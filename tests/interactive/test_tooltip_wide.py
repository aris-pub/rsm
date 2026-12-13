"""Tooltips of wide tables, equations and code blocks (rsm-hug1).

A tooltip is never wider than the screen. Wide content scrolls inside the
tooltip, as it scrolls in the text, and has the same Tab stop as in the text.
The page never becomes wider than the screen, and the pin button stays on
screen. A table pinned from its tooltip on a phone fits its pin.
"""

import pytest
from playwright.sync_api import expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

SETTLED = (
    "async () => { await window.rsm.mathIdle(); await document.fonts.ready;"
    " for (let i = 0; i < 4; i++) await new Promise(r => requestAnimationFrame(r)); }"
)

PHONE = {
    "viewport": {"width": 375, "height": 667},
    "is_mobile": True,
    "has_touch": True,
}
TABLET = {
    "viewport": {"width": 768, "height": 1024},
    "is_mobile": True,
    "has_touch": True,
}
DESKTOP = {"viewport": {"width": 1400, "height": 900}}
DEVICES = {"phone": PHONE, "tablet": TABLET, "desktop": DESKTOP}

# The box that scrolls each kind of wide content, in the text and in a tooltip.
SCROLLERS = {
    "#tab-wide": ".table-scroll",
    "#eq-wide": ".mathblock > .hr-content-zone",
    "#code-wide": "pre",
}

STATE = """([sel, ref]) => {
  const rect = (e) => { const r = e.getBoundingClientRect();
    return {left: r.left, right: r.right, top: r.top, bottom: r.bottom}; };
  const base = [...document.querySelectorAll('.tooltipster-base')].pop();
  const box = base.querySelector('.tooltipster-box');
  const pin = base.querySelector('.ref-pin');
  const p = rect(pin);
  const hit = document.elementFromPoint((p.left + p.right) / 2, (p.top + p.bottom) / 2);
  const scroller = base.querySelector(sel);
  const id = ref.slice(1);
  const target = document.getElementById(id);
  const inText = target.matches(sel) ? target : target.closest('.table-wrapper, figure, .mathblock')
    .querySelector(sel);
  return {
    screen: innerWidth,
    page: document.documentElement.scrollWidth,
    base: rect(base),
    box: rect(box),
    pin: p,
    pinHit: Boolean(hit && pin.contains(hit)),
    scroller: scroller && {
      rect: rect(scroller),
      overflow: scroller.scrollWidth - scroller.clientWidth,
      tabindex: scroller.getAttribute('tabindex'),
      role: scroller.getAttribute('role'),
      label: scroller.getAttribute('aria-label'),
    },
    text: {
      overflow: inText.scrollWidth - inText.clientWidth,
      tabindex: inText.getAttribute('tabindex'),
    },
  };
}"""


@pytest.fixture(params=list(DEVICES))
def device(request, browser):
    ctx = browser.new_context(**DEVICES[request.param])
    yield request.param, ctx.new_page()
    ctx.close()


def _open(page, server):
    page.goto(f"{server}/pinned_wide.html")
    page.wait_for_function(RSM_READY, timeout=15_000)
    page.evaluate(SETTLED)


def _show_tooltip(page, ref, touch):
    link = page.locator(f'.manuscript a.reference[href="{ref}"]').last
    link.scroll_into_view_if_needed()
    link.tap() if touch else link.hover()
    button = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{ref}"]').last
    expect(button).to_be_visible(timeout=5000)
    page.evaluate(SETTLED)
    page.wait_for_timeout(300)
    return button


