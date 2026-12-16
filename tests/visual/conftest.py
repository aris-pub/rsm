"""Pytest fixtures for visual regression tests."""

import http.server
import socketserver
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import rsm


# Override default threshold to tolerate sub-pixel rendering variance under parallel execution
@pytest.fixture
def assert_snapshot(pytestconfig: Any, request: Any, browser_name: str) -> Callable:
    """Override pytest-playwright-visual's assert_snapshot with higher threshold.

    Increases threshold from 0.1 to 0.2 to tolerate minor anti-aliasing and font hinting
    differences that occur under CPU contention during parallel test execution.
    """
    import os
    import shutil
    from io import BytesIO
    from pathlib import Path

    from PIL import Image
    from pixelmatch.contrib.PIL import pixelmatch

    test_name = str(Path(request.node.name))
    test_dir = str(Path(request.node.name)).split("[", 1)[0]

    def compare(
        img: bytes,
        *,
        threshold: float = 0.2,
        name=f"{test_name}.png",
        fail_fast=False,
        max_diff_pixels: int = 0,
    ) -> None:
        update_snapshot = pytestconfig.getoption("--update-snapshots")
        test_file_name = str(os.path.basename(Path(request.node.fspath))).strip(".py")
        filepath = (
            Path(request.node.fspath).parent.resolve()
            / "snapshots"
            / test_file_name
            / test_dir
        )
        filepath.mkdir(parents=True, exist_ok=True)
        file = filepath / name
        results_dir_name = (
            Path(request.node.fspath).parent.resolve() / "snapshot_tests_failures"
        )
        test_results_dir = results_dir_name / test_file_name / test_name
        if test_results_dir.exists():
            shutil.rmtree(test_results_dir)
        if update_snapshot:
            file.write_bytes(img)
            pytest.fail("--> Snapshots updated. Please review images")
        # A new or resized snapshot also lands in snapshot_tests_failures/, which CI
        # uploads, so the Linux baseline can be taken from the artifact.
        if not file.exists():
            file.write_bytes(img)
            test_results_dir.mkdir(parents=True, exist_ok=True)
            (test_results_dir / f"Actual_{name}").write_bytes(img)
            pytest.fail("--> New snapshot(s) created. Please review images")
        img_a = Image.open(BytesIO(img))
        img_b = Image.open(file)
        if img_a.size != img_b.size:
            test_results_dir.mkdir(parents=True, exist_ok=True)
            img_a.save(f"{test_results_dir}/Actual_{name}")
            img_b.save(f"{test_results_dir}/Expected_{name}")
            pytest.fail(f"--> Snapshot size changed: {img_b.size} -> {img_a.size}")
        img_diff = Image.new("RGBA", img_a.size)
        # fail_fast off so pixelmatch counts every differing pixel for the budget.
        # max_diff_pixels stays 0 by default (exact match), so most tests are
        # unchanged; callers opt into a small budget only where justified.
        mismatch = pixelmatch(
            img_a, img_b, img_diff, threshold=threshold, fail_fast=False
        )
        if mismatch <= max_diff_pixels:
            return
        else:
            test_results_dir.mkdir(parents=True, exist_ok=True)
            img_diff.save(f"{test_results_dir}/Diff_{name}")
            img_a.save(f"{test_results_dir}/Actual_{name}")
            img_b.save(f"{test_results_dir}/Expected_{name}")
            pytest.fail(
                f"--> Snapshots DO NOT match! {mismatch} px differ (budget {max_diff_pixels})"
            )

    return compare


# Viewport configurations aligned with BRAIID responsive breakpoints
# Mobile-first approach: 14px base below 1024px, 16px from 1024px
VIEWPORTS = [
    ("mobile", 375, 667),  # narrow desktop window: mouse, phone width (14px base)
    ("phone", 375, 667),  # a phone: touch and mobile viewport (see the page fixture)
    ("tablet", 768, 1024),  # iPad - tests sm breakpoint (14px base, wider side padding)
    (
        "desktop",
        1280,
        720,
    ),  # Standard desktop - tests lg breakpoint (16px base, 1024px+)
]


