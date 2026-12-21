"""Visual regression tests for the Map view of the sidebar's Contents card.

The map of a long paper (fixtures/map-long.rsm, 12 sections, 53 subsections
and 49 figures) on a phone, in the wide panel of a wide window and in the
normal panel of a narrower one, with a highlight dot, in both themes.
Behaviour is covered by tests/interactive/test_map_view.py.

Baselines are generated on the Linux CI runner (see tests/visual/README.md).
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

FIXTURE = Path(__file__).parent / "fixtures" / "map-long.rsm"
IMAGES = Path(__file__).parent / "fixtures"
RSM_READY = "() => window.__rsmShown === true && window.__rsmInitialized === true"
SIZES = {
    "phone": {"width": 412, "height": 915},
    "wide": {"width": 1920, "height": 1000},
    "narrow": {"width": 1100, "height": 800},
}


def _open_map(serve_rsm_html, page: Page, size: str, theme: str) -> None:
    page.set_viewport_size(SIZES[size])
    page.emulate_media(reduced_motion="reduce")
    serve_rsm_html(
        FIXTURE.read_text(), dark_theme=theme == "dark", image_dir=IMAGES, sidebar=True
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(content="* { transition: none !important; }")
    page.evaluate(
        """() => {
        const ps = [...document.querySelectorAll('.manuscript p')]
            .filter((p) => p.getClientRects().length);
        ps[Math.floor(ps.length * 0.47)].setAttribute('data-minimap-mark', 'yellow');
        ps[Math.floor(ps.length * 0.5)].setAttribute('data-minimap-mark', 'pink');
        window.scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * 0.45);
    }"""
    )
    page.wait_for_timeout(300)
    view = "document" if size == "phone" else "contents"
    btn = page.locator(f'.rail-strip-btn[data-view="{view}"]')
    map_btn = page.locator('.rail-toc-switch .toc-switch-btn[data-toc-view="map"]')
    if size == "phone":
        btn.tap()
        page.wait_for_selector(".proof-rail.open")
        map_btn.tap()
    else:
        btn.click()
        page.wait_for_selector(".proof-rail.open")
        map_btn.click()
    page.wait_for_selector(".rsm-map-col .rsm-map-row")
    page.wait_for_function("() => document.querySelectorAll('.rsm-map-dot').length === 2")
    page.mouse.move(SIZES[size]["width"] / 2, SIZES[size]["height"] / 2)
    page.wait_for_timeout(500)


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", ["phone"])
def test_map_on_a_phone(serve_rsm_html, page: Page, assert_snapshot, size, theme):
    _open_map(serve_rsm_html, page, size, theme)
    assert_snapshot(page.screenshot(animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", ["wide", "narrow"])
def test_map_on_a_computer(serve_rsm_html, page: Page, assert_snapshot, size, theme):
    _open_map(serve_rsm_html, page, size, theme)
    assert_snapshot(page.screenshot(animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", ["wide"])
def test_map_on_the_next_columns(
    serve_rsm_html, page: Page, assert_snapshot, size, theme
):
    _open_map(serve_rsm_html, page, size, theme)
    page.locator(".rsm-map-pager button").last.click()
    page.wait_for_timeout(500)
    box = page.locator(".proof-rail").bounding_box()
    assert_snapshot(page.screenshot(clip=box, animations="disabled"))
