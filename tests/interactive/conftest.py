"""Pytest fixtures for interactive behavior tests.

These tests drive a real browser (via Playwright) against a running static
file server to verify JS behavior: toasts, tooltips, clipboard, and iframe contexts.
"""

import contextlib
import functools
import http.server
import os
import threading
from pathlib import Path
from typing import Any

import pytest

import rsm

# The reader sets __rsmShown when the page is shown, and __rsmInitialized once
# the key and click handlers are set up. The pre-paint script shows the page
# after 3 s even if onload.js has not finished, so on a busy machine the page
# can be shown before the handlers exist. A test that only checks the page
# before it is ready waits for __rsmShown alone.
RSM_READY = "() => window.__rsmShown === true && window.__rsmInitialized === true"


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    # The default of 5 is too small: Chromium opens many connections at once
    # for a page's scripts and styles, and the ones that overflow wait for a
    # TCP retry, so the page loads seconds late and tests time out.
    request_queue_size = 128


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@contextlib.contextmanager
def _chdir(path: Path):
    # contextlib.chdir needs Python 3.11 and the project supports 3.10.
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


def _write_iframe_hosts(serve_dir: Path) -> None:
    """Write host pages that embed basic.html in an iframe."""
    # Mirrors the RSM Sphinx docs: sandbox="allow-scripts allow-same-origin"
    (serve_dir / "iframe-sandboxed.html").write_text(
        '<!DOCTYPE html><html><body style="margin:0">'
        '<iframe id="rsm-frame" src="basic.html"'
        ' sandbox="allow-scripts allow-same-origin"'
        ' style="width:100%;height:100vh;border:none;"></iframe>'
        "</body></html>"
    )
    # Mirrors Press: no sandbox attribute
    (serve_dir / "iframe-unsandboxed.html").write_text(
        '<!DOCTYPE html><html><body style="margin:0">'
        '<iframe id="rsm-frame" src="basic.html"'
        ' style="width:100%;height:100vh;border:none;"></iframe>'
        "</body></html>"
    )


# Fixtures built with the reader sidebar (`rsm build --sidebar`).
SIDEBAR_FIXTURES = {
    "wide-math-in-paragraph",
    "sidebar",
    "sidebar_figure",
    "sidebar_long",
    "sidebar_state_nested",
    "collapsed",
    "deplens",
    "reorder",
    "minimap",
    "margin_captions",
    "wide_tables",
    "asides",
    "shareview_long",
    "widget_preview",
    "video_preview",
    "calc_preview",
    "rawhtml",
    "toc_switch_sidebar",
    "pin_targets",
    "responsive-math",
    "tabs",
    "look_and_feel",
    "nested_blocks",
    "pinned_wide",
    "nested_menus",
    "pin_nested",
    "map_long",
    "contents_views",
}

# Fixtures whose :figure: assets must be read at build time. Asset paths resolve
# from the working directory, so these build from inside the fixtures folder.
ASSET_FIXTURES = {"minimap", "map_long", "contents_views"}


@pytest.fixture(scope="session")
def interactive_server(tmp_path_factory: Any):
    """Build RSM fixtures, start rsm serve, yield base URL, tear down on exit."""
    serve_dir = tmp_path_factory.mktemp("interactive")

    fixtures_dir = Path(__file__).parent / "fixtures"
    for rsm_file in sorted(fixtures_dir.glob("*.rsm")):
        cwd = fixtures_dir if rsm_file.stem in ASSET_FIXTURES else Path.cwd()
        with _chdir(cwd):
            rsm.build(
                path=str(rsm_file),
                output_dir=str(serve_dir),
                output_filename=rsm_file.stem + ".html",
                write_output=True,
                handrails=True,
                standalone=False,
                strict=True,
                sidebar=rsm_file.stem in SIDEBAR_FIXTURES,
            )

    # Copy image assets so figures can render. Most fixtures build from the
    # repo root, where their media is not found, so it goes into assets/ here,
    # where the standard build links it from.
    import shutil

    (serve_dir / "assets").mkdir(exist_ok=True)
    for img in fixtures_dir.iterdir():
        if img.suffix.lower() in {
            ".png",
            ".jpg",
            ".jpeg",
            ".gif",
            ".svg",
            ".webp",
            ".webm",
            ".mp4",
        }:
            shutil.copy(img, serve_dir / "assets" / img.name)

    _write_iframe_hosts(serve_dir)

    # A plain static server, not `rsm serve`: livereload reloads every
    # connected page once about 3 seconds after it starts, which interrupts
    # whichever test is loading a page at that moment.
    handler = functools.partial(_QuietHandler, directory=str(serve_dir))
    httpd = _Server(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture
def folder_build(tmp_path: Path):
    """Build RSM as a folder build in tmp_path, served over HTTP, for a test
    that needs its own document but is not about the standalone build. Call it
    with the files to copy next to the source (videos, images) and the
    arguments for rsm.build, and it returns the page's URL."""
    servers: list[_Server] = []

    def _build(*, name: str = "page", files: tuple = (), **kwargs: Any) -> str:
        import shutil

        for f in files:
            shutil.copy(f, tmp_path / Path(f).name)
        kwargs.setdefault("sidebar", False)
        # Asset paths resolve from the working directory.
        with _chdir(tmp_path):
            rsm.build(
                output_dir=str(tmp_path),
                output_filename=f"{name}.html",
                write_output=True,
                **{"handrails": True, "lint": False, **kwargs},
            )
        if not servers:
            handler = functools.partial(_QuietHandler, directory=str(tmp_path))
            servers.append(_Server(("127.0.0.1", 0), handler))
            threading.Thread(target=servers[0].serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{servers[0].server_address[1]}/{name}.html"

    yield _build
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict[str, Any]) -> dict[str, Any]:
    """Grant clipboard permissions so clipboard tests work outside sandboxed iframes."""
    return {
        **browser_context_args,
        "permissions": ["clipboard-read", "clipboard-write"],
    }
