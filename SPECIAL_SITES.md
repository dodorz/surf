# Special Site Handling (English)

This document records site-specific URL matching and handler behavior in Surf.

Chinese version: `SPECIAL_SITES_zh.md`

---

## Overview

Surf uses the `SPECIAL_SITE_HANDLERS` mapping to apply custom logic for specific domains.

After extraction, a shared cleanup pass removes boilerplate that surrounds an article body: ad slots and ad labels, "editors' picks" / "related content" / "most popular" / "trending" rails, podcast and newsletter promos, share bars, and navigation (nav/footer/form/button). It matters most on paywalled and archived pages, where Readability only finds a teaser and Surf falls back to the original container, which still carries all of that. Duplicate copies of the title and standfirst (a paywall hero renders them twice) are collapsed as well. A short page never loses its body: the pass refuses to drop the article when the result would be empty or, on a long page, more than 70% shorter.

Anti-bot interstitials are retried with rotated TLS fingerprints before a browser is launched: the curl-cffi profiles go Chrome → Safari, because DataDome (`nytimes.com`) rejects the Chromium handshake while Cloudflare (`theatlantic.com`) rejects Safari. A single fixed profile always fails on one side or the other.
Before this mapping is checked, common short URLs (`t.co`, `bit.ly`, `tinyurl.com`, `xhslink.com`, `xhslink.cn`, `pca.st`, plus the publishers' own shorteners `nyti.ms`, `wapo.st`, `on.wsj.com`, `bloom.bg`, `tny.sh`, `ti.me`, `reut.rs`, `lat.ms`, `theatl.re`, `econ.st`, `da.gd`, `t.ly`) are resolved to their final long URL so matching, default policies, fetching, paywall detection and front matter `source` all use the canonical target. The order is deliberate: paywall detection keys off the article host, so it must never run on the shortener's host. Shorteners that answer with a click-through page instead of a redirect are handled by reading the destination link out of that page. When the input itself is not a URL but free-form share text containing one (for example a copied Xiaohongshu share message), the first URL is extracted before this resolution runs. Xiaohongshu short links are special: anonymous requests are bounced to `shard.xiaohongshu.com` and then to the `rednote.com` login wall, so an `xhslink` input that resolves to a `rednote.com` note is retried on the equivalent `www.xiaohongshu.com` address by the handler.

> Browser backend note: the headless browser steps described for the handlers below (including Twitter/X, WeChat, Juejin, Xiaohongshu, NCPSSD, GitHub, Wikipedia, Weibo/Threads, and the paywall archive-snapshot fallback) all use the backend configured by `[Browser] backend` (`playwright` or `obscura`). These handlers automate a real page (locators, waits, downloads), so they require the optional Playwright extra (`uv sync --extra browser`); the generic headless dynamic-page fetch does not — it drives Obscura over the raw DevTools protocol. Zhihu's browser fallback is an exception: it always launches the visible Playwright browser, because Zhihu's `zse-ck` challenge does not resolve in a headless session. Juejin also retries with Playwright when its configured backend stops on the proof-of-work shell. Only headed interactive login, PDF generation (with a local Chrome/Chromium CLI fallback), and the NCPSSD full-text PDF download use Playwright outside those handlers.
Each site entry may define:
- `patterns`: URL regex list
- `handler`: handler function
- `default_no_proxy`: default no-proxy policy (overridable by CLI)
- `force_proxy`: default force-proxy policy (overridable by CLI)
- `default_no_translate`: default raw-language policy (overridable by CLI)
- `default_thread`: default thread direction (`after`) with author scope `all`, overridable by `--thread`, `--thread-author`, or `--no-thread`

### Paywalled Articles

When Surf detects a paywall it first asks `wallhop.io` (`https://wallhop.io/raw/<url>`, then `https://wallhop.io/<url>`), which fetches the article from its own network and therefore sees content this IP is denied (DataDome/Cloudflare) or gated behind a paywall. Every candidate is validated before it replaces the document: HTTP 200, at least 5000 bytes, no bot-challenge markers, at least 1200 visible characters and at least 500 more than the blocked page already produced (wallhop has to actually buy something), plus `_detect_paywall` must not report an incomplete document — a truncated teaser, a bot interstitial or a bare-domain shell falls through to the archive chain. Signals that fire on fully readable pages (known paywall domain, paywall CSS scaffolding, paywall meta keywords, paywall text patterns — English and Chinese alike) are deliberately not treated as failures. wallhop's own UI (`div.bar`, `p.foot`) and the `WallHop | ` title/og:title prefix are stripped from the result. Chinese-language editions differ: `cn.nytimes.com` is in `Fetcher._FREE_SIBLING_HOSTS` because it serves the full article for free (60 sampled articles carried no subscriber CTA), so the `nytimes.com` paywall-domain signal is skipped for it; `cn.wsj.com` and `cn.ft.com` are not exempt, they gate articles with Chinese CTAs (`订阅以继续`, `已阅读 N%（M字），剩余…`, `成为付费会员`). A fetch that lands on an error page (`页面没有找到` / `Page Not Found` / HTTP 4xx) is reported as a missing page instead of being saved as a note. The service is controlled by `[Paywall] bypass` (default `wallhop`; `none`/`false`/`off`/empty disables third-party bypasses). Because wallhop serves live content rather than a capture, front matter `archive` is left empty for it and only set when an archive snapshot is used.

If wallhop cannot help, Surf looks up an existing archive snapshot before failing the extraction. The archive domains are attempted in this order: `archive.ph`, `archive.today`, `archive.is`, `archive.fo`, `archive.li`, `archive.vn`, and `archive.md`. The `https://<domain>/newest/<url>` redirect is fetched first through curl-cffi with rotated TLS profiles (`chrome131`, `safari15_5`, `safari17_2_ios`): archive.today drops plain `requests` TLS fingerprints from many networks, so the same URL times out there and returns the capture over an impersonated handshake. The plain-requests attempt is kept as a fallback for hosts where curl-cffi is unavailable. Each domain is tried through the configured proxy and then directly. If no headless attempt succeeds, Surf cycles through the same domains in visible browsers for manual CAPTCHA completion. The successful snapshot URL is written to front matter `archive`.

---

## Supported Special Sites

- Pocket Casts Episodes
- Xiaoyuzhou (小宇宙) Episodes
- Twitter/X
- WeChat Official Accounts
- Zhihu
- Juejin
- Xiaohongshu
- The Guardian
- The New Yorker
- Substack
- GitHub
- Wikipedia
- arXiv
- Bluesky
- Weibo
- Threads
- V2EX
- Reddit
- NCPSSD
- Douban
- BBC
- Foreign Affairs

### Pocket Casts Episodes

**Domains**:
- `pca.st`
- `pocketcasts.com`

**Matching patterns**:
```regex
^https?://(www\.)?pca\.st/episode/[0-9a-f-]+/?$
^https?://(www\.)?pocketcasts\.com/podcast/.../<podcast-id>/.../<episode-id>
```

**Handler**: `Fetcher._fetch_pocketcasts_episode`

**Processing flow**:
1. Resolve `pca.st/episode/<id>` share links to the Pocket Casts canonical episode URL.
2. Extract the podcast name, episode title, podcast UUID, and episode UUID from the canonical URL as a minimum fallback.
3. Fetch the episode page and prefer JSON-LD, Open Graph, embedded Show Notes, publication date, duration, author, and audio URL.
4. If the regular request does not provide usable content, try loading the dynamic page with Playwright.
5. If the page does not expose a feed URL, query the public Apple Podcasts directory by podcast name and only accept an exact podcast-name match.
6. If a public RSS feed is available, fetch it and match the episode by GUID/UUID or title to recover Show Notes, publication date, duration, and audio URL.
7. Return a direct Markdown payload so the normal translation, Markdown, HTML, PDF, and front matter pipeline remains unchanged.

**Fallback behavior**:
- A CloudFront/WAF block does not immediately fail the task. If the share-link redirect can be resolved, Surf still emits the podcast name, episode title, UUIDs, and source link.
- Front matter `source` uses the final Pocket Casts long URL; the original `pca.st` link may be retained as an opening link in the body when needed.
- The generated episode title is `Episode Title - Podcast Name`; the default filename prefixes it with `[播客]`, for example `[播客] Episode Title - Podcast Name`.
- Show Notes are emitted under a `## Show Notes` section; they are not copied wholesale into front matter `description`, and the `Podcast`, `Podcast ID`, and `Episode ID` labels are protected from translation.
- The episode publication date is written to front matter `created` when available, and `translator` remains empty unless translation changes the output.
- With `-w/--transcribe`, the RSS audio enclosure is downloaded and converted to 16 kHz mono float32 PCM, then transcribed locally through `transcribe-cpp` (also supported for Xiaoyuzhou episodes).
- With `-a/--format audio`, Pocket Casts and Xiaoyuzhou episode URLs download the original episode enclosure and preserve its source format (for example `.m4a`); `-o/--output` selects the exact destination, otherwise `[Output].audio_dir` is used. Ordinary web pages keep the existing TTS behavior for this option.
- Xiaoyuzhou marks unpaid episodes as private. When the page exposes a public preview, Surf downloads the preview and marks the output as `[试听]`; it never treats the short placeholder enclosure as the full episode. Full audio requires access to the episode in Xiaoyuzhou.
- The optional backend is installed with `uv sync --extra transcribe`; `[Transcription].model_path` must point to a GGUF model and `ffmpeg` must be available.
- The transcript is appended under `## Transcript` with segment timestamps. Transcript text follows the same language mode as the rest of the document (`trans` / `raw` / `both` from CLI, config defaults, and site policy). Show Notes and Transcript are language-detected and translated independently so Chinese notes cannot suppress English transcript translation. The current first version does not automatically download models or enable diarization.
- In Surf Web, the Podcast transcription checkbox is shown only after the URL is recognized as a Pocket Casts or Xiaoyuzhou episode; checking it performs the same local transcription as `-w/--transcribe`.

---

### Xiaoyuzhou (小宇宙) Episodes

**Domains**:
- `xiaoyuzhoufm.com`

**Matching patterns**:
```regex
^https?://(www\.)?xiaoyuzhoufm\.com/episode/<episode-id>
```

**Handler**: `Fetcher._fetch_xiaoyuzhoufm_episode` (reuses the Pocket Casts payload flow)

**Processing flow**:
1. Fetch the episode page with a regular request.
2. Parse the embedded `__NEXT_DATA__` JSON for the episode object: title, Show Notes HTML, publication date, duration, audio enclosure URL, podcast title, and author.
3. If `__NEXT_DATA__` is unavailable, fall back to Open Graph metadata (`og:title`, `og:description`, `og:audio`) using the same extractor as Pocket Casts.
4. If the regular request does not yield a title, retry once through the Playwright browser path.
5. Return the same direct Markdown payload shape as Pocket Casts so translation, Markdown, HTML, PDF, and front matter behavior stays consistent.

**Fallback behavior**:
- Front matter `source` uses the final episode URL.
- The generated episode title is `Episode Title - Podcast Name`; the default filename prefixes it with `[播客]`.
- Show Notes are emitted under `## Show Notes`; the `Podcast`, `Podcast ID`, and `Episode ID` labels are protected from translation, and the author is written to front matter `author`.
- Duration is rendered as `HH:MM:SS`; the publication date is written to front matter `created` when available.
- With `-w/--transcribe`, the episode audio enclosure is downloaded and transcribed locally through `transcribe-cpp`, exactly like Pocket Casts.

---

### Xiaoyuzhou (小宇宙) Episodes

**Domains**:
- `xiaoyuzhoufm.com`

**Matching patterns**:
```regex
^https?://(www\.)?xiaoyuzhoufm\.com/episode/<episode-id>
```

**Handler**: `Fetcher._fetch_xiaoyuzhoufm_episode` (reuses the Pocket Casts payload flow)

**Processing flow**:
1. Fetch the episode page with a regular request.
2. Parse the embedded `__NEXT_DATA__` JSON for the episode object: title, Show Notes HTML, publication date, duration, audio enclosure URL, podcast title, and author.
3. If `__NEXT_DATA__` is unavailable, fall back to Open Graph metadata (`og:title`, `og:description`, `og:audio`) using the same extractor as Pocket Casts.
4. If the regular request does not yield a title, retry once through the Playwright browser path.
5. Return the same direct Markdown payload shape as Pocket Casts so translation, Markdown, HTML, PDF, and front matter behavior stays consistent.

**Fallback behavior**:
- Front matter `source` uses the final episode URL.
- The generated episode title is `Episode Title - Podcast Name`; the default filename prefixes it with `[播客]`.
- Show Notes are emitted under `## Show Notes`; the `Podcast`, `Podcast ID`, and `Episode ID` labels are protected from translation, and the author is written to front matter `author`.
- Duration is rendered as `HH:MM:SS`; the publication date is written to front matter `created` when available.
- With `-w/--transcribe`, the episode audio enclosure is downloaded and transcribed locally through `transcribe-cpp`, exactly like Pocket Casts.

---

For exact regex patterns and handler names, see `SPECIAL_SITE_HANDLERS` in `surf.py`.

---

## Key Policies by Site

### Twitter/X
- Prefers `uvx --from twitter-cli twitter` backend by default.
- Reuses local/browser cookies when possible.
- Includes fallback chain for login walls and unreachable `x.com` scenarios.
- Supports thread expansion with `--thread after|before|both|off` and `--thread-author same|all`.
- For tweet/article pages, the source URL stays in front matter `source`; it is no longer repeated at the top of the body.
- Author/screen name is written to front matter `author` instead of a leading `Author:` paragraph.

### WeChat / Xiaohongshu
- Default: no proxy, no translation (unless overridden).
- The WeChat handler returns only the article markup, and the extraction stage drops the page's `<head>` (Readability's rescue path leaves `<html><body>…`, or even a bare fragment). `OutputHandler._ensure_complete_html_document()` therefore rebuilds `<!DOCTYPE>`, `<head>`, `<title>`, charset and viewport when HTML is saved: the title comes from the document's own `<title>` and falls back to the resolved article title (`#activity-name` / `document.title` for WeChat). Pages that already arrive as a complete document (`-e raw`) are written unchanged.
- Xiaohongshu enables image OCR by default (the engine is chosen globally via `[OCR] engine` / `--ocr-engine`, default `auto` = PaddleOCR > RapidOCR > Tesseract; OCR text is appended below each image).
- Note URLs are fetched through a server-side rendered fast path first: the saved cookies are sent with a plain requests call, the title/body come from the `.note-content` DOM and the ordered gallery from `og:image` meta tags (about a second, no browser). The Playwright/Obscura browser path only runs when that fast path is unavailable (e.g. profile pages or an SSR miss).
- When unauthenticated short-link resolution lands on `xiaohongshu.com/login?redirectPath=...` (or the `rednote.com` variant), the encoded target note URL is unwrapped automatically so special-handler matching and fetching use the real note address instead of the login shell.
- Xiaohongshu short links on both `xhslink.com` and `xhslink.cn` are recognized and resolved to long note URLs (keeping only `xsec_token`), and the resolution request carries the saved cookies: anonymous hits are now bounced to `shard.xiaohongshu.com` and end on the `rednote.com` login wall, losing the note id. A `rednote.com/website-login/error` landing page is treated as a login redirect: the real note URL is recovered from its `redirectPath` query, so Surf no longer treats the empty login shell as content.
- `rednote.com` is the international front end of the same service, so its `explore`, `discovery/item` and `user/profile` URLs are handled too. Its note pages are frequently replaced by the login wall or a stripped document, so a `rednote.com` note URL is first retried on the equivalent `www.xiaohongshu.com` address, which still serves the full body and gallery to cookied requests.
- Newer note pages (and most `rednote.com` ones) render only the title and the hashtag line; the body and the gallery live in the page's embedded `__INITIAL_STATE__` JSON (`noteDetailMap`). Surf parses that payload to recover the real description, the tag list, the publication timestamp and the full `imageList`, and keeps whichever source is richer — a page with nothing but a title counts as no note body. Note CDNs include `rednotecdn.com`, not just `xhscdn.com`, so both are accepted for gallery images.
- Front matter `source` normalizes `rednote.com` to `xiaohongshu.com` and keeps only the canonical path plus `xsec_token`.
- Hashtags (`#话题` anchors) are lifted into front matter `tags` (text only, `#` removed) and their links are dropped from the body, so a note does not end with a row of search-result links.
- The footer's relative timestamp (`刚刚`, `昨天`, `3天前`, `2周前`, `1个月前`, `2年前`, and the English `just now`, `8d ago`, `2w ago`, ...) is converted to an absolute publication date and written to front matter `created` (date precision: relative stamps only identify a day, so no fabricated midnight time); `编辑于 ...` edit stamps are ignored, and the exact `time` timestamp from the page state wins when it is available. The date/location row is then removed from the body.
- Xiaohongshu fetches require a saved auth state (`surf --login xiaohongshu`); when the handler fails (missing/expired auth, risk-control or verification interstitial, redirect off the note page), the generic requests/browser fallback is skipped so login shells and verification pages are never emitted as content.
- The `--login xiaohongshu` window strips `navigator.webdriver` / `--enable-automation` and keeps the browser's own user agent: Xiaohongshu revokes a session created by an obvious automation client, which shows up as "scan the QR code, then get logged out again". The user agent used at login is stored as `surf_user_agent` in the auth state and reused for the SSR request headers and the browser context, and a state without the `web_session` cookie prints a warning instead of being saved silently.
- Risk-control states are detected from both the final URL (`/punish`, `/captcha`, verification paths) and HTTP 412/429 responses as well as visible page text (for example "当前环境异常", "请完成验证") and reported as explicit errors.

