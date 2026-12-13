"""Playwright is an optional dependency.

These tests pin the contract introduced when `playwright` moved from the hard
dependency list into the `browser` extra:

  * the metadata no longer requires Playwright to install Surf;
  * features that need it raise an actionable error instead of a bare
    `ModuleNotFoundError`;
  * PDF generation falls back to a local Chrome/Chromium CLI.
"""
import pathlib
import sys
import types

import pytest

import surf
from surf import OutputHandler


PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _project_metadata():
    try:
        import tomllib
    except ImportError:  # pragma: no cover - Python < 3.11
        pytest.skip("tomllib is required to read pyproject.toml")
    return tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_playwright_is_only_an_optional_extra():
    metadata = _project_metadata()["project"]
    assert "playwright" not in metadata["dependencies"]
    assert metadata["optional-dependencies"]["browser"] == ["playwright"]
    # The raw CDP client for the default Obscura backend is a hard dependency.
    assert any(dep.split(">=")[0] == "websockets" for dep in metadata["dependencies"])


def test_websockets_is_importable_without_playwright():
    pytest.importorskip("websockets.sync.client")


def test_require_playwright_raises_actionable_error(monkeypatch):
    # None in sys.modules makes the import fail even when the package is installed.
    monkeypatch.setitem(sys.modules, "playwright", None)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)

    with pytest.raises(surf.PlaywrightNotInstalled) as excinfo:
        surf._require_playwright("interactive login")

    message = str(excinfo.value)
    assert "interactive login" in message
    assert "uv sync --extra browser" in message
    assert "playwright install chromium" in message


def test_require_playwright_returns_helpers(monkeypatch):
    fake_sync_api = types.ModuleType("playwright.sync_api")
    fake_parent = types.ModuleType("playwright")
    sentinel = object()
    fake_sync_api.sync_playwright = sentinel
    fake_sync_api.TimeoutError = ValueError
    fake_parent.sync_api = fake_sync_api
    monkeypatch.setitem(sys.modules, "playwright", fake_parent)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake_sync_api)

    sync_playwright, timeout_error = surf._require_playwright("dynamic page rendering")
    assert sync_playwright is sentinel
    assert timeout_error is ValueError


class _FakeConfig:
    def __init__(self, pdf_dir, chrome_executable=""):
        self.pdf_dir = pdf_dir
        self.chrome_executable = chrome_executable

    def has_section(self, name):
        return name == "Browser"

    def get(self, section, key, fallback=None):
        if section == "Browser" and key == "chrome_executable":
            return self.chrome_executable
        return fallback

    def get_path(self, section, key, fallback=None):
        return str(self.pdf_dir)


def test_generate_pdf_falls_back_to_local_chrome(tmp_path, monkeypatch):
    calls = []

    monkeypatch.setattr(
        OutputHandler, "_generate_with_playwright", staticmethod(lambda *a, **k: False)
    )

    def _fake_chrome(html, filepath, config):
        calls.append(filepath)
        with open(filepath, "wb") as handle:
            handle.write(b"%PDF-1.4 fake")
        return True

    monkeypatch.setattr(
        OutputHandler, "_generate_with_headless_chrome", staticmethod(_fake_chrome)
    )

    filepath = OutputHandler.generate_pdf(
        "Title", "# Body", _FakeConfig(tmp_path), output_path=str(tmp_path / "out.pdf")
    )
    assert calls == [filepath]
    assert pathlib.Path(filepath).read_bytes().startswith(b"%PDF")


def test_generate_pdf_reports_failure_when_no_engine_is_available(tmp_path, monkeypatch):
    monkeypatch.setattr(
        OutputHandler, "_generate_with_playwright", staticmethod(lambda *a, **k: False)
    )
    monkeypatch.setattr(
        OutputHandler, "_generate_with_headless_chrome", staticmethod(lambda *a, **k: False)
    )
    monkeypatch.setattr(
        OutputHandler, "_generate_with_weasyprint", staticmethod(lambda *a, **k: False)
    )
    # The legacy behaviour is preserved: a path is returned even when rendering fails.
    filepath = OutputHandler.generate_pdf(
        "Title", "# Body", _FakeConfig(tmp_path), output_path=str(tmp_path / "out.pdf")
    )
    assert filepath.endswith("out.pdf")


