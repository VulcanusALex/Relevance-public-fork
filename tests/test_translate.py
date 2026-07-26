import json

import responses

from newsdash.translate import (
    build_cache,
    resolve_translate_endpoint,
    resolve_translate_extra_body,
    source_fingerprint,
    translate_items,
    translate_payloads,
)

CHAT_URL = "https://api.openai.com/v1/chat/completions"
ENV = {"LLM_API_KEY": "sk-test"}


def item(i, *, lang="en", score=0.5, title=None, summary="An English summary."):
    return {
        "id": f"id{i}", "title": title or f"Story {i}", "summary": summary,
        "lang": lang, "score": score, "source": "S",
    }


def completion(entries):
    return {"choices": [{"message": {"content": json.dumps({"items": entries})}}]}


def zh_entries(n, offset=0):
    return [{"i": k, "title": f"中文标题{k + offset}", "summary": f"中文摘要{k + offset}"}
            for k in range(n)]


# ---- off switches ---------------------------------------------------------

def test_no_api_key_makes_no_call():
    items = [item(1)]
    assert translate_items(items, {}, max_items=10) == 0
    assert "title_zh" not in items[0]


@responses.activate
def test_kill_switch_makes_no_call():
    items = [item(1)]
    env = {**ENV, "LLM_TRANSLATE_ENABLED": "0"}
    assert translate_items(items, env, max_items=10) == 0
    assert len(responses.calls) == 0


@responses.activate
def test_chinese_items_are_never_sent():
    items = [item(1, lang="zh"), item(2, lang="zh")]
    assert translate_items(items, ENV, max_items=10) == 0
    assert len(responses.calls) == 0


@responses.activate
def test_item_without_title_is_skipped():
    items = [{"id": "x", "title": "", "summary": "s", "lang": "en"}]
    assert translate_items(items, ENV, max_items=10) == 0
    assert len(responses.calls) == 0


# ---- the happy path -------------------------------------------------------

@responses.activate
def test_translates_and_records_fingerprint():
    responses.post(CHAT_URL, json=completion(zh_entries(2)))
    items = [item(1), item(2)]
    assert translate_items(items, ENV, max_items=10) == 2
    assert items[0]["title_zh"] == "中文标题0"
    assert items[1]["summary_zh"] == "中文摘要1"
    assert items[0]["translated_from"] == source_fingerprint(items[0])


@responses.activate
def test_batches_are_split_at_batch_size():
    # 8 pending items -> two calls (BATCH_SIZE is 6)
    responses.post(CHAT_URL, json=completion(zh_entries(6)))
    responses.post(CHAT_URL, json=completion(zh_entries(2, offset=6)))
    items = [item(i) for i in range(8)]
    assert translate_items(items, ENV, max_items=20) == 8
    assert len(responses.calls) == 2
    assert all("title_zh" in it for it in items)


# ---- cache ----------------------------------------------------------------

@responses.activate
def test_cache_hit_skips_the_network():
    items = [item(1)]
    cache = {"id1": {"title_zh": "缓存标题", "summary_zh": "缓存摘要",
                     "src": source_fingerprint(items[0])}}
    assert translate_items(items, ENV, max_items=10, cache=cache) == 0
    assert len(responses.calls) == 0
    assert items[0]["title_zh"] == "缓存标题"


@responses.activate
def test_changed_source_text_invalidates_the_cache():
    responses.post(CHAT_URL, json=completion(zh_entries(1)))
    items = [item(1, title="Rewritten headline")]
    cache = {"id1": {"title_zh": "旧标题", "summary_zh": "旧摘要", "src": "staleeeeeeee"}}
    assert translate_items(items, ENV, max_items=10, cache=cache) == 1
    assert items[0]["title_zh"] == "中文标题0"


def test_build_cache_ignores_untranslated_and_malformed_rows():
    cache = build_cache([
        {"id": "a", "title_zh": "有", "summary_zh": "摘要", "translated_from": "fp1"},
        {"id": "b", "title": "no translation"},
        {"no_id": True, "title_zh": "孤儿"},
        "not a dict",
    ])
    assert list(cache) == ["a"]
    assert cache["a"]["src"] == "fp1"


# ---- budget ---------------------------------------------------------------

@responses.activate
def test_budget_translates_highest_scoring_first():
    responses.post(CHAT_URL, json=completion(zh_entries(2)))
    items = [item(1, score=0.1), item(2, score=0.9), item(3, score=0.5)]
    assert translate_items(items, ENV, max_items=2) == 2
    assert len(responses.calls) == 1
    assert "title_zh" in items[1] and "title_zh" in items[2]  # 0.9 and 0.5
    assert "title_zh" not in items[0]                          # 0.1 dropped


@responses.activate
def test_payload_budget_is_shared_across_sections():
    responses.post(CHAT_URL, json=completion(zh_entries(2)))
    payloads = {
        "news": {"items": [item(1), item(2)]},
        "papers": {"items": [item(3), item(4)]},
    }
    assert translate_payloads(payloads, ENV, max_items=2) == 2
    # budget exhausted by news; papers never reaches the network
    assert len(responses.calls) == 1
    assert all("title_zh" not in it for it in payloads["papers"]["items"])


# ---- untrusted model output ----------------------------------------------

@responses.activate
def test_out_of_range_index_is_dropped_not_misapplied():
    responses.post(CHAT_URL, json=completion(
        [{"i": 0, "title": "对的", "summary": "s"},
         {"i": 99, "title": "越界", "summary": "s"}]))
    items = [item(1), item(2)]
    assert translate_items(items, ENV, max_items=10) == 1
    assert items[0]["title_zh"] == "对的"
    assert "title_zh" not in items[1]


@responses.activate
def test_empty_title_from_model_is_dropped():
    responses.post(CHAT_URL, json=completion([{"i": 0, "title": "   ", "summary": "s"}]))
    items = [item(1)]
    assert translate_items(items, ENV, max_items=10) == 0
    assert "title_zh" not in items[0]


@responses.activate
def test_http_error_leaves_items_untouched():
    responses.post(CHAT_URL, json={"error": "nope"}, status=500)
    items = [item(1)]
    assert translate_items(items, ENV, max_items=10) == 0
    assert "title_zh" not in items[0]


@responses.activate
def test_malformed_json_leaves_items_untouched():
    responses.post(CHAT_URL, json={"choices": [{"message": {"content": "not json"}}]})
    items = [item(1)]
    assert translate_items(items, ENV, max_items=10) == 0
    assert "title_zh" not in items[0]


# ---- endpoint / extra-body resolution ------------------------------------

def test_translate_model_overrides_the_brief_model():
    env = {"LLM_MODEL": "big-model", "LLM_TRANSLATE_MODEL": "fast-model"}
    assert resolve_translate_endpoint(env)[1] == "fast-model"


def test_translate_model_defaults_to_the_shared_model():
    assert resolve_translate_endpoint({"LLM_MODEL": "big-model"})[1] == "big-model"


def test_translate_extra_body_overrides_the_shared_one():
    env = {"LLM_EXTRA_BODY": '{"a": 1}',
           "LLM_TRANSLATE_EXTRA_BODY": '{"enable_thinking": false}'}
    assert resolve_translate_extra_body(env) == {"enable_thinking": False}


def test_translate_extra_body_falls_back_to_the_shared_one():
    assert resolve_translate_extra_body({"LLM_EXTRA_BODY": '{"a": 1}'}) == {"a": 1}
