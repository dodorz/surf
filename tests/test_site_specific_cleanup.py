"""Per-publication boilerplate cleanup for Guardian, New Yorker and Substack."""
from surf import ContentProcessor


def _clean(html, url):
    return ContentProcessor._strip_site_specific_boilerplate(html, url)


def test_guardian_drops_mailto_share_links():
    html = """
    <article>
      <p>Article body that must stay.</p>
      <a href="mailto:?subject=Share%20this%20article">Email this article</a>
      <a href="https://example.com/related">Related reading</a>
    </article>
    """
    cleaned = _clean(html, "https://www.theguardian.com/world/2026/dec/20/example")
    assert "Article body that must stay." in cleaned
    assert "mailto:" not in cleaned
    assert "Related reading" in cleaned


def test_new_yorker_drops_save_comic_and_rubric_links():
    html = """
    <article>
      <a class="RubricLink-rubric__link" href="/magazine/letter-from-oslo">Letter from Oslo</a>
      <h1>Story title</h1>
      <p>Article body that must stay.</p>
      <button>Save this story</button>
      <a href="/comic/share">Copy comic link</a>
      <a href="/store/comic">Shop this comic</a>
      <a href="/normal">Normal link</a>
    </article>
    """
    cleaned = _clean(html, "https://www.newyorker.com/magazine/2026/12/20/example")
    assert "Article body that must stay." in cleaned
    assert "Letter from Oslo" not in cleaned
    assert "Save this story" not in cleaned
    assert "Copy comic link" not in cleaned
    assert "Shop this comic" not in cleaned
    assert "Normal link" in cleaned


def test_substack_drops_share_links_counts_and_prev_next():
    html = """
    <html><head><link href="https://substackcdn.com/theme.css"></head>
    <article>
      <p>Article body that must stay.</p>
      <a href="https://example.substack.com/p/post?utm_source=substack&utm_medium=email&utm_content=share">Share</a>
      <div class="post-ufi"><button>Share</button><span>42</span></div>
      <div class="post-navigation">
        <a href="/p/previous">Previous</a>
        <a href="/p/next">Next</a>
      </div>
      <a href="/p/normal">Normal link</a>
    </article>
    </html>
    """
    cleaned = _clean(html, "https://example.substack.com/p/post")
    assert "Article body that must stay." in cleaned
    assert "utm_content=share" not in cleaned
    assert "post-ufi" not in cleaned
    assert "post-navigation" not in cleaned
    assert "Previous" not in cleaned
    assert "Next" not in cleaned
    assert "Normal link" in cleaned


def test_substack_is_detected_on_a_custom_domain_by_its_cdn_marker():
    html = """
    <html><head><link href="https://substackcdn.com/theme.css"></head>
    <article><p>Body.</p><a href="https://custom.example/p/x?utm_content=share">Share</a></article>
    </html>
    """
    cleaned = _clean(html, "https://custom.example/p/x")
    assert "Body." in cleaned
    assert "utm_content=share" not in cleaned


def test_a_plain_substack_link_does_not_enable_substack_cleanup():
    html = """
    <article>
      <p>Article body.</p>
      <a href="https://someone.substack.com/p/x">A Substack article</a>
      <a href="/p/next">Next</a>
    </article>
    """
    cleaned = _clean(html, "https://example.com/news/story")
    assert "Article body." in cleaned
    assert "A Substack article" in cleaned
    assert "Next" in cleaned