@pytest.fixture
def serve_rsm_html(page: Any, tmp_path: Path) -> Callable[[str, bool], Any]:
    """
    Fixture that serves RSM HTML to a Playwright page and returns the content element.

    Usage:
        def test_example(serve_rsm_html):
            fixture = Path("fixtures/example.rsm").read_text()
            serve_rsm_html(fixture)
            content.screenshot(path="test.png")

    Args:
        page: Playwright page fixture (injected by pytest-playwright)
        tmp_path: Pytest temporary path fixture

    Returns:
        Function that takes RSM source and optional dark_theme flag,
        returns the body element locator for screenshots
    """

    # Start HTTP server on random available port
    handler = http.server.SimpleHTTPRequestHandler

    def _serve(
        rsm_source: str,
        dark_theme: bool = False,
        image_dir: Path | None = None,
        sidebar: bool = False,
    ) -> Any:
        # Write RSM source to temp file
        rsm_file = tmp_path / "test.rsm"
        rsm_file.write_text(rsm_source, encoding="utf-8")

        # Build complete HTML using rsm.build()
        output_dir = tmp_path / "output"
        output_dir.mkdir(exist_ok=True)

        rsm.build(
            path=str(rsm_file),
            output_dir=str(output_dir),
            output_filename="test.html",
            write_output=True,
            handrails=True,
            standalone=False,
            strict=True,
            sidebar=sidebar,
        )

        # Copy extra asset files (e.g. images) into assets/, where the standard
        # build links them from, so the HTTP server can serve them
        if image_dir is not None:
            import shutil

            (output_dir / "assets").mkdir(exist_ok=True)
            for img in image_dir.iterdir():
                if img.suffix.lower() in {
                    ".png",
                    ".jpg",
                    ".jpeg",
                    ".gif",
                    ".svg",
                    ".webp",
                }:
                    shutil.copy(img, output_dir / "assets" / img.name)

        # Read the generated HTML file
        html_file = output_dir / "test.html"
        html_content = html_file.read_text()

        # Add dark theme class if requested. The build emits "<html lang=..
        # data-accent=..>", not a bare "<html>", so inject the class into the
        # real opening tag instead of matching "<html>" literally (rsm-si1).
        if dark_theme:
            html_content = html_content.replace("<html", '<html class="dark-theme"', 1)
            html_file.write_text(html_content)

        # A page asks for some 30 script files at once. A server that handles
        # one request at a time, with the default queue of 5, resets the
        # connections over that, and the page then runs with scripts missing.
        class ThreadedHTTPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
            allow_reuse_address = True
            daemon_threads = True
            request_queue_size = 128

        # Find available port
        with socketserver.TCPServer(("127.0.0.1", 0), handler) as s:
            port = s.server_address[1]

        # Serve the output directory without changing the process's working
        # directory, so requests made after the load (fonts fetched on hover)
        # are served from the same place.
        import functools

        server = ThreadedHTTPServer(
            ("127.0.0.1", port),
            functools.partial(handler, directory=str(output_dir)),
        )
        servers.append(server)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()

        # Navigate to the file using HTTP
        page.goto(f"http://127.0.0.1:{port}/test.html")

        # Wait for RSM JavaScript initialization to complete
        page.wait_for_function("() => window.__rsmShown === true", timeout=10000)

        # The page does not wait for the Google Fonts (rsm-duk2), so it can be
        # shown before they arrive. Wait until they have arrived and the math
        # drawn before them is drawn again, or the shot would use the fallback
        # fonts and math sized to them.
        page.wait_for_function("() => window.__rsmFontsArrived === true", timeout=15000)

        # Wait for fonts to fully load, including dynamically-injected @font-face
        # rules (e.g. MathJax's fonts). A single document.fonts.ready check is unreliable
        # here: if the CSS hasn't been parsed yet, status is trivially 'loaded'
        # because no font loads are pending. The double-ready pattern gives the
        # browser a tick to discover newly-injected @font-face rules.
        page.wait_for_function(
            """async () => {
            await document.fonts.ready;
            await new Promise(r => setTimeout(r, 100));
            await document.fonts.ready;
            return document.fonts.status === 'loaded';
        }""",
            timeout=15000,
        )

        # Wait for rendering (CSS transitions, layout reflow after font swap)
        page.wait_for_timeout(1500)

        # Return the body element for clean screenshots
        return page.locator("body")

    # The server stays up until the test ends: opening an aside or a pin can
    # fetch a font the first load did not need, and a stopped server leaves
    # that request, and document.fonts.ready, waiting forever.
    servers: list[socketserver.TCPServer] = []
    yield _serve
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def open_standalone(page: Any, tmp_path: Path) -> Callable[[str, bool], Any]:
    """Build RSM source as a standalone page and open it from file://, the way
    a reader opens a downloaded page. Returns the body element."""

    def _open(rsm_source: str, dark_theme: bool = False) -> Any:
        rsm_file = tmp_path / "standalone.rsm"
        rsm_file.write_text(rsm_source, encoding="utf-8")
        html = rsm.build(
            path=str(rsm_file),
            handrails=True,
            lint=False,
            standalone=True,
            strict=True,
        )
        if dark_theme:
            html = html.replace("<html", '<html class="dark-theme"', 1)
        html_file = tmp_path / "standalone.html"
        html_file.write_text(html, encoding="utf-8")
        page.goto(html_file.as_uri())
        page.wait_for_function("() => window.__rsmShown === true", timeout=10000)
        page.wait_for_function(
            """async () => {
            await document.fonts.ready;
            await new Promise(r => setTimeout(r, 100));
            await document.fonts.ready;
            return document.fonts.status === 'loaded';
        }""",
            timeout=15000,
        )
        page.wait_for_timeout(1500)
        return page.locator("body")

    return _open


