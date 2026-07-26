# 配置手册——「想改 X → 编辑 Y」

[English](CONFIG_REFERENCE.md) · 适用于 `config/*.json`、`config/presets/*.json`、`.github/workflows/update.yml`。

**核心方针**（承自 ai-news-radar）：密钥进 **Secrets**；调参进**配置文件**；GitHub Variables 只当**急停开关**。以下一切都是纯 JSON，由 `config/schema/` 里的 Schema 校验——`python scripts/validate_config.py` 会准确告诉你哪里不对。

## 1. 一分钟总览（出厂默认）

| 维度 | 默认值 | 位置 |
|---|---|---|
| 更新频率 | 每 2 小时（`17 */2 * * *`） | `update.yml` 的 cron 行 |
| 新闻窗口 | 24 小时 | `site.json → windows.news_hours` |
| 论文窗口 | 7 天 | `windows.papers_days` |
| 归档保留 | 14 天（上限 3000 条） | `windows.archive_days` |
| 启用的信源包 | `ai-news`、`general-news` | `sources.json → presets` |
| 主题 / 语言 | `the-type` / `en` | `site.json` |
| 可见性 | `public` | `site.json → visibility` |

## 2. `config/site.json`

| 键 | 取值 | 作用 |
|---|---|---|
| `title`、`subtitle` | 字符串 | 报头文字与 `<title>` |
| `visibility` | `"public"` \| `"private"` | **public**：新闻/论文明文，任何私密栏目永远加密。**private**：*所有*文件加密、站点直接进口令门；缺 `NEWSDASH_PASSPHRASE` 时构建**直接失败** |
| `languages` | `["en","zh"]` 的子集 | 提供哪些界面语言 |
| `default_language` | `"en"` \| `"zh"` | 访客切换之前的默认界面语言与内容语言 |
| `theme` | `"the-type"` \| `"papermod"` \| `"blowfish"` | 默认主题（访客可切换，按浏览器记忆）。旧值 `nyt`/`bear` 仍可通过校验，并自动映射为 `papermod`/`blowfish`。 |
| `timezone` | IANA 名称 | 日界与开窗边界（显示用访客本地时钟） |
| `windows.*` | 整数 | 见总览表；Schema 限定合理范围 |
| `threads.*` | 对象 | 「线索 · Threads」AI 关键词聚合模块（生效时取代 Highlights）——见 §2c |
| `translate.*` | 对象 | 外文条目的中文翻译——见 §2d |

### 2c. `threads` ——「线索 · Threads」AI 关键词聚合模块

```json
"threads": { "enabled": true, "max_threads": 6, "include_private": false }
```

| 键 | 取值 | 默认 | 作用 |
|---|---|---|---|
| `threads.enabled` | 布尔 | `true` | 构建 LLM 生成的**线索**区块。只有在配置了 `LLM_API_KEY`（§4a）时才真正生效，`--smoke` 下永不运行；关闭、无 Key，或模型返回的可用线索少于 2 条时，前端回退渲染既有的 Highlights 区块（遵循 `site.ranking`） |
| `threads.max_threads` | 整数，`2`–`6` | `6` | 每次构建的线索条数上限（Schema 强制范围） |
| `threads.include_private` | 布尔 | `false` | **显式同意开关。** 开启后会把你私密栏目的条目标题与摘要发送到你配置的 LLM 端点（§4a）——这是一次完全独立的第二次调用，依然用你自己的 Key 和端点，但仍然是离开你基础设施的第三方网络流量。输出永远只以加密形式写出（`threads-private.enc.json`），不论站点 `visibility` 为何都没有明文版本 |

线索取代 Today 页面上原本客户端计算的 Highlights 区块：最多 `max_threads`
条本次构建的 LLM 判定为「今日至少两个不同信源都触及」的关键词主题，各附
双语释义、一句「为何是现在」、一个收敛度判定，以及指回原始条目的逐信源
angle。确切载荷结构与 public/private 范围划分见 `docs/DATA_CONTRACT.md`
的 `threads.json` 一节。

### 2d. `translate` —— 外文条目的中文翻译

```json
"translate": { "enabled": true, "max_items": 40 }
```