### Zhihu
- Default: no proxy, no translation.
- Uses Zhihu-specific API/mirror/browser chain.
- Reuses saved Zhihu cookies for API/mirror requests when available.
- Direct page candidates are tried in order (article: original URL, `zhuanlan.zhihu.com/p/{id}`, `www.zhihu.com/p/{id}`, `m.zhihu.com/article/{id}`; answer: original URL, `www.zhihu.com/answer/{id}`, `m.zhihu.com/answer/{id}`), and the first candidate that yields extractable content wins.
- Every candidate response is validated: `zse-ck` challenge pages, error pages (for example `www.zhihu.com/p/{id}` answers new article ids with a 404 page), sign-in walls and homepage redirects are rejected so the next fallback runs instead of a bogus document.
- The browser fallback always launches the visible Playwright browser (even when `[Browser] backend = obscura`) because the `zse-ck` challenge does not resolve headlessly; it needs a graphical session (`DISPLAY`/`WAYLAND_DISPLAY`).
- `Accept-Encoding` advertises `br` only when a brotli decoder (`brotli`/`brotlicffi`) is installed.
- Filters links starting with `https://zhida.zhihu.com/search` from the extracted body while preserving visible text.
- Source URL, author, created time, and updated time are written to front matter instead of leading body paragraphs; author names are stripped of zero-width padding first.
- Upvote/comment counts are not emitted into the body.

