"""Tests for local bookmark files and Raindrop submission."""
import argparse
from pathlib import Path
from unittest.mock import Mock

import pytest

import surf
from surf import BookmarkError, BookmarkHandler, Config, _resolve_bookmark_settings


def _make_config(tmp_path, **bookmark):
    config = Config(str(tmp_path / "missing-config.ini"))
    if bookmark:
        for key, value in bookmark.items():
            if key in {"dir", "bookmark_dir"}:
                config.set("Output", "bookmark_dir", value)
            else:
                config.set("Bookmark", key, value)
    return config


def _args(**overrides):
    values = {
        "bookmark": False,
        "bookmark_site": None,
        "bookmark_format": None,
        "bookmark_dir": None,
        "bookmark_tags": None,
        "raindrop_token": None,
        "raindrop_collection": None,
        "format": None,
        "h": False,
        "p": False,
        "a": False,
        "P": False,
        "O": False,
        "output": None,
        "search": False,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def test_title_from_url_falls_back_to_the_last_path_segment():
    assert BookmarkHandler._title_from_url("https://example.com/post/article.html") == "article"
    assert BookmarkHandler._title_from_url("https://example.com/") == "example.com"
    assert BookmarkHandler._title_from_url("file:///tmp/%E4%B8%AD%E6%96%87.md") == "中文.md"


def test_bookmark_url_file_is_an_internet_shortcut(tmp_path):
    config = _make_config(tmp_path, format="url", fetch_metadata="false", dir=str(tmp_path / "bookmarks"))
    result = BookmarkHandler.add_bookmark(
        "https://example.com/page",
        config,
        _args(bookmark=True, bookmark_tags="one,two"),
        title="Example page",
    )
    assert len(result["files"]) == 1
    content = Path(result["files"][0]).read_text(encoding="utf-8")
    assert content.splitlines()[0] == "[InternetShortcut]"
    assert "URL=https://example.com/page" in content
    assert Path(result["files"][0]).suffix == ".url"


def test_markdown_bookmark_has_frontmatter_link_description_and_tags(tmp_path):
    config = _make_config(tmp_path, format="md", fetch_metadata="false", dir=str(tmp_path / "bookmarks"))
    html = "<html><head><title>Page</title></head><body><p>Body</p></body></html>"
    result = BookmarkHandler.add_bookmark(
        "https://example.com/page",
        config,
        _args(bookmark=True, bookmark_tags="cli,reading"),
        title="Page title",
        description="A useful page",
        html_content=html,
    )
    assert len(result["files"]) == 1
    content = Path(result["files"][0]).read_text(encoding="utf-8")
    assert content.startswith("---\n")
    assert "title: Page title" in content
    assert "source: https://example.com/page" in content
    assert "  - cli" in content and "  - reading" in content
    assert "# [Page title](https://example.com/page)" in content
    assert "> A useful page" in content
    assert "Tags: `cli`, `reading`" in content


def test_both_format_writes_two_files_and_avoids_overwriting(tmp_path):
    config = _make_config(tmp_path, format="both", fetch_metadata="false", dir=str(tmp_path / "bookmarks"))
    args = _args(bookmark=True)
    first = BookmarkHandler.add_bookmark("https://example.com", config, args, title="Example")
    second = BookmarkHandler.add_bookmark("https://example.com", config, args, title="Example")
    assert len(first["files"]) == 2
    assert len(second["files"]) == 2
    assert all(Path(path).exists() for path in first["files"] + second["files"])
    assert first["files"][0] != second["files"][0]
    assert first["files"][1] != second["files"][1]
    assert {Path(path).suffix for path in first["files"]} == {".url", ".md"}


def test_metadata_tags_are_used_when_no_tags_are_configured(tmp_path):
    config = _make_config(tmp_path, format="md", fetch_metadata="false", dir=str(tmp_path / "bookmarks"))
    html = '<html><head><title>Page</title><meta name="keywords" content="python, web"></head></html>'
    result = BookmarkHandler.add_bookmark(
        "https://example.com/page",
        config,
        _args(bookmark=True),
        title="Page",
        html_content=html,
    )
    content = Path(result["files"][0]).read_text(encoding="utf-8")
    assert "  - python" in content
    assert "  - web" in content


def test_raindrop_submission_posts_the_expected_payload(tmp_path, monkeypatch):
    config = _make_config(tmp_path, format="none", fetch_metadata="false")
    response = Mock(status_code=200)
    response.json.return_value = {"result": True, "item": {"_id": 99}}
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return response

    monkeypatch.setattr(surf, "_requests_post_interruptibly", fake_post)
    args = _args(bookmark_site="raindrop", raindrop_token="tok", raindrop_collection="42", bookmark_tags="a,b")
    result = BookmarkHandler.add_bookmark(
        "https://example.com/page",
        config,
        args,
        title="Page",
        description="Desc",
    )

    assert result["files"] == []
    assert result["raindrop"] == "https://app.raindrop.io/my/42/item/99"
    assert captured["url"] == BookmarkHandler.RAINDROP_ENDPOINT
    assert captured["headers"]["Authorization"] == "Bearer tok"
    assert captured["json"] == {
        "link": "https://example.com/page",
        "title": "Page",
        "excerpt": "Desc",
        "tags": ["a", "b"],
        "collection": {"$id": 42},
    }


def test_raindrop_collection_can_be_resolved_by_name(tmp_path, monkeypatch):
    config = _make_config(tmp_path, format="none", fetch_metadata="false")
    collections = Mock(status_code=200)
    collections.json.return_value = {"items": [{"_id": 7, "title": "Reading"}]}
    post = Mock(status_code=200)
    post.json.return_value = {"result": True, "item": {"_id": 5}}

    def fake_get(url, **kwargs):
        assert url == BookmarkHandler.RAINDROP_COLLECTIONS_ENDPOINT
        return collections

    def fake_post(url, **kwargs):
        return post

    monkeypatch.setattr(surf, "_requests_get_interruptibly", fake_get)
    monkeypatch.setattr(surf, "_requests_post_interruptibly", fake_post)
    args = _args(bookmark_site="raindrop", raindrop_token="tok", raindrop_collection="reading")
    result = BookmarkHandler.add_bookmark("https://example.com", config, args, title="Example")
    assert result["raindrop"] == "https://app.raindrop.io/my/7/item/5"


def test_raindrop_requires_a_token(tmp_path):
    config = _make_config(tmp_path, format="none", fetch_metadata="false")
    with pytest.raises(BookmarkError, match="token"):
        BookmarkHandler.submit_to_raindrop("https://example.com", config, token="", collection="0")


def test_raindrop_does_not_write_a_local_file_unless_requested(tmp_path):
    config = _make_config(tmp_path, format="both", fetch_metadata="false", dir=str(tmp_path / "bookmarks"))
    settings = _resolve_bookmark_settings(_args(bookmark_site="raindrop"), config)
    assert settings["write_local"] is False
    assert settings["format"] == "none"
    assert settings["submit"] is True


def test_bookmark_flag_uses_the_configured_format(tmp_path):
    config = _make_config(tmp_path, format="both", fetch_metadata="false", dir=str(tmp_path / "bookmarks"))
    settings = _resolve_bookmark_settings(_args(bookmark=True), config)
    assert settings["write_local"] is True
    assert settings["format"] == "both"


def test_explicit_bookmark_format_implies_a_local_file(tmp_path):
    config = _make_config(tmp_path, format="url")
    settings = _resolve_bookmark_settings(_args(bookmark_format="md"), config)
    assert settings["write_local"] is True
    assert settings["format"] == "md"


def test_invalid_config_format_falls_back_to_url(tmp_path, caplog):
    config = _make_config(tmp_path, format="nonsense")
    with caplog.at_level("WARNING"):
        settings = _resolve_bookmark_settings(_args(bookmark=True), config)
    assert settings["format"] == "url"
    assert any("Bookmark" in record.message or "bookmark" in record.message for record in caplog.records)


def test_validate_bookmark_args_requires_raindrop_token(tmp_path):
    config = _make_config(tmp_path, format="none", fetch_metadata="false")
    parser = argparse.ArgumentParser(add_help=False)
    with pytest.raises(SystemExit) as exc:
        surf._validate_bookmark_args(_args(bookmark_site="raindrop"), config, parser)
    assert exc.value.code == 2


def test_validate_bookmark_args_rejects_search_combination(tmp_path):
    config = _make_config(tmp_path)
    parser = argparse.ArgumentParser(add_help=False)
    with pytest.raises(SystemExit):
        surf._validate_bookmark_args(_args(bookmark=True, search=True), config, parser)


def test_run_bookmark_only_uses_fetched_metadata(tmp_path, monkeypatch):
    config = _make_config(tmp_path, format="md", fetch_metadata="true", dir=str(tmp_path / "bookmarks"))
    monkeypatch.setattr(
        BookmarkHandler,
        "_fetch_metadata",
        staticmethod(lambda *args, **kwargs: {"title": "Fetched title", "description": "Fetched desc"}),
    )
    args = _args(bookmark=True, url="https://example.com/article")
    result = BookmarkHandler.run_bookmark_only(args, config)
    assert result["title"] == "Fetched title"
    assert len(result["files"]) == 1
    content = Path(result["files"][0]).read_text(encoding="utf-8")
    assert "title: Fetched title" in content
    assert "> Fetched desc" in content


def test_legacy_bookmark_dir_key_still_works(tmp_path):
    config = _make_config(tmp_path, format="url", fetch_metadata="false")
    config.set("Bookmark", "dir", str(tmp_path / "legacy-bookmarks"))
    settings = _resolve_bookmark_settings(_args(bookmark=True), config)
    assert settings["directory"] == str(tmp_path / "legacy-bookmarks")


def test_unsupported_bookmark_site_is_rejected(tmp_path):
    config = _make_config(tmp_path, fetch_metadata="false")
    with pytest.raises(BookmarkError, match="Unsupported bookmark website"):
        BookmarkHandler.submit_to_site("https://example.com", config, site="pinboard")