def test_headless_chrome_pdf_command(tmp_path, monkeypatch):
    binary = tmp_path / "chrome"
    binary.write_text("")
    monkeypatch.setattr(
        OutputHandler, "_find_chrome_executable", staticmethod(lambda config: str(binary))
    )
    commands = []

    class _Result:
        returncode = 0
        stderr = b""

    def _fake_run(command, **kwargs):
        commands.append(command)
        target = [arg for arg in command if str(arg).startswith("--print-to-pdf=")][0]
        pathlib.Path(target.split("=", 1)[1]).write_bytes(b"%PDF-1.4 fake")
        return _Result()

    monkeypatch.setattr(surf.subprocess, "run", _fake_run)

    output = tmp_path / "out.pdf"
    assert OutputHandler._generate_with_headless_chrome("<html></html>", str(output), _FakeConfig(tmp_path))
    assert commands
    command = commands[0]
    assert command[1] == "--headless=new"
    assert any(arg.startswith("--print-to-pdf=") for arg in command)
    assert command[-1].startswith("file://")


def test_headless_chrome_pdf_retries_with_legacy_flag(tmp_path, monkeypatch):
    binary = tmp_path / "chrome"
    binary.write_text("")
    monkeypatch.setattr(
        OutputHandler, "_find_chrome_executable", staticmethod(lambda config: str(binary))
    )
    commands = []

    class _Result:
        stderr = b"unknown flag"

        def __init__(self, returncode):
            self.returncode = returncode

    def _fake_run(command, **kwargs):
        commands.append(command)
        if command[1] == "--headless=new":
            return _Result(1)
        target = [arg for arg in command if str(arg).startswith("--print-to-pdf=")][0]
        pathlib.Path(target.split("=", 1)[1]).write_bytes(b"%PDF-1.4 fake")
        return _Result(0)

    monkeypatch.setattr(surf.subprocess, "run", _fake_run)

    output = tmp_path / "out.pdf"
    assert OutputHandler._generate_with_headless_chrome("<html></html>", str(output), _FakeConfig(tmp_path))
    assert [command[1] for command in commands] == ["--headless=new", "--headless"]


def test_headless_chrome_without_binary(monkeypatch):
    monkeypatch.setattr(
        OutputHandler, "_find_chrome_executable", staticmethod(lambda config: None)
    )
    assert not OutputHandler._generate_with_headless_chrome(
        "<html></html>", "/tmp/surf-should-not-exist.pdf", _FakeConfig("/tmp")
    )


def test_find_chrome_executable_prefers_configured_path(tmp_path):
    binary = tmp_path / "chrome"
    binary.write_text("")
    assert OutputHandler._find_chrome_executable(_FakeConfig(tmp_path, str(binary))) == str(binary)


# --- launch failures carry an actionable hint -------------------------------


def test_missing_browser_binary_hint():
    error = Exception(
        "BrowserType.launch: Executable doesn't exist at "
        "/home/u/.cache/ms-playwright/chromium_headless_shell-1223/chrome-headless-shell"
    )
    hint = surf._playwright_launch_error_hint(error, "dynamic page rendering")
    assert hint and "playwright install chromium" in hint
    assert "dynamic page rendering" in hint


def test_missing_system_libraries_hint():
    # What `playwright install` prints on a slim Linux image without GTK.
    error = Exception(
        "BrowserType.launch: \n"
        "Host system is missing dependencies to run browsers.\n"
        "Missing libraries:\n    libgtk-3.so.0\n    libgdk-3.so.0"
    )
    hint = surf._playwright_launch_error_hint(error, "browser sessions")
    assert hint and "--with-deps" in hint