def pytest_collection_modifyitems(config: Any, items: list[Any]) -> None:
    """Group desktop tests to reduce CPU contention during parallel execution.

    Desktop tests have 16+ MathJax formulas and render significantly more content,
    causing CPU contention when run in parallel with 8 workers. By grouping them,
    pytest-xdist ensures they run on dedicated workers with less competition.
    """
    for item in items:
        if "desktop-1280-720" in item.nodeid:
            item.add_marker(pytest.mark.xdist_group(name="desktop_only"))


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict[str, Any]) -> dict[str, Any]:
    """Configure browser context for consistent visual testing."""
    return {
        **browser_context_args,
        "viewport": {"width": 1280, "height": 720},
        "device_scale_factor": 1,
    }


def _is_phone_run(request: Any) -> bool:
    callspec = getattr(request.node, "callspec", None)
    if callspec is None:
        return False
    return any(
        isinstance(v, str) and v.startswith("phone") for v in callspec.params.values()
    )


@pytest.fixture
def page(
    context: Any, browser: Any, browser_context_args: dict[str, Any], request: Any
) -> Any:
    """A phone run gets a touch, mobile-viewport context. A narrow desktop window
    never applies the touch-only rules ((hover: none) and (pointer: coarse)), so
    phone-width runs without this never showed what a phone shows."""
    if not _is_phone_run(request):
        p = context.new_page()
        yield p
        p.close()
        return
    ctx = browser.new_context(
        **{**browser_context_args, "is_mobile": True, "has_touch": True}
    )
    p = ctx.new_page()
    yield p
    ctx.close()


def move_mouse_away(page: Any, x: float = 0, y: float = 0) -> None:
    """Move the mouse out of the picture. A phone run has no mouse, since a
    mouse takes the page out of the touch set (touch.js)."""
    if not page.evaluate("() => document.documentElement.classList.contains('touch')"):
        page.mouse.move(x, y)
