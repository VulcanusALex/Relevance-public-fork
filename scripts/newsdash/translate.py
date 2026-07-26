"""Optional item-level Simplified-Chinese translation.

Foreign-language items get a ``title_zh``/``summary_zh`` pair so a Chinese
reader sees the whole feed in Chinese instead of only the natively-Chinese
sources. Same bolt-on discipline as summarize.py: zero HTTP calls whenever
``LLM_API_KEY`` is absent, ``LLM_TRANSLATE_ENABLED=0``, the site config turns
it off, or nothing needs translating. The core pipeline stays LLM-free.

Three cost controls, because this is the only enrichment that scales with
item count rather than being one call per build:

- **Cache.** Callers pass the previous build's items; an item whose source
  text fingerprint is unchanged reuses its stored translation. With a 24h
  news window and a 2-hourly cron, the steady state is a handful of new
  items per build rather than the whole feed.
- **Budget.** ``max_items`` caps how many items one build may translate.
  Highest-scoring items win, and the shortfall is logged rather than
  silently dropped.
- **Separate model.** ``LLM_TRANSLATE_MODEL`` / ``LLM_TRANSLATE_EXTRA_BODY``
  override the daily-brief model, so a cheap fast model can do the bulk
  translation while a stronger one writes the brief. Needed in practice:
  some reasoning models refuse ``enable_thinking: false`` and burn ~90% of
  their output budget on hidden reasoning per batch.

Batches run concurrently over per-thread sessions (``requests.Session`` is
not thread-safe), which matters on shared endpoints where a single small
batch can take minutes of queueing.
"""

from __future__ import annotations

import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Mapping

import requests

from .http import make_session
from .llm import (
    extract_json, post_chat, resolve_endpoint, resolve_extra_body, resolve_timeout,
)

TARGET_LANG = "zh"
BATCH_SIZE = 6
MAX_WORKERS = 3
# Generous: a 6-item batch of translations is well under this, but reasoning
# models spend part of the same budget on hidden chain-of-thought first.
MAX_TRANSLATE_TOKENS = 4000
SUMMARY_INPUT_MAX = 400

SYSTEM_PROMPT = (
    "你是一位专业的新闻编译，为一个中文读者的个人资讯站把外文条目译成简体中文。要求：\n"
    "1) 标题按中文新闻标题的习惯改写，简洁有力，不要英式长句，不要翻译腔；\n"
    "2) 摘要意译优先，通顺自然，不逐词直译，不添加原文没有的信息，也不做评论；\n"
    "3) 人名、地名、机构名使用通行中文译名，没有通行译名的保留原文；\n"
    "4) 学术与技术术语首次出现可用「中文（English）」的形式；\n"
    "5) 如果某条已经是中文，原样返回。\n"
    "只返回一个 json 对象，形如："
    '{"items":[{"i":0,"title":"中文标题","summary":"中文摘要"}]}，'
    "i 必须与输入条目的 i 一致，且每个输入条目都要有对应输出。"
)

_local = threading.local()


def _session() -> requests.Session:
    """One session per worker thread; requests.Session is not thread-safe."""
    sess = getattr(_local, "session", None)
    if sess is None:
        sess = _local.session = make_session()
    return sess


def source_fingerprint(item: Mapping) -> str:
    """Identity of the text that was translated, so edited items re-translate."""
    raw = f"{item.get('title') or ''}\x1f{item.get('summary') or ''}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def build_cache(previous_items: list[dict]) -> dict[str, dict]:
    """item id -> stored translation, from a previous build's payload items."""
    cache: dict[str, dict] = {}
    for it in previous_items or []:
        if not isinstance(it, dict):
            continue
        item_id, title_zh = it.get("id"), it.get("title_zh")
        if not item_id or not title_zh:
            continue
        cache[item_id] = {
            "title_zh": title_zh,
            "summary_zh": it.get("summary_zh") or "",
            "src": it.get("translated_from") or "",
        }
    return cache


def resolve_translate_endpoint(env: Mapping[str, str]) -> tuple[str, str]:
    base_url, model = resolve_endpoint(env)
    return base_url, (env.get("LLM_TRANSLATE_MODEL") or model).strip()


def resolve_translate_extra_body(env: Mapping[str, str]) -> dict:
    """LLM_TRANSLATE_EXTRA_BODY, falling back to the shared LLM_EXTRA_BODY.

    Kept separate because the translation model and the brief model are often
    different providers/families with incompatible knobs (e.g. one accepts
    ``enable_thinking: false`` and the other rejects it outright).
    """
    if (env.get("LLM_TRANSLATE_EXTRA_BODY") or "").strip():
        return resolve_extra_body({"LLM_EXTRA_BODY": env["LLM_TRANSLATE_EXTRA_BODY"]})
    return resolve_extra_body(env)


