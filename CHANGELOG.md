# Changelog

All notable changes to Relevance (及君) are documented here.
The version number lives in `scripts/newsdash/__init__.py` (`__version__`),
is emitted into `data/manifest.json` as `app_version`, and is shown on the
site under **Settings → About**. Bump it and add an entry here whenever a
round of significant changes lands. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/); versions follow semver
(minor = feature round, patch = fixes).

## [0.7.0] — 2026-07-26

### Added
- **Item-level Chinese translation** (`site.translate`,
  `scripts/newsdash/translate.py`) — foreign-language items get `title_zh` /
  `summary_zh`, so Chinese mode reads the whole feed instead of only the
  natively-Chinese sources. Closes the "ZH item translation" v0.2 candidate.
  Off by default; needs `LLM_API_KEY` like every other AI bolt-on. Three cost
  controls, because this is the only enrichment whose cost scales with item
  count: a `translated_from` fingerprint cache (unchanged items are never
  re-translated), a per-build `max_items` budget split evenly across sections,
  and `LLM_TRANSLATE_MODEL` / `LLM_TRANSLATE_EXTRA_BODY` so a cheap fast model
  can do the bulk work while a stronger one still writes the brief. Model
  output is not trusted: out-of-range or renumbered indices are dropped rather
  than smeared onto the wrong item. Titles and summaries only — a full-text
  article body is always the original.
- **Chinese source packs** `zh-news` and `zh-tech` — 澎湃新闻, 纽约时报中文网,
  德国之声, 法广, 自由亚洲, 华尔街见闻 / 量子位, 36氪, 少数派, 爱范儿, InfoQ,
  Solidot, 阮一峰, 美团技术团队. Every entry declares `lang: "zh"`.
- **`LLM_TIMEOUT` Variable** — read timeout for one completion (default 60,
  capped at 900). Shared/queued endpoints and reasoning models routinely
  exceed a minute on one call, which surfaced as a `ReadTimeout` that silently
  dropped the whole Threads block.

### Changed
- **Chinese mode no longer hides translated foreign items.** `content_lang.js`
  gains `localizedItem()` / `searchableText()`: a translated card renders its
  Chinese text, keeps the original headline as a small subtitle, carries a
  `译` badge, and matches searches in either language. Untranslated foreign
  items still stay hidden, as before.
- **Tag ids may contain CJK** (`^[a-z0-9一-鿿-]{2,32}$` in the sources
  and preset schemas), so a Chinese-first dashboard can show 「大模型」 rather
  than `llm` on its filter chips.
- Chinese typography for `[lang="zh-CN"]` content: looser line box, CJK font
  stack ahead of the theme's Latin faces, and mid-word break opportunities for
  Latin/URL runs embedded in CJK text.

### Fixed
- `APROPOS_OF_NOTHING_ENABLED` was documented as a kill switch but never
  passed through to the build step in `update.yml`, so setting it did nothing
  on a scheduled run.

## [0.6.0] — 2026-07-24

### Added
- **Per-thread interactive event timeline** — where a theme's story clearly
  unfolds over time, the LLM extracts 3–6 dated milestones from the day's
  items, the pipeline validates them (parsed, sorted, deduped, capped at 6,
  future dates rejected, item refs resolved like angles), and the frontend
  renders them as a hand-rolled, zero-dependency row of evenly-spaced dots
  under the thread title — tracing how the theme arose and where it stands
  today.

### Changed
- **"Why now" becomes "Why is it relevant to you?"** — the Threads relevance
  line now addresses the reader directly and is personalized against
  `interests.keywords` when a declared interest genuinely fits. The JSON
  field name (`why_now`) is unchanged; its length clip grows from 120 to 160
  characters per language.

## [0.5.3] — 2026-07-24

### Changed
- **papermod/blowfish Today reads top-to-bottom**: Top stories, then Top
  papers (then Following) stack in a single full-width column — sequential
  like the-type's feed — instead of the side-by-side two-column grid.

## [0.5.2] — 2026-07-24

Today-layout polish for the shared (papermod/blowfish) view.

### Changed
- **AI summary + Today's Image now share a two-column row** (image left,
  summary right — mirroring the-type's hero). Falls back gracefully: brief
  alone stays full-width, image alone stays in the grid.
- **Threads (or Highlights) is a full-width single column** above the grid;
  Top stories / Top papers / Following keep the two-column grid.
