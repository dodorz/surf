# 特殊网站处理文档（中文）

本文档记录了 surf 在处理 URL 时对特定网站的特殊匹配方式和处理动作。
英文版请见：`SPECIAL_SITES.md`。

---

## 概述

正文抽取完成后有一个统一的清理步骤，用来去掉正文周围的样板内容：广告位与广告标签、“编辑精选 / 相关内容 / 最受欢迎 / 热门”等推荐栏、播客与新闻简报推广、分享栏，以及导航（`nav`/`footer`/`form`/`button`）。它在付费墙与归档页面上最关键——那里 Readability 往往只抓到摘要，Surf 会退回使用原始容器，而那些内容全在里面。付费墙页面重复渲染的标题与导语（英雄区各一份）也会被合并掉。清理不会把正文删空：结果为空白、或长页面被削掉 70% 以上时会放弃清理并保留原文。

本文档中的常见短网址（`t.co`、`bit.ly`、`tinyurl.com`、`xhslink.com`、`xhslink.cn`、`pca.st`，以及媒体自己的短链 `nyti.ms`、`wapo.st`、`on.wsj.com`、`bloom.bg`、`tny.sh`、`ti.me`、`reut.rs`、`lat.ms`、`theatl.re`、`econ.st`、`da.gd`、`t.ly`）会在特殊网站匹配前解析为最终长网址，匹配规则、抓取、付费墙判断和 front matter 的 `source` 默认使用 canonical URL。这个顺序是有意为之：付费墙判断依据文章域名，绝不能在短链域名上进行。对不跳转、改用点击确认页的短链，会从该页面中读出目标地址。

> 浏览器后端说明：下文处理器中描述的无头浏览器步骤（含 Twitter/X、知乎、掘金、微信公众号、小红书、NCPSSD、GitHub、Wikipedia、微博/Threads、付费墙 archive 快照等）统一使用配置文件 `[Browser] backend` 指定的后端（`playwright` 或 `obscura`）。这些处理器会做真实页面自动化（定位元素、等待、下载），因此需要可选的 Playwright extra（`uv sync --extra browser`）；通用无头动态页抓取不需要——它通过原生 DevTools 协议驱动 Obscura。掘金是另一个例外：配置后端停在反爬挑战页时，处理器会显式回退 Playwright。只有有头交互式登录、PDF 生成（未装 Playwright 时回退到本机 Chrome/Chromium 命令行），以及 NCPSSD 全文 PDF 下载仍使用 Playwright。

- `patterns`: URL 匹配的正则表达式列表
- `handler`: 处理函数，接收 `(url, config, proxy_mode_override, custom_proxy_override)` 参数
- `default_no_proxy` (可选): 默认不使用代理，可被命令行参数覆盖
- `force_proxy` (可选): 默认强制使用代理，可被命令行参数覆盖
- `default_no_translate` (可选): 默认不翻译，可被命令行参数覆盖
- `default_thread` (可选): 默认开启 thread 抓取；当前方向为 `after`（向后），作者范围为 `all`（所有作者），可通过 `--thread`、`--thread-author` 或 `--no-thread` 覆盖

### 付费墙文章

Surf 检测到付费墙后会先请求 `wallhop.io`（依次尝试 `https://wallhop.io/raw/<url>` 与 `https://wallhop.io/<url>`）：它从自己的网络抓取文章，因此能看到本机 IP 被拒（DataDome/Cloudflare）或被付费墙挡住的内容。每个候选结果都要先通过校验才会替换现有文档：HTTP 200、至少 5000 字节、不含反爬挑战标记、可见文本至少 1200 字符且至少比被拦页面多出 500 字符（wallhop 必须真的有增量），并且 `_detect_paywall` 不得判定文档不完整——被截断的摘要、反爬插页或空壳域名页都会回落到归档链。会在正常可读页面上也命中的信号（已知付费墙域名、付费墙 CSS 脚手架、付费墙 meta 关键词、付费墙文案——中英文都算）被有意排除在失败条件之外。wallhop 自带的界面（`div.bar`、`p.foot`）以及 `WallHop | ` 标题/og:title 前缀会从结果中剥离。中文版站点情况不同：`cn.nytimes.com` 属于 `Fetcher._FREE_SIBLING_HOSTS`（全文免费，抽样 60 篇均无订阅提示），因此对它跳过 `nytimes.com` 的付费墙域名信号；`cn.wsj.com` 与 `cn.ft.com` 不在豁免内，它们用中文 CTA 限读（`订阅以继续`、`已阅读 N%（M字），剩余…`、`成为付费会员`）。抓取落到错误页（`页面没有找到` / `Page Not Found` / HTTP 4xx）时会按页面不存在报错，而不是存成笔记。该服务由 `[Paywall] bypass` 控制（默认 `wallhop`；`none`/`false`/`off`/留空表示关闭第三方绕过）。由于 wallhop 提供的是实时内容而非快照，使用它时 front matter 的 `archive` 保持为空，只有真正用到归档快照时才写入。

如果 wallhop 也无法解决，才会查询已有 Archive 快照并据此判定抓取失败。Archive 域名按以下顺序轮换：`archive.ph`、`archive.today`、`archive.is`、`archive.fo`、`archive.li`、`archive.vn`、`archive.md`。其中 `https://<域名>/newest/<url>` 跳转优先用 curl-cffi 并轮换 TLS 指纹（`chrome131`、`safari15_5`、`safari17_2_ios`）请求：archive.today 会丢弃很多网络环境下普通 `requests` 的 TLS 指纹，同一 URL 用普通请求只会超时，换成模拟浏览器的握手后才会返回快照；普通 requests 仅在 curl-cffi 不可用时作为回退。每个域名都会先经已配置代理尝试，再尝试直连。所有无头浏览器尝试均失败后，Surf 会按相同顺序打开各域名的可见浏览器窗口，等待人工完成 CAPTCHA。成功快照的 URL 会写入 front matter 的 `archive` 字段。

目标站点自身的反爬拦截也会先轮换 TLS 指纹再启动浏览器：curl-cffi 的指纹顺序是 Chrome → Safari，因为 DataDome（`nytimes.com`）拒绝 Chromium 握手而放行 Safari，Cloudflare（`theatlantic.com`）则正好相反。固定单一指纹必然会在其中一边失败。

---

## 特殊网站列表

- Pocket Casts（播客剧集）
- 小宇宙（播客剧集）
- Twitter/X
- Reddit
- 豆瓣帖子
- 微信公众号文章
- 知乎
- 掘金
- 小红书
- 卫报 The Guardian
- 纽约客 The New Yorker
- Substack
- GitHub
- Wikipedia
- arXiv
- Bluesky
- 微博
- Threads
- V2EX
- 国家哲学社会科学文献中心 (NCPSSD)
- BBC News
- Foreign Affairs

### Pocket Casts（播客剧集）

**域名**:
- `pca.st`
- `pocketcasts.com`

**匹配规则**:
```regex
^https?://(www\.)?pca\.st/episode/[0-9a-f-]+/?$
^https?://(www\.)?pocketcasts\.com/podcast/.../<podcast-id>/.../<episode-id>
```

**处理函数**: `Fetcher._fetch_pocketcasts_episode`

