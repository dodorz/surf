"""Tests for the Web UI bookmark output format."""
from pathlib import Path

import surf
import surf_web
from surf import Config


def _make_config(tmp_path, **bookmark):
    config = Config(str(tmp_path / "missing-config.ini"))
    for key, value in bookmark.items():
        if key in {"dir", "bookmark_dir"}:
            config.set("Output", "bookmark_dir", value)
        else:
            config.set("Bookmark", key, value)
    return config


def test_index_offers_bookmark_format_and_options():
    response = surf_web.app.test_client().get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'value="bookmark"' in html
    assert 'id="bookmarkFile" name="bookmark_file"' in html
    assert 'id="bookmarkFormat" name="bookmark_format"' in html
    assert 'id="bookmarkDir" name="bookmark_dir"' in html
    assert 'id="bookmarkTags" name="bookmark_tags"' in html
    assert 'id="bookmarkRaindrop" name="bookmark_raindrop"' in html


def test_web_ui_context_exposes_bookmark_defaults(tmp_path):
    config = _make_config(
        tmp_path,
        format="both",
        dir=str(tmp_path / "marks"),
        tags="one,two",
        raindrop="true",
    )
    context = surf_web.get_web_ui_context(config)
    assert context["default_bookmark_format"] == "both"
    assert context["default_bookmark_dir"] == str(tmp_path / "marks")
    assert context["default_bookmark_tags"] == "one,two"
    assert context["default_bookmark_raindrop"] is True
    assert context["default_bookmark_file"] is True


def test_web_ui_context_falls_back_for_invalid_bookmark_format(tmp_path):
    config = _make_config(tmp_path, format="nonsense")
    context = surf_web.get_web_ui_context(config)
    assert context["default_bookmark_format"] == "url"
    assert context["default_bookmark_file"] is True


def test_web_ui_context_disables_the_file_box_for_format_none(tmp_path):
    config = _make_config(tmp_path, format="none")
    context = surf_web.get_web_ui_context(config)
    assert context["default_bookmark_file"] is False
    assert context["default_bookmark_format"] == "url"


def test_save_endpoint_writes_both_bookmark_files(monkeypatch, tmp_path):
    config = _make_config(tmp_path, fetch_metadata="false")
    monkeypatch.setattr(surf_web, "get_config", lambda: config)
    bookmark_dir = tmp_path / "bookmarks"

    response = surf_web.app.test_client().post(
        "/api/save",
        json={
            "fileType": "bookmark",
            "saveDir": str(tmp_path),
            "customTitle": "",
            "data": {
                "title": "Page title",
                "original_title": "Page title",
                "metadata": {
                    "source_url": "https://example.com/page",
                    "html_content": "<html><head><title>Page title</title></head></html>",
                    "original_description": "A useful page",
                },
            },
            "formData": {
                "url": "https://example.com/page",
                "proxy": "no",
                "bookmark_format": "both",
                "bookmark_dir": str(bookmark_dir),
                "bookmark_tags": "alpha,beta",
                "bookmark_raindrop": False,
            },
        },
    )

    payload = response.get_json()
    assert response.status_code == 200
    assert payload["success"] is True
    url_file = bookmark_dir / "Page title.url"
    md_file = bookmark_dir / "Page title.md"
    assert url_file.exists()
    assert md_file.exists()
    assert "URL=https://example.com/page" in url_file.read_text(encoding="utf-8")
    md_content = md_file.read_text(encoding="utf-8")
    assert "# [Page title](https://example.com/page)" in md_content
    assert "> A useful page" in md_content
    assert "  - alpha" in md_content and "  - beta" in md_content


def test_save_endpoint_can_submit_only_to_raindrop(monkeypatch, tmp_path):
    config = _make_config(tmp_path, fetch_metadata="false", raindrop_token="tok")
    monkeypatch.setattr(surf_web, "get_config", lambda: config)
    called = {}

    def fake_submit(url, config, **kwargs):
        called.update(url=url, **kwargs)
        return "https://app.raindrop.io/my/0/item/1"

    monkeypatch.setattr(surf_web.BookmarkHandler, "submit_to_raindrop", staticmethod(fake_submit))

    response = surf_web.app.test_client().post(
        "/api/save",
        json={
            "fileType": "bookmark",
            "saveDir": str(tmp_path),
            "customTitle": "",
            "data": {
                "title": "Page",
                "original_title": "Page",
                "metadata": {"source_url": "https://example.com/page"},
            },
            "formData": {
                "url": "https://example.com/page",
                "proxy": "no",
                "bookmark_format": "none",
                "bookmark_file": False,
                "bookmark_dir": str(tmp_path / "bookmarks"),
                "bookmark_tags": "tag",
                "bookmark_raindrop": True,
            },
        },
    )

    payload = response.get_json()
    assert payload["success"] is True
    assert payload["savePath"] == "https://app.raindrop.io/my/0/item/1"
    assert called["url"] == "https://example.com/page"
    assert called["title"] == "Page"
    assert called["tags"] == ["tag"]
    assert not (tmp_path / "bookmarks").exists()


def test_save_endpoint_rejects_bookmarks_for_text_posts(monkeypatch, tmp_path):
    config = _make_config(tmp_path, fetch_metadata="false")
    monkeypatch.setattr(surf_web, "get_config", lambda: config)

    response = surf_web.app.test_client().post(
        "/api/save",
        json={
            "fileType": "bookmark",
            "saveDir": str(tmp_path),
            "customTitle": "",
            "data": {"title": "Text post", "metadata": {}},
            "formData": {
                "url": "Just some text without a link",
                "save_full_text": True,
                "proxy": "no",
                "bookmark_format": "url",
                "bookmark_dir": str(tmp_path / "bookmarks"),
            },
        },
    )

    payload = response.get_json()
    assert payload["success"] is False
    assert "书签只支持 URL" in payload["error"]


def test_save_job_bookmark_skips_conversion_and_writes_a_file(monkeypatch, tmp_path):
    config = _make_config(tmp_path, fetch_metadata="false")
    monkeypatch.setattr(surf_web, "get_config", lambda: config)
    monkeypatch.setattr(
        surf_web,
        "_process_web_request",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("conversion should be skipped")),
    )

    job_id = "test-bookmark-job"
    surf_web._store_save_job(
        job_id,
        {
            "status": "pending",
            "created_at": 0,
            "updated_at": 0,
            "data": {
                "fileType": "bookmark",
                "saveDir": str(tmp_path),
                "customTitle": "",
                "data": {
                    "title": "Example",
                    "original_title": "Example",
                    "metadata": {"source_url": "https://example.com"},
                },
                "formData": {
                    "url": "https://example.com",
                    "proxy": "no",
                    "bookmark_format": "url",
                    "bookmark_dir": str(tmp_path / "bookmarks"),
                    "bookmark_raindrop": False,
                },
            },
        },
    )
    surf_web._run_web_save_job(job_id)
    job = surf_web._get_save_job(job_id)
    assert job["status"] == "done"
    assert job["fileType"] == "bookmark"
    assert (tmp_path / "bookmarks" / "Example.url").exists()
    assert job["savePath"].endswith("Example.url")