def test_headed_without_xserver_hint():
    error = Exception(
        "BrowserType.launch: Target page, context or browser has been closed\n"
        "Looks like you launched a headed browser without having a XServer running."
    )
    hint = surf._playwright_launch_error_hint(error, "interactive login")
    assert hint and "xvfb-run" in hint


def test_unknown_launch_error_has_no_hint():
    assert surf._playwright_launch_error_hint(Exception("boom"), "x") is None


def test_install_hint_mentions_only_chromium():
    message = surf._PLAYWRIGHT_INSTALL_HINT.format(feature="a feature")
    assert "playwright install chromium" in message
    # Surf never launches Firefox/WebKit, so they must not be advertised.
    assert "Firefox and WebKit are not needed" in message


# --- reusing an already installed Chromium/Chrome/Edge ----------------------


@pytest.fixture(autouse=True)
def _clear_browser_env(monkeypatch):
    for name in ("SURF_CHROMIUM_EXECUTABLE", "SURF_CHROME_EXECUTABLE", "SURF_BROWSER_CHANNEL"):
        monkeypatch.delenv(name, raising=False)


class _BrowserConfig:
    """Config double that exposes arbitrary ``[Browser]`` keys."""

    def __init__(self, **browser):
        self._browser = browser

    def has_section(self, name):
        return name == "Browser"

    def get(self, section, key, fallback=None):
        if section == "Browser" and key in self._browser:
            return self._browser[key]
        return fallback


def test_launch_kwargs_default_to_bundled_chromium():
    assert surf._playwright_launch_kwargs(_BrowserConfig()) == {}


def test_launch_kwargs_use_configured_channel():
    assert surf._playwright_launch_kwargs(_BrowserConfig(launch_channel="msedge")) == {
        "channel": "msedge"
    }


def test_launch_kwargs_channel_from_environment(monkeypatch):
    monkeypatch.setenv("SURF_BROWSER_CHANNEL", "chrome-beta")
    assert surf._playwright_launch_kwargs(_BrowserConfig()) == {"channel": "chrome-beta"}


def test_launch_kwargs_executable_wins_over_channel(tmp_path):
    binary = tmp_path / "chromium"
    binary.write_text("")
    config = _BrowserConfig(launch_channel="chrome", chromium_executable=str(binary))
    assert surf._playwright_launch_kwargs(config) == {"executable_path": str(binary)}


def test_launch_kwargs_reuse_chrome_executable(tmp_path):
    # One [Browser] chrome_executable setting serves both PDF paths.
    binary = tmp_path / "chrome"
    binary.write_text("")
    assert surf._playwright_launch_kwargs(_BrowserConfig(chrome_executable=str(binary))) == {
        "executable_path": str(binary)
    }


def test_launch_kwargs_executable_from_environment(tmp_path, monkeypatch):
    binary = tmp_path / "chromium"
    binary.write_text("")
    monkeypatch.setenv("SURF_CHROMIUM_EXECUTABLE", str(binary))
    assert surf._playwright_launch_kwargs(_BrowserConfig()) == {"executable_path": str(binary)}


def test_launch_kwargs_missing_executable_falls_back_to_bundled():
    assert surf._playwright_launch_kwargs(_BrowserConfig(chromium_executable="/nope/chromium")) == {}


def test_launch_candidates_without_system_preference():
    # Plain headless fetches keep using the bundled Chromium by default.
    assert surf._playwright_launch_candidates(_BrowserConfig()) == [{}]


def test_launch_candidates_prefer_system_browsers(monkeypatch):
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: None)
    assert surf._playwright_launch_candidates(_BrowserConfig(), prefer_system=True) == [
        {"channel": "chrome"},
        {"channel": "msedge"},
        {},
    ]

def test_launch_candidates_include_detected_binary(monkeypatch):
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: "/usr/bin/chromium")
    assert surf._playwright_launch_candidates(_BrowserConfig(), prefer_system=True) == [
        {"channel": "chrome"},
        {"channel": "msedge"},
        {"executable_path": "/usr/bin/chromium"},
        {},
    ]