**处理流程**:
1. 将 `pca.st/episode/<id>` 分享链接解析为 Pocket Casts 的 canonical 剧集 URL。
2. 从 canonical URL 中提取播客名称、剧集标题、播客 UUID 和剧集 UUID，作为页面被拦截时的基本信息兜底。
3. 优先请求剧集页面，并解析 JSON-LD、Open Graph、页面内的 Show Notes、发布时间、时长、作者和音频地址。
4. 如果普通请求没有得到有效内容，尝试使用 Playwright 加载动态页面。
5. 如果页面没有直接提供 feed URL，则使用播客名称查询公开的 Apple Podcasts directory，只有精确匹配播客名称时才采用其 `feedUrl`。
6. 如果页面声明了公开 RSS feed，则下载 RSS，并优先使用剧集 GUID/UUID 或标题匹配对应的 `<item>`，补充 Show Notes、发布日期、时长和音频地址。
7. 生成 Surf 的 direct Markdown payload，继续沿用通用翻译、Markdown、HTML、PDF 和 front matter 流程。

**降级行为**:
- Pocket Casts 页面受到 CloudFront/WAF 拦截时，不会立即失败；只要成功解析分享链接重定向，就至少输出播客名称、剧集标题和来源链接。
- `source` 使用最终 Pocket Casts 长链接，原始 `pca.st` 分享链接在必要时保留为正文中的打开链接。
- 生成的剧集标题采用 `剧集标题 - 播客名称`；默认文件名会在前面增加 `[播客]`，例如 `[播客] 剧集标题 - 播客名称`。
- Show Notes 放在 `## Show Notes` 小节下，不会完整复制到 front matter 的 `description`；`Podcast`、`Podcast ID` 和 `Episode ID` 标签不会被翻译。
- 如果能取得剧集发布日期，则写入 front matter 的 `created`；只有输出实际发生翻译变化时才保留 `translator`。
- 使用 `-w/--transcribe` 时，会下载 RSS 中的音频地址，转换为 16 kHz 单声道 float32 PCM，并通过本地 `transcribe-cpp` 转写（小宇宙剧集同样支持）。
- 使用 `-a/--format audio` 访问 Pocket Casts 或小宇宙剧集时，会下载并保留原始音频格式（例如 `.m4a`）；`-o/--output` 指定精确路径，否则使用 `[Output].audio_dir`。普通网页仍保持该选项原有的 TTS 行为。
- 小宇宙会将未购买剧集标记为付费内容。如果页面公开提供试听，Surf 会下载试听并在文件名中标记 `[试听]`；不会把短的占位 enclosure 当成完整剧集。完整音频需要拥有小宇宙剧集访问权限。
- 可选后端通过 `uv sync --extra transcribe` 安装；`[Transcription].model_path` 必须指向 GGUF 模型，系统还需要安装 `ffmpeg`。
- 转写结果以分段时间戳写入 `## Transcript` 小节。转写文本遵循与正文相同的语言模式（命令行/配置/默认值的 `trans` / `raw` / `both`）。Show Notes 与 Transcript 会分别做语言检测和翻译，避免中文说明导致英文转写被整篇跳过。第一版不会自动下载模型，也不启用说话人识别。
- Web 界面只有在识别到 Pocket Casts 或小宇宙剧集 URL 后才显示 Podcast 转写复选框；勾选后执行与 `-w/--transcribe` 相同的本地转写。
- 当前不会自动下载模型或启用说话人识别；只有使用 `-w/--transcribe`（或 Web 界面识别到该站点后显示的 Podcast 转写入口）时才会下载并转写音频。

---

### 小宇宙（播客剧集）

**域名**:
- `xiaoyuzhoufm.com`

**匹配规则**:
```regex
^https?://(www\.)?xiaoyuzhoufm\.com/episode/<episode-id>
```

**处理函数**: `Fetcher._fetch_xiaoyuzhoufm_episode`（复用 Pocket Casts 的 payload 流程）

**处理流程**:
1. 使用普通请求获取剧集页面。
2. 解析页面内嵌的 `__NEXT_DATA__` JSON，提取剧集对象：标题、Show Notes HTML、发布时间、时长、音频地址、播客名称和作者。
3. 如果 `__NEXT_DATA__` 不可用，则复用 Pocket Casts 的提取器回退到 Open Graph 元数据（`og:title`、`og:description`、`og:audio`）。
4. 如果普通请求没有取得标题，再通过 Playwright 浏览器链路重试一次。
5. 生成与 Pocket Casts 相同结构的 direct Markdown payload，翻译、Markdown、HTML、PDF 和 front matter 行为保持一致。

**降级行为**:
- `source` 使用最终剧集页 URL。
- 生成的剧集标题采用 `剧集标题 - 播客名称`；默认文件名会在前面增加 `[播客]`。
- Show Notes 放在 `## Show Notes` 小节下；`Podcast`、`Podcast ID` 和 `Episode ID` 标签不会被翻译，作者写入 front matter 的 `author`。
- 时长渲染为 `HH:MM:SS`；如能取得发布日期则写入 front matter 的 `created`。
- 使用 `-w/--transcribe` 时，会下载剧集音频并通过本地 `transcribe-cpp` 转写，行为与 Pocket Casts 一致。

---

### 小宇宙（播客剧集）

**域名**:
- `xiaoyuzhoufm.com`

**匹配规则**:
```regex
^https?://(www\.)?xiaoyuzhoufm\.com/episode/<episode-id>
```

**处理函数**: `Fetcher._fetch_xiaoyuzhoufm_episode`（复用 Pocket Casts 的 payload 流程）

**处理流程**:
1. 使用普通请求获取剧集页面。
2. 解析页面内嵌的 `__NEXT_DATA__` JSON，提取剧集对象：标题、Show Notes HTML、发布时间、时长、音频地址、播客名称和作者。
3. 如果 `__NEXT_DATA__` 不可用，则复用 Pocket Casts 的提取器回退到 Open Graph 元数据（`og:title`、`og:description`、`og:audio`）。
4. 如果普通请求没有取得标题，再通过 Playwright 浏览器链路重试一次。
5. 生成与 Pocket Casts 相同结构的 direct Markdown payload，翻译、Markdown、HTML、PDF 和 front matter 行为保持一致。

**降级行为**:
- `source` 使用最终剧集页 URL。
- 生成的剧集标题采用 `剧集标题 - 播客名称`；默认文件名会在前面增加 `[播客]`。
- Show Notes 放在 `## Show Notes` 小节下；`Podcast`、`Podcast ID` 和 `Episode ID` 标签不会被翻译，作者写入 front matter 的 `author`。
- 时长渲染为 `HH:MM:SS`；如能取得发布日期则写入 front matter 的 `created`。
- 使用 `-w/--transcribe` 时，会下载剧集音频并通过本地 `transcribe-cpp` 转写，行为与 Pocket Casts 一致。

---

### 1. Twitter/X (推特)

**域名**:
- `twitter.com`
- `x.com`

**匹配规则**:
```regex
^https?://(www\.)?twitter\.com/
^https?://(www\.)?x\.com/
```

**处理函数**: `Fetcher._fetch_twitter_content`