def _needs_translation(item: Mapping) -> bool:
    return (item.get("lang") or "en") != TARGET_LANG and bool(item.get("title"))


def _translate_batch(batch: list[dict], base_url: str, api_key: str, model: str,
                     extra_body: dict, timeout: int) -> dict[int, dict]:
    """Return {index_in_batch: {"title","summary"}}; {} on any failure."""
    payload = {
        "items": [
            {
                "i": n,
                "title": it["title"],
                "summary": (it.get("summary") or "")[:SUMMARY_INPUT_MAX],
            }
            for n, it in enumerate(batch)
        ]
    }
    try:
        content = post_chat(
            base_url, api_key, model,
            [{"role": "system", "content": SYSTEM_PROMPT},
             {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            _session(), json_mode=True, max_tokens=MAX_TRANSLATE_TOKENS,
            extra_body=extra_body, timeout=timeout,
        )
        result = extract_json(content)
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "?"
        detail = ""
        if exc.response is not None:
            detail = exc.response.text.strip().replace(api_key, "***")[:200]
        print(f"[translate] error: HTTPError ({status}) {detail}")
        return {}
    except Exception as exc:  # noqa: BLE001 — resilience by design
        print(f"[translate] error: {type(exc).__name__}: {str(exc)[:200]}")
        return {}

    out: dict[int, dict] = {}
    for entry in result.get("items", []):
        if not isinstance(entry, dict):
            continue
        idx = entry.get("i")
        title = (entry.get("title") or "").strip()
        # Index must land inside this batch: a model that renumbers or invents
        # rows must not smear one item's translation onto another.
        if not isinstance(idx, int) or not 0 <= idx < len(batch) or not title:
            continue
        out[idx] = {"title": title, "summary": (entry.get("summary") or "").strip()}
    return out


def translate_items(items: list[dict], env: Mapping[str, str], *,
                    max_items: int, cache: Mapping[str, dict] | None = None,
                    label: str = "") -> int:
    """Attach title_zh/summary_zh in place. Returns the number newly translated.

    Cached hits are applied without any HTTP call. Items are serialized dicts
    (post ``Item.to_dict``), so this runs on assembled payloads.
    """
    api_key = env.get("LLM_API_KEY", "").strip()
    if not api_key or env.get("LLM_TRANSLATE_ENABLED") == "0":
        return 0

    cache = cache or {}
    pending: list[dict] = []
    for item in items:
        if not _needs_translation(item):
            continue
        fingerprint = source_fingerprint(item)
        hit = cache.get(item.get("id"))
        if hit and hit.get("src") == fingerprint:
            item["title_zh"] = hit["title_zh"]
            item["summary_zh"] = hit["summary_zh"]
            item["translated_from"] = fingerprint
            continue
        pending.append(item)

    if not pending:
        return 0

    # Budget: translate the most relevant items first, and say what was cut.
    pending.sort(key=lambda it: it.get("score") or 0, reverse=True)
    if len(pending) > max_items:
        print(f"[translate{label}] budget {max_items}: "
              f"{len(pending) - max_items} lower-scoring items left untranslated")
        pending = pending[:max_items]

    base_url, model = resolve_translate_endpoint(env)
    extra_body = resolve_translate_extra_body(env)
    timeout = resolve_timeout(env)
    batches = [pending[i:i + BATCH_SIZE] for i in range(0, len(pending), BATCH_SIZE)]

    with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(batches))) as pool:
        results = list(pool.map(
            lambda b: _translate_batch(
                b, base_url, api_key, model, extra_body, timeout),
            batches))

    done = 0
    for batch, mapping in zip(batches, results):
        for idx, translated in mapping.items():
            item = batch[idx]
            item["title_zh"] = translated["title"]
            item["summary_zh"] = translated["summary"]
            item["translated_from"] = source_fingerprint(item)
            done += 1

    print(f"[translate{label}] {done}/{len(pending)} items translated "
          f"in {len(batches)} batches (model={model})")
    return done


def translate_payloads(payloads: dict[str, dict], env: Mapping[str, str], *,
                       max_items: int,
                       caches: Mapping[str, Mapping[str, dict]] | None = None,
                       ) -> int:
    """Translate every section payload, sharing one budget across sections."""
    caches = caches or {}
    remaining = max_items
    total = 0
    for section, payload in payloads.items():
        if remaining <= 0:
            break
        done = translate_items(
            payload.get("items", []), env,
            max_items=remaining, cache=caches.get(section), label=f":{section}")
        total += done
        remaining -= done
    return total
