# Surf

**一个链接，一份干净的文档。**

Surf 把一个网页、一个本地文件或一句搜索词，变成一份去掉噪音、按需翻译的文档：Markdown、HTML、PDF、音频，或者一个 Pastebin 帖子。同一套流水线有两个前端——给脚本用的命令行，和给交互操作用的本地网页。

```
输入 ─▶ 抓取 ─▶ 正文提取 ─▶ (OCR) ─▶ 翻译 ─▶ 渲染 ─▶ 保存
```

- **一条命令就是一份文档。** `surf https://example.com` 直接写出 Markdown 笔记。
- **静态 HTML 到重 JavaScript 页面。** 默认走普通 HTTP，需要时自动（或手动）启用无头浏览器（Obscura，或 Playwright）。
- **真正的翻译。** 检测语言，调用 OpenAI Chat Completions、OpenAI Responses 或 Anthropic Messages 风格的 LLM 翻译，并把实际发生了什么写进 front matter。长文档按块翻译并自动重试；某一块重试后仍失败时保留该块原文并在日志里告警，而不是整篇放弃翻译。
- **一套流程五种产物。** Markdown、HTML、PDF、音频、Pastebin，PDF 甚至可以不依赖浏览器。
- **书签。** 可以把链接存成 `.url` 或 Markdown 书签文件，也可以直接提交到 Raindrop，不需要抓取和转换网页。
- **认识站点。** Twitter/X、Reddit、Bluesky、微博、Threads、V2EX、微信公众号、知乎、小红书、掘金、NCPSSD、Pocket Casts、小宇宙、GitHub、Wikipedia、卫报、纽约客、Substack、Foreign Affairs。
- **失败不会凭空消失。** 抓不下来的 URL 会写到磁盘，之后可以重试。

---

## 安装