**处理流程**:
1. 根据 `--twitter-backend` 或 `[Twitter].backend` 选择后端，默认 `cli`
2. 默认 `cli` 后端优先调用 `uvx --from twitter-cli twitter`，并尽量复用本机浏览器 Cookie
3. `uvx --from twitter-cli twitter` 若不可用、解析失败或无正文，则回退到 Surf 内置 native 链路
4. native 链路先使用 Twitter oEmbed API (`https://publish.twitter.com/oembed?url=...`) 获取嵌入内容
5. 检查返回内容是否为登录占位文案（支持多种引号/标点变体，如 "Don’t miss what’s happening"），若是优先尝试 syndication / fxTwitter API，再回退浏览器抓取
6. 检查返回的 HTML 是否为纯链接（Twitter Article 标志）
7. 如果是 Article（只有 t.co 链接），先解析 t.co 跳转，优先获取 `/i/article/...` 真实地址，再调用 `fetch_with_browser`
8. 直接访问的 Article URL 同时支持 `/i/article/<id>` 和 `/<user>/article/<id>`，内部会统一规范化到 `/i/article/<id>` 后再抓取
9. 若 `x.com` / oEmbed 本身因代理、TLS 或连接问题不可达，会优先直接尝试基于 status id 的 `cdn.syndication.twimg.com` / `api.fxtwitter.com` 兜底，减少对 `x.com` 页面加载的依赖
10. 浏览器抓取后，优先保留主 tweet/article 的 DOM 容器，以尽量保住粗体等行内样式和插图；仅在无法定位正文块时，才回退到 JSON-LD / `og:description` 等结构化文本提取
11. 若浏览器结果仍为登录占位页，尝试 `api.fxtwitter.com` 提取 tweet/article 内容；仍失败则返回 `None` 交由通用抓取链路处理（避免输出占位 HTML）
12. **代理策略**: Twitter/X 使用统一代理顺序：显式参数（`-x env/win/custom/no`）> 环境变量 > `config.ini` > WinHTTP；若属于隐式代理链路且连接失败，会自动回退到直连；显式传入 `-x win`、`-x custom` 或 `-n` 时严格遵循用户指定
13. 对非 Article 的短消息，标题统一使用 `正文第一句 - 作者名 on X`；该标题会同时用于最终标题、YAML/TOML 头中的 `title` 以及保存文件名
14. 对 Article 长文页面，保留文章自身 `<title>`（不使用“第一句 - 作者名 on 站点”规则）
15. 默认开启 `--thread after --thread-author all`：在成功取回当前贴文后，会向后补取当前贴文之后的后续回帖
16. 可通过 `--thread before` 改为向前取上文，`--thread both` 同时取前后，或通过 `--thread-author same` 只保留当前贴文作者

**支持的内容类型**:
- 普通推文 (Tweet): `/username/status/123456`
- Twitter 文章 (Article): `/i/article/123456`、`/<user>/article/123456`，或推文中包含文章链接

**特殊说明**:
- Twitter Article 页面是动态加载的单页应用（SPA）
- 使用 `domcontentloaded` 等待策略（非 networkidle）
- 等待 5 秒让 JavaScript 完成内容加载
- 自动识别并过滤登录引导占位文案，避免把占位文本当正文
- 支持复用 `--login twitter` 保存的登录态抓取（若已保存）
- Twitter/X 抓取会优先复用认证目录中的持久 profile（若存在）
- 如果系统可用 `uvx`，默认 `cli` 后端会优先使用 `uvx --from twitter-cli twitter` 读取本机浏览器 Cookie，再回退到 Surf 内置抓取链路
- Twitter/X 默认走隐式代理链路（环境变量 > `config.ini` > WinHTTP）；若该代理链路失败，会自动回退到直连
- 显式传入 `-x win`、`-x custom` 或 `-n` 时，不会再自动切换到其他代理模式
- 当 X 本站抓取失败时，支持 fxTwitter API JSON 兜底提取
- 对无法直接提取正文的页面，使用结构化元数据（JSON-LD / OpenGraph）兜底提取
- 自动清理 UI 元素（点赞、转发、统计等）
- 帖子/长文的来源 URL 仅写入 front matter 的 `source`，不再在正文标题下重复输出
- 作者或账号名写入 front matter 的 `author`，不再作为正文开头的 `Author:` 行保留

---

### 2. Reddit

**域名**:
- `reddit.com`
- `old.reddit.com`
- `new.reddit.com`
- `redd.it`

**匹配规则**:
```regex
^https?://(www\.|old\.|new\.)?reddit\.com/r/[^/]+/comments/
^https?://(www\.|old\.|new\.)?reddit\.com/comments/
^https?://redd\.it/[A-Za-z0-9]+/?$
```

**处理函数**: `Fetcher._fetch_reddit_content`

**处理流程**:
1. 先把 `old.reddit.com`、`new.reddit.com` 和 `redd.it` 短链接规范化为 `www.reddit.com` 下的标准帖子 URL
2. 对标准帖子 URL 拼接 `.json?raw_json=1`，直接请求 Reddit comments JSON 接口
3. 若存在 `surf --login reddit` 保存的登录态，会提取其中 `reddit.com` 相关 Cookie 附加到 requests 请求头
4. 从顶层 `t3` 数据中识别主贴标题、作者、subreddit、发布时间、分数、评论数和正文
5. 对外链贴保留 `Link: ...` 字段，避免只拿到标题却丢失目标链接
6. 仅当显式传入 `--thread after|both` 或 `-t` 时，才会追加评论 thread；`--thread before` 对 Reddit 主贴抓取无意义，会记录并忽略
7. 若同时传入 `--thread-author same`，则只保留主贴作者本人发表的评论
8. 若 Reddit 专用链路失败，则返回 `None` 交给通用抓取链路继续处理

**特殊说明**:
- 默认不对 Reddit 开启 thread 扩展；保持和普通 URL 一致，只有显式传参才抓评论
- 评论正文优先使用 Reddit JSON 中的 HTML 字段转 Markdown，尽量保留链接和基本格式
- 已保存的 Reddit 登录态除用于 JSON 请求外，也会在浏览器抓取链路中复用

---

### 3. 豆瓣帖子

**域名**: `www.douban.com`

**匹配规则**:
```regex
^https?://www\.douban\.com/topic/\d+/
```

**处理方式**:
1. 沿用通用抓取链路，不新增独立站点 handler
2. `https://www.douban.com/doubanapp/dispatch?uri=...` 会在进入站点匹配/抓取前规范化为对应的 `https://www.douban.com/...` 页面 URL
3. 若存在 `surf --login douban` 保存的登录态，会在 requests 与浏览器回退链路中自动复用 `douban.com` 相关 Cookie
4. 当来源 URL 匹配 `https://www.douban.com/topic/<id>/` 时，从页面 DOM 中提取帖子作者与创建时间写入 front matter
5. front matter 中的 `source` 会移除 Douban 末尾的追踪参数，例如 `?_spm_id=...&_dtcc=1`

**元数据提取规则**:
- 作者：`div.article-main div.article-meta a.author-name`
- 创建时间：`div.article-main div.article-meta div.topic-meta span.create-time`

---

### 4. 微信公众号文章

**域名**: `mp.weixin.qq.com`

**匹配规则**:
```regex
^https?://mp\.weixin\.qq\.com/s/
^https?://mp\.weixin\.qq\.com/.*__biz=
```

**处理函数**: `Fetcher._fetch_wechat_article`

**处理流程**:
1. 使用 Playwright 启动 Chromium 浏览器
2. 模拟 iPhone 微信浏览器 User-Agent
3. 等待 `#js_content` 元素加载（最长 15 秒）
4. 提取文章标题和内容
5. 如果 HTML 内容为空，尝试从 JavaScript 变量中解析（支持 `JsDecode` 解密）
6. 返回完整的 HTML 文档