| 键 | 取值 | 默认 | 作用 |
|---|---|---|---|
| `translate.enabled` | 布尔 | `false` | 为 `lang != "zh"` 的条目生成 `title_zh` / `summary_zh`。同样需要 `LLM_API_KEY`（§4a），`--smoke` 下永不运行；Variable `LLM_TRANSLATE_ENABLED=0` 是急停开关 |
| `translate.max_items` | 整数，`1`–`200` | `40` | **单次构建**最多翻译多少条，所有栏目共享这一个预算，且按栏目均分（news 的 24 小时窗口体量远大于 papers 的 7 天窗口，先到先得会让 papers 一条都分不到）；某栏目没用完的份额顺延给下一个。超出预算的部分按 `score` 从低到高丢弃，并在日志里写明丢了几条——不做静默截断 |

翻译是唯一一个**开销随条目数增长**的 AI 功能（其余都是每次构建一两次调用），
所以有三重成本控制：

1. **缓存。** 每次构建先读上一次的 `news.json` / `papers.json`，条目的
   `title`+`summary` 指纹（`translated_from` 字段）没变就直接复用已有译文，
   不发请求。24 小时窗口配 2 小时 cron，稳态下每次只有个位数新条目需要翻译。
2. **预算。** 见上面的 `max_items`。
3. **独立模型。** Variable `LLM_TRANSLATE_MODEL` 与 `LLM_TRANSLATE_EXTRA_BODY`
   可以让翻译走一个便宜快速的模型，而每日简报仍用强模型（§4a）。这在实践中
   是必需的：部分推理模型拒绝 `enable_thinking: false`，会把约 90% 的输出预算
   花在隐藏的思维链上，逐批翻译时代价高得离谱。

只翻译标题与摘要。全文阅读器里的正文永远是原文——`translate.py` 不碰它。
前端行为：界面切到中文时，有译文的外文条目会正常出现在信息流里（没有译文的
外文条目仍然被隐藏），卡片标记 `译` 角标，原标题以小字副标题保留，搜索框中
英文都能命中。

## 3. `config/sources.json`

```jsonc
{
  "presets": ["ai-news", "general-news"],        // 启用的信源包
  "interests": {
    "keywords": ["data visualization", "LLM"],   // 供给评分公式里 0.35 的相关度项
    "boost": 0.15                                 // 命中任一关键词的额外加分（0–0.5）
  },
  "sources": [ /* 自定义信源 + 对预置信源的覆盖 */ ],
  "tag_rules": [                                  // 全局标签规则：作用于该栏目的所有
    { "tag": "llm", "any": ["LLM", "大模型"] },    // 信源（包内规则只作用于本包信源）；
    { "tag": "vis", "any": ["chart"], "section": "papers" }  // 省略 section 则覆盖全部内容栏目
  ]
}
```

**评分公式**：`0.45·新鲜度 + 0.35·关键词相关度 + 0.20·信源权重`；新鲜度按指数衰减（半衰期：新闻 12 小时 / 论文 84 小时）。信源报告了引用数的论文改用
`0.35·新鲜度 + 0.25·相关度 + 0.15·权重 + 0.25·引用影响力`（对数缩放，约 1000 次引用饱和），高被引论文优先展示——前端的"优先"排序与今日页都基于此。

**按 id 覆盖预置信源**——同 `id` 条目按字段合并：

```json
{ "id": "hn_frontpage_ai", "enabled": false }
{ "id": "verge_ai", "weight": 0.4 }
```

**`enabled`**：`true`（常开）· `false`（关闭）· `"auto"`（`secret_ref` 列出的环境变量齐备时开——有密钥就自动开）。不动配置的急停：把 GitHub *Variable* `<信源ID大写>_ENABLED` 设为 `0`（如 `HN_FRONTPAGE_AI_ENABLED=0`）。

## 4. 信源类型

| `type` | 默认类别 | 必填 | 说明 |
|---|---|---|---|
| `rss` | open | `url` | 可加 `keywords` 做标题过滤；若 RSS/Atom 自带足量正文，会自动进入站内全文阅读 |
| `opml` | open | `url` 或 `path` | `RSS_MAX_FEEDS` 限制展开数（默认 10） |
| `feed-json` | open | `url` | JSON Feed 1.x 或裸数组 |
| `static-page` | open | `url`（+ `query` CSS 选择器） | 条目以构建时间为时间戳 |
| `arxiv` | optional | `query` | 如 `cat:cs.HC OR cat:cs.GR`，或 `au:"Jane Doe"` |
| `openalex` | optional | `query` 和/或 `filter` | 只有配 `OPENALEX_API_KEY` 才可靠 |
| `crossref` | optional | `issn` 列表或 `query` | 期刊追踪；按记录创建日期算新旧 |
| `semanticscholar` | optional | `query` | 免密钥尽力而为 |