### Juejin

**Domains**:
- `juejin.cn`

**Matching pattern**:
```regex
^https?://(www\.)?juejin\.cn/post/\d+
```

**Handler**: `Fetcher._fetch_juejin_article`

**Processing flow**:
1. Juejin answers plain HTTP clients with a small proof-of-work anti-bot shell (an inline `setInterval` hash loop followed by `Please wait...` and a page reload).
2. The handler forces a headless browser fetch with the direct connection by default; the configured backend is used first.
3. If the configured backend is Obscura and it stops on the challenge page, the handler retries explicitly with Playwright for the rendered article.
4. The returned HTML must contain `h1.article-title` or `.article-viewer`; a challenge shell is rejected.
5. The title comes from JSON-LD `headline` or `h1.article-title`, not Juejin's `<title>` (which concatenates the headline and the first paragraph).
6. JSON-LD supplies the author, `datePublished`/`dateModified`; the breadcrumb category becomes a front matter tag.

**Fallback behavior**:
- `no_generic_fallback` is enabled: if the browser fetch cannot produce the article, Surf reports a failure instead of saving the anti-bot shell as content.

### Media Article Chrome (The Guardian / The New Yorker / Substack)

These publications do not need a full special fetch handler, but their extracted
articles keep UI chrome that generic boilerplate stripping misses. After extraction,
`ContentProcessor._strip_site_specific_boilerplate` removes:

- **The Guardian**: share links whose `href` is a `mailto:` address.
- **The New Yorker**: "Save this story"/`保存此故事`; "Copy comic link"/`复制漫画链接`;
  "Shop this comic"/"Buy this comic"/`选购此漫画`/`购买此漫画`; and the article rubric
  (section) link identified by its `rubric__link` class.
- **Substack** (including custom newsletter domains detected through `substackcdn.com`):
  share links carrying `utm_content=share`/`utm_source=substack&utm_medium=email`, share
  counts/`post-ufi` bars, and previous/next post navigation.

The LLM prompts also instruct the model to keep personal names, author names, bylines,
publication names, organization names and quoted proper nouns in their original form.
Surf's front matter author field was already taken from page metadata without translation.

### Social Thread Sites (Twitter/X, Bluesky, Weibo, Threads)
- Default thread direction: `after`; default author scope: `all`.
- Short-post title normalization: `First sentence - Author on Site`.

### Reddit
- Scope: Reddit post/comment permalinks on `www.reddit.com`, `old.reddit.com`, `new.reddit.com`, and `redd.it` short links.
- Normalizes supported Reddit URLs to canonical `www.reddit.com` post URLs, then fetches the `.json?raw_json=1` comments endpoint.
- Reuses saved `reddit.com` cookies from `surf --login reddit` for both direct requests and browser fallback when available.
- Main post content is extracted from the top-level `t3` payload; link posts preserve the outbound target as `Link: ...`.
- Replies are included only when the user explicitly enables thread fetching with `--thread after|both` or `-t`; there is no Reddit-specific default thread expansion.
- `--thread-author same` keeps only comments written by the original post author.