**HTML 输出**: handler 返回的文档只保留正文标记，内容提取阶段会丢掉原页面的 `<head>`（Readability 的 rescue 路径只留下 `<html><body>…`，甚至返回裸片段）。因此保存 HTML 时统一由 `OutputHandler._ensure_complete_html_document()` 补齐 `<!DOCTYPE>`、`<head>`、`<title>`、charset 与 viewport：标题优先用文档自带的 `<title>`，缺失时回退到解析出的文章标题（微信即 `#activity-name` / `document.title`）。已经是完整文档的页面（`-e raw`）保持原样。

**User-Agent**:
```
Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile MicroMessenger/8.0.30
```

**内容提取策略**:
1. 优先从 DOM 获取：`#js_content` 或 `.rich_media_content`
2. 备选方案：从 JavaScript 变量中提取（支持 `desc: JsDecode("...")` 格式）

**默认策略**:
- **默认不使用代理（仅非 Windows）**: 微信在非 Windows 平台默认不使用代理，优先级：命令行参数 > 默认策略 > 环境变量 > 配置文件 > WinHTTP
- **默认不翻译**: 微信默认不进行翻译，优先级：命令行参数 > 默认策略 > 配置文件

**使用命令行覆盖**:
```bash
# 强制使用代理（覆盖默认策略）
surf "https://mp.weixin.qq.com/s/..." -x custom --set-proxy http://proxy:port

# 强制翻译（覆盖默认策略）
surf "https://mp.weixin.qq.com/s/..." -l trans
```

---

### 4. 知乎 (Zhihu)

**域名**:
- `zhihu.com`
- `zhuanlan.zhihu.com`

**匹配规则**:
```regex
^https?://(www\.)?zhihu\.com/question/\d+/answer/\d+
^https?://zhuanlan\.zhihu\.com/p/\d+
^https?://(www\.)?zhihu\.com/p/\d+
```

**处理函数**: `Fetcher._fetch_zhihu_content`

**处理流程**:
1. 优先识别知乎问答页回答链接和专栏文章链接
2. 对问答页调用知乎 API `https://www.zhihu.com/api/v4/answers/{answer_id}`（若存在 `surf --login zhihu` 保存的登录态，会将其中 `zhihu.com` 相关 Cookie 附加到 API 与镜像页请求，降低无 Cookie 时的 403）
3. 对专栏页调用知乎 API `https://www.zhihu.com/api/v4/articles/{article_id}`（同上）
4. 从 API 返回中提取标题、作者、创建/更新时间、点赞/评论统计和正文 HTML
5. 为输出 HTML 添加 `referrer` 元标签，减少知乎图片链路的 403 问题
6. 如果 API 被拒绝或返回异常，则尝试公开镜像页（如 `en.zhihu.com/answer/{id}`、`www.zhihu.com/p/{id}`）提取正文，响应同样先做可用性校验
7. 镜像页失败后依次尝试直连候选页：专栏为原始 URL、`zhuanlan.zhihu.com/p/{id}`、`www.zhihu.com/p/{id}`、`m.zhihu.com/article/{id}`，问答为原始 URL、`www.zhihu.com/answer/{id}`、`m.zhihu.com/answer/{id}`；每个候选都先做校验，再依次尝试 DOM 提取与 `js-initialData` JSON 提取，取第一个成功的候选
8. 候选响应的可用性校验会丢弃 zse-ck 挑战页、错误页（`www.zhihu.com/p/{id}` 对新文章 ID 会返回 404 页面）、登录墙以及被重定向到首页的响应，避免把非正文页当成正文、阻断后续回退
9. 直连全部失败后回退到浏览器抓取：知乎始终使用 **Playwright 可见浏览器策略**（即使 `[Browser] backend = obscura`），因为无头 Obscura 会卡在 zse-ck 挑战的空文档上；先访问首页获取 Cookie，再打开目标页并等待 `.Post-RichTextContainer` / `.RichContent .RichContent-inner` 等正文容器出现
10. 如果知乎专用链路整体失败，则直接返回失败，不再进入通用 `requests -> browser` 回退，避免再次命中 403 和安全验证页

**特殊说明**:
- 主要解决知乎问答页直接 `requests` 抓取时常见的 `403 Forbidden`
- 问答页优先保留问题标题作为文档标题
- 专栏页支持 `zhuanlan.zhihu.com/p/...` 和 `www.zhihu.com/p/...`；两者的页面结构一致（`h1.Post-Title` + `.Post-RichTextContainer .RichText`），但 `requests` 直连时都会先命中 zse-ck 挑战页，因此实际抓取依赖校验后的候选链与可见浏览器回退
- API 被限制时会额外尝试公开镜像页，减少对浏览器环境的依赖
- 浏览器回退需要图形会话（Linux 上的 `DISPLAY` / `WAYLAND_DISPLAY`）；缺失时会输出明确提示，建议先在桌面会话执行 `surf --login zhihu`
- 作者名中的零宽空格会被清理后再写入 front matter
- 页面请求的 `Accept-Encoding` 只有在本机安装了 brotli 解码器（`brotli` / `brotlicffi`）时才会声明 `br`，避免拿到无法解码的原始字节
- **默认不使用代理**
- **默认不翻译**
- 支持 `surf --login zhihu` 保存知乎登录态；保存的 Cookie 会同时用于 **API / 镜像页 `requests` 请求** 与 Playwright 浏览器抓取（未登录时 API 常见 403，属预期，将自动走镜像与浏览器回退）
- 知乎专用链路失败后不会再进入通用回退链路，避免把安全验证页当作正文
- 正文中以 `https://zhida.zhihu.com/search` 开头的链接会被过滤，仅保留可见文本
- 来源 URL、作者、创建时间、更新时间写入 front matter，不再作为正文开头段落输出
- 赞同数 / 评论数不再额外输出为正文一行

---

### 掘金 (Juejin)

**域名**:
- `juejin.cn`

**匹配规则**:
```regex
^https?://(www\.)?juejin\.cn/post/\d+
```

**处理函数**: `Fetcher._fetch_juejin_article`

**处理流程**:
1. 掘金对普通 HTTP 客户端返回一个很小的反爬工作量证明页：内联脚本用 `setInterval` 暴力计算哈希，随后显示 `Please wait...` 并刷新页面。
2. 处理器强制走无头浏览器抓取，默认使用直连；优先使用配置的 `[Browser] backend`。
3. 如果配置的后端是 Obscura 且停在挑战页，处理器会显式用 Playwright 重试，等待渲染后的正文。
4. 返回的 HTML 必须包含 `h1.article-title` 或 `.article-viewer`；挑战页会被拒绝。
5. 标题取自 JSON-LD 的 `headline` 或 `h1.article-title`，不使用掘金被污染的 `<title>`（它会把标题和正文第一段拼在一起）。
6. JSON-LD 提供作者、`datePublished`/`dateModified`；面包屑分类写入 front matter 的 tags。

**回退行为**:
- 启用了 `no_generic_fallback`：浏览器抓不到正文时直接报错，不会把反爬挑战页当作内容保存。

### 媒体文章清理（卫报 / 纽约客 / Substack）

这些媒体不需要完整的专用抓取处理器，但抽取后的正文仍会残留通用清理漏掉的界面元素。
正文抽取完成后会执行 `ContentProcessor._strip_site_specific_boilerplate`：

