"""Visual guard for an equation with text right after it, with no blank line.

The equation and the text are one paragraph, with one paragraph handrail. The
fixture also has an equation on its own, which has no paragraph handrail.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

from .conftest import move_mouse_away

RSM_READY = "() => window.__rsmShown === true"
FIXTURE = Path(__file__).parent / "fixtures" / "equation-paragraph.rsm"

# "mobile" is a narrow window with a mouse, and "phone" has touch.
WIDTHS = [("mobile", 375, 667), ("phone", 375, 667), ("desktop", 1280, 720)]


@pytest.mark.visual
class TestEquationParagraph:
    @pytest.mark.parametrize("hovered", [False, True], ids=["at-rest", "hovered"])
    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", WIDTHS)
    def test_text_right_after_an_equation(
        self,
        serve_rsm_html: callable,
        page: Page,
        assert_snapshot: callable,
        viewport_name: str,
        width: int,
        height: int,
        theme: str,
        hovered: bool,
    ) -> None:
        page.set_viewport_size({"width": width, "height": height})
        serve_rsm_html(FIXTURE.read_text(), dark_theme=theme == "dark")
        page.wait_for_function(RSM_READY, timeout=10_000)
        equation = page.locator("#eq-text mjx-container")
        if hovered and viewport_name == "phone":
            # A phone cannot hover. A tap shows the handrail there.
            equation.tap()
        elif hovered:
            equation.hover()
        else:
            move_mouse_away(page)
        # The handrail dots fade in.
        page.wait_for_timeout(400)
        # The handrails are left of the section, so the shot is of the page.
        assert_snapshot(page.screenshot())