### Douban
- Scope: topic posts matching `https://www.douban.com/topic/<id>/`.
- Normalizes `https://www.douban.com/doubanapp/dispatch?uri=...` into the canonical `https://www.douban.com/...` page URL before site matching/fetching.
- Reuses saved `douban.com` cookies from `surf --login douban` for direct requests and browser fallback when available.
- For topic posts, front matter extracts the author from `div.article-main div.article-meta a.author-name`.
- For topic posts, front matter extracts the created time from `div.article-main div.article-meta div.topic-meta span.create-time`.
- Front matter `source` strips Douban tracking query suffixes such as `?_spm_id=...&_dtcc=1`.

### V2EX
- Scope: `https://v2ex.com/t/<id>` and `https://www.v2ex.com/t/<id>` topic pages.
- Forces configured proxy by default, preferring `[Network].custom_proxy` when present; explicit `-x/--proxy` or `-n` still wins.
- Default: raw language, main topic only.
- Use `-t` / `--thread` to include replies. Reply pages (`?p=...`) are fetched and deduplicated when pagination is present.
- Uses a V2EX-specific DOM parser and direct Markdown payload so generic readability does not mistake replies for the main post.

### arXiv
- Scope: `https://arxiv.org/abs/<id>`, `https://arxiv.org/pdf/<id>`, and `https://arxiv.org/html/<id>`.
- Fetches the HTML version of the paper (`/html/<id>v1`) which has the full paper content.
- Extracts metadata (title, authors, abstract, subjects) from the abstract page.
- Falls back to abstract page content extraction if the HTML version is unavailable.