- **卫报（The Guardian）**：删除 `href` 为 `mailto:` 的分享链接。
- **纽约客（The New Yorker）**：删除「Save this story」/「保存此故事」、「Copy comic link」/
  「复制漫画链接」、「Shop this comic」/「Buy this comic」/「选购此漫画」/「购买此漫画」，
  以及带 `rubric__link` 类的文章栏目链接。
- **Substack**（包括通过 `substackcdn.com` 识别的自定义域名通讯）：
  删除带 `utm_content=share`/`utm_source=substack&utm_medium=email` 的分享链接、
  `post-ufi` 分享/计数栏，以及上一篇/下一篇导航链接。

翻译提示词同时要求保留人名、作者名、署名、出版物名、机构名和引用的专有名词，不翻译也不音译。
front matter 里的 `author` 本来就取自页面元数据，不会经过翻译。

### 5. 小红书 (Xiaohongshu)

**域名**: `xiaohongshu.com`、`rednote.com`（国际版前端，同一后端）

**匹配规则**:
```regex
^https?://(www\.)?xiaohongshu\.com/explore/
^https?://(www\.)?xiaohongshu\.com/discovery/item/
^https?://(www\.)?xiaohongshu\.com/user/profile/
^https?://(www\.)?rednote\.com/explore/
^https?://(www\.)?rednote\.com/discovery/item/
^https?://(www\.)?rednote\.com/user/profile/
^https?://xhslink\.com/
^https?://xhslink\.cn/
```

**处理函数**: `Fetcher._fetch_xiaohongshu`

**特点**:
- 需要登录才能访问完整内容
- **SSR 快速路径优先**：笔记 URL（`explore` / `discovery/item`）先用已保存的 Cookie 直接请求服务端渲染的 HTML（约 1 秒内完成、无需浏览器），从 `.note-content` DOM 提取标题/正文、从 `og:image` meta 提取有序图集；仅当该路径不可用时才回退到浏览器抓取
- 支持短链接自动解析（`xhslink.com` / `xhslink.cn` → `xiaohongshu.com`），解析时带上已保存的 Cookie：未登录的短链请求现在会被跳到 `shard.xiaohongshu.com` 再落到 `rednote.com/login`，丢失笔记地址；带登录态则直接 302 到笔记页；落到 `rednote.com/website-login/error` 时，会从 `redirectPath` 参数里还原真正的笔记 URL，不再把空登录壳当作正文
- 同时支持 `rednote.com`（小红书国际版前端，与 `xiaohongshu.com` 同后端）：`rednote.com` 的笔记页常被登录墙或精简页替换，因此遇到 `rednote.com` 笔记 URL 时会先尝试等价的 `www.xiaohongshu.com` 地址，拿到完整正文与图集后再回退到原地址
- 小红书新版/`rednote.com` 笔记页的 DOM 只剩标题和话题行，正文与图集放在页面内嵌的 `__INITIAL_STATE__`（`noteDetailMap`）JSON 里：解析该载荷可取回 `desc`（真正的正文）、`tagList`、`time`（发布时间戳）与完整的 `imageList`，两处来源取其内容更全者，仅剩标题时视为无正文
- 支持直接粘贴完整分享文本（如 `打开App查看 https://xhslink.cn/o/xxx，复制本条信息`），命令行会先提取其中的 URL
- 短链解析时若小红书把未登录请求重定向到 `/login?redirectPath=<笔记URL>`（含 `rednote.com/login`），会自动解包 `redirectPath` 还原真实笔记地址（否则会匹配不到处理规则而输出登录页噪音）
- 抓取后自动识别风控/验证拦截页（如 `/punish`、`/captcha` 链接、HTTP 412/429，或页面出现“当前环境异常”“请完成验证”等提示），命中时直接报错并提示刷新登录态，而不是输出验证页的界面噪音
- 若页面被弹回首页/搜索页（已不在 `explore`、`discovery/item`、`user/profile` 内容路径上），同样直接报错，避免把导航栏等 UI 当作正文输出
- 处理失败时不进行通用抓取回退（`no_generic_fallback`），避免登录壳/验证页被当成正文
- 对已由专用处理器整理好的笔记 HTML，跳过通用 Readability 正文抽取，直接保留 `<article>` 中的图文内容，避免短文本笔记在二次抽取时丢失插图/题图
- 笔记多图按正文相关容器中的 DOM 顺序提取；若正文块未直接包含图集，则按该顺序在正文前补齐缺失图片，减少图序错乱和重复图片
- 优先从笔记详情数据中的 `imageList` / `imagesList` 等字段提取图集；一旦确定最终图集，会移除正文中的小红书图片节点，只保留单份有序图集，避免重复和无关插图
- 当前对小红书图集额外应用一个经验性顺序修正：若检测到“最后一张图被提前到第一位”的常见偏移，则通过循环左移将第一张图放到末尾
- 默认开启文章插图 OCR；引擎由全局 `[OCR] engine` / `--ocr-engine` 决定（默认 auto：PaddleOCR > RapidOCR > Tesseract，可选 paddleocr、rapidocr、tesseract），并在图片下追加 OCR 文本块；可通过 `--no-ocr` 显式关闭

**短链接支持**:
- 自动识别 `http://xhslink.com/xxxxx` 与 `http://xhslink.cn/xxxxx` 格式的短链接
- 自动解析并重定向到完整的长链接
- 短链接解析过程中若遇到 412/429 或验证/风控页面，会直接失败并给出明确提示
- 元数据中保存的长链接仅保留 `xsec_token` 参数
- 示例：
  - 短链接：`http://xhslink.com/o/44WPgb4b8J4`
  - 解析后：`https://www.xiaohongshu.com/explore/69765621000000000e00c91e?xsec_token=CB_OFtXIEBO6WUWQwEGJO26hp_JXiroO_HkoGjCmq9X7c=`

**使用流程**:

1. **首次登录**（必需）:
   ```bash
   surf --login xiaohongshu
   ```
   这会打开浏览器窗口，您需要：
   - 手动登录小红书账号
   - 完成任何验证码验证
   - 等到页面真的显示账号/头像（扫码后仍停在登录墙不算登录成功）
   - 登录成功后按回车保存会话
   - 如果目标机器是无 GUI 的 Linux 服务器，请在有桌面的机器完成此步骤

   登录窗口会去掉 `navigator.webdriver` 等自动化标记并保留浏览器原生 UA，否则小红书的
   风控会在扫码成功后立刻作废会话（「登入后立即登出」）。登录实际使用的 UA 会写进登录态
   文件（`surf_user_agent`），后续抓取复用它；保存时若没有 `web_session` Cookie 会打印
   警告而不是静默保存一份未登录状态。

2. **迁移到无 GUI Linux（可选）**:
   ```bash
   # 在桌面机器导出登录态
   surf --export-auth xiaohongshu ./xiaohongshu_state.json

   # 在 Linux 服务器导入登录态
   surf --import-auth xiaohongshu ./xiaohongshu_state.json
   ```

3. **正常使用**:
   ```bash
   surf "https://www.xiaohongshu.com/explore/NOTE_ID"
   ```
   系统会自动使用保存的登录状态

4. **清除登录状态**:
   ```bash
   surf --clear-auth xiaohongshu
   # 或清除所有网站的登录状态
   surf --clear-auth all
   ```

