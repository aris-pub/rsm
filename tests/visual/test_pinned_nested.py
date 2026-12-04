"""Visual guard for a pinned theorem with nested blocks on a phone (rsm-fbgw).

A pin has no menu dots, neither on the pinned block nor on the blocks nested in
it, so the handrail lines of the theorem and its paragraphs and equation are
not broken by dots. The shot is clipped to the pin. The fixture is shared with
tests/interactive/test_pin_dots.py, where the behaviour is tested.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"
FIXTURE = Path(__file__).parents[1] / "interactive" / "fixtures" / "pin_nested.rsm"


def _settle(page: Page) -> None:
    """Wait for any math render and two drawn frames."""
    page.evaluate(
        """async () => {
            await Promise.race([window.rsm.mathIdle(), new Promise(r => setTimeout(r, 5000))]);
            await document.fonts.ready;
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        }"""
    )
    page.wait_for_timeout(300)


@pytest.mark.visual
class TestPinnedNested:
    # The "phone" id gives the test a touch context (tests/visual/conftest.py).
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    @pytest.mark.parametrize("viewport", ["phone-375"])
    def test_pinned_theorem(
        self,
        serve_rsm_html: callable,
        page: Page,
        assert_snapshot: callable,
        viewport: str,
        dark: bool,
    ) -> None:
        page.set_viewport_size({"width": 375, "height": 667})
        serve_rsm_html(FIXTURE.read_text(), dark_theme=dark, sidebar=True)
        page.wait_for_function(RSM_READY, timeout=10_000)
        assert page.evaluate("document.documentElement.classList.contains('touch')")
        page.evaluate(
            "async () => { const t = await import('/static/tooltips.js');"
            " t.pinTarget('#thm-a'); }"
        )
        pin = page.locator('.rail-pinned-body > [data-pin-target="#thm-a"]')
        pin.wait_for(state="visible", timeout=3000)
        _settle(page)
        assert_snapshot(pin.screenshot(animations="disabled"))
