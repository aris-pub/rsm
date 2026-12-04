"""Pinning from a reference tooltip closes the tooltip where the Pinned panel
opens over the page (rsm-cjup).

On a phone the Pinned panel opens over the page, so a tooltip left open would
cover the new pin: the tooltip closes. On a touch tablet and on a computer the
panel opens in the sidebar, beside the text, and the tooltip stays open, as
before. When the pin control had keyboard focus, focus goes back to the
reference that opened the tooltip, as it stays on the block after Pin is
chosen in a block's menu.
"""

import pytest
from playwright.sync_api import Browser, Page, expect

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"
PINS = ".rail-pinned-body > [data-pin-target]"
HREF = "#calc-a"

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

TIP_OPEN = (
    "() => [...document.querySelectorAll('.tooltipster-base')]"
    ".some(t => t.getClientRects().length && getComputedStyle(t).opacity !== '0')"
)

# Whether the element at the centre of each line of the pin belongs to the pin.
UNCOVERED = """(pin) => [...pin.querySelectorAll('.step')].every((step) => {
  const r = step.getBoundingClientRect();
  const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return !!el && pin.contains(el);
})"""


@pytest.fixture(params=list(DEVICES))
def device(request, browser: Browser, interactive_server: str):
    ctx = browser.new_context(**DEVICES[request.param])
    page = ctx.new_page()
    page.goto(f"{interactive_server}/pinned_wide.html")
    page.wait_for_function(RSM_READY, timeout=15_000)
    yield request.param, page
    ctx.close()


def _touch(page: Page) -> bool:
    return page.evaluate("() => document.documentElement.classList.contains('touch')")


def _open_tooltip(page: Page):
    ref = page.locator(f'.manuscript a.reference[href="{HREF}"]').last
    ref.scroll_into_view_if_needed()
    ref.tap() if _touch(page) else ref.hover()
    button = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{HREF}"]').last
    expect(button).to_be_visible(timeout=5000)
    return ref, button


def _pinned(page: Page):
    pin = page.locator(f'{PINS}[data-pin-target="{HREF}"]')
    expect(pin).to_be_visible(timeout=3000)
    # The Pinned view may still be sliding in, and the tooltip fading out.
    page.wait_for_timeout(600)
    return pin


def test_a_tap_on_the_pin_control_closes_the_tooltip_only_on_a_phone(device):
    name, page = device
    _, button = _open_tooltip(page)
    if _touch(page):
        button.tap()
    else:
        button.click()
    pin = _pinned(page)
    if name == "phone":
        assert not page.evaluate(TIP_OPEN)
        assert pin.evaluate(UNCOVERED)
    else:
        assert page.evaluate(TIP_OPEN)


def test_after_pinning_from_the_keys_focus_lands_on_the_reference(device):
    name, page = device
    ref, button = _open_tooltip(page)
    button.focus()
    page.keyboard.press("Enter")
    _pinned(page)
    if name == "phone":
        assert not page.evaluate(TIP_OPEN)
        assert ref.evaluate("(el) => el === document.activeElement")
    else:
        assert page.evaluate(TIP_OPEN)
        assert button.evaluate("(el) => el === document.activeElement")
