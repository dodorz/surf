# Surf

**Turn a link into a clean document.**

Surf takes a web page, a local file, or a search query, strips the clutter, optionally
translates it, and writes Markdown, HTML, PDF, audio, or a Pastebin post. There are two
front ends over the same pipeline: a command line for scripting, and a local web page for
interactive use.

```
input ─▶ fetch ─▶ extract ─▶ (OCR) ─▶ translate ─▶ render ─▶ save
```

- **One command per document.** `surf https://example.com` writes a Markdown note.
- **Static HTML to JavaScript-heavy pages.** Plain HTTP by default, a headless browser
  (Obscura, or Playwright) when a page needs one.
- **Real translation.** Detects the language, translates with an OpenAI Chat Completions,
  OpenAI Responses, or Anthropic Messages LLM, and records what happened in the
  front matter. Long documents are translated chunk by chunk with retries, and a chunk
  that still fails keeps its source text (with a warning in the log) instead of
  discarding the whole translation.
- **Five outputs from one pipeline.** Markdown, HTML, PDF, audio, Pastebin — including a
  browser-less PDF chain.
- **Bookmarks.** Save the URL as a `.url` or Markdown bookmark and/or push it to Raindrop
  without converting the page.
- **Site-aware.** Twitter/X, Reddit, Bluesky, Weibo, Threads, V2EX, WeChat, Zhihu,
  Xiaohongshu, Juejin, NCPSSD, Pocket Casts, Xiaoyuzhou, GitHub, Wikipedia, The Guardian,
  The New Yorker, Substack, Foreign Affairs.
- **Failures are not lost.** A URL that cannot be fetched is written to disk so you can
  retry it later.

---

## Install