def test_launch_candidates_keep_configured_channel_first(monkeypatch):
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: None)
    assert surf._playwright_launch_candidates(_BrowserConfig(launch_channel="chrome"), prefer_system=True) == [
        {"channel": "chrome"},
        {"channel": "msedge"},
        {},
    ]
    assert surf._playwright_launch_candidates(_BrowserConfig(launch_channel="chrome-beta"), prefer_system=True) == [
        {"channel": "chrome-beta"},
        {"channel": "chrome"},
        {"channel": "msedge"},
        {},
    ]


def test_launch_candidates_skip_channels_for_executable(tmp_path, monkeypatch):
    binary = tmp_path / "chromium"
    binary.write_text("")
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: "/usr/bin/chromium")
    assert surf._playwright_launch_candidates(
        _BrowserConfig(chromium_executable=str(binary)), prefer_system=True
    ) == [{"executable_path": str(binary)}, {}]


def test_launch_with_browser_fallback_retries_bundled(monkeypatch):
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: None)
    calls = []

    def _launch(**kwargs):
        calls.append(kwargs)
        if "channel" in kwargs:
            raise RuntimeError("channel unavailable")
        return "browser"

    assert surf._launch_with_browser_fallback(
        _launch, _BrowserConfig(), feature="test", prefer_system=True, headless=True
    ) == "browser"
    assert calls == [
        {"headless": True, "channel": "chrome"},
        {"headless": True, "channel": "msedge"},
        {"headless": True},
    ]


def test_launch_with_browser_fallback_reports_hint():
    def _launch(**kwargs):
        raise RuntimeError("Executable doesn't exist at /missing/chromium")

    with pytest.raises(RuntimeError) as excinfo:
        surf._launch_with_browser_fallback(_launch, _BrowserConfig(), feature="dynamic page rendering")
    message = str(excinfo.value)
    assert "playwright install chromium" in message
    assert "chromium_executable" in message


def test_pdf_engine_launches_with_configured_browser(tmp_path, monkeypatch):
    binary = tmp_path / "chromium"
    binary.write_text("")
    launched = {}

    class _Page:
        def set_content(self, html):
            launched["html"] = html

        def pdf(self, path, format=None, **kwargs):
            launched["pdf_kwargs"] = {"format": format, **kwargs}
            pathlib.Path(path).write_bytes(b"%PDF-1.4 fake")

    class _Browser:
        def new_page(self):
            return _Page()

        def close(self):
            launched["closed"] = True

    class _Chromium:
        def launch(self, **kwargs):
            launched.update(kwargs)
            return _Browser()

    class _Playwright:
        chromium = _Chromium()

    class _CM:
        def __enter__(self):
            return _Playwright()

        def __exit__(self, *a):
            return False

    fake_sync_api = types.ModuleType("playwright.sync_api")
    fake_sync_api.sync_playwright = lambda: _CM()
    fake_sync_api.TimeoutError = TimeoutError
    fake_parent = types.ModuleType("playwright")
    fake_parent.sync_api = fake_sync_api
    monkeypatch.setitem(sys.modules, "playwright", fake_parent)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake_sync_api)

    output = tmp_path / "out.pdf"
    assert OutputHandler._generate_with_playwright(
        "<html></html>", str(output), _BrowserConfig(chromium_executable=str(binary))
    )
    assert launched["executable_path"] == str(binary)
    assert launched["headless"] is True
    assert launched["pdf_kwargs"]["format"] == "A4"
    assert launched["pdf_kwargs"]["prefer_css_page_size"] is True
    assert output.read_bytes().startswith(b"%PDF")


def test_launch_candidates_headless_system_fallback(monkeypatch):
    # Without `playwright install chromium`, headless sessions fall back to an
    # installed browser instead of failing outright.
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: None)
    assert surf._playwright_launch_candidates(_BrowserConfig(), system_fallback=True) == [{}]
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: "/usr/bin/chromium")
    assert surf._playwright_launch_candidates(_BrowserConfig(), system_fallback=True) == [
        {},
        {"executable_path": "/usr/bin/chromium"},
    ]


