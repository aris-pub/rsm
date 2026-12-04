"""axe checks for a Book page (rsm-orhf), in light and dark."""

from pathlib import Path

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Page

FIXTURE = Path(__file__).parents[1] / "visual" / "fixtures" / "book.rsm"
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]


def _assert_clean(results):
    violations = results.response["violations"]
    assert violations == [], "\n".join(
        f"{v['id']}: {[n['target'] for n in v['nodes']]}" for v in violations
    )


@pytest.mark.accessibility
@pytest.mark.parametrize("dark_theme", [False, True])
@pytest.mark.parametrize("width", [390, 1440])
def test_book_page_passes_axe(serve_rsm_a11y, page: Page, dark_theme: bool, width: int):
    page.set_viewport_size({"width": width, "height": 900})
    page = serve_rsm_a11y(FIXTURE.read_text(), dark_theme, sidebar=True)
    assert page.evaluate("document.documentElement.dataset.theme") == "book"
    _assert_clean(Axe().run(page, options={"runOnly": {"type": "tag", "values": TAGS}}))


@pytest.mark.accessibility
@pytest.mark.parametrize("dark_theme", [False, True])
def test_book_graph_switch_passes_axe(serve_rsm_a11y, page: Page, dark_theme: bool):
    page.set_viewport_size({"width": 1440, "height": 900})
    page = serve_rsm_a11y(FIXTURE.read_text(), dark_theme)
    page.locator("nav.toc .toc-graph-toggle").click()
    _assert_clean(Axe().run(page, options={"runOnly": {"type": "tag", "values": TAGS}}))
