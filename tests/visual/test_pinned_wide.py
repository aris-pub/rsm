"""Visual guard for a wide equation and a wide table in the Pinned view
(rsm-gfds).

A pinned equation that does not fit the pin shrinks, never below 80%, and a box
that still does not fit scrolls, as in the text. A pinned equation stays left
of the column of the pin's Unpin and Go to icons. Each shot is clipped to the
pin. The tooltip of a wide table on a phone fits the screen (rsm-hug1). The
fixture is shared with tests/interactive/test_pin_wide.py and
tests/interactive/test_tooltip_wide.py, where the behaviour is tested.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"
FIXTURE = Path(__file__).parents[1] / "interactive" / "fixtures" / "pinned_wide.rsm"

WIDTHS = [("mobile", 375, 667), ("desktop", 1400, 900)]


def _settle(page: Page) -> None:
    """Wait for any math render and two drawn frames, so a shot never catches a
    pin between its measurement and its new layout."""
    page.evaluate(
        """async () => {
            await Promise.race([window.rsm.mathIdle(), new Promise(r => setTimeout(r, 5000))]);
            await document.fonts.ready;
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        }"""
    )
    page.wait_for_timeout(300)


@pytest.mark.visual
class TestPinnedWide:
    # eq-shrink fits in the text on a desktop and shrinks to fit a pin. eq-wide
    # stops at 80% and scrolls. tab-fit fits in the text on a desktop and
    # scrolls in a pin. No equation reaches into the column of the pin's icons.
    @pytest.mark.parametrize("href", ["#eq-shrink", "#eq-wide", "#tab-fit"])
    @pytest.mark.parametrize("viewport_name,width,height", WIDTHS)
    def test_pinned(
        self,
        serve_rsm_html: callable,
        page: Page,
        assert_snapshot: callable,
        viewport_name: str,
        width: int,
        height: int,
        href: str,
    ) -> None:
        page.set_viewport_size({"width": width, "height": height})
        serve_rsm_html(FIXTURE.read_text(), sidebar=True)
        page.wait_for_function(RSM_READY, timeout=10_000)
        page.evaluate("() => localStorage.clear()")
        page.evaluate(
            "async (href) => { const t = await import('/static/tooltips.js');"
            " t.pinTarget(href); }",
            href,
        )
        pin = page.locator(f'.rail-pinned-body > [data-pin-target="{href}"]')
        pin.wait_for(state="visible", timeout=3000)
        page.mouse.move(0, 0)
        _settle(page)
        assert_snapshot(pin.screenshot(animations="disabled"))


@pytest.mark.visual
class TestWideTooltip:
    # The tooltip of a wide table on a phone fits the screen, its pin button is
    # on screen, and the table scrolls inside it (rsm-hug1). The shot is the
    # whole screen, so a page made wider by the tooltip would show.
    @pytest.mark.parametrize("scheme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name", ["phone"])
    def test_wide_table_tooltip(
        self,
        serve_rsm_html: callable,
        page: Page,
        assert_snapshot: callable,
        viewport_name: str,
        scheme: str,
    ) -> None:
        page.set_viewport_size({"width": 375, "height": 667})
        page.emulate_media(color_scheme=scheme)
        serve_rsm_html(FIXTURE.read_text(), sidebar=True)
        page.wait_for_function(RSM_READY, timeout=10_000)
        page.evaluate("() => localStorage.clear()")
        link = page.locator('.manuscript a.reference[href="#tab-wide"]')
        link.scroll_into_view_if_needed()
        link.tap()
        page.locator('.tooltipster-base .ref-pin[data-pin-target="#tab-wide"]').wait_for(
            state="visible", timeout=3000
        )
        _settle(page)
        assert_snapshot(page.screenshot(animations="disabled"))
