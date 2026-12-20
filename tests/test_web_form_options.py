"""The Web UI options panel sits outside the composer form.

`new FormData(surfForm)` therefore misses language, proxy, OCR and output
settings. getCurrentFormData must merge the named controls from the panel or
the server falls back to defaults (for example translating a Chinese page that
the user explicitly marked as "keep original").
"""
import surf_web


def test_get_current_form_data_merges_options_panel_controls():
    html = surf_web.HTML_TEMPLATE
    assert "#optionsPanel input[name]" in html
    assert "#optionsPanel select[name]" in html
    assert "#optionsPanel textarea[name]" in html
    assert "fd.append(field.name, field.value)" in html


def test_language_controls_have_a_name_for_form_submission():
    html = surf_web.HTML_TEMPLATE
    assert 'name="lang" value="trans"' in html
    assert 'name="lang" value="raw"' in html
    assert 'name="lang" value="both"' in html
