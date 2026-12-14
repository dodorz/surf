"""Tests for the Juejin (juejin.cn) special-site handler."""
import json

import surf
from surf import Fetcher, OutputHandler

JUEJIN_URL = "https://juejin.cn/post/7718429092379164714"

JUEJIN_HTML = """<!DOCTYPE html>
<html><head>
<title>Rust 版本的 rpi 桌面端来了`rpi` 有桌面端了，叫 **WorkrPi**。从终端里的 AI 编程助手到现在 - 掘金</title>
<meta name="description" content="`rpi` 有桌面端了，叫 **WorkrPi**。">
</head><body>
<h1 class="article-title">Rust 版本的 rpi 桌面端来了</h1>
<div class="article-viewer markdown-body"><p>Article body.</p></div>
<script type="application/ld+json">
%s
</script>
</body></html>""" % json.dumps(
    [
        {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": "Rust 版本的 rpi 桌面端来了",
            "description": "`rpi` 有桌面端了，叫 **WorkrPi**。",
            "author": {"@type": "Organization", "name": "BiggFish"},
            "datePublished": "2026-12-13T15:10:39+00:00",
            "dateModified": "2026-12-13T15:11:30+00:00",
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"name": "稀土掘金"},
                {"name": "人工智能"},
                {"name": "文章"},
            ],
        },
    ],
    ensure_ascii=False,
)


def test_juejin_url_matching():
    assert OutputHandler._is_juejin_url(JUEJIN_URL)
    assert OutputHandler._is_juejin_url("https://www.juejin.cn/post/123")
    assert not OutputHandler._is_juejin_url("https://juejin.cn/user/abc")
    assert not OutputHandler._is_juejin_url("https://example.com/post/123")


def test_juejin_handler_is_registered_with_browser_defaults():
    config = surf.SPECIAL_SITE_HANDLERS["juejin"]
    assert config["handler"] is Fetcher._fetch_juejin_article
    assert config["default_no_proxy"] is True
    assert config["default_no_translate"] is True
    assert config["no_generic_fallback"] is True
    assert config["patterns"] == [r"^https?://(www\.)?juejin\.cn/post/\d+"]


def test_juejin_title_prefers_json_ld_and_h1():
    assert OutputHandler._extract_juejin_title(JUEJIN_HTML) == "Rust 版本的 rpi 桌面端来了"

    html_without_ldjson = JUEJIN_HTML.split("<script")[0] + "</body></html>"
    assert OutputHandler._extract_juejin_title(html_without_ldjson) == "Rust 版本的 rpi 桌面端来了"


def test_juejin_title_strips_the_site_suffix_when_only_title_exists():
    html = "<html><head><title>Some article - 掘金</title></head><body></body></html>"
    assert OutputHandler._extract_juejin_title(html) == "Some article"


def test_juejin_tags_use_the_breadcrumb_category():
    assert OutputHandler._extract_juejin_tags(JUEJIN_HTML) == ["人工智能"]


def test_juejin_metadata_uses_json_ld():
    metadata = OutputHandler._extract_metadata(JUEJIN_HTML, source_url=JUEJIN_URL)
    assert metadata["title"] == "Rust 版本的 rpi 桌面端来了"
    assert metadata["author"] == "BiggFish"
    assert metadata["created"].startswith("2026-12-13")
    assert metadata["updated"].startswith("2026-12-13")
    assert metadata["tags"] == ["人工智能"]
    assert metadata["source"] == JUEJIN_URL


def test_juejin_proof_of_work_shell_is_an_antibot_page():
    shell = (
        '<html><head><script>var challenge="x";'
        'setInterval(function(){/* hashcash proof of work */},1)</script></head>'
        "<body>Please wait...</body></html>"
    )
    assert Fetcher._is_antibot_challenge_page(shell)