Surf is distributed as a Python package and is easiest to run through
[uv](https://github.com/astral-sh/uv).

```bash
git clone https://github.com/dodorz/surf.git && cd surf
uv sync
```

That installs the core dependencies, including the OCR engines (PaddleOCR, RapidOCR,
pytesseract — the Tesseract binary itself is a system package).

Surf needs a CPython where every binary dependency publishes wheels, so the
interpreter is pinned to **3.13** in `.python-version` (the newest version covered by
PaddlePaddle, ONNX Runtime and RapidOCR on Linux, macOS and Windows). `uv sync` and
`uv run` download that interpreter automatically when it is missing — you do not need
to install Python yourself, and `uv run surf ...` keeps working on every platform. On
interpreters or CPUs where the PaddlePaddle runtime is unavailable, PaddleOCR is
skipped automatically and the OCR chain falls back to RapidOCR and Tesseract.

Optional extras, only if you need them:

| Extra | Adds | Install |
| --- | --- | --- |
| `browser` | Playwright: interactive login, special-site page automation, NCPSSD full-text PDF, the Playwright PDF engine | `uv sync --extra browser && uv run playwright install chromium` |
| `pdf` | WeasyPrint: browser-less PDF rendering | `uv sync --extra pdf` |
| `transcribe` | Local podcast transcription via transcribe.cpp | `uv sync --extra transcribe` |

#### Playwright setup

**When you need it.** The default install (`uv sync`) fetches nearly everything
without Playwright: plain HTTP, the Obscura browser backend for dynamic pages, archive
snapshot lookups over curl-cffi, and PDF rendering through a local Chrome/Chromium CLI,
WeasyPrint, typst or pandoc. Install the `browser` extra when you want any of these:

| Need Playwright for | Why Obscura / plain HTTP cannot cover it |
| --- | --- |
| `--login SITE`, `--export-auth` as a result of it | Interactive login is a *headed* browser window (Obscura is headless-only) in which a human types credentials and passes CAPTCHAs |
| Zhihu pages | Its `zse-ck` challenge never clears in a headless Obscura session, so the fallback deliberately switches to a visible Playwright window — this happens even with `[Browser] backend = obscura` |
| `[Browser] backend = playwright`, `-B playwright`, or `[Browser] obscura_fetch = playwright` | You asked for Playwright instead of Obscura's native CDP client. The special-site handlers (Xiaohongshu, WeChat, NCPSSD, GitHub README, Wikipedia, Twitter/X threads, archive.today) then drive Playwright too |
| `[PDF] engine = playwright`, or `auto` on a host with no Chrome/Chromium binary | Renders the document with Playwright's Chromium (`page.pdf`) |
| Archive.today's visible CAPTCHA window | That last-resort window is Playwright; without a desktop session Surf skips it and reports the failure instead |

You do **not** need it for: ordinary and dynamic page fetching (Obscura's native CDP
client), paywall snapshots (curl-cffi), the Wayback Machine, OCR, translation, or PDFs
rendered with Chrome, WeasyPrint, typst or pandoc.

Surf only ever drives **Chromium**, so install that one browser — a bare
`uv run playwright install` also downloads Firefox and WebKit:

```bash
uv sync --extra browser
uv run playwright install chromium
```

On a bare Linux server (no GTK/X libraries) install Chromium together with the system
libraries it needs:

```bash
uv run playwright install --with-deps chromium
```

Without them Playwright reports `Host system is missing dependencies … libgtk-3.so.0,
libgdk-3.so.0`. That warning is about Firefox/WebKit, which Surf never launches: headless
Chromium runs fine. Headed features (interactive login, the visible CAPTCHA window) also
need an X server — run them on a desktop session or under `xvfb-run`.

When a launch does fail, Surf prints the cause in one line rather than Playwright's
banner, so you can tell "Chromium not downloaded", "system libraries missing" and "no X
server" apart.

#### Reusing an installed browser

A desktop machine that already ships a Chromium-compatible browser does not need
Playwright's bundled Chromium. Point Playwright at the installed one in `[Browser]`:

```ini
launch_channel = chrome        ; chrome, chrome-beta, chrome-dev, chrome-canary,
                               ; msedge, msedge-beta, msedge-dev, msedge-canary
chromium_executable =          ; /usr/bin/chromium, /snap/bin/chromium, Brave, Vivaldi, ...
```

`chromium_executable` wins and is passed to Playwright as `executable_path`;
`launch_channel` becomes `channel`. Environment overrides: `SURF_CHROMIUM_EXECUTABLE`
and `SURF_BROWSER_CHANNEL`. `[Browser] chrome_executable` / `SURF_CHROME_EXECUTABLE`
(the Playwright-free PDF fallback setting) is reused for Playwright launches when
`chromium_executable` is empty, so one path can serve both.

Interactive login and the persistent Twitter profile try the configured browser first, then
the installed Chrome (`channel = chrome`), then Edge (`channel = msedge`), then any
Chromium binary detected on `PATH`, under `/Applications`, or in the Windows Chrome/Edge
install locations, and only then Playwright's bundled Chromium. The Playwright-free PDF
fallback uses the same detection, so a desktop install works without
`playwright install chromium`. Plain headless fetches still default to the bundled
build and only fall back to a detected system browser when that build was never installed.
With either setting above you can skip the browser download:

```bash
uv sync --extra browser       # no `playwright install chromium` step needed
```

Keep in mind that a system browser's version must be new enough for the Playwright
release you installed — a much older Chromium can reject the CDP commands Playwright
sends.

`curl_cffi` (browser TLS fingerprints) is part of the core dependencies: Cloudflare/DataDome
blocks and the archive.today paywall lookup both depend on it. The `curlcffi` extra is kept
only for older installs.

Surf's default headless backend is **Obscura**, a separate binary. Install it from the
[Obscura releases](https://github.com/h4ckf0r0day/obscura/releases) and make sure it is on
`PATH` (or set `[Browser] obscura_executable`). Surf starts and reuses a managed
`obscura serve` process over the Chrome DevTools Protocol, so no Playwright install is
needed for ordinary dynamic pages.

Then create a configuration file and add at least one LLM provider:

```bash
cp config.ini.example config.ini
```

Surf looks for `config.ini` next to the script first, then
`$XDG_CONFIG_HOME/surf/config.ini` (default `~/.config/surf/config.ini`).

---

## Quick start

```bash
uv run surf "https://example.com"                  # Markdown, translated to Chinese
uv run surf "https://example.com" -r               # keep the original language
uv run surf "https://example.com" -b               # bilingual
uv run surf "https://example.com" -h               # HTML
uv run surf "https://example.com" -p               # PDF
uv run surf "https://example.com" -a               # text-to-speech audio
uv run surf "https://example.com" -P               # publish to Pastebin
uv run surf "https://example.com" -o ~/note.md     # explicit output path
uv run surf "https://example.com" -O               # print to stdout
```

Short flags can be combined: `surf -hrn URL` is `-h -r -n` (HTML, original language, no
proxy).

The web UI runs the same pipeline:

```bash
uv run python surf_web.py                # http://127.0.0.1:18473
```

---

## Inputs

Surf accepts one positional argument. What it means depends on the input itself.

### A URL

```bash
uv run surf "https://example.com/article"
```

If the argument is text that contains a URL — a Xiaohongshu share message, for instance —
the first `http(s)` URL is extracted. Common short links (`t.co`, `bit.ly`, `tinyurl.com`,
`xhslink.com`, `xhslink.cn`, `pca.st/episode/...`, and the publishers' own shorteners
`nyti.ms`, `wapo.st`, `on.wsj.com`, `bloom.bg`, `tny.sh`, `econ.st`, …) are resolved to
their final URL **before** site rules and paywall detection run, and the resolved URL is
what lands in the front matter. That order matters: a paywall must be judged on the
article's host, not on the shortener. Shorteners that answer with a click-through page
instead of a redirect (da.gd, t.ly) are handled too — the destination is read from that
page.

The CLI handles one URL per invocation; use a shell loop or `-S/--search` for batches. The
Web UI does accept several URLs at once and renders one card per URL.

Text with no URL at all is only meaningful in the Web UI, which saves it as a post with
the first sentence as the title. The CLI requires a URL, a local path, or `-S` keywords.

### A local file

Local HTML, Markdown, text, and PDF files go through the same pipeline as web pages.

```bash
uv run surf /tmp/article.html          # OS path
uv run surf ~/docs/readme.md           # translated like any other document
uv run surf file:///tmp/article.html   # file:// URI
uv run surf "C:\Temp\notes.txt"        # Windows path
```

Recognised types: `.html`, `.htm`, `.md`, `.txt`, `.rst`, `.adoc`, `.pdf`. Anything else is
read as plain text. On Windows, Unix-style paths in arguments and config values are
accepted and normalised (`~/Note/x.md` resolves under `%USERPROFILE%`).

### A PDF

When the input resolves to a PDF — by URL, by `file://`, or by local path — the output
format decides what happens:

```bash
uv run surf "https://example.com/paper.pdf"        # extract text → Markdown
uv run surf "https://example.com/paper.pdf" -h     # extract text → HTML
uv run surf "https://example.com/paper.pdf" -p     # keep the original PDF, byte for byte
```

Detection uses `Content-Type`, the response body, and `Content-Disposition`, so the URL
does not have to end in `.pdf`. Text extraction uses `pypdf`; scanned PDFs are not OCR'd,
so use `-p` to keep the source. If the PDF host is dead, Surf asks the Wayback Machine for
a snapshot and uses the archived raw PDF, recording it in the front matter `archive`
field.

### Keywords

With `-S/--search`, the argument is a query instead of a URL:

```bash
uv run surf -S "python asyncio tutorial"
```

Surf searches, prints a numbered "title + URL" list, and fetches only what you select. See
[Keyword search](#keyword-search).

### A social thread

```bash
uv run surf -t       "https://x.com/user/status/123"   # later posts (default range)
uv run surf --thread before "https://x.com/user/status/123"
uv run surf --thread both --thread-author same "https://x.com/user/status/123"
uv run surf --no-thread "https://bsky.app/profile/user.bsky.social/post/abc123"
```

Twitter/X, Bluesky, Weibo, and Threads expand threads by default (`after`, all authors).
V2EX saves only the main post unless `-t/--thread` is given, in which case replies are
included.

---

## Outputs

`-f/--format` picks the output type; the single-letter flags are shorthand for it.

| Format | Flag | Shorthand |
| --- | --- | --- |
| Markdown | `-f md` | default |
| HTML | `-f html` | `-h` |
| PDF | `-f pdf` | `-p` |
| Audio | `-f audio` | `-a` |
| Pastebin | `-f publish` | `-P` |

### Markdown

The default. Files are written to `[Output] md_dir` and named after the title, with a YAML
front matter block recording `title`, `source`, `created`, `description`, and — when
translation actually changed the text — `translator`. GitHub repositories that declare a
project homepage also get a `github` field (see below).

```bash
uv run surf "https://example.com" --no-front-matter   # skip the front matter block
uv run surf "https://example.com" --archive           # also archive the source URL
```

Titles used as filenames keep CJK punctuation and valid symbols; only characters the
filesystem rejects are removed. `--archive` submits the final source URL to the Internet
Archive and writes the snapshot into the front matter; the default comes from
`[Output] archive`.

### HTML

```bash
uv run surf "https://example.com" -h
uv run surf "https://example.com" -h --html-inline     # self-contained file
```

`--html-inline` embeds external CSS/JS so the file works offline on its own (`[Output]
html_inline` sets the default).

The saved file is always a complete document: extraction keeps only the article markup
(and sometimes only a bare fragment), so `surf` rebuilds the `<!DOCTYPE>`, `<head>`,
`<title>` and charset around it, taking the title from the page or from the resolved
article title. A page that already arrives as a complete document (`-e raw`) is written
unchanged.

### PDF

PDFs are rendered from the document's HTML, so a browser is not strictly required. The
`[PDF] engine` chain is tried in order:

| Engine | What it uses | Needs |
| --- | --- | --- |
| `playwright` | Installed Chromium through Playwright | `--extra browser` ([setup](#playwright-setup)) |
| `chrome` | Local `google-chrome` / `chromium` / Edge with `--headless=new --print-to-pdf` | a Chrome binary |
| `weasyprint` | Pure-Python HTML/CSS renderer, downloads and embeds remote images | `--extra pdf`, system Pango |
| `typst` | Converts the HTML to Typst markup and runs `typst` | the `typst` binary |
| `pandoc` | Hands the HTML to `pandoc`, which drives typst/weasyprint/xelatex/… | `pandoc` + an engine |

```ini
[PDF]
engine = auto              ; playwright, chrome, weasyprint, typst, pandoc
format = A4                ; A0-A6, Letter, Legal, Tabloid, Ledger, or "210mm 297mm"
typst_executable = typst   ; env: SURF_TYPST_EXECUTABLE
typst_fonts =              ; extra font dirs, comma or ':' separated
pandoc_executable = pandoc ; env: SURF_PANDOC_EXECUTABLE
pandoc_pdf_engine =        ; empty = auto-detect
pandoc_args =              ; e.g. --toc -V CJKmainfont="Noto Serif CJK SC"
```

Pick or reorder engines with a comma-separated list, e.g. `engine = typst,weasyprint`.
`format` sets the paper size for every engine: named sizes like `A4`, `Letter`, `Legal`,
`Tabloid`, `Ledger`, or a CSS size such as `210mm 297mm`. HTML-based engines get a
matching `@page` rule, Playwright receives it as `page.pdf(format=...)`,
and typst maps it to its paper name.
Chrome is auto-detected, or set `[Browser] chrome_executable` / `SURF_CHROME_EXECUTABLE`.
CommonMark tables and fenced code blocks render correctly. CJK text works with any
installed CJK font.

### Audio and speech

```bash
uv run surf "https://example.com" -a                              # save MP3
uv run surf "https://example.com" -s                              # read it aloud
uv run surf "https://example.com" -a --tts-voice en-US-AriaNeural
uv run surf "https://example.com" -a --tts-rate +10% --tts-volume -20%
```

Speech comes from `edge-tts`; voice, rate, and volume default to the `[TTS]` section and
can be overridden per run. For Pocket Casts and Xiaoyuzhou episodes, `-a` downloads the
original episode audio instead (keeping the source extension, e.g. `.m4a`), bounded by
`[Transcription] max_audio_mb` and `audio_timeout`.

Microsoft's TTS endpoint intermittently drops the connection (`No audio was received`,
websocket close 1006) even for valid requests, so a synthesis is retried up to three times
with a short backoff before failing. Audio is synthesised into a `*.part` file and only
moved into place once it actually contains audio, so an empty `.mp3` is never produced. A page whose text is only images,
symbols or whitespace is reported (`TTS skipped: nothing to read aloud here`) and the
command exits non-zero; a failed synthesis also removes its leftovers instead of leaving a
0-byte file behind.

### Pastebin

```bash
uv run surf "https://example.com" -P
```

Publishing writes no local file and prints the paste URL. It needs a `[publish.pastebin]
api_dev_key`; `api_paste_expire_date` and `api_paste_private` are optional.

### Bookmarks

Bookmarking takes the URL itself, not the extracted article text, so it does not fetch or
convert the page unless you also ask for an output format.

```bash
uv run surf --bookmark "https://example.com"                    # .url file only
uv run surf --bookmark --bookmark-format md "https://example.com" # Markdown bookmark
uv run surf --bookmark --bookmark-format both "https://example.com"
uv run surf --bookmark-site "https://example.com"                    # Raindrop only
uv run surf --bookmark --bookmark-site "https://example.com"         # file + Raindrop
uv run surf -h --bookmark "https://example.com"                 # save HTML, then bookmark
```

Local bookmark files and bookmark websites are independent toggles. `--bookmark` only
writes a file; `--bookmark-site` only submits to the bookmark website (raindrop by default); pass both for both. `[Bookmark]
format = none` turns the local file off, while `[Bookmark] raindrop = false` turns the
website submission off.

The default local format comes from `[Bookmark] format` (`url`, `md`, `both`, or `none`).
`.url` files are standard Internet Shortcuts (`[InternetShortcut]` + `URL=`); Markdown
bookmarks reuse Surf's front matter (`title`, `source`, `created`, `updated`, `tags`) and
contain a link plus the page description. Files go to `[Output] bookmark_dir`, or `--bookmark-dir`.

Raindrop submission uses the Raindrop REST API and needs a token from
<https://app.raindrop.io/settings/integrations>:

```bash
uv run surf --bookmark-site --raindrop-token YOUR_TOKEN "https://example.com"
uv run surf --bookmark-site --raindrop-collection Reading "https://example.com"
```

A collection may be a numeric id or a case-insensitive name (`0` means Unsorted). Tags
come from `--bookmark-tags` / `[Bookmark] tags`, or from the page keywords when neither is
set. `[Bookmark] site = raindrop` selects the bookmark website provider; Raindrop is
currently the only provider, with more left for future extension. When `[Bookmark]
raindrop = true`, every `--bookmark` run is also submitted. The token can also be supplied
through `SURF_RAINDROP_TOKEN`.

Combining bookmark flags with an explicit output format (`-f md`, `-h`, `-p`, `-a`, `-P`,
`-o`) runs the normal conversion first, then bookmarks the resolved source URL.

### Choosing where it goes

```bash
uv run surf "https://example.com" -o output.md      # explicit file
uv run surf "https://example.com" -o ~/Note/out.md  # ~ expands on Windows too
uv run surf "https://example.com" -o -              # stdout
uv run surf "https://example.com" -O                # same as -o -
uv run surf -p "https://example.com" -o out.pdf
```

`-o` overrides the configured directory. Without it, each format uses its own directory:
`md_dir`, `html_dir`, `pdf_dir`, `audio_dir`.

---

## Translation

```bash
uv run surf "https://example.com"          # -l trans (default)
uv run surf "https://example.com" -r       # -l raw, no translation
uv run surf "https://example.com" -b       # -l both, original + translation
uv run surf "https://example.com" --llm l2 # pick another configured provider
```

Translation runs only when the detected language differs from `[Output]
target_language`, and long documents are split into segments so they fit the model's
context. Front matter records `translator` only when the content or title actually
changed; language detection alone does not count.

`title` and `description` are flattened to a single line — line breaks, tabs,
non-breaking spaces and repeated whitespace collapse, and spaces between CJK characters
are dropped — so the YAML stays valid. A trailing sentence-ending period is removed from
`title`, and GitHub's auto-generated "Contribute to … development by creating an account
on GitHub." sentence is stripped before translation so translated output never carries a
translated copy of it.

### LLM API styles

Each `[LLM.<name>]` section talks to its provider with one of three wire formats,
selected by `api_style`:

| `api_style` | Endpoint | Notes |
| --- | --- | --- |
| `chat` (default) | `/chat/completions` | OpenAI Chat Completions style, works with every OpenAI-compatible gateway |
| `responses` | `/responses` | OpenAI Responses style, sent through the official SDK |
| `anthropic` | `/v1/messages` | Anthropic Messages style, sent with `requests` |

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

`base_url` for `anthropic` may be the host, the host plus `/v1`, or the full
`/v1/messages` URL. Auth defaults to the `x-api-key` header; set
`auth_header = bearer` (or `both`) for Anthropic-compatible gateways that expect
`Authorization: Bearer`. The API version defaults to `2023-06-01` and can be changed
with `anthropic_version`. `max_tokens` is optional (`max_tokens` for chat/anthropic,
`max_output_tokens` for responses; Anthropic defaults to 4096) and `timeout` only
applies to the Anthropic Messages request (default 120s). Each translation chunk is tried
three times before it gives up; the chunk then keeps its source text and the run log says
how many chunks were left untranslated.

---

## Fetching

### Proxy

```bash
uv run surf "https://example.com" -x env               # http_proxy / https_proxy / no_proxy
uv run surf "https://example.com" -x win               # Windows Internet Settings (Windows only)
uv run surf "https://example.com" -c http://127.0.0.1:7890
uv run surf "https://example.com" -x custom --set-proxy http://127.0.0.1:7890
uv run surf "https://example.com" -n                   # direct connection
```

Modes are `env`, `win`, `custom`, and `no`; `-c` is `-x custom` with an optional inline
URL, and `-n` is `-x no`. Without a flag the CLI resolves a proxy implicitly — reasonable
on a Windows desktop where many sites need a local proxy. If an implicit proxy fails with
a proxy/TLS handshake error, Surf retries once without it before falling back to a
browser. Explicit modes are never silently changed.

The [Web UI](#web-ui) starts at `no` instead, because it usually runs on a server where
public sites are directly reachable.

### Content extraction

```bash
uv run surf "https://example.com" -e trafilatura   # -T
uv run surf "https://example.com" -e readability   # -R
uv run surf "https://example.com" -e raw           # -U, keep the original HTML
```

`auto` (the default, `[Content] extractor`) tries Readability and falls back to
Trafilatura. Both remove ads, sidebars, and navigation. Content-like inline SVG diagrams
are converted to Markdown image references while decorative icons are dropped.

### Headless browser

```bash
uv run surf "https://example.com" --browser
uv run surf "https://example.com" -B playwright
uv run surf "https://example.com" -B obscura
uv run surf "https://example.com" -B auto          # follow [Browser] backend
```

Use `--browser` to force rendering through a headless browser instead of plain HTTP, and
`-B/--browser-backend` to choose which one. Obscura is the default and needs no Python
extra:

- `[Browser] obscura_fetch = auto` uses raw CDP and falls back to the Playwright client on
  protocol errors; `native` never falls back; `playwright` uses the legacy client — so
  `auto` needs Playwright installed only as a fallback, while `playwright` always does
  (see [Playwright setup](#playwright-setup)).
- A configured CDP endpoint that is already alive is treated as external: Surf connects
  to it but does not start or stop it.
- Requests from different web-server threads coordinate access, and a managed Obscura
  service is safely replaced when the proxy changes.
- Bloomberg-family sites force Obscura stealth mode even when `obscura_stealth = false`,
  because the default headless profile cannot pass PerimeterX.
- Zhihu is the exception: its browser fallback always opens a visible Playwright window,
  because the `zse-ck` challenge does not resolve headlessly. That needs the `browser`
  extra with Chromium, plus a graphical session on Linux.

If a headed browser is impossible, archive.today's CAPTCHA fallback now fails fast instead
of launching a browser that cannot work.

### Image OCR

```bash
uv run surf "https://example.com/article" --ocr
uv run surf "https://example.com/article" --ocr --ocr-engine tesseract --ocr-lang eng
uv run surf "https://www.xiaohongshu.com/explore/..." --no-ocr
uv run surf --ocr /path/to/image.png                 # OCR a local image directly
```

OCR appends recognised text below each article image. The default engine is `auto`
(PaddleOCR → RapidOCR → Tesseract); `--ocr-engine` forces one — with `rapidocr`, Tesseract
is still the fallback. `--ocr-lang` applies to Tesseract only. Xiaohongshu enables OCR by
default; every other site needs `--ocr` or `[OCR] enabled = true`. At most `[OCR] max_images`
images per article are OCR'd (default 20, `--ocr-max-images N`, `0` means no limit; the Web UI
exposes the same field); the run log reports how many images the limit skipped. Xiaohongshu notes also
move their `#hashtags` into front matter `tags` (the in-body tag links are dropped) and turn
the footer's relative date (`3天前`, `2周前`, ...) into an absolute `created`. A failing image is
skipped rather than aborting the fetch, and engines run in a short-lived child process so
their memory is not retained by a web worker.

Tesseract hands over plain text and keeps the author's paragraphs: wrapped lines inside a
paragraph are joined back together and only the blank lines stay as paragraph breaks.
PaddleOCR and RapidOCR return one box per visual line, so the recognised text is regrouped
by detector geometry — a line that sits one normal line-height below the previous one, at
the same left margin, continues that paragraph; extra leading, an indented first line or a
different text size starts a new one. That keeps wrapped sentences whole and stops every
visual line from becoming a hard break.

---

## Podcasts and transcription

Pocket Casts and Xiaoyuzhou episode links are resolved to Show Notes, publication date,
duration, and the audio enclosure:

```bash
uv run surf "https://pca.st/episode/ef99d8d4-a16c-48c3-a844-9a88163450d3" -r
uv run surf "https://www.xiaoyuzhoufm.com/episode/69018660740634ca4785c3b8" -a
```

The front matter title is `Episode Title - Podcast Name` and the default filename adds a
`[播客]` prefix. Show Notes are emitted under `## Show Notes`; when a date is available it
becomes `created`. Podcast metadata labels stay untranslated even when the notes are
translated. If the episode page is blocked, the information in the share redirect is
preserved.

Local transcription needs the optional backend and a GGUF model:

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
timestamps = none        ; none = plain paragraphs, segment = [HH:MM:SS] per line
ffmpeg_path = ffmpeg
max_audio_mb = 2048
audio_timeout = 120
```

Transcript text follows the active language mode; Show Notes and the transcript are
translated independently.

---

## Sites with special handling

Surf ships handlers for Twitter/X, Reddit, Bluesky, Weibo, Threads, V2EX, WeChat Official
Accounts, Zhihu, Xiaohongshu, Juejin, NCPSSD, Pocket Casts, Xiaoyuzhou, GitHub, Wikipedia,
The Guardian, The New Yorker, Substack, and Foreign Affairs. Highlights:

Site defaults are part of the same system: WeChat, Zhihu, Xiaohongshu, Juejin, NCPSSD,
V2EX, and BBC default to no proxy and no translation (Xiaohongshu also enables image OCR),
and every one of those defaults can be overridden by an explicit flag.

- **Media chrome cleanup.** The Guardian loses `mailto:` share links; The New Yorker loses
  Save this story/comic copy/shop controls and its rubric link; Substack loses share links,
  share counts and previous/next navigation. Translation prompts keep author and
  publication names untranslated.
- **Juejin** serves an anti-bot proof-of-work shell to plain HTTP clients, so the handler
  forces a headless browser fetch (falling back to Playwright when Obscura stops on the
  challenge). It then takes the title from JSON-LD/`h1.article-title` instead of the polluted
  `<title>`, and records the JSON-LD author, publication/update dates, and breadcrumb
  category as front matter tags.
- **Twitter/X** prefers `uvx --from twitter-cli twitter` and reuses local browser cookies,
  resolves `t.co` links, normalises `/user/article/<id>` to `/i/article/<id>`, keeps the
  main tweet DOM so inline emphasis and media survive, and falls back to syndication,
  fxTwitter, and `api.fxtwitter.com` when X itself is unreachable.
- **Short posts** (Twitter/X, Bluesky, Weibo, Threads) are titled
  `First sentence - Author on Site`; long-form articles keep their own title.
- **Reddit** reads the JSON comments endpoint and reuses saved cookies; replies appear
  only with an explicit `--thread after|both` or `-t`.
- **Xiaohongshu** fetches the server-rendered note page with saved cookies first and only
  falls back to a browser; expired auth and risk-control responses are reported as errors
  instead of being emitted as content.
- **GitHub** fetches the resolved README/blob file. For a repository root (`/owner/repo`)
  whose About sidebar declares a project homepage, front matter `source` is that homepage
  and the GitHub URL moves to its own `github` field; without one, `source` stays on GitHub.
  Embedded HTML fragments in Markdown are converted back to Markdown; fenced code examples
  are preserved.
- **Foreign Affairs** strips the share/citation modal and subscription pitch so freely
  readable essays are not mistaken for paywalled ones.
- **Boilerplate is stripped after extraction**: ad slots and ad labels, "editors'
  picks", "related content", "most popular"/"trending" rails, podcast and newsletter
  promos, share bars and navigation. This matters most on paywalled/archived pages, where
  Readability only finds a teaser and the original container (which still holds all of it)
  is used instead; duplicate hero copies of the title and standfirst go too.
- **Paywalls** are bypassed in two steps. First `wallhop.io`, which fetches the article
  from its own network and so sees content your IP is denied (DataDome/Cloudflare) or gated
  behind a paywall; its response is validated before use (still paywalled, still a challenge,
  a stub, or no longer than the blocked page already gave means it is discarded) and its own
  UI and `WallHop | ` title prefix are stripped.
  Then the archive chain: `archive.today/newest/<url>` through curl-cffi (archive.today
  drops plain `requests` TLS fingerprints, so the same URL times out there and redirects to
  the capture over an impersonated handshake), the Wayback availability API with the
  toolbar-free `id_` document, and finally the `archive.ph` / `archive.is` / `archive.fo` / …
  chain through a browser, ending with a visible CAPTCHA window. Tracking parameters and
  fragments are stripped when looking up snapshots, and if Readability only recovers a
  teaser, Trafilatura is run as well. Paywall text signals cover both the English and the
  Chinese wording (`订阅《华尔街日报》，畅读全文`, `订阅后继续阅读`, `本文为付费文章`, …) so the
  Chinese editions of WSJ/FT/NYT are detected too; generic footer words like `订阅` /
  `请登录` are deliberately not markers. `cn.nytimes.com` is exempt: it serves the full
  article for free (60 sampled articles carried no subscriber CTA), whereas `cn.wsj.com`
  and `cn.ft.com` do gate theirs.
- **Error pages are not articles.** A fetch that lands on "页面没有找到" / "Page Not
  Found" (or an HTTP 4xx) is reported as a missing page instead of being saved as a note,
  so a deleted or mistyped URL no longer produces a document full of recommendation links.

  The article URL is sent to wallhop.io when it is enabled; `[Paywall] bypass` in
  `config.ini` disables third-party bypasses (`bypass = none`) so only the archive chain
  runs. Front matter `archive` is only set for a real archive capture — wallhop serves live
  content, not a snapshot.
- **Anti-bot blocks** are retried with rotated TLS profiles (Chrome → Safari): DataDome
  (nytimes.com) rejects the Chromium handshake but accepts Safari, while Cloudflare
  (theatlantic.com) does the reverse, so one fixed profile always fails somewhere.

Matching rules, per-site actions, and maintenance notes live in `SPECIAL_SITES.md`
(English) and `SPECIAL_SITES_zh.md` (中文). Keep them in sync with the code.

---

## Authentication

Some sites need a login. Surf stores a Playwright auth state per site and reuses it.

```bash
uv run surf --login xiaohongshu
uv run surf --export-auth xiaohongshu ~/Note/xhs_state.json   # move it to another machine
uv run surf --import-auth xiaohongshu ~/Note/xhs_state.json
uv run surf --clear-auth xiaohongshu
uv run surf --clear-auth all
```

Supported sites: `xiaohongshu`, `twitter` (alias `x`), `reddit`, `zhihu`, `douban`,
`ncpssd`. State lives in `%LOCALLAPPDATA%\surf\` on Windows and
`~/.local/cache/surf/` on Linux and macOS.

`--login` needs a desktop session (an X server or `xvfb-run`) plus the `browser` extra with
Chromium installed — see [Playwright setup](#playwright-setup). On headless Linux it fails
fast instead of trying to open a browser: log in on a desktop machine and move the state
with `--export-auth` / `--import-auth`.

How the login window behaves:

- It drives an installed Chrome/Edge/Chromium when one exists (see
  [Reusing an installed browser](#reusing-an-installed-browser)) instead of forcing a download.
- It removes Playwright's automation markers (`navigator.webdriver`, `--enable-automation`)
  and keeps the browser's native user agent. Anti-bot systems revoke a freshly created
  session when they see an automation client, which typically looks like "scan the QR code,
  log in, and get logged out again". A hand-written user agent is itself a signal, so Surf
  no longer substitutes one.
- The user agent the login actually used is stored in the state file as `surf_user_agent`
  and reused by later fetches and by `--export-auth` / `--import-auth` transfers, keeping the
  cookie/fingerprint pair consistent.
- After saving it prints the captured cookies and warns when the site's session cookie is
  missing (`web_session` for Xiaohongshu, `z_c0` for Zhihu, ...). Such a state would only
  fetch logged-out pages, so log in until the account/avatar is visible before pressing
  Enter.

Notes per site:

- **Twitter/X** first tries to import cookies from your real browser (or
  `TWITTER_AUTH_TOKEN` / `TWITTER_CT0`) through `twitter-cli`, which is usually more
  reliable than X's automated login page; if that is unavailable it opens a visible
  Playwright window and keeps a persistent profile.
- **Twitter/X** also accepts `--twitter-backend auto|cli|native`, `--twitter-browser`,
  and `--twitter-profile` for cookie import. `--twitter-cli-bin` is deprecated and
  ignored.
- **Zhihu** cookies feed API and mirror requests and help with browser verification.
- **NCPSSD** login is required by some secure full-text PDF downloads.

### Cloudflare cookies

Sites behind Cloudflare WAF can be reached by reusing a `cf_clearance` cookie from your
own browser:

1. Visit the site in Chrome and pass the challenge.
2. DevTools → Application → Cookies → pick the domain.
3. Copy the `cf_clearance` value.

```bash
uv run surf --set-cf-clearance example.com "cf_clearance=VALUE"
uv run surf --clear-cf-clearance example.com
uv run surf --clear-cf-clearance all
```

Or write it into the config file:

```ini
[Cloudflare]
example.com = cf_clearance=VALUE
```

The cookie must come from Chrome or another Chromium-based browser — Surf impersonates a
Chrome TLS fingerprint, so Firefox and Safari cookies will not work. These cookies expire
within 30 minutes to 24 hours; when one expires, the normal challenge handling takes over
again.

---

## Keyword search

```bash
uv run surf -S "python asyncio tutorial"                    # interactive picker
uv run surf -S "python asyncio tutorial" --search-top 3     # first 3, no prompt
uv run surf -S "python asyncio tutorial" --feel-lucky       # first result only
uv run surf -S "python asyncio tutorial" --search-merge     # one merged document
uv run surf -S "python asyncio tutorial" --search-prefix asyncio
uv run surf -S "python asyncio tutorial" --search-preview 3 --search-delay 2
```

`-S` turns the positional argument into keywords. Surf searches, prints the first
`--search-preview` results as a numbered list, and runs the selected URLs through the
normal fetch → extract → translate → save pipeline. One failing result is logged and
skipped instead of aborting the batch.

**Engines** — `--search-engine auto|duckduckgo|bing|searxng|metaso|deepseek` (default:
`[Search] engine`, `auto`). `auto` follows `[Search] engine_order`, which defaults to
keyless engines first (DuckDuckGo → Bing) and then the configured API engines
(DeepSeek → SearXNG → Metaso).

```ini
[Search]
engine = auto
engine_order =                        ; e.g. deepseek, bing, duckduckgo
limit = 5             ; results retrieved per run, 1-20
preview = 5           ; rows shown in the interactive picker
searxng_url =         ; self-hosted instance with the JSON API enabled
metaso_api_key =      ; https://metaso.cn open API
deepseek_api_key =    ; POST https://api.deepseek.com/v1/tools/search
deepseek_url =        ; optional endpoint override
```

`engine_order` is honoured as written: the listed engines are tried in that order, and any
usable engine you left out is appended as a last-resort tail (so a stale key on your first
choice cannot silence the search). Naming an engine whose credentials are missing is
allowed — it simply fails and the next candidate runs. Unknown names are ignored with a
warning. The chosen order is logged as `Search engine order: a -> b -> c`.

DeepSeek search supports `site:`, `lang:`, `after:`, `before:`, exact phrases, and
exclusion.

**Selecting** — enter `1`, `1,3-5`, `1 3 5`, or `all`; an empty line cancels. Invalid input
is re-prompted up to three times. When stdin is not a terminal (scripts, CI), all
retrieved results are processed; prefer `--search-top N` or `--feel-lucky` to keep batches
deterministic.

**Output** — one file per result by default, or one merged document with
`--search-merge`. No search-specific directory is created; files land in the regular
`[Output]` directories and are always named `[<prefix>]<title>`. The prefix defaults to
the keywords (truncated to 40 characters); `--search-prefix` overrides it, trailing
separators are normalised, and an already bracketed prefix is kept as-is. In search mode
`-o/--output` accepts only `-` (stdout). Every file records `search_query` in the front
matter, and tracking parameters (`utm_*`, `fbclid`, `gclid`, `dclid`, `spm`, …) are stripped
from the result URL before fetching and from the front matter `source`.

All other options (`-l`, `-p`, `-h`, `-a`, `-e`, proxy flags, `--archive`, …) apply to
every result.

---

## Web UI

```bash
uv run python surf_web.py                              # http://127.0.0.1:18473
uv run python surf_web.py --port 8080
uv run python surf_web.py --host 0.0.0.0 --root /surf
```

The page is one screen: a composer at the top, an options panel below it, then result
cards. Everything the composer needs is visible; everything that is a per-run preference
lives in the collapsible options panel, whose header summarises the current choices
(language · proxy · OCR · format).

### What the page does

- **Two input modes.** *Link / text* fetches URLs or saves pasted text as a post;
  *keyword search* runs the same search pipeline as `-S` and shows a checkbox list of
  hits, from which you fetch only what you want.
- **One primary action: 保存.** The large accent button at the right of the composer is
  the everyday path — it fetches with the current options and queues the file in the
  chosen format, without rendering anything first. Two quieter buttons sit beside it.
- **预览 (preview).** Renders result cards so you can read the content and pick a format
  per document. In search mode the same button becomes 搜索 and lists hits to select.
- **全文保存 (save as-is).** Keeps the pasted text intact even when it contains URLs, and
  saves it directly as a post — the shortcut for "this is my note, do not fetch anything".
  It is a one-shot mode: the next 保存 press goes back to normal link behaviour.
- **One card per document.** Each card has an editable save directory and filename, then
  format buttons (MD / HTML / PDF / 音频 / Pastebin / 书签) so you can export the same
  result in any format without re-fetching. A 朗读 button generates speech on the spot.
- **Bookmarks.** The 书签 format has two independent switches: 保存书签文件 writes a
  `.url` and/or Markdown file into `[Output] bookmark_dir`; 保存到书签网站 submits the
  source URL to Raindrop. Either one can be used alone. Bookmark options live in the
  output panel: file format, directory, tags and the two switches. Raindrop needs
  `[Bookmark] raindrop_token` or `SURF_RAINDROP_TOKEN`; bookmark saves never write a
  document or run translation.
- **Three preview tabs.** Markdown, HTML, and the raw extracted text sit side by side.
- **Merge card.** When one run produces several results, an extra card merges them into a
  single Markdown/HTML/PDF/audio document.
- **Live translation.** With translation enabled the card appears immediately with the
  original text, then refreshes in place when the background translation job finishes.
  Web translations run one at a time so a batch of queued URLs cannot flood the LLM
  endpoint. If a requested translation still fails, or any chunk remains in the source
  language after retries, the save is marked failed instead of reporting success.
- **Save queue.** Background saves are listed with their state (queued, saving, done,
  failed) and a task counter in the top bar; the panel hides itself once the queue drains.
- **Site-aware defaults.** Typing a URL applies that site's defaults — sites that keep the
  original language hide the LLM provider until you choose a translation mode, sites whose
  effective OCR default is off hide the engine selector, and the podcast transcription
  toggle only appears for Pocket Casts and Xiaoyuzhou episodes.
- **OCR image budget.** Next to the OCR engine selector there is a 最多识别图片数 field that
  sets how many images per article are OCR'd (`0` = no limit); it starts at `[OCR] max_images`
  (default 20) and is sent with the run, so a long image gallery is no longer cut off silently.
- **Proxy default.** The Web UI starts at `no` proxy (see [Proxy](#proxy)). Pick another
  mode when your deployment needs it.
- **Keyboard.** `Ctrl`/`Cmd` + `Enter` submits the composer.

GitHub repository and Markdown URLs use the ordinary language default in the Web UI:
non-Chinese content is translated unless you choose raw mode.

### Deploying

The built-in server is Flask's development server, so its production warning is expected.
For anything long-running, point a WSGI server at `surf_web:app`:

```bash
uv run waitress-serve --listen=0.0.0.0:18473 --threads=4 surf_web:app
```

Waitress keeps one copy of the application in memory (a thread pool instead of prefork
workers). That matters on small hosts: each gunicorn worker pays its own ~70 MB Python
baseline.

If you expose it to the internet, put it behind a reverse proxy with HTTPS and open only
the port you need.

### Behind a reverse proxy

Serving under a path prefix (`http://IP:8000/surf`) needs `--root`:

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

The trailing `/` in `proxy_pass` strips the prefix before forwarding
(`/surf/api/process` → `/api/process`), so `--root` is not needed in that case. If
`proxy_pass` has no trailing slash and the path is forwarded as-is, `--root /surf` is
required.

---

## Configuration

`config.ini.example` documents every option; the sections that matter most:

```ini
[LLM]
provider = LLM1                     ; default provider name
; web UI: how long a queued translation job may run before the save gives up
translation_job_timeout = 1800

[LLM.LLM1]
api_style = chat                    ; chat, responses, or anthropic
base_url = https://api.openai.com/v1
api_key = your_api_key_here
model = gpt-3.5-turbo

[Output]
target_language = zh-cn             ; translation target
md_dir = ./notes
pdf_dir = ./pdf
bookmark_dir = ./bookmarks          ; bookmark files (created on demand)
html_dir = ./web
audio_dir = ./audio
archive = false                     ; default for --archive
no_front_matter = false             ; default for --no-front-matter
html_inline = false                 ; default for --html-inline

[PDF]
engine = auto                       ; playwright, chrome, weasyprint, typst, pandoc
format = A4                         ; A0-A6, Letter, Legal, Tabloid, Ledger, or "210mm 297mm"
typst_executable = typst            ; env: SURF_TYPST_EXECUTABLE
typst_fonts =                       ; extra font dirs
pandoc_executable = pandoc          ; env: SURF_PANDOC_EXECUTABLE
pandoc_pdf_engine =                 ; empty = auto-detect
pandoc_args =                       ; e.g. --toc -V CJKmainfont="Noto Serif CJK SC"

[Content]
extractor = auto                    ; auto, readability, trafilatura, raw

[Paywall]
bypass = wallhop                   ; third-party bypass before archive.today; none = off

[Network]
proxy_mode = env                    ; env, win, custom, no
custom_proxy =

[TTS]
voice = zh-CN-XiaoxiaoNeural
rate = +0%
volume = +0%

[Browser]
backend = obscura                   ; obscura or playwright
obscura_executable = obscura
obscura_endpoint = http://127.0.0.1:9222
obscura_fetch = auto                ; auto, native, playwright
obscura_stealth = false
obscura_navigation_timeout = 60
launch_channel =                    ; chrome, chrome-beta, msedge, ... (bundled when empty)
chromium_executable =               ; system Chromium path (Snap/Flatpak, Brave, ...)
chrome_executable =                 ; for the Playwright-free PDF fallback (and Playwright)
curlcffi_mode = auto                ; false, true, auto

[OCR]
enabled = false                     ; Xiaohongshu overrides this to true
engine = auto                       ; auto, paddleocr, rapidocr, tesseract
lang = chi_sim+eng
max_images = 20                     ; 0 = no limit; --ocr-max-images overrides

[Bookmark]
format = url                        ; none, url, md, both
site = raindrop                     ; bookmark website provider (only raindrop for now)
; fetch_metadata = true            ; best-effort title/description fetch
; tags = reading, science
raindrop = false                    ; enable bookmark website submission
raindrop_token =                    ; env: SURF_RAINDROP_TOKEN
raindrop_collection = 0             ; id, name, or 0 (Unsorted)

[publish.pastebin]
api_dev_key = your_pastebin_api_key_here
```

`SURF_LOG_LEVEL` (e.g. `SURF_LOG_LEVEL=INFO`) raises log verbosity for long-running
deployments; `--verbose` does the same for a single CLI run. Surf logs only warnings by
default.

---

## CLI reference

Grouped by the same sections as `--help`.

**Input**

| Option | Meaning |
| --- | --- |
| `URL \| PATH \| KEYWORDS` | The single positional argument. Not needed for auth commands. |

**Output**

| Option | Meaning |
| --- | --- |
| `-f, --format {md,pdf,html,audio,publish}` | Output format (default `md`) |
| `-h` `-p` `-a` `-P` | Shorthands for `-f html/pdf/audio/publish` |
| `-o, --output PATH` | Output path, or `-` for stdout |
| `-O` | Same as `-o -` |
| `--html-inline` | Inline CSS/JS into HTML |
| `--no-front-matter` | Omit YAML front matter |
| `--archive` | Submit the source URL to the Wayback Machine |

**Bookmarks**

| Option | Meaning |
| --- | --- |
| `--bookmark` | Write a local bookmark file (no page conversion unless a format flag is given) |
| `--bookmark-format {none,url,md,both}` | Bookmark file format (default `[Bookmark] format`) |
| `--bookmark-dir DIR` | Directory for bookmark files |
| `--bookmark-tags TAGS` | Comma-separated tags for the Markdown file and Raindrop |
| `--bookmark-site [SITE]` | Save to a bookmark website (default `raindrop`) |
| `--raindrop-token TOKEN` | Raindrop API token (or `SURF_RAINDROP_TOKEN`) |
| `--raindrop-collection ID\|NAME` | Raindrop collection (`0` = Unsorted) |

**Language and audio**

| Option | Meaning |
| --- | --- |
| `-l, --lang {trans,raw,both}` | Translation mode (default `trans`) |
| `-r` `-b` | Shorthands for `-l raw` / `-l both` |
| `--llm PROVIDER` | LLM provider for this run |
| `-s, --speak` | Read the result aloud |
| `--tts-voice` `--tts-rate` `--tts-volume` | Override `[TTS]` for this run |
| `-w, --transcribe` | Transcribe a podcast episode locally |
| `--transcript-timestamps {none,segment}` | Timestamp style for transcripts |

**Extraction and rendering**

| Option | Meaning |
| --- | --- |
| `-e, --extractor {auto,readability,trafilatura,raw}` | Extraction strategy |
| `-R` `-T` `-U` | Shorthands for `readability` / `trafilatura` / `raw` |
| `--browser` | Force headless browser rendering |
| `-B, --browser-backend {auto,obscura,playwright}` | Which headless backend |

**Network**

| Option | Meaning |
| --- | --- |
| `-x, --proxy {env,win,custom,no}` | Proxy mode (`win` is Windows-only) |
| `-c [PROXY]` | Custom proxy, optionally inline |
| `-n` | No proxy |
| `--set-proxy URL` | Proxy URL for `-x custom` |

**Threads and social sites**

| Option | Meaning |
| --- | --- |
| `-t, --thread [{after,before,both,off}]` | Thread range |
| `--no-thread` | Disable thread expansion |
| `--thread-author {same,all}` | Author scope (default `all`) |
| `--twitter-backend {auto,cli,native}` | Twitter/X backend |
| `--twitter-browser` `--twitter-profile` | Cookie source for `twitter-cli` |

**OCR**

| Option | Meaning |
| --- | --- |
| `--ocr` / `--no-ocr` | Enable or disable image OCR |
| `--ocr-engine {rapidocr,tesseract,paddleocr,auto}` | Engine or fallback chain |
| `--ocr-max-images N` | OCR at most `N` images per article (`0` = no limit) |
| `--ocr-lang LANGS` | Tesseract languages |

**Search** (`-S/--search` only)

| Option | Meaning |
| --- | --- |
| `-S, --search` | Treat the input as keywords |
| `--search-engine` | `auto`, `duckduckgo`, `bing`, `searxng`, `metaso`, `deepseek` |
| `--search-limit N` | Results to retrieve (max 20) |
| `--search-preview N` | Rows in the picker |
| `--search-top N` / `--feel-lucky` | Skip the picker |
| `--search-merge` | One merged document |
| `--search-prefix PREFIX` | Filename prefix |
| `--search-delay SECONDS` | Pause between fetches |

**Authentication and cookies**

| Option | Meaning |
| --- | --- |
| `--login SITE` | Interactive login |
| `--clear-auth SITE` | Delete saved auth (`all` for every site) |
| `--export-auth SITE FILE` / `--import-auth SITE FILE` | Move auth state between machines |
| `--set-cf-clearance DOMAIN COOKIE` | Store a Cloudflare clearance cookie |
| `--clear-cf-clearance DOMAIN` | Delete it (`all` for every domain) |

**Runtime**

| Option | Meaning |
| --- | --- |
| `--config FILE` | Use a specific config file |
| `--verbose` | Verbose logging |
| `--version` / `--help` | Version / this reference |

---

## Exit status and failure notes

Exit status is `0` on success and non-zero when the input could not be processed (the CLI
uses `1` for a failed fetch/convert/save and `130` for Ctrl+C).

When the CLI or the Web UI cannot fetch, convert, or save a web URL — including search
results — Surf writes the URL itself to `[Output] md_dir` as `获取失败_<title>.md` (or a
host/path slug when there is no title). Existing unrelated files with the same name are
never overwritten, and an existing note for the same URL is reused, so these files double
as a retry queue.

---

## More documentation

| File | Contents |
| --- | --- |
| `SPECIAL_SITES.md` / `SPECIAL_SITES_zh.md` | Every URL rule and handler action, in detail |
| `config.ini.example` | All configuration keys with comments |
| `surf.py --help` | The CLI reference above, from the source |
| `surf_web.py --help` | Web server options |
