"""Visual guard for responsive display math (rsm-cwm).

A display equation that does not fit its room moves its number under it,
then shrinks, never below 80%, then scrolls with a soft shadow on each side
where it continues. A calc row does the same with its reason mark (and, on the
first row, the calc's number), and a calc shrinks as a whole. The same rules
apply in tooltips and pins.

Each shot is clipped to the element it guards. The rules apply at every width,
so the fixture has each state twice: once sized for the 375px column and once
for the wider 1280px column, and each test picks the one for its width. The
fixture is shared with tests/interactive/test_responsive_math.py.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"
FIXTURE = Path(__file__).parents[1] / "interactive" / "fixtures" / "responsive-math.rsm"

WIDTHS = [("mobile", 375, 667), ("desktop", 1280, 720)]

# The equation that shows each state, by the width of the viewport.
EQUATIONS = [
    pytest.param({"mobile": "#eq-short", "desktop": "#eq-short"}, None, id="fits"),
    pytest.param(
        {"mobile": "#eq-under", "desktop": "#eq-under-desktop"}, None, id="number-under"
    ),
    pytest.param(
        {"mobile": "#eq-shrink", "desktop": "#eq-shrink-desktop"}, None, id="shrunk"
    ),
    pytest.param(
        {"mobile": "#eq-wide", "desktop": "#eq-wide-desktop"}, None, id="floor-scrolls"
    ),
    pytest.param(
        {"mobile": "#eq-wide", "desktop": "#eq-wide-desktop"},
        "middle",
        id="floor-scrolled-to-middle",
    ),
]

# A calc whose first two rows do not fit beside their marks, by width.
CALCS = {"mobile": "#calc-two", "desktop": "#calc-two-desktop"}
# Shrunk in a tooltip at both widths: the tooltip is narrower than the column.
TOOLTIP_REF = "#eq-shrink"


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
    @pytest.mark.parametrize("selectors,scroll", EQUATIONS)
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
        selectors: dict,
        scroll: str | None,
    ) -> None:
        selector = selectors[viewport_name]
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
        calc = CALCS[viewport_name]
        _load(serve_rsm_html, page, width, height, theme)
        row = page.locator(f"{calc} > .hr-content-zone > .step").nth(1)
        row.scroll_into_view_if_needed()
        if state == "reason-open":
            row.locator(":scope > .hr-info-zone .hr-collapse").click()
            page.mouse.move(0, 0)
            page.evaluate(
                "() => document.activeElement && document.activeElement.blur()"
            )
        elif state == "row-focused":
            row.focus()
        assert_snapshot(_shot(page, calc))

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
        _hover_ref(page, TOOLTIP_REF)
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