- **The masthead's bottom border is gone in every theme** — separation now
  comes from the scroll-ramped blur/shadow alone.
- **the-type's hero third line shows just the year** ("2026" / "2026年")
  instead of repeating the full date.

## [0.5.1] — 2026-07-23

Theme round follow-up: one design language for motion and the masthead.

### Changed
- **The staggered page fade-in and the scroll-ramped blurred sticky
  masthead now apply to all three themes**, not just one each: the fade
  moved from `the-type`-scoped CSS into the shared base (the shared Today
  layout gained the same stagger), and the masthead treatment moved from
  `blowfish.css` into `assets/styles.css` with a per-theme blur tint
  (`--mast-rgb`).
- **The sticky masthead is now full-bleed** — it escapes the centered
  column and spans the whole viewport (`margin-inline: calc(50% - 50vw)`
  with compensating padding; `html { overflow-x: clip }` guards against the
  scrollbar-width phantom overflow, and the scroll listener moved to a
  document-level capture listener so the ramp survives root-overflow
  retargeting).

## [0.5.0] — 2026-07-23

Theme round.

### Added
- **PaperMod theme** (`papermod`, 纸墨) replaces "Newsprint" — an adaptation
  of [hugo-PaperMod](https://github.com/adityatelange/hugo-PaperMod) (MIT):
  monochrome palette, bordered entry cards with a hover lift, title-left /
  nav-right masthead, system fonts only.
- **Lowkey Blowfish theme** (`blowfish`, 河豚) replaces "Bear" — an
  adaptation of [Blowfish](https://github.com/nunocoracao/blowfish) (MIT)
  after its `blowfish_lowkey` preset (congo scheme, fixed header): zinc
  neutrals, violet accent, tinted tag pills, and a **sticky masthead whose
  backdrop blur fades in with scroll** (opacity ramps over the first 300px,
  like Blowfish's fixed header; opaque fallback where `backdrop-filter` is
  unsupported).
- **`the-type`'s staggered fade-in now plays on every tab** — News, Papers,
  Clippings, Settings, and the reader, not just Today. In-view re-renders
  (e.g. typing in the feed search) don't replay it.
- **Theme design credits** line under the Settings theme picker (The Type ·
  PaperMod · Blowfish).

### Changed / Deprecated
- Theme keys `nyt`/`bear` are **deprecated aliases** of
  `papermod`/`blowfish`: stored preferences migrate on first load, configs
  and setup issues using the old keys still validate and are normalized —
  nothing breaks. Bear's ʕ•ᴥ•ʔ wordmark retires with the theme.

## [0.4.3] — 2026-07-24

### Fixed
- Apropos-of-Nothing now falls back to keyless Google News RSS when GDELT is rate-limited or returns nothing. GDELT throttles GitHub's shared runner IPs wholesale (429 on every attempt since 2026-07-14), so the v0.4.2 backoff and broadened query alone never recovered the card. The fallback runs the same cleaned search terms against Google News with its own two-tier query — exact quoted phrases over the last 14 days, then unquoted broadened terms over 30 days when the niche query comes back empty — feeds results into the existing candidate/summary flow, and is best-effort: any failure logs and skips without failing the build.

## [0.4.2] — 2026-07-24

### Fixed
- Apropos-of-Nothing card had stopped appearing (0 of the last 40 builds): GDELT rate-limits GitHub's shared runner IPs and the single attempt gave up, zero-result niche queries skipped silently, and one malformed LLM response killed the run. Now: 429 backoff (20s/40s), a broadened unquoted 2-week fallback query when the exact-phrase search has no hits, one retry on malformed LLM JSON, and every skip path logs.

## [0.4.1] — 2026-07-23

### Fixed
- Threads · 线索 never generated on scheduled builds: thinking-mode models
  (deepseek-v4-flash thinks by default) exhausted the 4000-token cap on
  hidden reasoning (finish_reason=length, empty content). THREADS_MAX_TOKENS
  → 16000, and new `LLM_EXTRA_BODY` Variable passes provider-specific
  request keys, e.g. `{"thinking": {"type": "disabled"}}`.
- Threads section title is now monolingual per view: "Threads" (EN) /
  "线索" (ZH).

## [0.4.0] — 2026-07-23

Appearance round.

### Added
- **Designed dark variants for all three themes** — `the-type` gets a warm
  charcoal "Lamplight" palette, `nyt` a night-newsprint palette, and
  `bear`'s existing dark palette is promoted alongside them. Follows the
  system color scheme by default, with a Light/Dark/Auto override in
  Settings and a ☀/☾ toggle in the header, persisted per device. Scheme
  changes cross-fade smoothly (skipped under `prefers-reduced-motion`).
- **`the-type` Today hero now shows the latest update time.**
- **Time-aware poetic greetings** — six day slots, deterministic per day,
  bilingual (en/zh).

### Changed
- **`the-type`'s hardcoded ink colors tokenized** — a pure refactor; light
  rendering is unchanged.

## [0.3.0] — 2026-07-23

Threads · 线索 round.

### Added
- **Threads · 线索** — a build-time LLM keyword-aggregation block that
  replaces the client-computed Highlights block: up to `threads.max_threads`
  bilingual keyword-themes where at least two different sources converge
  today, each with a cognitively light gloss, a "why now" occasion line, a
  convergence verdict, and per-source angles that link back to the
  underlying items. One bilingual LLM call per scope; works with any
  OpenAI-compatible endpoint; gracefully falls back to Highlights whenever
  it's off, keyless, or the model returns too few threads.
- **Private-scope Threads** behind `threads.include_private` (default
  `false`, explicit consent) — a fully separated call over
  `category: "private"` input only, written encrypted-only to
  `threads-private.enc.json` (AAD `newsdash:v1:threads-private`); no
  plaintext variant exists regardless of site visibility. Ships dormant in
  this template (`threads.include_private: false`, no private sections
  configured) — custom private-section wiring exercised end-to-end.
- **Shared `scripts/newsdash/llm.py` client** — extracted from
  `summarize.py`'s OpenAI-compatible post/parse helpers, now shared by
  `summarize.py`, `apropos.py`, `todays_image.py`, and `threads.py`.
- **`LLM_THREADS_ENABLED` kill switch** (Variable) — turns Threads off
  without touching `LLM_API_KEY` or `site.json`.

### Fixed / Security
- **Archive plaintext leak (pre-existing)** — the rolling `archive.json`
  build loop did not filter by category, so once a private section existed
  on a `visibility: "public"` site, its items would have been archived into
  the *plaintext* archive alongside open/optional items. The loop now
  explicitly skips `category: "private"` sections before folding items into
  the archive map.

### Docs
- New `docs/THREADS_DESIGN.md` design note (Tamarkin's *Apropos of
  Something* + Latour's "Visualisation and Cognition").

## [0.2.0] — 2026-07-21

Onboarding & scheduling round.

### Added
- **First-deploy tutorial** — a one-time 5-slide setup checklist greets the
  first successful load, deep-linking to the deployer's own Issue form,
  Actions secrets page, and skill README; reopenable from Settings → About.
- **Guided 4-step skill workflow** (`skills/newsdash/SKILL.md` → "Guided
  setup"): ① Source Studio, a local gitignored HTML editor that hands the
  agent a source plan; ② Test & report, per-source health/freshness checks
  rendered as a chart; ③ Priority, an interview mapped onto
  `interests.*`/`weight` plus the new `ranking` knob; ④ Categories, custom
  nav tabs via `sections[]` metadata.
- **Homepage Highlights block** — top-scored items pooled across loaded
  sections with a per-source diversity cap (`site.json → ranking`:
  `highlights`, `max_per_source`).
- **Custom nav tabs** — `site.json → sections[]` gives custom sections
  bilingual labels, ordering, and a custom-only `kind` override.
- **Configurable update frequency** — `NEWSDASH_UPDATE_FREQ` repo variable
  (`2h` default / `3x` / `daily`) throttles the Actions cron at zero cost
  for skipped runs; settable from the setup Issue form or the skill.
  Recommended for private repos, which have limited free Actions minutes.

### Changed
- `docs/CONFIG_REFERENCE.md` / `docs/DATA_CONTRACT.md` document the new
  `ranking` and `sections[]` keys and manifest fields.

## [0.1.0] — 2026-07-19

Baseline: the Relevance template as of the 2026-07 restructure — rebrand
from "Personal Newsdash", tab merges (Clippings, unified Settings), the
private-source pipeline (`SRC_<ID>_URL`, AES-256-GCM envelope), source
discovery tooling (`scripts/discover_source.py`) and the Page Skill｜书童
maintainer skill.
