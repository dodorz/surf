"""Saved HTML must keep a <title>, even though extraction drops the page <head>.

Content extraction returns only the article markup, and Readability's rescue
path wraps it in ``<html><body>`` with no ``<head>`` at all.  ``save_html`` used
to treat that (or a bare fragment) as "already a document" and write it out
verbatim, so WeChat articles - whose source page clearly defines a
``<title>`` - ended up in title-less HTML files.
"""
import re

import surf
from surf import ContentProcessor, OutputHandler


class _FakeConfig:
    def get_path(self, section, key, fallback=None):
        return fallback or "."


ARTICLE_BODY = "".join(
    f"<p>这是第{i}段正文内容，用来模拟一篇完整的微信公众号长文。</p>" for i in range(1, 20)
)


def _title_of(html):
    match = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.DOTALL | re.IGNORECASE)
    return match.group(1) if match else None


def test_extraction_returns_a_document_without_head():
    # The pipeline's premise for this fix: extraction strips the page <head>.
    source = (
        "<html><head><meta charset='utf-8'><title>公众号标题</title></head>"
        f"<body><article>{ARTICLE_BODY}</article></body></html>"
    )
    title, cleaned = ContentProcessor.extract_content(source)
    assert title == "公众号标题"
    assert "<title>" not in cleaned
    assert not re.match(r"\s*(?:<!doctype|<html[^>]*>\s*<head)", cleaned, re.IGNORECASE)


def test_saved_html_keeps_the_page_title(tmp_path):
    source = (
        "<html><head><meta charset='utf-8'><title>公众号标题</title></head>"
        f"<body><div id='js_content'>{ARTICLE_BODY}</div></body></html>"
    )
    _title, cleaned = ContentProcessor.extract_content(source)
    output_path = tmp_path / "wechat.html"
    OutputHandler.save_html("公众号标题", cleaned, _FakeConfig(), output_path=str(output_path))

    saved = output_path.read_text(encoding="utf-8")
    assert _title_of(saved) == "公众号标题"
    assert "这是第1段正文内容" in saved
    assert saved.lstrip().lower().startswith("<!doctype")
    assert "<head>" in saved and "<body>" in saved


def test_rescued_document_without_head_is_completed():
    rescued = f"<html><body><div><article>{ARTICLE_BODY}</article></div></body></html>"
    completed = OutputHandler._ensure_complete_html_document(rescued, "回退标题")
    assert _title_of(completed) == "回退标题"
    assert "<head>" in completed
    assert "这是第1段正文内容" in completed


def test_bare_fragment_is_wrapped_into_a_document():
    completed = OutputHandler._ensure_complete_html_document("<p>fragment</p>", "Fragment")
    assert _title_of(completed) == "Fragment"
    assert "<p>fragment</p>" in completed
    assert completed.lstrip().lower().startswith("<!doctype")


def test_empty_title_tag_gets_filled_from_the_article_title():
    dangling = f"<html><head><meta charset='utf-8'><title></title></head><body>{ARTICLE_BODY}</body></html>"
    completed = OutputHandler._ensure_complete_html_document(dangling, "真实标题")
    assert _title_of(completed) == "真实标题"


def test_complete_document_is_left_untouched():
    # ``-e raw`` must keep the original page byte-for-byte.
    raw = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>原始标题</title>"
        f"<style>.a{{color:red}}</style></head><body><h1>原始标题</h1>{ARTICLE_BODY}</body></html>"
    )
    assert OutputHandler._ensure_complete_html_document(raw, "别的标题") == raw


def test_loose_body_nodes_are_moved_inside_body():
    loose = "<html><head><title>T</title></head><p>hi</p></html>"
    completed = OutputHandler._ensure_complete_html_document(loose, "T")
    assert _title_of(completed) == "T"
    body_match = re.search(r"<body>(.*?)</body>", completed, re.DOTALL)
    assert body_match and "<p>hi</p>" in body_match.group(1)