def test_launch_candidates_headless_match_configured_browser(monkeypatch):
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: None)
    assert surf._playwright_launch_candidates(
        _BrowserConfig(launch_channel="msedge"), system_fallback=True
    ) == [{"channel": "msedge"}, {}]


def test_browser_session_falls_back_to_detected_binary(monkeypatch):
    monkeypatch.setattr(surf, "_detect_system_browser_binary", lambda: "/usr/bin/chromium")
    launched = []

    class _Browser:
        def close(self):
            pass

    class _Chromium:
        def launch(self, **kwargs):
            launched.append(kwargs)
            if kwargs.get("executable_path"):
                return _Browser()
            raise RuntimeError("Executable doesn't exist at /ms-playwright/...")

    class _PW:
        chromium = _Chromium()

    class _CM:
        def __enter__(self):
            return _PW()

        def __exit__(self, *a):
            return False

    fake_sync_api = types.ModuleType("playwright.sync_api")
    fake_sync_api.sync_playwright = lambda: _CM()
    fake_sync_api.TimeoutError = TimeoutError
    fake_parent = types.ModuleType("playwright")
    fake_parent.sync_api = fake_sync_api
    monkeypatch.setitem(sys.modules, "playwright", fake_parent)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake_sync_api)

    with surf.Fetcher._browser_session(
        _BrowserConfig(backend="playwright"), "https://example.com", headless=True
    ):
        pass
    assert launched[0] == {"headless": True, "args": []}
    assert launched[1]["executable_path"] == "/usr/bin/chromium"


# --- login state diagnostics -------------------------------------------------


def test_report_login_state_warns_without_session_cookie(capsys):
    assert not surf.AuthHandler.report_login_state(
        "xiaohongshu", {"cookies": [{"name": "a1", "value": "x"}]}
    )
    output = capsys.readouterr().out
    assert "web_session" in output
    assert "surf --login xiaohongshu" in output


def test_report_login_state_accepts_logged_in_state(capsys):
    state = {
        "cookies": [
            {"name": "a1", "value": "x"},
            {"name": "web_session", "value": "y"},
        ],
        "surf_user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Edge/140.0",
    }
    assert surf.AuthHandler.report_login_state("xiaohongshu", state)
    output = capsys.readouterr().out
    assert "web_session" in output
    assert "Edge/140.0" in output


def test_saved_user_agent_reads_fingerprint(monkeypatch):
    monkeypatch.setattr(
        surf.AuthHandler,
        "load_state",
        staticmethod(lambda site_name, log_load=True: {"cookies": [], "surf_user_agent": "UA/1"}),
    )
    assert surf.AuthHandler.saved_user_agent("xiaohongshu") == "UA/1"
    monkeypatch.setattr(
        surf.AuthHandler, "load_state", staticmethod(lambda site_name, log_load=True: None)
    )
    assert surf.AuthHandler.saved_user_agent("xiaohongshu") == ""


def test_create_context_with_auth_strips_fingerprint_keys(monkeypatch):
    recorded = {}

    class _Context:
        pass

    class _Browser:
        def new_context(self, **kwargs):
            recorded.update(kwargs)
            return _Context()

    state = {
        "cookies": [{"name": "web_session", "value": "v", "domain": ".xiaohongshu.com"}],
        "origins": [],
        "surf_user_agent": "UA/2",
    }
    monkeypatch.setattr(
        surf.AuthHandler, "load_state", staticmethod(lambda site_name: state)
    )
    context = surf.AuthHandler.create_context_with_auth(
        _Browser(), "xiaohongshu", viewport={"width": 1280, "height": 800}
    )
    assert isinstance(context, _Context)
    # Playwright may only receive its documented storage_state keys.
    assert recorded["storage_state"] == {"cookies": state["cookies"], "origins": []}
    assert recorded["user_agent"] == "UA/2"


def test_login_launch_disables_automation_flags():
    # Xiaohongshu revokes a QR-code login that runs under navigator.webdriver.
    assert "--disable-blink-features=AutomationControlled" in surf._STEALTH_LAUNCH_ARGS