@pytest.mark.parametrize("ref", list(SCROLLERS))
def test_a_wide_tooltip_fits_the_screen_and_scrolls_inside(device, interactive_server, ref):
    name, page = device
    _open(page, interactive_server)
    _show_tooltip(page, ref, touch=name != "desktop")
    s = page.evaluate(STATE, [SCROLLERS[ref], ref])

    assert s["page"] <= s["screen"], s
    # The tooltip and its box stay within the screen, and the box stays within
    # the tooltip, whose width tooltipster sets.
    assert s["base"]["left"] >= 0 and s["base"]["right"] <= s["screen"], s
    assert s["box"]["left"] >= s["base"]["left"] - 0.5, s
    assert s["box"]["right"] <= s["base"]["right"] + 0.5, s
    # The pin button is whole on the screen, and a tap there reaches it.
    assert s["pin"]["left"] >= 0 and s["pin"]["right"] <= s["screen"], s
    assert s["pin"]["right"] <= s["box"]["right"] + 0.5, s
    assert s["pinHit"], s
    # The wide content scrolls in its own box, inside the tooltip.
    assert s["scroller"], s
    assert s["scroller"]["overflow"] > 0, s
    assert s["scroller"]["rect"]["right"] <= s["box"]["right"] + 0.5, s
    # It has the same Tab stop as in the text, with a name.
    assert s["scroller"]["tabindex"] == s["text"]["tabindex"], s
    if s["text"]["tabindex"] == "0":
        assert s["scroller"]["role"] == "group", s
        assert s["scroller"]["label"], s


@pytest.mark.parametrize("ref", list(SCROLLERS))
def test_a_wide_tooltip_scrolls_with_the_keyboard(browser, interactive_server, ref):
    """The arrow keys scroll the wide box in a tooltip once it has focus, as
    they do in the text. A box without a Tab stop in the text has none here."""
    ctx = browser.new_context(**DESKTOP)
    page = ctx.new_page()
    try:
        _open(page, interactive_server)
        _show_tooltip(page, ref, touch=False)
        box = page.locator(f".tooltipster-base {SCROLLERS[ref]}").last
        if box.get_attribute("tabindex") != "0":
            pytest.skip("no Tab stop in the text either")
        box.focus()
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(300)
        assert box.evaluate("(e) => e.scrollLeft") > 0
    finally:
        ctx.close()


def test_a_table_pinned_from_its_tooltip_on_a_phone_fits_its_pin(browser, interactive_server):
    ctx = browser.new_context(**PHONE)
    page = ctx.new_page()
    try:
        _open(page, interactive_server)
        button = _show_tooltip(page, "#tab-wide", touch=True)
        button.tap()
        pin = page.locator('.rail-pinned-body > [data-pin-target="#tab-wide"]')
        expect(pin).to_be_visible()
        page.evaluate(SETTLED)
        s = pin.evaluate(
            """(pin) => { const r = pin.getBoundingClientRect();
              const box = pin.querySelector('.table-scroll');
              return {screen: innerWidth, page: document.documentElement.scrollWidth,
                      left: r.left, right: r.right,
                      overflow: box.scrollWidth - box.clientWidth,
                      boxRight: box.getBoundingClientRect().right}; }"""
        )
        assert s["page"] <= s["screen"], s
        assert s["left"] >= 0 and s["right"] <= s["screen"], s
        assert s["overflow"] > 0 and s["boxRight"] <= s["right"] + 0.5, s
    finally:
        ctx.close()


def test_a_wide_calc_row_ends_before_the_pin_button(device, interactive_server):
    """A calc row that is too wide has its number under it. In a tooltip the
    row ends at the end of the content, so it is not cut at the tooltip's
    edge, and a click on the pin button reaches the button (rsm-45q5)."""
    name, page = device
    _open(page, interactive_server)
    _show_tooltip(page, "#calc-a", touch=name != "desktop")
    s = page.evaluate(
        """() => {
          const tip = [...document.querySelectorAll('.tooltipster-base')].pop();
          const wrapper = tip.querySelector('.manuscriptwrapper');
          const pin = tip.querySelector('.ref-pin').getBoundingClientRect();
          const hit = document.elementFromPoint(
            pin.left + pin.width / 2, pin.top + pin.height / 2);
          const rows = [...tip.querySelectorAll('.calc-preview .step')];
          return {
            end: wrapper.getBoundingClientRect().right
              - parseFloat(getComputedStyle(wrapper).paddingRight),
            rows: rows.map((r) => r.getBoundingClientRect().right),
            under: rows.filter((r) => r.matches('.math-number-under')).length,
            pinHit: Boolean(hit && hit.closest('.ref-pin')),
          };
        }"""
    )
    assert s["under"] > 0, s
    for right in s["rows"]:
        assert right <= s["end"] + 0.5, s
    assert s["pinHit"], s
