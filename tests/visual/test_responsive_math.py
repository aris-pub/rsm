"""Visual guard for responsive display math (rsm-cwm).

A display equation that does not fit its room moves its number under it,
then shrinks, never below 80%, then scrolls with a soft shadow on each side
where it continues. A calc row does the same with its reason mark (and, on the
first row, the calc's number), and a calc shrinks as a whole. The same rules
apply in tooltips and pins.

Each shot is clipped to the element it guards. At 1280 most of these equations
fit, so those shots guard the resting layout. The fixture is shared with
tests/interactive/test_responsive_math.py.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"
FIXTURE = Path(__file__).parents[1] / "interactive" / "fixtures" / "responsive-math.rsm"

WIDTHS = [("mobile", 375, 667), ("desktop", 1280, 720)]

# What each equation in the fixture shows at 375px.
EQUATIONS = [
    pytest.param("#eq-short", None, id="fits"),
    pytest.param("#eq-under", None, id="number-under"),
    pytest.param("#eq-shrink", None, id="shrunk"),
    pytest.param("#eq-wide", None, id="floor-scrolls"),
    pytest.param("#eq-wide", "middle", id="floor-scrolled-to-middle"),
]

CALC = "#calc-two"
MOVED_ROW = f"{CALC} > .hr-content-zone > .step >> nth=1"


def _load(serve_rsm_html, page: Page, width: int, height: int, theme: str) -> None:
    page.set_viewport_size({"width": width, "height": height})
    serve_rsm_html(FIXTURE.read_text(), dark_theme=theme == "dark", sidebar=True)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.mouse.move(0, 0)


def _settle(page: Page) -> None:
    """Wait for any math render and two drawn frames, so a shot never catches an
    equation between its measurement and its new layout."""
    page.evaluate(
        """async () => {
            await Promise.race([window.rsm.mathIdle(), new Promise(r => setTimeout(r, 5000))]);
            await document.fonts.ready;
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        }"""
    )
    page.wait_for_timeout(300)


def _shot(page: Page, selector: str) -> bytes:
    element = page.locator(selector).last
    element.scroll_into_view_if_needed()
    _settle(page)
    return element.screenshot(animations="disabled")


def _hover_ref(page: Page, href: str) -> None:
    ref = page.locator(f'.manuscript a.reference[href="{href}"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    page.wait_for_selector(".tooltipster-base", state="visible", timeout=3000)
    _settle(page)


@pytest.mark.visual
class TestResponsiveMath:
    @pytest.mark.parametrize("selector,scroll", EQUATIONS)
    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", WIDTHS)
    def test_equation(
        self,
        serve_rsm_html: callable,
        page: Page,
        assert_snapshot: callable,
        viewport_name: str,
        width: int,
        height: int,
        theme: str,
        selector: str,
        scroll: str | None,
    ) -> None:
        _load(serve_rsm_html, page, width, height, theme)
        if scroll == "middle":
            page.locator(f"{selector} > .hr-content-zone").evaluate(
                "z => { z.scrollLeft = (z.scrollWidth - z.clientWidth) / 2; }"
            )
        assert_snapshot(_shot(page, selector))

    @pytest.mark.parametrize("state", ["reason-closed", "reason-open", "row-focused"])
    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", WIDTHS)
    def test_calc(
        self,
        serve_rsm_html: callable,
        page: Page,
        assert_snapshot: callable,
        viewport_name: str,
        width: int,
        height: int,
        theme: str,
        state: str,
    ) -> None:
        _load(serve_rsm_html, page, width, height, theme)
        row = page.locator(MOVED_ROW)
        row.scroll_into_view_if_needed()
        if state == "reason-open":
            row.locator(":scope > .hr-info-zone .hr-collapse").click()
            page.mouse.move(0, 0)
            page.evaluate(
                "() => document.activeElement && document.activeElement.blur()"
            )
        elif state == "row-focused":
            row.focus()
        assert_snapshot(_shot(page, CALC))

    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", WIDTHS)
    def test_tooltip(
        self,
        serve_rsm_html: callable,
        page: Page,
        assert_snapshot: callable,
        viewport_name: str,
        width: int,
        height: int,
        theme: str,
    ) -> None:
        _load(serve_rsm_html, page, width, height, theme)
        _hover_ref(page, "#eq-wide")
        assert_snapshot(
            page.locator(".tooltipster-base").last.screenshot(animations="disabled")
        )

    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", WIDTHS)
    def test_pinned_calc(
        self,
        serve_rsm_html: callable,
        page: Page,
        assert_snapshot: callable,
        viewport_name: str,
        width: int,
        height: int,
        theme: str,
    ) -> None:
        _load(serve_rsm_html, page, width, height, theme)
        page.evaluate("() => localStorage.clear()")
        _hover_ref(page, "#calc-wide")
        page.locator(
            '.tooltipster-base .ref-pin[data-pin-target="#calc-wide"]'
        ).last.click()
        pin = '.rail-pinned-body > [data-pin-target="#calc-wide"]'
        page.wait_for_selector(pin, state="visible", timeout=3000)
        page.mouse.move(0, 0)
        assert_snapshot(_shot(page, pin))
