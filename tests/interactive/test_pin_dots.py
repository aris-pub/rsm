"""Interactive tests: a pinned copy has no menu dots and no menu, on every device.

This holds for the pinned block and for every block nested in it (rsm-fbgw).
Each test pins one block, a theorem with paragraphs and an equation or a proof
with steps, either from the block's menu in the text or from the pin control in
a reference's tooltip. It then checks that no dots in the pin can be seen or
tapped, and that neither a tap nor the "." key opens a menu from inside the pin.
"""

import pytest
from playwright.sync_api import Browser, Page, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

PINS = ".rail-pinned-body > [data-pin-target]"

DEVICES = {
    "phone": {
        "viewport": {"width": 375, "height": 667},
        "is_mobile": True,
        "has_touch": True,
    },
    "tablet": {
        "viewport": {"width": 768, "height": 1024},
        "is_mobile": True,
        "has_touch": True,
    },
    "computer": {"viewport": {"width": 1400, "height": 900}},
}

# For each dot in a pin: whether it can be seen, and whether a tap at its
# centre or anywhere in its tap area of one chunk would land on a dot.
_DOTS = """() => [...document.querySelectorAll('.rail-pinned-body .hr-border-dots')].map(e => {
  const s = getComputedStyle(e);
  const r = e.getBoundingClientRect();
  const shown = s.display !== 'none' && s.visibility !== 'hidden'
    && Number(s.opacity) > 0 && r.width > 0 && r.height > 0;
  const cx = r.x + r.width / 2, cy = r.y + r.height / 2;
  const points = [[cx, cy], [cx - 20, cy], [cx + 20, cy], [cx, cy - 20], [cx, cy + 20]];
  const hit = points.some(([x, y]) => {
    const el = document.elementFromPoint(x, y);
    return !!(el && el.closest('.hr-border-dots'));
  });
  return {shown, hit, x: cx, y: cy};
})"""


@pytest.fixture(params=list(DEVICES))
def device(request, browser: Browser, interactive_server: str):
    ctx = browser.new_context(**DEVICES[request.param])
    page = ctx.new_page()
    page.goto(f"{interactive_server}/pin_nested.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.reload()
    page.wait_for_function(RSM_READY, timeout=10_000)
    assert _touch(page) == (request.param != "computer")
    yield request.param, page
    ctx.close()


def _touch(page: Page) -> bool:
    return page.evaluate("() => document.documentElement.classList.contains('touch')")


def _press(page: Page, locator) -> None:
    if _touch(page):
        locator.tap()
    else:
        locator.hover()
        locator.click()


def _pin_from_menu(page: Page, href: str) -> None:
    block = page.locator(f".manuscript {href}")
    block.scroll_into_view_if_needed()
    if not _touch(page):
        block.hover()
    _press(page, block.locator(":scope > .hr-border-zone .hr-border-dots"))
    _press(page, page.locator('#hr-menu-singleton [data-role="pin"]'))


def _pin_from_tooltip(page: Page, href: str) -> None:
    ref = page.locator(f'.manuscript a.reference[href="{href}"]').first
    ref.scroll_into_view_if_needed()
    if _touch(page):
        ref.tap()
    else:
        ref.hover()
    pin = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{href}"]').last
    expect(pin).to_be_visible(timeout=3000)
    _press(page, pin)
    # On a tablet or a computer the tooltip stays open after the pin control
    # is pressed, and it can cover part of the pin. A tap or a click on the
    # title closes it. On a phone it is already closed.
    # The Pinned view slides in and moves the title on a tablet. A tap at a
    # point measured during the slide can land on the panel and close it, so
    # the locator's own tap is used: it waits until the title stops moving.
    # The point is past the tap area of the heading's dots, which is one chunk.
    title = page.locator(".manuscript h1").first
    at = {"x": 60, "y": title.bounding_box()["height"] / 2}
    if _touch(page):
        title.tap(position=at)
    else:
        title.click(position=at)
    page.wait_for_function(
        "() => [...document.querySelectorAll('.tooltipster-base')]"
        ".every(t => !t.getClientRects().length || getComputedStyle(t).opacity === '0')",
        timeout=5000,
    )


def _pinned(page: Page, href: str):
    copy = page.locator(f'{PINS}[data-pin-target="{href}"]')
    expect(copy).to_be_visible(timeout=3000)
    # The Pinned view may still be sliding in.
    page.wait_for_timeout(400)
    if not _touch(page):
        copy.hover()
    return copy


def _menu_open(page: Page) -> bool:
    return page.evaluate("() => !!document.querySelector('.hr-menu-open')")


@pytest.mark.parametrize("how", ["menu", "tooltip"])
@pytest.mark.parametrize("href", ["#thm-a", "#pf-a"], ids=["theorem", "proof"])
class TestPinnedCopyHasNoDots:
    def _pin(self, page: Page, how: str, href: str):
        (_pin_from_menu if how == "menu" else _pin_from_tooltip)(page, href)
        return _pinned(page, href)

    def test_no_dot_in_the_pin_is_shown_or_can_be_tapped(self, device, how, href):
        _, page = device
        copy = self._pin(page, how, href)
        # The pinned block and the blocks nested in it each have dots.
        assert copy.locator(".hr-border-dots").count() >= 3
        dots = page.evaluate(_DOTS)
        assert dots
        assert [d for d in dots if d["shown"] or d["hit"]] == []

    def test_a_tap_on_a_dot_opens_no_menu(self, device, how, href):
        _, page = device
        self._pin(page, how, href)
        for d in page.evaluate(_DOTS):
            if _touch(page):
                page.touchscreen.tap(d["x"], d["y"])
            else:
                page.mouse.click(d["x"], d["y"])
            page.wait_for_timeout(100)
            assert not _menu_open(page), d

    def test_the_menu_key_opens_no_menu(self, device, how, href):
        _, page = device
        copy = self._pin(page, how, href)
        blocks = copy.locator("[tabindex]").all()
        if copy.get_attribute("tabindex") is not None:
            blocks.insert(0, copy)
        assert blocks
        for block in blocks:
            block.focus()
            page.keyboard.press(".")
            assert not _menu_open(page)