**技术实现**:
- 使用 Playwright 的 `storage_state()` 保存/恢复登录状态
- 状态文件默认存储在 Windows 的 `%LOCALLAPPDATA%\surf\auth\` 或 Linux/macOS 的 `~/.local/cache/surf/auth/`
- 笔记抓取顺序：SSR 快速路径（`requests` + Cookie + `.note-content`/`og:image` 解析）→ 浏览器路径（Playwright 加载 `__INITIAL_STATE__`/DOM 提取）→ 失败即报错；登录态过期与风控命中在 SSR 阶段即快速失败，不会白白启动浏览器
- SSR 提取时会去掉与合成 `<h1>` 重复的正文内标题；`og:image` 中的站点 logo（`picasso-static`）与头像（`sns-avatar-qc`）会被过滤，仅保留笔记图集
- 无 GUI Linux 上不会再在抓取流程中自动启动交互登录；如果状态缺失或过期，会提示用户先刷新并导入登录态
- 生成 front matter 的 `source` 时会规范化小红书分享链接，只保留主路径和 `xsec_token`，移除 `source=webshare`、`xhsshare=pc_web` 等分享跟踪参数；`rednote.com` 会归一化为 `xiaohongshu.com`
- 正文中的话题标签（`#话题` 链接）会提取为 front matter 的 `tags`（只保留文本、去掉 `#`），正文里的标签链接会被移除，避免文末变成一串搜索结果链接
- 文末的相对时间（`刚刚`、`昨天`、`3天前`、`2周前`、`1个月前`、`2年前`，以及英文界面的 `just now`、`8d ago`、`2w ago` 等）会按当前日期换算成绝对发布日期写入 front matter 的 `created`（精确到天：相对时间只能确定是哪一天，因此不编造 00:00 时刻）；`编辑于 ...` 属于修改时间，不参与换算；若页面状态里带 `time` 时间戳，则优先用精确时间戳。日期/地区那一行随后从正文中移除

**内容提取**:
- 标题：从 `h1` 或页面标题提取
- 正文：从 `.note-content`, `.content`, `.desc` 等选择器提取
- 图片：提取 `xhscdn.com` 域名的图片
- 头像处理：来自 `sns-avatar-qc.xhscdn.com` 的头像图片显示为 60x60 圆形

**默认策略**:
- **默认不使用代理（仅非 Windows）**: 小红书在非 Windows 平台默认不使用代理，优先级：命令行参数 > 默认策略 > 环境变量 > 配置文件 > WinHTTP
- **默认不翻译**: 小红书默认不进行翻译，优先级：命令行参数 > 默认策略 > 配置文件

**使用命令行覆盖**:
```bash
# 强制使用代理（覆盖默认策略）
surf "https://www.xiaohongshu.com/..." -x custom --set-proxy http://proxy:port

# 强制翻译（覆盖默认策略）
surf "https://www.xiaohongshu.com/..." -l trans
```

---

### 6. GitHub

**域名**: `github.com`

**匹配规则**:
```regex
^https?://(www\.)?github\.com/[^/]+/[^/]+/?$
```

**处理函数**: `Fetcher._fetch_github_readme`

**处理流程**:
1. 解析 URL 提取仓库所有者 (owner) 和仓库名 (repo)
2. 加载仓库主页，查找语言特定的 README 文件（如 README_zh.md）
3. 根据配置的目标语言优先选择对应语言的 README
4. 导航到 README 文件页面（如有语言特定版本）
5. 提取 `<article class="markdown-body">` 元素内容
6. 移除所有 `aria-label^="Permalink:"` 的锚点元素（GitHub 标题旁的"¶"符号）
7. 构建完整的 HTML 文档返回

**特殊说明**:
- 优先提取语言特定的 README（如 README_zh.md）
- 自动移除 permalink 锚点链接，避免空链接显示
- 提取仓库标题和描述信息
- 仓库页（如 `https://github.com/USER/REPO`）会从实际 README Markdown 文件抓取内容。front matter 的 `source` 默认是仓库页 URL；如果仓库右侧 About 里声明了项目主页（如 `<a href="https://preactjs.com">preactjs.com</a>`），则 `source` 写该主页，GitHub 地址移到独立的 `github` 字段。主页只从「同时列出仓库 Resources 的最内层 About 区块」读取，因此站点级菜单（About Partners Changelog）与侧栏导航（topics、readme 锚点、forks、activity）不会被误取
- 不带分支的 Markdown 文件 URL（如 `https://github.com/USER/REPO/PATH/TO/FILE.md`）会尝试从 `main` / `master` 分支抓取实际文件，但 front matter 的 `source` 保留用户输入的无分支 URL
- 直接抓取到的 Markdown 中若包含内嵌 HTML 片段，会继续转换为 Markdown；代码围栏中的 HTML 示例保持原样
- Markdown 正文中的相对链接仍按实际抓取的 blob 文件 URL 解析，不受 `source` 保留策略影响
- **Web 语言默认值**: Surf Web 中 GitHub 仓库页和 Markdown 文件 URL 使用普通语言默认值，非中文 Markdown 默认翻译为中文；如需保留原文，可手动选择 `raw`
- **标题不翻译**: 仓库名称保持原文（通过 `skip_title_translation` 配置），README 内容可以翻译
- **文件名策略**: 保存 Markdown 文件时，GitHub URL 使用页面 `<title>` 作为文件名基准

---

### 6. Wikipedia

**域名**:
- `wikipedia.org`
- `*.wikipedia.org` (如 `en.wikipedia.org`, `zh.wikipedia.org`)

**匹配规则**:
```regex
^https?://(www\.)?wikipedia\.org/wiki/
^https?://[a-z]{2}\.wikipedia\.org/wiki/
```

**处理函数**: `Fetcher._fetch_wikipedia`

**处理流程**:
1. 加载 Wikipedia 页面
2. 提取 `#mw-content-text .mw-parser-output` 内容区域
3. **DOM 清洗优化**:
   - 移除引用标记（`sup.reference`, `sup a[href^="#cite_note"]`）
   - 移除编辑链接（`.mw-editsection`）
   - 移除目录（`#toc`, `.toc`）
   - 修复表格标题显示
   - 移除文章消息框（`.ambox`, `.mbox`, `.tmbox`）
   - 移除导航模板（`.navbox`）
   - 移除提示框（`.hatnote`, `.dablink`, `.rellink`）
   - 清理空段落和空标题
4. 构建结构化的 HTML 文档

**特殊说明**:
- 适用于所有语言版本的 Wikipedia
- 保留信息框（infobox）但优化布局
- 添加表格样式美化输出

---

### 7. arXiv

**域名**: `arxiv.org`

**匹配规则**:
```regex
^https?://arxiv\.org/abs/\d{4}\.\d{4,5}
^https?://arxiv\.org/pdf/\d{4}\.\d{4,5}
^https?://arxiv\.org/html/\d{4}\.\d{4,5}
```

**处理函数**: `Fetcher._fetch_arxiv`

**处理流程**:
1. 从 URL 中提取论文 ID（如 `2605.15184`）
2. 获取摘要页（`/abs/<id>`）提取元数据：标题、作者、摘要、学科分类
3. 获取 HTML 版本（`/html/<id>v1`），提取 `<div class="ltx_page_main">` 中的完整论文内容
4. 构建包含元数据和论文正文的结构化 HTML 文档

**特殊说明**:
- `/abs/` 页面的 BibTeX 弹窗常被 Readability 误提取，因此优先获取 `/html/` 版本
- HTML 版本由 LaTeXML 生成，包含完整的论文正文、公式、表格和参考文献
- 如果 HTML 版本不可用，回退到摘要页内容提取

