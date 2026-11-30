"""Handrail layout comes from braiid.css, not from scripts (rsm-657).

The zones of an offset handrail (border, spacer, info) take their height from
CSS, so no script sets an inline height on them, and a pinned copy of a block
gets zones as tall as the copy, not as tall as the block in the text.
"""

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"
PINS = ".rail-pinned-body > [data-pin-target]"

ZONES = ":scope > :is(.hr-border-zone, .hr-spacer-zone, .hr-info-zone)"

_ZONE_HEIGHTS = """(root) => {
    const out = [];
    for (const hr of root.querySelectorAll('.hr.hr-offset')) {
        const box = hr.getBoundingClientRect();
        for (const z of hr.querySelectorAll('%s')) {
            if (getComputedStyle(z).display === 'none') continue;
            out.push({hr: hr.className, zone: z.className, inline: z.style.height,
                      zoneH: z.getBoundingClientRect().height, hrH: box.height});
        }
    }
    return out;
}""" % ZONES


def _load(page: Page, server: str, name: str, width: int = 1400) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{server}/{name}.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.goto(f"{server}/{name}.html", wait_until="load")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(300)


def _zones(page: Page, root: str = "document") -> list[dict]:
    if root == "document":
        return page.evaluate(f"() => ({_ZONE_HEIGHTS})(document)")
    return page.locator(root).evaluate(_ZONE_HEIGHTS)


class TestOffsetHandrailZones:
    def test_no_inline_height_after_load(self, page: Page, interactive_server: str):
        _load(page, interactive_server, "nested_steps")
        zones = _zones(page)
        assert zones
        assert [z for z in zones if z["inline"]] == []

    @pytest.mark.parametrize("width", [1400, 800])
    def test_zones_are_as_tall_as_their_block(
        self, page: Page, interactive_server: str, width
    ):
        _load(page, interactive_server, "nested_steps", width=1400)
        # A narrower window rewraps the text, so the blocks change height after
        # the page has loaded.
        page.set_viewport_size({"width": width, "height": 900})
        page.wait_for_timeout(300)
        zones = _zones(page)
        assert zones
        bad = [z for z in zones if abs(z["zoneH"] - z["hrH"]) > 0.02]
        assert bad == []

    def test_pinned_copy_zones_fit_the_copy(self, page: Page, interactive_server: str):
        _load(page, interactive_server, "sidebar")
        ref = page.locator('.manuscript a.reference[href="#st-1"]').first
        ref.scroll_into_view_if_needed()
        ref.hover()
        pin = page.locator('.tooltipster-base .ref-pin[data-pin-target="#st-1"]').last
        expect(pin).to_be_visible(timeout=3000)
        pin.click()
        expect(page.locator(f'{PINS}[data-pin-target="#st-1"]')).to_have_count(1)
        page.wait_for_timeout(400)
        zones = _zones(page, ".rail-pinned-body")
        assert zones
        assert [z for z in zones if z["inline"]] == []
        bad = [z for z in zones if abs(z["zoneH"] - z["hrH"]) > 0.02]
        assert bad == []