Surf 是一个 Python 包，用 [uv](https://github.com/astral-sh/uv) 运行最省心。

```bash
git clone https://github.com/dodorz/surf.git && cd surf
uv sync
```

这会装上核心依赖，包含 OCR 引擎（PaddleOCR、RapidOCR、pytesseract；Tesseract 二进制本身属于系统包）。

Surf 需要所有二进制依赖都提供 wheel 的 CPython，因此解释器在 `.python-version` 中固定为
**3.13**（PaddlePaddle、ONNX Runtime、RapidOCR 在 Linux、macOS、Windows 上都支持的最新版本）。
本机没有该解释器时 `uv sync` / `uv run` 会自动下载，无需自己安装 Python，各平台上的
`uv run surf ...` 用法保持不变。如果运行环境（解释器或 CPU）不支持 PaddlePaddle，
PaddleOCR 会被自动跳过，OCR 链回落到 RapidOCR 和 Tesseract。

只有确实需要时才装可选 extra：

| Extra | 提供 | 安装 |
| --- | --- | --- |
| `browser` | Playwright：交互式登录、特殊站点页面自动化、NCPSSD 全文 PDF、Playwright PDF 引擎 | `uv sync --extra browser && uv run playwright install chromium` |
| `pdf` | WeasyPrint：不依赖浏览器的 PDF 渲染 | `uv sync --extra pdf` |
| `transcribe` | 通过 transcribe.cpp 在本地转写播客 | `uv sync --extra transcribe` |

#### Playwright 安装说明

**什么时候需要它。** 默认安装（`uv sync`）已经能覆盖绝大部分功能：普通 HTTP 抓取、
动态页面用的 Obscura 后端、走 curl-cffi 的 archive 快照查询，以及通过本机
Chrome/Chromium 命令行、WeasyPrint、typst 或 pandoc 渲染 PDF。只有下面这些情况才需要
装 `browser` extra：

| 需要 Playwright 的场景 | 为什么 Obscura / 普通 HTTP 覆盖不了 |
| --- | --- |
| `--login 站点`（以及由它产出的 `--export-auth`） | 交互式登录要开一个**有头**浏览器窗口（Obscura 只有无头模式），由人手动输入账号、过 CAPTCHA |
| 知乎 | 它的 `zse-ck` 挑战在无头 Obscura 会话里永远过不去，兜底会主动切到可见的 Playwright 窗口——即使 `[Browser] backend = obscura` 也会发生 |
| `[Browser] backend = playwright`、`-B playwright` 或 `[Browser] obscura_fetch = playwright` | 你显式要求用 Playwright 而不是 Obscura 原生 CDP。此时特殊站点处理器（小红书、微信公众号、NCPSSD、GitHub README、Wikipedia、Twitter/X thread、archive.today）也会走 Playwright |
| `[PDF] engine = playwright`，或 `auto` 且本机没有 Chrome/Chromium 二进制 | 用 Playwright 的 Chromium 渲染文档（`page.pdf`） |
| archive.today 的可见 CAPTCHA 窗口 | 这是最后一层兜底窗口，由 Playwright 打开；没有桌面会话时 Surf 直接跳过并报错 |

不需要它的场景：普通与动态页面抓取（Obscura 原生 CDP 客户端）、付费墙快照
（curl-cffi）、Wayback Machine、OCR、翻译，以及用 Chrome / WeasyPrint / typst /
pandoc 渲染的 PDF。

Surf 只会驱动 **Chromium**，因此只装这一个浏览器即可——不带参数的
`uv run playwright install` 会连 Firefox 和 WebKit 一起下载：

```bash
uv sync --extra browser
uv run playwright install chromium
```

裸 Linux 服务器（没有 GTK/X 相关库）用下面的命令，连同 Chromium 需要的系统库一起装：

```bash
uv run playwright install --with-deps chromium
```

否则 Playwright 会报 `Host system is missing dependencies … libgtk-3.so.0, libgdk-3.so.0`。
这条警告针对的是 Firefox/WebKit，而 Surf 从不启动它们：无头 Chromium 照常可用。
有头功能（交互式登录、可见的 CAPTCHA 窗口）另外需要 X server——请在桌面会话或
`xvfb-run` 下运行。

真正启动失败时，Surf 会用一行说明原因，而不是甩出 Playwright 的框线横幅，因此
「Chromium 没下载」「系统库缺失」「没有 X server」三种情况可以区分开。

#### 复用系统已装的浏览器

桌面机器上通常已经装好了 Chromium 系浏览器，这时完全不需要 Playwright 自带的
Chromium，在 `[Browser]` 里指过去即可：

```ini
launch_channel = chrome        ; chrome、chrome-beta、chrome-dev、chrome-canary、
                               ; msedge、msedge-beta、msedge-dev、msedge-canary
chromium_executable =          ; /usr/bin/chromium、/snap/bin/chromium、Brave、Vivaldi 等
```

`chromium_executable` 优先级更高，会作为 `executable_path` 传给 Playwright；
`launch_channel` 则作为 `channel`。环境变量覆盖：`SURF_CHROMIUM_EXECUTABLE`、
`SURF_BROWSER_CHANNEL`。`[Browser] chrome_executable` /
`SURF_CHROME_EXECUTABLE`（原本给无 Playwright 的 PDF 回退用）在
`chromium_executable` 为空时也会用于 Playwright，因此一个路径就能同时服务两边。

交互式登录和 Twitter 持久化 profile 的启动顺序是：配置的浏览器 → 已安装的 Chrome
（`channel = chrome`）→ Edge（`channel = msedge`）→ `PATH`、`/Applications` 或 Windows
Chrome/Edge 安装目录中的 Chromium/Chrome/Edge 二进制 → 最后才退回 Playwright 自带的
Chromium。无 Playwright 的 PDF 回退用同一套探测逻辑，所以桌面环境不执行
`playwright install chromium` 也能用。普通无头抓取仍默认使用自带构建，只有自带构建
根本没装时才退回探测到的系统浏览器。配置上面任一项后可以跳过浏览器下载：

```bash
uv sync --extra browser       # 无需再执行 `playwright install chromium`
```

注意：系统浏览器版本要能配合你装的 Playwright 版本，过旧的 Chromium 可能不支持
Playwright 发送的 CDP 命令。

`curl_cffi`（模拟浏览器 TLS 指纹）现在属于核心依赖：Cloudflare/DataDome 拦截与 archive.today 付费墙快照查询都依赖它。`curlcffi` extra 仅为兼容旧安装保留。

Surf 默认的无头后端是 **Obscura**，它是一个独立二进制。请从
[Obscura Releases](https://github.com/h4ckf0r0day/obscura/releases) 安装并确保它在 `PATH` 中（或设置 `[Browser] obscura_executable`）。Surf 会按需启动并复用受管理的 `obscura serve` 进程，通过 Chrome DevTools Protocol 通信，因此普通动态页面不需要安装 Playwright。

然后准备配置并至少填一个 LLM provider：

```bash
cp config.ini.example config.ini
```

Surf 先找脚本同目录的 `config.ini`，找不到再回退到 `$XDG_CONFIG_HOME/surf/config.ini`（默认 `~/.config/surf/config.ini`）。

---

## 快速开始

```bash
uv run surf "https://example.com"                  # Markdown，翻译为中文
uv run surf "https://example.com" -r               # 保留原文
uv run surf "https://example.com" -b               # 双语对照
uv run surf "https://example.com" -h               # HTML
uv run surf "https://example.com" -p               # PDF
uv run surf "https://example.com" -a               # 文本转语音音频
uv run surf "https://example.com" -P               # 发布到 Pastebin
uv run surf "https://example.com" -o ~/note.md     # 指定输出路径
uv run surf "https://example.com" -O               # 打印到 stdout
```

短参数可以连写：`surf -hrn URL` 等价于 `-h -r -n`（HTML、保留原文、不使用代理）。

Web 界面跑的是同一条流水线：

```bash
uv run python surf_web.py                # http://127.0.0.1:18473
```

---

## 输入

Surf 只有一个位置参数，它是什么由内容本身决定。

### 链接

```bash
uv run surf "https://example.com/article"
```

参数是带有 URL 的说明文字（比如小红书分享文案）时，会提取其中第一个 `http(s)` URL。常见短链（`t.co`、`bit.ly`、`tinyurl.com`、`xhslink.com`、`xhslink.cn`、`pca.st/episode/...`，以及媒体自己的短链 `nyti.ms`、`wapo.st`、`on.wsj.com`、`bloom.bg`、`tny.sh`、`econ.st` 等）会**先**解析成最终地址，再做站点规则匹配与付费墙判断，front matter 里记录的也是解析后的地址——顺序很关键：付费墙要按文章的域名判断，而不是按短链域名。对不跳转、改用点击确认页的短链（`da.gd`、`t.ly`），会从该页面里读出目标地址。

命令行一次只处理一个 URL；批量请用 shell 循环或 `-S/--search`。Web 界面可以一次输入多个 URL，并为每个 URL 生成一张卡片。

完全没有 URL 的纯文字只在 Web 界面里有意义：它会被当成一篇帖子保存，第一句作为标题，这是随手记笔记的常规方式。命令行要求输入 URL、本地路径，或者配合 `-S` 的关键词。

### 本地文件

本地 HTML、Markdown、文本和 PDF 文件与网页走同一条流水线。

```bash
uv run surf /tmp/article.html          # 操作系统路径
uv run surf ~/docs/readme.md           # 和其它文档一样会被翻译
uv run surf file:///tmp/article.html   # file:// URI
uv run surf "C:\Temp\notes.txt"        # Windows 路径
```

识别类型：`.html`、`.htm`、`.md`、`.txt`、`.rst`、`.adoc`、`.pdf`，其它一律按纯文本读取。在 Windows 上，参数和配置中的 Unix 风格路径会被接受并归一化（`~/Note/x.md` 解析到 `%USERPROFILE%` 下）。

### PDF

输入指向 PDF 时（URL、`file://` 或本地路径皆可），由输出格式决定行为：

```bash
uv run surf "https://example.com/paper.pdf"        # 提取文本 → Markdown
uv run surf "https://example.com/paper.pdf" -h     # 提取文本 → HTML
uv run surf "https://example.com/paper.pdf" -p     # 原样保留 PDF，逐字节一致
```

判断依据是 `Content-Type`、响应体与 `Content-Disposition`，所以 URL 不必以 `.pdf` 结尾。文本提取使用 `pypdf`；扫描版 PDF 不做 OCR，需要时用 `-p` 保留原文件。若 PDF 站点已失效，Surf 会向 Wayback Machine 查询快照并使用归档的原始 PDF，同时把快照写入 front matter 的 `archive` 字段。

### 搜索词

配合 `-S/--search` 时，参数是查询词而不是 URL：

```bash
uv run surf -S "python asyncio 教程"
```

Surf 先搜索，打印带编号的「标题 + URL」列表，只抓取你选中的条目。详见[关键词搜索](#关键词搜索)。

### 社交线程

```bash
uv run surf -t               "https://x.com/user/status/123"   # 后续帖文（默认方向）
uv run surf --thread before  "https://x.com/user/status/123"
uv run surf --thread both --thread-author same "https://x.com/user/status/123"
uv run surf --no-thread "https://bsky.app/profile/user.bsky.social/post/abc123"
```

Twitter/X、Bluesky、微博、Threads 默认展开线程（`after`，所有作者）。V2EX 默认只保存主贴，只有传 `-t/--thread` 才包含回帖。

---

## 输出

`-f/--format` 决定输出类型，单字母参数是它的简写。

| 格式 | 参数 | 简写 |
| --- | --- | --- |
| Markdown | `-f md` | 默认 |
| HTML | `-f html` | `-h` |
| PDF | `-f pdf` | `-p` |
| 音频 | `-f audio` | `-a` |
| Pastebin | `-f publish` | `-P` |

### Markdown

默认格式。文件写入 `[Output] md_dir`，以标题命名，并带一段 YAML front matter，记录 `title`、`source`、`created`、`description`，以及——仅在翻译确实改动了内容时——`translator`。声明了项目主页的 GitHub 仓库还会多一个 `github` 字段（见下文）。

```bash
uv run surf "https://example.com" --no-front-matter   # 不写 front matter
uv run surf "https://example.com" --archive           # 同时归档原始链接
```

标题作为文件名时保留中文标点和合法符号，只过滤文件系统不允许的字符。`--archive` 会把最终的 `source` URL 提交到 Internet Archive，并把快照写进 front matter；默认值来自 `[Output] archive`。

### HTML

```bash
uv run surf "https://example.com" -h
uv run surf "https://example.com" -h --html-inline     # 自包含单文件
```

`--html-inline` 会把外部 CSS/JS 内联进文件，离线也能独立打开（默认值由 `[Output] html_inline` 控制）。

保存的文件始终是完整文档：内容提取只保留正文标记（有时只是一个裸片段），因此 `surf` 会围绕它重建 `<!DOCTYPE>`、`<head>`、`<title>` 和编码声明，标题取自原页面或已解析出的文章标题。已经是完整文档的页面（`-e raw`）则原样写出。

### PDF

PDF 由文档的 HTML 渲染而来，因此并不强制需要浏览器。`[PDF] engine` 引擎链按顺序尝试：

| 引擎 | 使用什么 | 依赖 |
| --- | --- | --- |
| `playwright` | 通过 Playwright 调用已安装的 Chromium | `--extra browser`（见 [Playwright 安装说明](#playwright-安装说明)） |
| `chrome` | 本机 `google-chrome` / `chromium` / Edge 的 `--headless=new --print-to-pdf` | 一个 Chrome 二进制 |
| `weasyprint` | 纯 Python 的 HTML/CSS 渲染器，远程图片会下载后内嵌 | `--extra pdf`、系统 Pango |
| `typst` | 把 HTML 转成 Typst 标记后调用 `typst` | `typst` 二进制 |
| `pandoc` | 把 HTML 交给 `pandoc`，由它驱动 typst/weasyprint/xelatex… | `pandoc` 加一个引擎 |

```ini
[PDF]
engine = auto              ; playwright, chrome, weasyprint, typst, pandoc
format = A4                ; A0-A6、Letter、Legal、Tabloid、Ledger，或 "210mm 297mm"
typst_executable = typst   ; 环境变量: SURF_TYPST_EXECUTABLE
typst_fonts =              ; 追加字体目录，逗号或 ':' 分隔
pandoc_executable = pandoc ; 环境变量: SURF_PANDOC_EXECUTABLE
pandoc_pdf_engine =        ; 留空 = 自动探测
pandoc_args =              ; 例如 --toc -V CJKmainfont="Noto Serif CJK SC"
```

引擎可用逗号列表挑选或排序，例如 `engine = typst,weasyprint`。`format` 设置所有引擎的纸张尺寸：`A4`、`Letter`、`Legal`、`Tabloid`、`Ledger` 等名称，或 `210mm 297mm` 这样的 CSS 尺寸。HTML 系引擎会得到对应的 `@page` 规则，Playwright 通过 `page.pdf(format=...)` 接收，typst 会映射到自己的纸张名。Chrome 会自动探测，也可以用 `[Browser] chrome_executable` / `SURF_CHROME_EXECUTABLE` 指定。CommonMark 表格与围栏代码块可以正确渲染；中文只要系统装了任一 CJK 字体即可。

### 音频与朗读

```bash
uv run surf "https://example.com" -a                              # 保存 MP3
uv run surf "https://example.com" -s                              # 直接朗读
uv run surf "https://example.com" -a --tts-voice en-US-AriaNeural
uv run surf "https://example.com" -a --tts-rate +10% --tts-volume -20%
```

语音由 `edge-tts` 提供；语音、语速、音量默认取 `[TTS]` 小节，可按次覆盖。对 Pocket Casts 和小宇宙剧集，`-a` 改为下载原始音频（保留 `.m4a` 等源扩展名），受 `[Transcription] max_audio_mb` 与 `audio_timeout` 限制。

微软的 TTS 接口会间歇性断连（`No audio was received`、WebSocket 1006），即使请求本身完全合法，因此合成失败会最多重试 3 次（带短暂退避）后才报错。音频先写成 `*.part`，确认确实有音频内容后才改名到位，因此不会产出 0 字节的 `.mp3`。若页面正文只剩图片、符号或空白，会提示 `TTS skipped: nothing to read aloud here` 并以非零状态退出；合成失败时同样会清理残留文件，而不是留下空文件。

### Pastebin

```bash
uv run surf "https://example.com" -P
```

发布不写本地文件，成功后打印 paste 链接。需要在 `[publish.pastebin] api_dev_key` 填好 key；`api_paste_expire_date` 和 `api_paste_private` 可选。

### 书签

书签功能处理的是 URL 本身，而不是提取后的正文。因此除非同时指定输出格式，否则不会抓取或转换页面。

```bash
uv run surf --bookmark "https://example.com"                     # 只写 .url 文件
uv run surf --bookmark --bookmark-format md "https://example.com"  # 写 Markdown 书签
uv run surf --bookmark --bookmark-format both "https://example.com"
uv run surf --bookmark-site "https://example.com"                     # 只提交 Raindrop
uv run surf --bookmark --bookmark-site "https://example.com"          # 文件 + Raindrop
uv run surf -h --bookmark "https://example.com"                  # 先存 HTML，再加书签
```

本地书签文件和书签网站是两个独立开关：`--bookmark` 只写文件，`--bookmark-site` 只提交网站，两个都传则两者都做。`[Bookmark] format = none` 关闭本地文件，`[Bookmark] raindrop = false` 关闭网站提交。

本地书签格式由 `[Bookmark] format` 决定（`url`、`md`、`both` 或 `none`）。`.url` 是标准的 Internet Shortcut 文件（`[InternetShortcut]` + `URL=`）；Markdown 书签复用 Surf 的 front matter（`title`、`source`、`created`、`updated`、`tags`），正文是一条链接和页面描述。文件存到 `[Output] bookmark_dir`，也可以用 `--bookmark-dir` 指定。

Raindrop 提交走 Raindrop REST API，需要先在 <https://app.raindrop.io/settings/integrations> 生成 token：

```bash
uv run surf --bookmark-site --raindrop-token YOUR_TOKEN "https://example.com"
uv run surf --bookmark-site --raindrop-collection Reading "https://example.com"
```

收藏集可以是数字 id，也可以是名称（大小写不敏感，`0` 表示 Unsorted）。标签来自 `--bookmark-tags` / `[Bookmark] tags`；两者都没设时使用页面 keywords。`[Bookmark] site = raindrop` 选择书签网站提供方，目前仅支持 Raindrop，其余留待扩展。`[Bookmark] raindrop = true` 时，每次 `--bookmark` 也会提交 Raindrop。token 也可通过环境变量 `SURF_RAINDROP_TOKEN` 提供。

书签参数与显式输出格式（`-f md`、`-h`、`-p`、`-a`、`-P`、`-o`）同时使用时，会先完成正常转换，再对最终解析出的源 URL 加书签。

### 决定存到哪里

```bash
uv run surf "https://example.com" -o output.md      # 指定文件
uv run surf "https://example.com" -o ~/Note/out.md  # ~ 在 Windows 上同样有效
uv run surf "https://example.com" -o -              # 标准输出
uv run surf "https://example.com" -O                # 等价于 -o -
uv run surf -p "https://example.com" -o out.pdf
```

`-o` 会覆盖配置目录。不给 `-o` 时，各格式分别使用 `md_dir`、`html_dir`、`pdf_dir`、`audio_dir`。

---

## 翻译

```bash
uv run surf "https://example.com"          # -l trans（默认）
uv run surf "https://example.com" -r       # -l raw，不翻译
uv run surf "https://example.com" -b       # -l both，原文 + 译文
uv run surf "https://example.com" --llm l2 # 换一个已配置的 provider
```

只有当检测到的语言与 `[Output] target_language` 不同时才会翻译；长文会切分成段以适配模型上下文。只有正文或标题真的被改写时，front matter 才写入 `translator`；单纯的语言判断不算翻译。

`title` 和 `description` 会被压成单行——换行、制表符、不换行空格与连续空白合并，中文字符之间的空格去掉——保证 YAML 始终有效。`title` 末尾的句号会被删除；GitHub 自动生成的 "Contribute to … development by creating an account on GitHub." 会在翻译前从 `title` 和 `description` 中移除，避免译文里出现被翻译过的这句话。

### LLM API 风格

每个 `[LLM.<name>]` 小节通过 `api_style` 选择一种接口风格：

| `api_style` | 端点 | 说明 |
| --- | --- | --- |
| `chat`（默认） | `/chat/completions` | OpenAI Chat Completions 风格，兼容所有 OpenAI 风格网关 |
| `responses` | `/responses` | OpenAI Responses 风格，走官方 SDK |
| `anthropic` | `/v1/messages` | Anthropic Messages 风格，用 `requests` 直发 |

```ini
[LLM.chat_gateway]
api_style = chat
base_url = https://api.deepseek.com/v1
api_key = sk-...
model = deepseek-chat

[LLM.openai_responses]
api_style = responses
base_url = https://api.openai.com/v1
api_key = sk-...
model = gpt-4.1-mini

[LLM.claude]
api_style = anthropic
base_url = https://api.anthropic.com
api_key = sk-ant-...
model = claude-3-5-sonnet-latest
max_tokens = 8192
```

`anthropic` 的 `base_url` 可以只写域名、写域名加 `/v1`，或直接写完整的 `/v1/messages`。默认使用 `x-api-key` 头；如果 Anthropic 兼容网关要求 `Authorization: Bearer`，设 `auth_header = bearer`（或 `both`）。API 版本默认为 `2023-06-01`，可用 `anthropic_version` 修改。`max_tokens` 可选（chat/anthropic 用 `max_tokens`，responses 用 `max_output_tokens`；Anthropic 默认 4096），`timeout` 只作用于 Anthropic Messages 请求（默认 120 秒）。每个翻译分块最多重试 3 次；仍然失败的块保留原文，运行日志会说明有几块没有翻译成功。

---

## 抓取

### 代理

```bash
uv run surf "https://example.com" -x env               # http_proxy / https_proxy / no_proxy
uv run surf "https://example.com" -x win               # Windows Internet Settings（仅 Windows）
uv run surf "https://example.com" -c http://127.0.0.1:7890
uv run surf "https://example.com" -x custom --set-proxy http://127.0.0.1:7890
uv run surf "https://example.com" -n                   # 直连
```

模式有 `env`、`win`、`custom`、`no`；`-c` 就是带可选内联地址的 `-x custom`，`-n` 就是 `-x no`。不传参数时，CLI 会隐式解析代理——这在很多站点都需要本地代理的 Windows 桌面上是合理的。如果隐式代理因代理/TLS 握手失败，Surf 会先不带代理重试一次，再回退到浏览器；显式指定的模式绝不会被悄悄改掉。

[Web 界面](#web-界面)则默认 `no`，因为它通常跑在公网可直连的服务器上。

### 正文提取

```bash
uv run surf "https://example.com" -e trafilatura   # -T
uv run surf "https://example.com" -e readability   # -R
uv run surf "https://example.com" -e raw           # -U，保留原始 HTML
```

`auto`（默认，`[Content] extractor`）先试 Readability，失败再回退 Trafilatura，两者都会去掉广告、侧边栏和导航。带内容语义的内嵌 SVG 图表会转成 Markdown 图片引用，装饰性图标会被丢弃。

### 无头浏览器

```bash
uv run surf "https://example.com" --browser
uv run surf "https://example.com" -B playwright
uv run surf "https://example.com" -B obscura
uv run surf "https://example.com" -B auto          # 跟随 [Browser] backend
```

`--browser` 强制用无头浏览器渲染而不是普通 HTTP，`-B/--browser-backend` 选择用哪一个。Obscura 是默认后端，不需要任何 Python extra：

- `[Browser] obscura_fetch = auto` 走原生 CDP，协议出错时回退 Playwright 客户端；`native` 从不回退；`playwright` 使用旧版客户端——因此 `auto` 只是「有 Playwright 时用它兜底」，而 `playwright` 必须装（见 [Playwright 安装说明](#playwright-安装说明)）。
- 配置的 CDP endpoint 若已在运行，会被视为外部服务：只连接，不启动也不停止。
- Web 服务器不同线程会协调访问；代理变化时，受管理的 Obscura 服务会被安全替换。
- Bloomberg 系列站点即使 `obscura_stealth = false` 也会强制开启 Obscura 隐身模式，因为默认无头配置过不了 PerimeterX。
- 知乎是例外：它的浏览器兜底始终打开可见的 Playwright 窗口，因为 `zse-ck` 挑战在无头会话中无法通过；这需要 `browser` extra 与 Chromium，Linux 上还需要图形会话。

如果根本无法启动有头浏览器，archive.today 的 CAPTCHA 兜底现在会快速失败，而不是启动一个注定失败的浏览器。

### 插图 OCR

```bash
uv run surf "https://example.com/article" --ocr
uv run surf "https://example.com/article" --ocr --ocr-engine tesseract --ocr-lang eng
uv run surf "https://www.xiaohongshu.com/explore/..." --no-ocr
uv run surf --ocr /path/to/image.png                 # 直接对本地图片 OCR
```

OCR 会把识别文本附在每张插图下方。默认引擎是 `auto`（PaddleOCR → RapidOCR → Tesseract）；`--ocr-engine` 可强制其中一个——即使选 `rapidocr`，Tesseract 仍是回退项。`--ocr-lang` 只对 Tesseract 生效。小红书默认开启 OCR，其它站点需要 `--ocr` 或 `[OCR] enabled = true`。每篇文章最多 OCR `[OCR] max_images` 张图（默认 20，可用 `--ocr-max-images N` 调整，`0` 表示不限制，Web UI 里也有对应输入框），被上限跳过的图片数量会写进运行日志。小红书笔记还会把正文里的 `#话题` 提取为 front matter 的 `tags`（正文中的标签链接会被移除），并把文末的相对时间（`3天前`、`2周前` 等）换算成绝对日期写入 `created`。单张图片失败只会跳过它，不会中断抓取；引擎在短生命周期子进程中运行，内存不会被 Web worker 长期占住。

OCR 文本按原文档的段落还原，而不是按识别出的每一行硬插换行：Tesseract 返回纯文本，段落内的折行会被重新拼接，只有空行才作为段落分隔；PaddleOCR / RapidOCR 每行返回一个检测框，因此按检测框几何关系重组——与上一行保持正常行距且左边界对齐的行视为同一段的续行，行距明显变大（段间距）、首行缩进或字号明显变化则视为新段落。这样折行的句子不会被切断，也不会把每一行都变成独立的段落。

---

## 播客与转写

Pocket Casts 和小宇宙的剧集链接会解析出 Show Notes、发布时间、时长与音频地址：

```bash
uv run surf "https://pca.st/episode/ef99d8d4-a16c-48c3-a844-9a88163450d3" -r
uv run surf "https://www.xiaoyuzhoufm.com/episode/69018660740634ca4785c3b8" -a
```

front matter 的标题是 `剧集标题 - 播客名称`，默认文件名带 `[播客]` 前缀。Show Notes 输出在 `## Show Notes` 下；能取到日期时写入 `created`。即使 Show Notes 被翻译，播客元信息标签也保持不变。若剧集页面被拦截，分享链接里的基本信息仍会被保留。

本地转写需要可选后端和 GGUF 模型：

```bash
uv sync --extra transcribe
uv run surf "https://pca.st/episode/..." -w
uv run surf "https://pca.st/episode/..." -w --transcript-timestamps segment
```

```ini
[Transcription]
backend = auto
model_path = /path/to/whisper-small-Q8_0.gguf
language = auto
timestamps = none        ; none = 纯段落，segment = 每行 [HH:MM:SS]
ffmpeg_path = ffmpeg
max_audio_mb = 2048
audio_timeout = 120
```

转写文本遵循当前语言模式；Show Notes 与转写稿分别独立翻译。

---

## 特殊站点

Surf 内置 Twitter/X、Reddit、Bluesky、微博、Threads、V2EX、微信公众号、知乎、小红书、掘金、NCPSSD、Pocket Casts、小宇宙、GitHub、Wikipedia、卫报、纽约客、Substack 和 Foreign Affairs 的处理器。要点：

站点默认值也是同一套机制的一部分：微信、知乎、小红书、掘金、NCPSSD、V2EX、BBC 默认不使用代理、不翻译（小红书还默认开启插图 OCR），这些默认值都可以被显式参数覆盖。

- **媒体界面清理。** 卫报删除 `mailto:` 分享链接；纽约客删除「保存此故事」、漫画复制/选购链接和栏目链接；Substack 删除分享链接、分享计数和上一篇/下一篇导航。翻译提示词会保留作者名与出版物名不翻译。
- **掘金** 对普通 HTTP 客户端返回反爬工作量证明页，因此处理器强制走无头浏览器（Obscura 卡在挑战页时回退 Playwright），并用 JSON-LD / `h1.article-title` 取标题，而不是被污染的 `<title>`；JSON-LD 里的作者、发布/更新时间、面包屑分类会写入 front matter。
- **Twitter/X** 优先 `uvx --from twitter-cli twitter` 并复用本机浏览器 Cookie，解析 `t.co` 链接，把 `/user/article/<id>` 规范化为 `/i/article/<id>`，尽量保留主 tweet 的 DOM 以留住行内样式与媒体，X 本身连不通时依次回退 syndication、fxTwitter 和 `api.fxtwitter.com`。
- **短帖子**（Twitter/X、Bluesky、微博、Threads）标题为 `第一句 - 作者名 on 站点`；长文保留文章自身标题。
- **Reddit** 读 JSON 评论端点并复用已保存 Cookie；只有显式传 `--thread after|both` 或 `-t` 才包含回复。
- **小红书** 先用已保存 Cookie 抓服务端渲染的笔记页，失败才回退浏览器；登录态过期与风控响应会作为错误报告，而不会被当作正文输出。
- **GitHub** 从解析后的 README/blob 文件取内容。仓库首页（`/owner/repo`）如果右侧 About 里有项目主页链接，front matter 的 `source` 写该主页，GitHub 地址移到独立的 `github` 字段；没有主页时 `source` 仍指向 GitHub。Markdown 里内嵌的 HTML 片段会转回 Markdown，围栏代码示例原样保留。
- **Foreign Affairs** 会移除分享/引用弹窗和订阅推销，避免可免费阅读的文章被误判为付费墙。
- **正文抽取后会统一清理样板内容**：广告位与广告标签、「编辑精选」「相关内容」「最受欢迎 / 热门」等推荐栏、播客与新闻简报推广、分享栏和导航。这在付费墙/归档页面上最关键——那里 Readability 只抓到摘要，改用原始容器时这些内容都在正文里；重复的英雄区标题与导语也会被合并。
- **付费墙** 分两步绕过。先走 `wallhop.io`——它从自己的网络抓取文章，因此能看到你的 IP 被拒（DataDome/Cloudflare）或被付费墙挡住的内容；返回结果会先校验（仍是付费墙、仍是挑战页、是空壳，或比被拦页面多出来的文字不够多就丢弃），并去掉它自带的界面与 `WallHop | ` 标题前缀。再走归档链：先用 curl-cffi 请求 `archive.today/newest/<url>`（archive.today 会丢弃普通 `requests` 的 TLS 指纹，同一 URL 用普通请求只会超时，换成浏览器握手后一秒即跳转到快照），再查 Wayback availability API 并下载无工具栏的 `id_` 文档，最后通过浏览器依次尝试 `archive.ph` / `archive.is` / `archive.fo` / …，仍失败则打开可见窗口等待人工过 CAPTCHA。查询快照时会去掉跟踪参数与 fragment；若 Readability 只抓到摘要，还会再跑一次 Trafilatura。付费墙文案信号同时覆盖中英文两种措辞（`订阅《华尔街日报》，畅读全文`、`订阅后继续阅读`、`本文为付费文章` 等），因此 WSJ/FT/NYT 的中文版也能识别；页脚通用的 `订阅`、`请登录` 有意不作为判定依据。`cn.nytimes.com` 属于豁免：它全文免费（抽样 60 篇均无订阅提示），而 `cn.wsj.com` 与 `cn.ft.com` 确实限读。
- **错误页不会被当成文章。** 抓取落到「页面没有找到」/「Page Not Found」（或 HTTP 4xx）时按页面不存在报错，不再把推荐链接串存成笔记，因此删掉或拼错的 URL 不会再产出假文档。

  启用时文章 URL 会发送给 wallhop.io；`config.ini` 里的 `[Paywall] bypass` 可关闭第三方绕过（`bypass = none`），只走归档链。front matter 的 `archive` 只在真正用到归档快照时才写入——wallhop 提供的是实时内容而非快照。
- **反爬拦截** 会轮换 TLS 指纹（Chrome → Safari）重试：DataDome（nytimes.com）拒绝 Chromium 握手但放行 Safari，Cloudflare（theatlantic.com）则相反，固定单一指纹必然会在某一边失败。

完整的匹配规则、处理动作和维护要求见 `SPECIAL_SITES_zh.md`（中文）与 `SPECIAL_SITES.md`（English），请与代码保持同步。

---

## 认证

有些站点需要登录。Surf 按站点保存一份 Playwright 登录态并复用。

```bash
uv run surf --login xiaohongshu
uv run surf --export-auth xiaohongshu ~/Note/xhs_state.json   # 搬到另一台机器
uv run surf --import-auth xiaohongshu ~/Note/xhs_state.json
uv run surf --clear-auth xiaohongshu
uv run surf --clear-auth all
```

支持的站点：`xiaohongshu`、`twitter`（别名 `x`）、`reddit`、`zhihu`、`douban`、`ncpssd`。登录态在 Windows 上位于 `%LOCALLAPPDATA%\surf\`，在 Linux/macOS 上位于 `~/.local/cache/surf/`。

`--login` 需要图形会话（X server 或 `xvfb-run`），并且要装 `browser` extra 与 Chromium，见 [Playwright 安装说明](#playwright-安装说明)。在无头 Linux 上它会快速失败而不是尝试打开浏览器——请在桌面机器登录，再用 `--export-auth` / `--import-auth` 迁移登录态。

登录窗口的行为：

- 本机已有 Chrome/Edge/Chromium 时直接驱动它们（见 [复用系统已装的浏览器](#复用系统已装的浏览器)），不再强制下载自带 Chromium。
- 去掉 Playwright 的自动化标记（`navigator.webdriver`、`--enable-automation`），并保留浏览器原生 User-Agent。风控系统一旦看到自动化客户端会立刻作废新建的会话，表现就是「扫码登录后马上被登出」。手写 UA 本身就是个可被识别的信号，所以 Surf 不再替换 UA。
- 登录实际使用的 UA 会以 `surf_user_agent` 存进登录态文件，后续抓取以及 `--export-auth` / `--import-auth` 迁移都会继续使用它，保证 Cookie 与指纹成对。
- 保存后会打印抓到的 Cookie，并在缺少站点会话 Cookie（小红书 `web_session`、知乎 `z_c0` 等）时给出警告——这种登录态抓到的都是未登录页面，所以请等到页面真的显示账号/头像再按回车。

各站点说明：

- **Twitter/X** 先通过 `twitter-cli` 从真实浏览器（或 `TWITTER_AUTH_TOKEN` / `TWITTER_CT0`）导入 Cookie，这通常比 X 的自动登录页可靠；不可用时才打开可见的 Playwright 窗口并保留持久 profile。
- **Twitter/X** 还接受 `--twitter-backend auto|cli|native`、`--twitter-browser`、`--twitter-profile` 控制 Cookie 导入；`--twitter-cli-bin` 已废弃并被忽略。
- **知乎** 的 Cookie 会用于 API 与镜像请求，并帮助通过浏览器验证。
- **NCPSSD** 的部分安全全文 PDF 下载必须登录。

### Cloudflare Cookie

被 Cloudflare WAF 拦截的站点，可以复用自己浏览器里的 `cf_clearance`：

1. 用 Chrome 打开目标站点并通过验证。
2. DevTools → Application → Cookies → 选中该域名。
3. 复制 `cf_clearance` 的值。

```bash
uv run surf --set-cf-clearance example.com "cf_clearance=VALUE"
uv run surf --clear-cf-clearance example.com
uv run surf --clear-cf-clearance all
```

也可以写进配置：

```ini
[Cloudflare]
example.com = cf_clearance=VALUE
```

Cookie 必须来自 Chrome 或其它 Chromium 内核浏览器——Surf 模拟的是 Chrome 的 TLS 指纹，Firefox 和 Safari 的 Cookie 不会生效。这类 Cookie 通常在 30 分钟到 24 小时内失效，过期后由常规的挑战处理流程接管。

---

## 关键词搜索

```bash
uv run surf -S "python asyncio 教程"                        # 交互选择
uv run surf -S "python asyncio 教程" --search-top 3         # 前 3 条，不询问
uv run surf -S "python asyncio 教程" --feel-lucky           # 只要第一条
uv run surf -S "python asyncio 教程" --search-merge         # 合并成一个文档
uv run surf -S "python asyncio 教程" --search-prefix asyncio
uv run surf -S "python asyncio 教程" --search-preview 3 --search-delay 2
```

`-S` 把位置参数变成关键词。Surf 先搜索，把前 `--search-preview` 条结果打印成编号列表，再让选中的 URL 走完整的 抓取 → 提取 → 翻译 → 保存 流程。单条失败只记日志并跳过，不会中断整批。

**引擎** —— `--search-engine auto|duckduckgo|bing|searxng|metaso|deepseek`（默认取 `[Search] engine`，即 `auto`）。`auto` 按 `[Search] engine_order` 指定的顺序尝试；默认顺序是免 key 的引擎在前（DuckDuckGo → Bing），再接已配置的 API 引擎（DeepSeek → SearXNG → Metaso）。

```ini
[Search]
engine = auto
engine_order =                        ; 例如 deepseek, bing, duckduckgo
limit = 5             ; 每次获取的结果数，1-20
preview = 5           ; 交互列表显示的行数
searxng_url =         ; 已开启 JSON API 的自建实例
metaso_api_key =      ; https://metaso.cn 开放 API
deepseek_api_key =    ; POST https://api.deepseek.com/v1/tools/search
deepseek_url =        ; 可选接口覆盖
```

`engine_order` 按字面顺序生效：列出的引擎依次尝试，未列出但可用的引擎会追加在末尾兜底（避免首选 key 失效就什么都搜不到）。可以写尚未配置凭证的引擎——它只会失败一次，接着试下一个。无法识别的名字会被忽略并告警。最终采用的顺序会以 `Search engine order: a -> b -> c` 写进日志。

DeepSeek 搜索支持 `site:`、`lang:`、`after:`、`before:`、精确短语和排除语法。

**选择** —— 输入 `1`、`1,3-5`、`1 3 5` 或 `all`；空行表示取消。非法输入最多重试三次。stdin 不是终端时（脚本、CI）会处理全部已获取结果；脚本里建议用 `--search-top N` 或 `--feel-lucky` 保证行为确定。

**输出** —— 默认每条结果一个文件，`--search-merge` 合并成一个文档。不会创建搜索专用目录；文件进常规 `[Output]` 目录，名字固定为 `[<前缀>]<标题>`。前缀默认取关键词（超长截到 40 字符），`--search-prefix` 可覆盖，末尾分隔符会被规范化，已经带中括号的前缀不会重复包裹。搜索模式下 `-o/--output` 只接受 `-`（标准输出）。每个文件都会在 front matter 记录 `search_query`，结果 URL 在抓取前以及写入 front matter `source` 时会去掉 `utm_*`、`fbclid`、`gclid`、`dclid`、`spm` 等跟踪参数。

其它选项（`-l`、`-p`、`-h`、`-a`、`-e`、代理相关、`--archive` 等）对每条结果均生效。

---

## Web 界面

```bash
uv run python surf_web.py                              # http://127.0.0.1:18473
uv run python surf_web.py --port 8080
uv run python surf_web.py --host 0.0.0.0 --root /surf
```

整个页面就是一屏：顶部输入区，下面可折叠的选项面板，再往下是结果卡片。输入需要的东西都直接可见；每次运行才需要的偏好都在可折叠面板里，面板标题会实时汇总当前选择（语言 · 代理 · OCR · 格式）。

### 页面能做什么

- **两种输入模式。** *链接 / 文本* 抓取 URL，或把粘贴的文字当作帖子保存；*关键词搜索* 走和 `-S` 相同的搜索流程，列出可勾选的结果，只抓你要的。
- **主按钮只有一个：保存。** 输入区右侧那个大号主色按钮就是日常路径——按当前选项抓取，直接按所选格式进后台保存队列，不先生成预览。
- **预览。** 生成结果卡片，可以先读内容再逐份选择格式保存。搜索模式下这个按钮变成 *搜索*，列出条目供勾选。
- **全文保存。** 即使文字里含 URL 也整段保留，直接当帖子保存——"这是我自己写的笔记，别去抓"的快捷方式。它是一次性模式：下一次按「保存」会回到正常链接行为。
- **每份文档一张卡片。** 卡片上有可编辑的保存目录和文件名，然后是格式按钮（MD / HTML / PDF / 音频 / Pastebin / 书签），同一份结果不用重新抓取就能导出成任意格式。*朗读* 按钮当场生成语音。
- **书签。** 「书签」格式有两个独立开关：「保存书签文件」按 `[Output] bookmark_dir` 生成 `.url` 和/或 Markdown 文件；「保存到书签网站」把源 URL 提交到 Raindrop。两者可以只开一个。书签选项在输出面板里：文件格式、目录、标签和两个开关。提交 Raindrop 需要配置 `[Bookmark] raindrop_token` 或 `SURF_RAINDROP_TOKEN`；书签保存不会生成文档，也不会跑翻译。
- **三个预览页签。** Markdown、HTML 和原始提取文本并排。
- **合并卡片。** 一次运行产生多份结果时，会多出一张卡片把它们合并成一个 Markdown/HTML/PDF/音频文档。
- **实时翻译。** 开启翻译时卡片先显示原文，后台翻译任务完成后原地刷新。Web 端翻译一次只跑一个，因此批量提交多个 URL 不会同时冲击 LLM 接口；如果翻译仍然失败，或重试后仍有分块保留原文，该次保存会标记为失败，而不是报成功。
- **保存队列。** 后台保存任务列出状态（排队中 / 保存中 / 已完成 / 失败），顶栏有任务计数；队列清空后面板自动隐藏。
- **站点感知默认值。** 输入 URL 会应用该站点默认值——默认保留原文的站点会隐藏 LLM provider，直达你手动选择翻译模式；有效 OCR 默认为关闭时隐藏引擎选择；播客转写开关只在 Pocket Casts 和小宇宙剧集 URL 下出现。
- **OCR 图片数预算。** OCR 引擎选择器下面有一个「最多识别图片数」输入框，控制每篇文章识别多少张图（`0` 表示不限制），默认取 `[OCR] max_images`（20），随本次任务提交，长图集不会再被静默截断。
- **代理默认值。** Web 界面默认 `no` 代理（见[代理](#代理)），部署确实需要时再切换。
- **键盘。** `Ctrl`/`Cmd` + `Enter` 提交输入区。

GitHub 仓库页和 Markdown 文件 URL 在 Web 界面上使用普通语言默认值：非中文内容默认翻译为中文，除非你选择原文模式。

### 部署

内置服务器是 Flask 的开发服务器，它提示不要用于生产是正常的。需要长期运行时，请让 WSGI 服务器加载 `surf_web:app`：

```bash
uv run waitress-serve --listen=0.0.0.0:18473 --threads=4 surf_web:app
```

waitress 在内存里只保留一份应用（线程池而非多进程 worker）。这在小型主机上很关键：每个 gunicorn worker 都要各付一份约 70 MB 的 Python 基线内存。

如果暴露到公网，请在前面加一层带 HTTPS 的反向代理，并只开放必要端口。

### 反向代理后面运行

需要在路径前缀下提供服务（`http://IP:8000/surf`）时，使用 `--root`：

```bash
uv run python surf_web.py --host 127.0.0.1 --port 18473 --root /surf
```

```nginx
location /surf/ {
    proxy_pass http://127.0.0.1:18473/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

`proxy_pass` 末尾的 `/` 会在转发前剥掉前缀（`/surf/api/process` → `/api/process`），这种情况下不需要 `--root`。如果 `proxy_pass` 末尾没有 `/` 且路径原样转发，则必须 `--root /surf`。

---

## 配置

`config.ini.example` 记录了全部可选项，最常改的是这些：

```ini
[LLM]
provider = LLM1                     ; 默认 provider 名称
; Web UI：排队中的翻译任务最长可运行多久，超时后保存放弃等待（秒）
translation_job_timeout = 1800

[LLM.LLM1]
api_style = chat                    ; chat、responses 或 anthropic
base_url = https://api.openai.com/v1
api_key = your_api_key_here
model = gpt-3.5-turbo

[Output]
target_language = zh-cn             ; 翻译目标语言
md_dir = ./notes
pdf_dir = ./pdf
bookmark_dir = ./bookmarks           ; 书签文件（按需创建）
html_dir = ./web
audio_dir = ./audio
archive = false                     ; --archive 的默认值
no_front_matter = false             ; --no-front-matter 的默认值
html_inline = false                 ; --html-inline 的默认值

[PDF]
engine = auto                       ; playwright, chrome, weasyprint, typst, pandoc
format = A4                         ; A0-A6、Letter、Legal、Tabloid、Ledger，或 "210mm 297mm"
typst_executable = typst            ; 环境变量: SURF_TYPST_EXECUTABLE
typst_fonts =                       ; 追加字体目录
pandoc_executable = pandoc          ; 环境变量: SURF_PANDOC_EXECUTABLE
pandoc_pdf_engine =                 ; 留空 = 自动探测
pandoc_args =                       ; 例如 --toc -V CJKmainfont="Noto Serif CJK SC"

[Content]
extractor = auto                    ; auto, readability, trafilatura, raw

[Paywall]
bypass = wallhop                   ; 归档之前的第三方绕过；none = 关闭

[Network]
proxy_mode = env                    ; env, win, custom, no
custom_proxy =

[TTS]
voice = zh-CN-XiaoxiaoNeural
rate = +0%
volume = +0%

[Browser]
backend = obscura                   ; obscura 或 playwright
obscura_executable = obscura
obscura_endpoint = http://127.0.0.1:9222
obscura_fetch = auto                ; auto, native, playwright
obscura_stealth = false
obscura_navigation_timeout = 60
launch_channel =                    ; chrome、chrome-beta、msedge 等（空 = 自带 Chromium）
chromium_executable =               ; 系统 Chromium 路径（Snap/Flatpak、Brave 等）
chrome_executable =                 ; 无 Playwright 的 PDF 回退（同时供 Playwright 使用）
curlcffi_mode = auto                ; false, true, auto

[OCR]
enabled = false                     ; 小红书会覆盖为 true
engine = auto                       ; auto, paddleocr, rapidocr, tesseract
lang = chi_sim+eng
max_images = 20                     ; 0 表示不限制；--ocr-max-images 可覆盖

[Bookmark]
format = url                        ; none、url、md、both
site = raindrop                     ; 书签网站提供方（目前仅 raindrop）
; fetch_metadata = true            ; 尽力抓取标题/描述
; tags = reading, science
raindrop = false                    ; 每次 --bookmark 都提交书签网站
raindrop_token =                    ; 环境变量：SURF_RAINDROP_TOKEN
raindrop_collection = 0             ; id、名称，或 0（Unsorted）

[publish.pastebin]
api_dev_key = your_pastebin_api_key_here
```

`SURF_LOG_LEVEL`（例如 `SURF_LOG_LEVEL=INFO`）可提高长期运行时的日志详细度；单次 CLI 运行可用 `--verbose`。默认只输出 WARNING 级日志。

---

## 命令行参考

按 `--help` 的分组排列。

**输入**

| 参数 | 含义 |
| --- | --- |
| `URL \| PATH \| KEYWORDS` | 唯一的位置参数。认证类命令不需要它。 |

**输出**

| 参数 | 含义 |
| --- | --- |
| `-f, --format {md,pdf,html,audio,publish}` | 输出格式（默认 `md`） |
| `-h` `-p` `-a` `-P` | `-f html/pdf/audio/publish` 的简写 |
| `-o, --output PATH` | 输出路径，`-` 表示标准输出 |
| `-O` | 等价于 `-o -` |
| `--html-inline` | HTML 中内联 CSS/JS |
| `--no-front-matter` | 不写 YAML front matter |
| `--archive` | 把源链接提交到 Wayback Machine |

**书签**

| 参数 | 含义 |
| --- | --- |
| `--bookmark` | 写本地书签文件（不给输出格式时只做书签，不转换页面） |
| `--bookmark-format {none,url,md,both}` | 书签文件格式（默认 `[Bookmark] format`） |
| `--bookmark-dir DIR` | 书签文件目录 |
| `--bookmark-tags TAGS` | 逗号分隔的标签，用于 Markdown 书签和 Raindrop |
| `--bookmark-site [SITE]` | 保存到书签网站（默认 `raindrop`） |
| `--raindrop-token TOKEN` | Raindrop API token（或 `SURF_RAINDROP_TOKEN`） |
| `--raindrop-collection ID\|NAME` | Raindrop 收藏集（`0` = Unsorted） |

**语言与音频**

| 参数 | 含义 |
| --- | --- |
| `-l, --lang {trans,raw,both}` | 翻译模式（默认 `trans`） |
| `-r` `-b` | `-l raw` / `-l both` 的简写 |
| `--llm PROVIDER` | 本次运行使用的 LLM provider |
| `-s, --speak` | 朗读结果 |
| `--tts-voice` `--tts-rate` `--tts-volume` | 覆盖本次运行的 `[TTS]` |
| `-w, --transcribe` | 本地转写播客剧集 |
| `--transcript-timestamps {none,segment}` | 转写稿时间戳样式 |

**提取与渲染**

| 参数 | 含义 |
| --- | --- |
| `-e, --extractor {auto,readability,trafilatura,raw}` | 正文提取策略 |
| `-R` `-T` `-U` | `readability` / `trafilatura` / `raw` 的简写 |
| `--browser` | 强制无头浏览器渲染 |
| `-B, --browser-backend {auto,obscura,playwright}` | 使用哪个无头后端 |

**网络**

| 参数 | 含义 |
| --- | --- |
| `-x, --proxy {env,win,custom,no}` | 代理模式（`win` 仅 Windows） |
| `-c [PROXY]` | 自定义代理，可内联地址 |
| `-n` | 不使用代理 |
| `--set-proxy URL` | `-x custom` 使用的代理地址 |

**线程与社交站点**

| 参数 | 含义 |
| --- | --- |
| `-t, --thread [{after,before,both,off}]` | 线程范围 |
| `--no-thread` | 关闭线程展开 |
| `--thread-author {same,all}` | 作者范围（默认 `all`） |
| `--twitter-backend {auto,cli,native}` | Twitter/X 后端 |
| `--twitter-browser` `--twitter-profile` | `twitter-cli` 的 Cookie 来源 |

**OCR**

| 参数 | 含义 |
| --- | --- |
| `--ocr` / `--no-ocr` | 开启或关闭插图 OCR |
| `--ocr-engine {rapidocr,tesseract,paddleocr,auto}` | 指定引擎或回退链 |
| `--ocr-lang LANGS` | Tesseract 语言 |
| `--ocr-max-images N` | 每篇文章最多 OCR 的图片数（`0` 表示不限制） |

**搜索**（仅配合 `-S/--search`）

| 参数 | 含义 |
| --- | --- |
| `-S, --search` | 把输入当作关键词 |
| `--search-engine` | `auto`、`duckduckgo`、`bing`、`searxng`、`metaso`、`deepseek` |
| `--search-limit N` | 获取的结果数（上限 20） |
| `--search-preview N` | 交互列表显示的行数 |
| `--search-top N` / `--feel-lucky` | 跳过交互选择 |
| `--search-merge` | 合并为一个文档 |
| `--search-prefix PREFIX` | 文件名前缀 |
| `--search-delay SECONDS` | 两次抓取之间的等待 |

**认证与 Cookie**

| 参数 | 含义 |
| --- | --- |
| `--login SITE` | 交互式登录 |
| `--clear-auth SITE` | 删除某站点登录态（`all` 表示全部） |
| `--export-auth SITE FILE` / `--import-auth SITE FILE` | 在不同机器间迁移登录态 |
| `--set-cf-clearance DOMAIN COOKIE` | 保存 Cloudflare 验证 Cookie |
| `--clear-cf-clearance DOMAIN` | 删除它（`all` 表示全部域名） |

**运行时**

| 参数 | 含义 |
| --- | --- |
| `--config FILE` | 使用指定配置文件 |
| `--verbose` | 详细日志 |
| `--version` / `--help` | 版本 / 本参考 |

---

## 退出码与失败记录

成功时退出码为 `0`；输入无法处理时非零（抓取/转换/保存失败为 `1`，Ctrl+C 为 `130`）。

CLI 或 Web 界面无法抓取、转换或保存某个网页 URL（包括搜索结果）时，Surf 会把该 URL 本身写入 `[Output] md_dir`，文件名为 `获取失败_<标题>.md`（没有标题时用域名/路径生成的短标识）。同名的无关文件不会被覆盖；同一 URL 已有的记录会被复用，因此这些文件同时充当重试队列。

---

## 更多文档

| 文件 | 内容 |
| --- | --- |
| `SPECIAL_SITES_zh.md` / `SPECIAL_SITES.md` | 每条 URL 规则与处理动作的细节 |
| `config.ini.example` | 全部配置项及注释 |
| `surf.py --help` | 上面这份命令行参考的源码版本 |
| `surf_web.py --help` | Web 服务器参数 |