---

### 8. Bluesky

**域名**: `bsky.app`

**匹配规则**:
```regex
^https?://bsky\.app/profile/[^/]+/post/
```

**处理函数**: `Fetcher._fetch_bluesky`

**处理流程**:
1. 解析 URL 提取用户 handle 和帖子 ID
2. 调用 Bluesky 官方 API 解析 handle 为 DID
   - `https://public.api.bsky.app/xrpc/com.atproto.identity.resolveHandle`
3. 使用 DID 构造 `at://` URI
4. 调用官方 API 获取帖子线程
   - `https://public.api.bsky.app/xrpc/app.bsky.feed.getPostThread`
5. 提取帖子内容、作者信息、发布时间、互动数据
6. 逐条提取 thread 中每条帖子自己的嵌入媒体（图片、外部链接卡片、视频封面/播放列表），并尽量优先使用 API 返回的原始媒体 URL
7. 默认开启 `--thread after --thread-author all`：沿 replies 链向后补取后续回帖；可用 `--thread-author same` 只保留当前贴文作者
8. 按“前文 -> 当前帖子 -> 后续回复”的自然顺序构建 HTML 文档返回，媒体跟随各自帖子原位渲染

**特殊说明**:
- 使用 Bluesky 官方公共 API (xrpc)
- 获取当前帖子以及 thread 片段；默认向后取所有作者的后续回帖，也支持 `before` / `both` 以及 `--thread-author same`
- 支持按帖子顺序提取并渲染嵌入图片、外部链接卡片，以及部分视频卡片信息
- 短帖子标题统一使用 `正文第一句 - 作者名 on Bsky`，并同步用于 front matter `title` 与默认文件名
- 显示点赞、转发、回复统计数据

---

### 9. 微博 (Weibo)

**域名**:
- `weibo.com`
- `m.weibo.cn`

**匹配规则**:
```regex
^https?://(www\.)?weibo\.com/
^https?://m\.weibo\.cn/
```

**处理函数**: `Fetcher._fetch_social_thread_page`

**处理流程**:
1. 使用 Playwright 打开页面并等待动态内容加载
2. 从页面中的帖子卡片提取作者、时间、正文和帖子链接
3. 识别当前目标贴文
4. 默认开启 `--thread after --thread-author all`：保留当前贴文以及它之后的后续回帖
5. 若使用 `--thread-author same`，则只保留当前贴文作者
6. 构建结构化 HTML 返回
7. 短帖子标题统一使用 `正文第一句 - 作者名 on Weibo`，并同步用于 front matter `title` 与默认文件名

---

### 10. Threads

**域名**: `threads.net`

**匹配规则**:
```regex
^https?://(www\.)?threads\.net/@[^/]+/post/
```

**处理函数**: `Fetcher._fetch_social_thread_page`

**处理流程**:
1. 使用 Playwright 打开 Threads 贴文页
2. 从页面中的帖子卡片提取作者、时间、正文和帖子链接
3. 识别当前目标贴文
4. 默认开启 `--thread after --thread-author all`：保留当前贴文以及它之后的后续回帖
5. 若使用 `--thread-author same`，则只保留当前贴文作者
6. 构建结构化 HTML 返回
7. 短帖子标题统一使用 `正文第一句 - 作者名 on Threads`，并同步用于 front matter `title` 与默认文件名

---

### 11. V2EX

**域名**: `v2ex.com` / `www.v2ex.com`

**匹配规则**:
```regex
^https?://(www\.)?v2ex\.com/t/\d+
```

**处理函数**: `Fetcher._fetch_v2ex_topic`

**处理流程**:
1. 默认强制使用代理访问 V2EX；若 `[Network].custom_proxy` 已配置，则优先使用该自定义代理；显式传入 `-x/--proxy` 或 `-n` 时仍严格遵循用户指定。
2. 使用 `requests` 获取主题页，并通过 V2EX 专用 DOM 解析器提取标题、作者、节点、发布时间和主贴正文。
3. 默认只输出主贴，避免通用 readability 将回帖误判为正文。
4. 使用 `-t` / `--thread` 时包含回帖；若页面存在 `?p=...` 分页，会继续抓取后续回帖页并去重。
5. 默认不翻译，保留 V2EX 原文语言；如需翻译可显式使用 `-l trans`。
6. 返回 direct Markdown payload，绕过通用正文抽取流程，保证主贴和回帖边界稳定。

**示例**:
```bash
surf "https://v2ex.com/t/1208365" -r
surf "https://v2ex.com/t/1208365" -r -t
```

---

### 12. 国家哲学社会科学文献中心 (NCPSSD)

**域名**:
- `ncpssd.cn`
- `ncpssd.org`

**匹配规则**:
```regex
^https?://ncpssd\.cn/Literature/
^https?://ncpssd\.org/Literature/
```

**处理函数**: `Fetcher._fetch_ncpssd_article`

**处理要求**:
1. **强制使用浏览器**: 使用 Playwright 浏览器渲染以获取动态加载的内容。
2. **默认不翻译**: 满足用户对学术文献原文查阅的需求。
3. **默认不使用代理（仅非 Windows）**: 提高访问速度（除非使用命令行参数 `-x` 强制启用）。
4. **标题提取**: 强制使用页面中的 `<h1>` 标签内容作为标题（用于文件名和 Markdown 元数据）。
5. **完整内容获取**: 专门提取包括中英文摘要、作者信息、出版物信息、页码范围、总页数、关键词和学科分类等详细元数据。
6. **认证复用**: 支持 `surf --login ncpssd` 保存登录态，并在后续浏览器会话中自动复用。
7. **PDF 直链下载优先**: 对 `https://ncpssd.cn/Literature/secure/articleinfo?params=...`（含 `.org`）在 `-p/--format pdf` 模式下，优先模拟点击页面“全文下载”按钮，保存站点原始全文 PDF；失败时回退为 Surf 生成的 PDF。
8. **PDF 命名规则**: 当下载原始全文 PDF 成功时，文件名优先使用 `论文标题-作者-期刊.pdf`（来自 articleinfo 页面字段），便于归档检索。
9. **默认输出为 PDF**: 对受保护文章详情页（`/Literature/secure/articleinfo?params=...`）若用户未显式指定输出格式，则默认按 PDF 输出（等价于隐式 `-p`）。

**技术细节**:
- 使用 JavaScript `evaluate` 脚本精准提取页面元素。
- 构建结构化的 HTML 文章，包含标题、作者、机构、出版物、摘要等部分。
- 处理完成后，由系统转换为标准的 Markdown 格式。
- PDF 直链下载通过 Playwright `expect_download` + 点击“全文下载”按钮触发，并使用保存的 `ncpssd` 登录态处理受保护资源。

### 13. BBC News

**域名**: `bbc.com`

**匹配规则**:
```regex
^https?://(www\.)?bbc\.(?:com|co\.uk)/(?:zhongwen|news|[a-z]{2,})/
```

**处理函数**: `Fetcher._fetch_bbc`

**处理流程**:
1. 使用 `requests` 库发起普通 HTTP 请求获取文章页面。
2. BBC 文章采用服务端渲染（Next.js），完整内容已在初始 HTML 响应中，无需 JavaScript 渲染。
3. 直接返回原始 HTML，交由通用提取流程（Readability/trafilatura）处理。

**默认策略**:
- `default_no_proxy`: True（大多数地区可直接访问 BBC，默认不使用代理）