### GitHub
- Repo URLs such as `https://github.com/USER/REPO` fetch the best matching README Markdown file directly. Front matter `source` is the repository URL unless the repo's About sidebar declares a project homepage (`<a href="https://preactjs.com">preactjs.com</a>`), in which case `source` becomes that homepage and the GitHub URL moves to a separate `github` field. The homepage is read from the innermost About block that also lists the repo's Resources, so the site-wide "About Partners Changelog" menu and sidebar links (topics, readme anchor, forks, activity) are never picked.
- Branchless Markdown URLs such as `https://github.com/USER/REPO/PATH/TO/FILE.md` fetch from `main`/`master` candidates, while front matter `source` remains the branchless URL.
- Embedded HTML fragments inside directly fetched Markdown are converted back to Markdown while fenced code examples are preserved.
- Relative links inside fetched Markdown are resolved against the actual blob URL used for content, not the preserved source URL.
- Surf Web uses the normal language default for GitHub repo and Markdown URLs: non-Chinese Markdown is translated to Chinese unless raw mode is selected manually.

### NCPSSD
- Scope: `.../Literature/secure/articleinfo?params=...` pages.
- Default output format for this scope: PDF (implicit `-p`) unless user explicitly chooses another format.
- In PDF mode, prioritizes original full-text download via the page’s `全文下载` flow.
- Reuses `--login ncpssd` auth state.
- Original PDF filename prefers: `PaperTitle-Author-Journal.pdf`.
- If metadata is not present in DOM, falls back to page async API metadata.