通用字段：`id`（snake_case，唯一）、`name`、`section`（`news`/`papers`/`following`/`private`）、`weight`（0–1，默认 0.8）、`max_results`（默认 50）、`lang`（`"zh"`/`"en"` 固定该信源条目的语言；省略则逐条自动检测）。当前界面语言也会筛选可见新闻/研究内容：英文模式只显示英文条目；中文模式显示中文条目，以及已翻译的外文条目（§2d）——未翻译的外文条目仍然隐藏。Schema **拒绝**在 `category: "private"` 信源上出现 `url`/`path`。

v1 的全文阅读器没有配置开关。仅对 RSS/Atom 信源，若 feed 条目本身提供足量嵌入正文，管线会标记 **可阅读全文**，把清洗后的纯文本写入 `data/articles/`，前端通过 `#/read/<section>/<item_id>` 打开。只有摘要的 feed 仍与过去一样跳转到原站。

### 关注学者与实验室（`following` 栏目）

把任意信源指向 `section: "following"`，就会得到独立的"关注"导航页，按被关注对象分组。最合适的是带 `filter` 的 `openalex` 信源——复制粘贴模板见 `examples/follows.sources.snippet.json`：

```json
{ "id": "follow_jane_doe", "type": "openalex", "section": "following",
  "name": "Jane Doe", "filter": "authorships.author.id:A5023888391" }
```

在 <https://openalex.org> 搜索学者，作者页 URL 结尾即 `A…` id；实验室/机构用 `authorships.institutions.lineage:I…`。arXiv 作者检索（`au:"Jane Doe"`）和实验室博客 RSS 指向同一栏目同样可行。全部免密钥——零 Secret 构建保持绿色。

### 私密 URL 信源

当抓取一个信源需要带权限的 URL 或 Token 时，把它归为**私密**
（`category: "private"`）——Schema **拒绝**在这类条目上出现
`url`/`path`，地址因此永远不会进仓库。改用 `secret_ref` 指定**唯一一个**
GitHub Secret，其*值*就是完整的凭据 URL（必须以 `https://` 开头）；构建时
才读进内存，绝不写回配置、日志或任何输出文件。支持私密 URL 的
`type`：`rss`、`feed-json`、`static-page`。`section` 默认为
`"private"`——前端把它渲染成独立的锁定（🔒）页面，解锁后才可见，且只有
你真的配置了私密信源时才会出现。

```json
{ "id": "my_feed", "category": "private", "type": "rss",
  "section": "private", "name": "我的私密信源",
  "enabled": "auto", "secret_ref": ["SRC_MY_FEED_URL"] }
```

Secret 名必须匹配 `^SRC_[A-Z0-9_]+$`（约定写法：`SRC_<ID>_URL`，`<ID>` 取
信源 `id` 的大写）。`enabled: "auto"` 用的正是 §3 里那条通用规则：
`secret_ref` 列出的密钥全部齐备就开——这里就是那唯一一个
`SRC_<ID>_URL`。不设置它，信源会干净地跳过，`skip_reason` 为
`"not_configured"`（零 Secret 构建照样保持绿色）；`validate_config.py`
会打印 `waiting: <id> (set secret: SRC_…)` 提示。`<ID>_ENABLED=0` 急停开关
对私密信源同样有效，优先级最高。

### 4a. 可选 AI 增强功能（每日简报 + 今日一图 + 无关一则 + 线索 · Threads）

不是信源——一个构建时的附加功能，默认关闭，没有任何配置文件字段（所有开关都是环境变量，读取方式与 `CONTACT_MAILTO`/`OPENALEX_API_KEY` 完全一致）。只在服务端运行：用你自己的 Key，绝非访客提供的 Key。构建会分别请求英文与中文摘要；只有找到 CC0 图片时才追加一次简短图片说明调用，并且每次定时构建最多一次图库检索（绝不按访客次数调用）——按设计做了预算控制。
此外，它也可以让 LLM 先根据当前 `news`/`papers` 标题与短摘要提出一个刻意离题的公开新闻检索词，再通过 GDELT 的公开 DOC API 检索一次，并把结果写成一个带来源链接的“无关一则”卡片。

