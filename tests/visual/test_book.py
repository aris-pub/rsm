"""Visual guard for Book, the second design system (rsm-orhf).

The fixture sets :theme: book. A handful of states: the top of the paper, a
lemma with its proof, and the contents with the graph on, on a desktop and a
phone, in light and dark. Baselines are generated on Linux CI.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"
FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE = FIXTURES / "book.rsm"

VIEWPORTS = [("phone", 390, 844), ("desktop", 1440, 900)]


def _load(serve_rsm_html, page: Page, width: int, height: int, theme: str) -> None:
    page.set_viewport_size({"width": width, "height": height})
    serve_rsm_html(
        FIXTURE.read_text(), dark_theme=theme == "dark", image_dir=FIXTURES, sidebar=True
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(
        content="main.manuscriptwrapper { transition: none !important; }"
    )
    page.mouse.move(0, 0)


def _settle(page: Page) -> None:
    page.evaluate(
        """async () => {
            await document.fonts.ready;
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        }"""
    )
    page.wait_for_timeout(300)


@pytest.mark.visual
class TestBook:
    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", VIEWPORTS)
    def test_top_of_the_paper(
        self, serve_rsm_html, page: Page, assert_snapshot, viewport_name, width, height, theme
    ) -> None:
        """Title, authors with their details, abstract and contents."""
        _load(serve_rsm_html, page, width, height, theme)
        page.evaluate("() => scrollTo(0, 0)")
        _settle(page)
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", VIEWPORTS)
    def test_lemma_and_proof(
        self, serve_rsm_html, page: Page, assert_snapshot, viewport_name, width, height, theme
    ) -> None:
        """Labels on a hairline, step numbers leading their steps, the closing
        rules, and the sketch with no closing mark."""
        _load(serve_rsm_html, page, width, height, theme)
        page.evaluate(
            "() => { document.querySelector('#lem-bound').scrollIntoView(); scrollBy(0, -40); }"
        )
        _settle(page)
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize("viewport_name,width,height", VIEWPORTS)
    def test_contents_with_the_graph(
        self, serve_rsm_html, page: Page, assert_snapshot, viewport_name, width, height
    ) -> None:
        """The Graph switch on: the graph beside the list, or under it on a
        phone."""
        _load(serve_rsm_html, page, width, height, "light")
        page.locator("nav.toc .toc-graph-toggle").click()
        page.mouse.move(0, 0)
        _settle(page)
        assert_snapshot(page.locator("nav.toc").screenshot(animations="disabled"))

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_citations_notes_and_bibliography(
        self, serve_rsm_html, page: Page, assert_snapshot, theme
    ) -> None:
        """Citation plates, footnote circles, the notes list and the
        bibliography numerals."""
        _load(serve_rsm_html, page, 1440, 900, theme)
        page.evaluate("() => scrollTo(0, document.body.scrollHeight)")
        _settle(page)
        assert_snapshot(page.screenshot(animations="disabled"))