### BBC

**Domains**:
- `bbc.com`

**Matching patterns**:
```regex
^https?://(www\.)?bbc\.(?:com|co\.uk)/(?:zhongwen|news|[a-z]{2,})/
```

**Handler**: `Fetcher._fetch_bbc`

**Processing flow**:
1. Fetch the article page with a regular HTTP request (requests library).
2. BBC articles are server-side rendered (Next.js), so the full article content is available in the initial HTML response.
3. Return the raw HTML for the generic extraction pipeline (Readability/trafilatura).

**Default policies**:
- `default_no_proxy`: True (BBC is accessible without proxy in most regions)

**Fallback behavior**:
- If the special handler fails, Surf falls back to the generic fetch flow which may use the browser backend.

### Foreign Affairs

**Domains**:
- `foreignaffairs.com`

**Matching patterns**:
```regex
^https?://(www\.)?foreignaffairs\.com/(?!(?:authors|topics|regions|tags|issues|user|subscribe|search)/)[a-z0-9-]+/[a-z0-9-]+
```

**Handler**: `Fetcher._fetch_foreignaffairs_article`

**Processing flow**:
1. Fetch the article page with a regular HTTP request (requests library).
2. Remove the reading chrome from `<article>`:
   - `.article-tools` / `.js--article-tools` (the "Listen / Share / Print / Save" bar whose tooltips say "Subscribe to unlock this feature"),
   - `.js--modal` / `.wrapper__modal` (the share & citation dialog that repeats the headline, byline and citation tabs),
   - `.paywall-free-article` (the "You are reading a free article" subscription pitch),
   - newsletter sign-up blocks and DFP ad slots.
3. Return the cleaned HTML for the generic extraction pipeline (Readability/trafilatura).
4. When the page carried the "free article" banner, inject `<meta name="surf-free-article" content="true">` so the paywall detector knows the essay is readable.

**Default policies**:
- None. Chinese/English detection, proxy mode and translation behave like a regular page.

**Notes**:
- Foreign Affairs names the real article body `paywall-content`, and its pages include a `Subscribe to unlock this feature` tooltip plus the "You are reading a free article" banner. Both used to look like a paywall even though the full text was already present, which made Surf take the archive-snapshot path (and emit `archive.ph`-rewritten links). Only `.paywall-free-article` is stripped, so genuinely locked essays keep their paywall markers and still trigger the archive fallback.
- Paywall detection treats an explicit free signal (`article:content_tier=free`, `article:access=public`, `surf-free-article=true`, or a visible "free article" notice on a page with a substantial body) as authoritative, and only lets ambiguous CSS names such as `paywall-content` count while the extracted body still looks like a teaser.

**Fallback behavior**:
- If the special handler fails, Surf falls back to the generic fetch flow which may use the browser backend.

---

## Fallback Behavior

If a special handler fails or returns `None`, Surf falls back to generic fetch/conversion flow unless the site explicitly disables generic fallback.

---

## Documentation Maintenance

When changing any special-site behavior, keep both docs synchronized:
- `SPECIAL_SITES_zh.md` (Chinese)
- `SPECIAL_SITES.md` (English)

Typical change triggers:
- Add/remove special sites
- Update URL patterns
- Change handler logic or fallback order
- Change default policies (proxy/translation/thread/output)
- Change auth-dependent behavior

---

**Last Updated**: 2026-06-12
**Doc Version**: 1.0