| 配置这个 Secret…… | ……就会得到 |
|---|---|
| `LLM_API_KEY` | 今日页面问候语后出现按语言分别生成的 AI 每日简报，「头条」「优选论文」栏目各附一行对应语言摘要；今日页末尾还会出现“无关一则”卡片，链接到一条刻意偏离当前信息流的公开新闻 |
| `LLM_API_KEY` **加上** `SMITHSONIAN_API_KEY` | 上述功能，外加「今日一图」栏目：从 [Smithsonian Open Access API](https://www.si.edu/openaccess) 中挑选一张与当日内容有松散、创意关联的公共领域图片，附一句 AI 生成的说明与来源链接 |
| `LLM_API_KEY`（配合 `threads.enabled`，默认开启） | Today 页面出现「线索 · Threads」区块：最多 `threads.max_threads` 条双语关键词主题，覆盖今日至少两个不同信源的共同话题，取代原本客户端计算的 Highlights 区块。设 `threads.include_private: true` 还会对私密栏目跑一次完全独立、只加密输出的调用（§2c） |

`LLM_API_KEY` 面向任何 OpenAI Chat Completions 兼容端点
（`{LLM_BASE_URL}/chat/completions`，`Authorization: Bearer`）——OpenAI、
OpenRouter、Groq、Together、自建 Ollama/vLLM 均可；用 `LLM_BASE_URL` /
`LLM_MODEL` 两个 Variable 调整端点/模型（默认：`https://api.openai.com/v1`、
`gpt-4o-mini`）。`SMITHSONIAN_API_KEY` 在 <https://api.data.gov/signup/>
免费申请——该 Key 通用于所有 api.data.gov API，包括 Smithsonian。

硬性保证：

- 只读取你的 `news`/`papers` 条目。
- “无关一则”只把新闻/论文标题与短摘要发给你配置的 LLM，再检索 GDELT 的公开新闻；访客浏览器不会为这张卡片联系 LLM 或 GDELT。
- 如果 GDELT 被限流，或公开新闻检索没有可用结果，这次构建只会省略“无关一则”
  卡片；不会让仪表盘失败或降级。
- 英文与中文摘要分别生成；每个摘要都会读取英中两种输入，但优先围绕目标语言。
- 「线索」每次构建**每个范围只调用一次**双语 LLM（公开一次；只有开启
  `threads.include_private` 时才会对私密类别输入再跑一次完全独立的调用）；
  `--smoke` 下永不运行；关闭、无 Key，或模型返回不足 2 条可用线索时，
  一律回退到 Highlights 区块。
- `--smoke` 时**绝不**发出任何网络请求，无论配置了哪些 Key。
- 只有 Smithsonian 明确标注 `usage.access: "CC0"` 的图片才会展示——权利
  状态不确定的结果一律视为「今日无图」。
- 与其他任何栏目遵循完全相同的公开/私密加密规则：`visibility: "public"`
  时明文，`visibility: "private"` 时加密。私密范围「线索」是唯一例外——
  即使站点 `visibility: "public"`，输出也永远只加密。
- `LLM_SUMMARY_ENABLED=0` / `TODAYS_IMAGE_ENABLED=0` /
  `APROPOS_OF_NOTHING_ENABLED=0` / `LLM_THREADS_ENABLED=0`（Variable）可在
  保留 Key 的情况下单独急停某个 AI 功能。

确切的载荷结构见 `docs/DATA_CONTRACT.md` 的 `insights.json` 与
`threads.json` 两节。

## 5. 信源包（`config/presets/<id>.json`）

```json
{
  "id": "academic-hci",
  "name": { "en": "Academic · HCI", "zh": "学术 · 人机交互" },
  "category": "optional",
  "section": "papers",
  "sources": [
    { "id": "arxiv_hci", "type": "arxiv", "name": "arXiv cs.HC",
      "query": "cat:cs.HC", "max_results": 60, "weight": 1.0 }
  ],
  "tag_rules": [
    { "tag": "eval-study", "any": ["user study", "participants"] }
  ]
}
```

在 `sources.json` 的 `presets` 里加上 `"academic-hci"` 即启用。`tag_rules` 只作用于**本包自己的信源**——AI 包的规则不会给 BBC 的新闻打标签。

## 6. Secrets 与 Variables 总表

| 名称 | 类型 | 谁需要 |
|---|---|---|
| `NEWSDASH_PASSPHRASE` | Secret | 一切加密（私密栏目；`visibility:"private"` 时全站） |
| `OPENALEX_API_KEY` | Secret | 稳定的 `openalex` |
| `FOLLOW_OPML_B64` | Secret | 私人 OPML |
| `LLM_API_KEY` | Secret | AI 每日简报 + 分栏摘要 + 无关一则（§4a） |
| `SMITHSONIAN_API_KEY` | Secret | 今日一图（§4a）；需同时配置 `LLM_API_KEY` |
| `SRC_<ID>_URL` | Secret | 某个私密信源（`category: "private"`、`secret_ref`）的凭据 URL——见 §4 |
| `CONTACT_MAILTO` | Variable | CrossRef/OpenAlex 礼貌池 |
| `<ID>_ENABLED` | Variable | 设 `0` = 急停信源 `<id>` |
| `RSS_MAX_FEEDS` | Variable | OPML 展开上限 |
| `LLM_BASE_URL` / `LLM_MODEL` | Variable | AI 端点与模型（§4a） |
| `LLM_TIMEOUT` | Variable | 单次 LLM 调用的读超时秒数（默认 `60`，上限 `900`）。共享/排队型推理端点，或会先思考再输出的推理模型，单次调用经常超过一分钟——超时会让整个区块静默消失，把这个值调大即可 |
| `LLM_TRANSLATE_MODEL` / `LLM_TRANSLATE_EXTRA_BODY` | Variable | 只给中文翻译用的模型与请求体补丁；不设则沿用 `LLM_MODEL` / `LLM_EXTRA_BODY`（§2d） |
| `LLM_SUMMARY_ENABLED` / `TODAYS_IMAGE_ENABLED` / `APROPOS_OF_NOTHING_ENABLED` / `LLM_THREADS_ENABLED` / `LLM_TRANSLATE_ENABLED` | Variable | 设 `0` = 急停对应 AI 功能 |

## 7. 「想改 X」速查表

| 我想…… | 改这里 |
|---|---|
| 更快/更慢更新 | `update.yml` 的 cron（公开仓库可用 `*/30 * * * *`；私有仓库注意每月 2000 分钟） |
| 更长的新闻窗口 | `site.json → windows.news_hours` |
| 开关外文条目的中文翻译 | `site.json → translate.enabled`，或 Variable `LLM_TRANSLATE_ENABLED=0`（§2d） |
| 翻译花太多钱/太慢 | 调低 `site.json → translate.max_items`，或用 `LLM_TRANSLATE_MODEL` 换个便宜快模型（§2d） |
| 论文回看更久 | `windows.papers_days` |
| 归档留更久 | `windows.archive_days` |
| 关掉某个预置源 | `sources.json` 加 `{ "id": "...", "enabled": false }` |
| 追踪一本期刊 | 新建 crossref 信源，填它的 `issn` |
| 关注某学者/实验室 | openalex 信源加 `filter` + `section: "following"`（见 §4） |
| 给全站加主题标签 | `sources.json` 顶层 `tag_rules`（见 §3） |
| 加一个私密信源 | 加一条配置（`category: "private"`、`secret_ref`）+ 设一个对应的 `SRC_<ID>_URL` Secret（见 §4） |
| 把某信源标为中文 | 信源上加 `"lang": "zh"` |
| 提升我的主题 | `interests.keywords`（+ `boost`） |
| 开启 AI 增强功能 | Secret `LLM_API_KEY`（§4a） |
| 加上今日一图 | Secret `SMITHSONIAN_API_KEY`（+ `LLM_API_KEY`）（§4a） |
| 开关「线索」 | `site.json → threads.enabled`（默认 `true`）或 Variable `LLM_THREADS_ENABLED=0`（§2c、§4a） |
| 让「线索」包含私密条目 | `site.json → threads.include_private: true`（§2c——显式同意） |
| 调整线索条数 | `site.json → threads.max_threads`（2–6，默认 6）（§2c） |
| 立刻停掉某个信源 | Variable `<信源ID大写>_ENABLED=0` |
| 换默认主题/语言 | `site.json → theme` / `default_language` |
| 改站名 | `site.json → title` |

手改之后：`python scripts/validate_config.py`，提交——下一次定时运行自动生效（或 `gh workflow run update.yml`）。
