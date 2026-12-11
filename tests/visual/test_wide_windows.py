"""Visual guard for wide windows (rsm-0oyf).

The top of a page with an aside and a figure caption in the margin column, at
1920, 2560 and 3440px, in BRAIID and in Book. The margin column and the open
panel are at most as wide as the side limit and stay next to the text, and the closed strip
is at the open panel's left edge. Each shot is of the window, not of the
whole page. Baselines are generated on Linux CI. The fixture is shared with
tests/interactive/test_margin_wide_windows.py, which measures the same page.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"
FIXTURES = Path(__file__).parent / "fixtures"
BRAIID_SRC = (FIXTURES / "wide-windows.rsm").read_text()
_TITLE, _REST = BRAIID_SRC.split("\n", 1)
BOOK_SRC = f"{_TITLE}\n\n:config: {{\n  :theme: book\n}}\n::\n{_REST}"
SOURCES = {"braiid": BRAIID_SRC, "book": BOOK_SRC}

WIDTHS = [("wide-1920", 1920), ("wide-2560", 2560), ("wide-3440", 3440)]


@pytest.mark.visual
class TestWideWindows:
    @pytest.mark.parametrize("name,width", WIDTHS)
    @pytest.mark.parametrize("design", ["braiid", "book"])
    def test_margin_column_at_rest(
        self, serve_rsm_html, page: Page, assert_snapshot, design, name, width
    ) -> None:
        """The aside and the caption are next to the text, as wide as the side limit, with
        empty room between them and the window's right edge."""
        page.set_viewport_size({"width": width, "height": 900})
        serve_rsm_html(SOURCES[design], image_dir=FIXTURES, sidebar=True)
        page.wait_for_function(RSM_READY, timeout=10_000)
        page.mouse.move(1, 1)
        page.evaluate(
            """async () => {
                scrollTo(0, 0);
                await document.fonts.ready;
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            }"""
        )
        page.wait_for_timeout(300)
        in_margin = page.evaluate(
            """() => ['#bip', 'figure#fig-a > figcaption'].map((s) =>
                document.querySelector(s).classList.contains('rsm-margin-item'))"""
        )
        assert in_margin == [True, True]
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize("name,width", WIDTHS)
    @pytest.mark.parametrize("design", ["braiid", "book"])
    def test_panel_open(
        self, serve_rsm_html, page: Page, assert_snapshot, design, name, width
    ) -> None:
        """The Contents view is open: the panel is next to the text, as wide
        as the side limit, with empty room between it and the window's left
        edge."""
        page.set_viewport_size({"width": width, "height": 900})
        serve_rsm_html(SOURCES[design], image_dir=FIXTURES, sidebar=True)
        page.wait_for_function(RSM_READY, timeout=10_000)
        page.click('.rail-strip-btn[data-view="contents"]')
        page.wait_for_selector(".proof-rail.open", timeout=5_000)
        page.mouse.move(1, 1)
        page.evaluate(
            """async () => {
                scrollTo(0, 0);
                await document.fonts.ready;
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            }"""
        )
        page.wait_for_timeout(500)
        assert_snapshot(page.screenshot(animations="disabled"))
