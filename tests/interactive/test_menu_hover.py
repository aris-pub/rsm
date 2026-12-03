"""Test that the handrail menu stays open while the mouse is inside it."""

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"


class TestMenuStaysOpenOnHover:
    def test_menu_stays_open_when_moving_between_items(
        self, page: Page, interactive_server: str
    ):
        page.goto(f"{interactive_server}/basic.html")
        page.wait_for_function(RSM_READY, timeout=10_000)

        # Open the menu
        dots = page.locator(".hr:not(.hr-hidden) .hr-border-dots").first
        dots.click()

        menu = page.locator("#hr-menu-singleton .hr-menu")
        expect(menu).to_be_visible()

        # Get bounding boxes of two different menu items
        items = page.locator("#hr-menu-singleton .hr-menu-item:visible")
        assert items.count() >= 2, "Need at least two visible menu items"

        box0 = items.nth(0).bounding_box()
        box1 = items.nth(1).bounding_box()

        # Move mouse from center of first item to center of second item
        # using small steps so the browser fires real mouseleave/mouseenter
        page.mouse.move(
            box0["x"] + box0["width"] / 2,
            box0["y"] + box0["height"] / 2,
        )
        page.mouse.move(
            box1["x"] + box1["width"] / 2,
            box1["y"] + box1["height"] / 2,
            steps=10,
        )

        # Menu must still be visible
        expect(menu).to_be_visible()


class TestSwitchingMenus:
    """Clicking another block's dots moves the menu to that block (rsm-3edu)."""

    # A click sent by script, because a real pointer may leave the open menu on
    # its way to the other dots, and that closes the menu. A tap never does.
    CLICK_NTH = """(n) => {
      const dots = [...document.querySelectorAll(
        '.manuscript .hr:not(.hr-hidden) > .hr-border-zone .hr-border-dots')];
      dots[n].click();
      const d = dots[n].getBoundingClientRect();
      const menu = document.querySelector('#hr-menu-singleton .hr-menu');
      const m = menu.getBoundingClientRect();
      return {
        open: document.querySelectorAll('.hr-menu-open').length,
        isOpen: dots[n].closest('.hr').classList.contains('hr-menu-open'),
        top: m.top - d.top, height: m.height,
      };
    }"""

    @pytest.mark.parametrize("width", [1280, 375])
    def test_second_menu_opens_at_its_own_dots(
        self, page: Page, interactive_server: str, width: int
    ):
        page.set_viewport_size({"width": width, "height": 800})
        page.goto(f"{interactive_server}/basic.html")
        page.wait_for_function(RSM_READY, timeout=10_000)

        # Where the menu of the second block opens when no menu is open.
        alone = page.evaluate(self.CLICK_NTH, 2)
        page.evaluate(self.CLICK_NTH, 2)  # closes it

        first = page.evaluate(self.CLICK_NTH, 0)
        assert first["open"] == 1
        second = page.evaluate(self.CLICK_NTH, 2)
        assert second["open"] == 1
        assert second["isOpen"]
        assert second["height"] > 0
        assert second["top"] == pytest.approx(alone["top"], abs=1)