**降级行为**:
- 若特殊处理器失败，回退到常规抓取流程（可能会使用浏览器后端）。

### 14. Foreign Affairs

**域名**: `foreignaffairs.com`

**匹配规则**:
```regex
^https?://(www\.)?foreignaffairs\.com/(?!(?:authors|topics|regions|tags|issues|user|subscribe|search)/)[a-z0-9-]+/[a-z0-9-]+
```

**处理函数**: `Fetcher._fetch_foreignaffairs_article`

**处理流程**:
1. 使用 `requests` 库发起普通 HTTP 请求获取文章页面。
2. 清理 `<article>` 内的阅读干扰元素：
   - `.article-tools` / `.js--article-tools`（「Listen / Share / Print / Save」工具栏，其提示文字为 “Subscribe to unlock this feature”），
   - `.js--modal` / `.wrapper__modal`（分享与引用弹窗，会重复标题、作者和引用标签页），
   - `.paywall-free-article`（“You are reading a free article” 订阅推销框），
   - 新闻订阅模块与 DFP 广告位。
3. 返回清理后的 HTML，交由通用提取流程（Readability/trafilatura）处理。
4. 若页面出现「免费文章」横幅，则注入 `<meta name="surf-free-article" content="true">`，告知付费墙检测该文可读。

**默认策略**:
- 无。中英文判断、代理模式与翻译行为与普通网页一致。

**说明**:
- Foreign Affairs 把真正的正文容器命名为 `paywall-content`，页面同时带有 “Subscribe to unlock this feature” 提示和 “You are reading a free article” 横幅。这些标记过去会被判定为付费墙，即使全文已经在 HTML 中，导致 Surf 走 archive 快照路径（并把链接改写成 `archive.ph` 前缀）。处理器只移除 `.paywall-free-article`，因此真正受限的文章仍保留付费墙标记并继续触发 archive 回退。
- 付费墙检测把明确的免费信号（`article:content_tier=free`、`article:access=public`、`surf-free-article=true`，或正文足够长且页面明示「free article」）视为权威依据；`paywall-content` 这类含义模糊的 CSS 命名只有在正文仍像摘要（过短）时才计入分数。

**降级行为**:
- 若特殊处理器失败，回退到常规抓取流程（可能会使用浏览器后端）。

---

## 通用处理逻辑

### 处理器查找流程

当用户输入 URL 时，系统执行以下步骤：

1. **输入规范化**: 若输入本身不是 URL，而是包含 URL 的分享文本（如小红书分享的 `打开App查看 https://xhslink.cn/o/xxx，复制本条信息`），先提取其中的第一个 URL
2. **短网址解析**: 对 `t.co`、`bit.ly`、`tinyurl.com`、`xhslink.com`、`xhslink.cn` 等常见短网址先解析为最终长网址
3. **URL 分发**: 调用 `Fetcher.fetch()` 方法
4. **特殊处理检查**: 调用 `_get_handler_for_url(url)` 遍历 `SPECIAL_SITE_HANDLERS`
5. **模式匹配**: 使用编译后的正则表达式匹配解析后的 URL
6. **调用处理器**: 如果匹配成功，调用对应的 `handler` 函数
7. **回退机制**: 如果处理器返回 `None`，回退到常规抓取（requests 或 Playwright）；若站点配置了 `no_generic_fallback`（如小红书、Pocket Casts、小宇宙等），则直接失败，不进行通用回退

### 回退处理

如果特殊处理失败或返回 `None`，系统会：
1. 使用 `requests` 库抓取页面
2. 检测内容是否需要 JavaScript（长度 < 1000 或包含 `<noscript>`）
3. 如需要，切换到 Playwright 浏览器抓取

### 内容提取

无论使用何种方式获取 HTML，最终都会调用 `ContentProcessor.extract_content()`：
1. 预处理 HTML（标准化图片、移除懒加载）
2. 使用 Readability 库提取主要内容
3. 使用指纹匹配技术找回图片等元素
4. 备选方案：使用 Trafilatura 库

---

## 添加新的特殊网站处理

### 1. 定义匹配模式

在 `SPECIAL_SITE_HANDLERS` 字典中添加新条目：

```python
SPECIAL_SITE_HANDLERS = {
    "twitter": {
        "patterns": [
            r"^https?://(www\.)?twitter\.com/",
            r"^https?://(www\.)?x\.com/",
        ],
        "handler": Fetcher._fetch_twitter_oembed,
    },
    "wechat": {
        "patterns": [
            r"^https?://mp\.weixin\.qq\.com/s/",
            r"^https?://mp\.weixin\.qq\.com/.*__biz=",
        ],
        "handler": Fetcher._fetch_wechat_article,
    },
    # 新增网站示例
    "example_site": {
        "patterns": [
            r"^https?://example\.com/",
        ],
        "handler": Fetcher._fetch_example_site,
    },
}
```

### 2. 实现处理函数

在 `Fetcher` 类中实现静态方法：

```python
@staticmethod
def _fetch_example_site(url, config, proxy_mode_override=None, custom_proxy_override=None):
    """
    获取 example.com 的特殊处理
    
    Args:
        url: 目标 URL
        config: Config 对象
        proxy_mode_override: 命令行代理模式覆盖
        custom_proxy_override: 命令行自定义代理覆盖
    
    Returns:
        HTML 内容字符串，如果失败返回 None
    """
    req_proxies, pw_proxy = Fetcher._get_proxies(
        config, proxy_mode_override, custom_proxy_override
    )
    
    try:
        # 实现特殊抓取逻辑
        # ...
        return html_content
    except Exception as e:
        logger.warning(f"Example site handler failed: {e}")
        return None  # 返回 None 触发回退处理
```

### 3. 更新本文档

添加对应的文档说明，包括：
- 网站名称和域名
- 匹配规则（正则表达式）
- 处理函数
- 详细的处理流程
- 特殊说明（如代理策略、内容提取策略等）
- 依赖的配置项

---

## 文档维护要求

**重要**: 当修改以下内容时，必须同步更新本文档：

1. **新增特殊网站处理**: 在 `SPECIAL_SITE_HANDLERS` 中添加新条目时
2. **修改匹配规则**: 更新任何网站的 `patterns` 时
3. **变更处理逻辑**: 修改任何 `handler` 函数的实现时
4. **调整代理策略**: 修改网站的代理使用方式时
5. **添加配置依赖**: 引入新的配置项时

文档维护责任人：所有开发者

---

## 相关代码位置

| 功能 | 代码位置 |
|------|---------|
| 特殊网站处理器定义 | `surf.py:1604-1664` |
| 处理器查找逻辑 | `surf.py:1670-1695` |
| Twitter 处理函数 | `surf.py:627-695` |
| 微信处理函数 | `surf.py:697-767` |
| 小红书处理函数 | `surf.py:884-1023` |
| GitHub 处理函数 | `surf.py:1128-1244` |
| Wikipedia 处理函数 | `surf.py:1247-1412` |
| Bluesky 处理函数 | `surf.py:1415-1600` |
| 小红书内容清理 | `surf.py:558-603` |
| AuthHandler 认证管理 | `surf.py:2039-2194` |
| MediaHandler 媒体处理 | `surf.py:2196-2322` |
| 主函数策略应用 | `surf.py:2432-2463` |
| 内容提取逻辑 | `surf.py:1698-1750` |

---

**最后更新日期**: 2026-05-19
**文档版本**: 1.5
