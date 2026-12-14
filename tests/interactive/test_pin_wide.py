"""Wide equations, calcs and tables in the Pinned view (rsm-gfds).

A pin is measured like the block in the text: an equation that does not fit the
pin shrinks, down to the floor, and a box that still does not fit scrolls and
gets a Tab stop (tabindex 0), the role group and a name. A box that fits gets
none of these. Each block is pinned from its handrail menu and from a reference
tooltip, on a desktop and on a phone.
"""

import pytest
from playwright.sync_api import expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

PINS = ".rail-pinned-body > [data-pin-target]"
SETTLED = (
    "async () => { await window.rsm.mathIdle(); await document.fonts.ready;"
    " for (let i = 0; i < 4; i++) await new Promise(r => requestAnimationFrame(r)); }"
)
FLOOR = 0.8

DESKTOP = {"viewport": {"width": 1400, "height": 900}}
PHONE = {
    "viewport": {"width": 375, "height": 740},
    "is_mobile": True,
    "has_touch": True,
}

BOXES = """(pin) => [...pin.querySelectorAll(
    '.table-scroll, .mathblock > .hr-content-zone,'
    + ' .step > .hr-content-zone > .statement > .paragraph > .hr-content-zone')]
  .map((z) => ({
    overflow: z.scrollWidth - z.clientWidth,
    tabindex: z.getAttribute('tabindex'),
    role: z.getAttribute('role'),
    label: z.getAttribute('aria-label'),
  }))"""

# The scale of the math against MathJax's own size, and the state that
# mathscroll.js sets on the pin.
STATE = """(pin) => {
  const block = pin.matches('.mathblock, .calc') ? pin : pin.querySelector('.mathblock, .calc');
  const m = block && block.querySelector('mjx-container > mjx-math');
  return {
    scale: m ? parseFloat(getComputedStyle(m).fontSize)
      / parseFloat(getComputedStyle(m.parentElement).fontSize) : 1,
    fit: block ? block.style.getPropertyValue('--math-fit') : '',
    under: [...pin.querySelectorAll('.math-number-under')].length
      + (pin.matches('.math-number-under') ? 1 : 0),
    tabs: [...pin.querySelectorAll('[tabindex="0"]')].length,
  };
}"""

REFRESH = (
    "async () => { const m = await import('/static/mathscroll.js');"
    " for (let i = 0; i < 3; i++) m.refresh(document); }"
)

TARGETS = ["#eq-shrink", "#eq-fit", "#eq-wide", "#calc-a", "#tab-wide", "#tab-fit"]
# A calc is pinned from a reference only: its menu has no Pin item.
WAYS = [
    pytest.param(ref, how, id=f"{ref}-{how}")
    for ref in TARGETS
    for how in ("menu", "tooltip")
    if not (ref == "#calc-a" and how == "menu")
]


def _handrail(page, ref):
    if ref.startswith("#tab"):
        return page.locator(f".manuscript .table-wrapper:has({ref}) > figcaption.hr")
    return page.locator(f".manuscript {ref}.hr")


def _show_dots(hr):
    """On a phone a block that hides its rail shows its dots after a tap
    highlights it."""
    if "hr-hidden" in hr.get_attribute("class"):
        hr.locator(":scope > .hr-content-zone").tap()


def _pin(page, ref, how, phone):
    if how == "menu":
        hr = _handrail(page, ref)
        hr.scroll_into_view_if_needed()
        dots = hr.locator(":scope > .hr-border-zone .hr-border-dots")
        if phone:
            _show_dots(hr)
            dots.tap()
        else:
            hr.hover()
            dots.click()
        item = page.locator('#hr-menu-singleton [data-role="pin"]')
        item.tap() if phone else item.click()
    else:
        link = page.locator(f'.manuscript a.reference[href="{ref}"]').last
        link.scroll_into_view_if_needed()
        link.tap() if phone else link.hover()
        button = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{ref}"]').last
        expect(button).to_be_visible(timeout=5000)
        button.tap() if phone else button.click()
    pin = page.locator(f'{PINS}[data-pin-target="{ref}"]')
    expect(pin).to_be_visible()
    page.evaluate(SETTLED)
    return pin


@pytest.fixture(params=["desktop", "phone"])
def device(request, browser):
    phone = request.param == "phone"
    ctx = browser.new_context(**(PHONE if phone else DESKTOP))
    yield phone, ctx.new_page()
    ctx.close()


def _open(page, server):
    page.goto(f"{server}/pinned_wide.html")
    page.wait_for_function(RSM_READY, timeout=15_000)
    page.evaluate(SETTLED)


@pytest.mark.parametrize("ref,how", WAYS)
def test_a_pinned_box_that_overflows_has_a_tab_stop(device, interactive_server, ref, how):
    phone, page = device
    _open(page, interactive_server)
    pin = _pin(page, ref, how, phone)
    boxes = pin.evaluate(BOXES)
    assert boxes
    for box in boxes:
        if box["overflow"] > 0:
            assert box["tabindex"] == "0", boxes
            assert box["role"] == "group", boxes
            assert box["label"], boxes
        else:
            assert box["tabindex"] is None and box["role"] is None, boxes


@pytest.mark.parametrize("how", ["menu", "tooltip"])
def test_an_equation_that_fits_the_text_shrinks_to_fit_its_pin(
    browser, interactive_server, how
):
    ctx = browser.new_context(**DESKTOP)
    page = ctx.new_page()
    try:
        _open(page, interactive_server)
        assert page.locator(".manuscript #eq-shrink").evaluate(STATE)["scale"] == pytest.approx(1)
        pin = _pin(page, "#eq-shrink", how, phone=False)
        state = pin.evaluate(STATE)
        assert FLOOR - 0.005 <= state["scale"] < 1, state
        assert all(b["overflow"] <= 0 for b in pin.evaluate(BOXES))
    finally:
        ctx.close()


@pytest.mark.parametrize("ref,how", WAYS)
def test_a_pin_keeps_its_state_when_measured_again(device, interactive_server, ref, how):
    """A pin starts as a copy of the block in the text, with the state that
    mathscroll.js set for the text. Measuring the pin again changes nothing
    once that state has been replaced by the pin's own."""
    phone, page = device
    _open(page, interactive_server)
    pin = _pin(page, ref, how, phone)
    before = pin.evaluate(STATE)
    page.evaluate(REFRESH)
    assert pin.evaluate(STATE) == before


# The right edge of what the content zone shows, and the left edge of the Unpin
# and Go to icons. The zone clips the formula, so its right edge is the right
# edge of the visible formula.
EDGES = """(pin) => {
  const zone = pin.querySelector(':scope > .hr-content-zone').getBoundingClientRect();
  const icons = [...pin.querySelectorAll(':scope > .hr-info-zone :is(.pin-unpin, .pin-goto)')]
    .map((b) => b.getBoundingClientRect());
  return {
    zoneRight: zone.right,
    iconsLeft: Math.min(...icons.map((r) => r.left)),
    iconsShown: [...pin.querySelectorAll(':scope > .hr-info-zone :is(.pin-unpin, .pin-goto)')]
      .every((b) => getComputedStyle(b).opacity === '1'),
  };
}"""


@pytest.mark.parametrize("how", ["menu", "tooltip"])
@pytest.mark.parametrize("ref", ["#eq-shrink", "#eq-fit", "#eq-wide"])
def test_a_pinned_equation_stays_left_of_the_icons(device, interactive_server, ref, how):
    """The first row of a pinned calc stays left of the icons (rsm-12c), and so
    does a pinned equation: it never reaches into their column, even when its
    number moves."""
    phone, page = device
    _open(page, interactive_server)
    pin = _pin(page, ref, how, phone)
    if not phone:
        pin.hover()
        page.wait_for_timeout(300)
    edges = pin.evaluate(EDGES)
    assert edges["iconsShown"], edges
    assert edges["zoneRight"] <= edges["iconsLeft"] + 0.5, edges


# The horizontal centre of the Unpin and Go to icons, and of every number and
# reason mark in the info zones of a pin. A number's centre is the centre of its
# text, not of its box.
CENTRES = """(pin) => {
  const centre = (r) => r.left + r.width / 2;
  const text = (e) => { const range = document.createRange(); range.selectNodeContents(e);
    return centre(range.getBoundingClientRect()); };
  const shown = (e) => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const icons = [...pin.querySelectorAll(':scope > .hr-info-zone :is(.pin-unpin, .pin-goto) svg')]
    .map((e) => centre(e.getBoundingClientRect()));
  const items = [];
  for (const zone of pin.querySelectorAll('.hr-info-zone')) {
    if (!shown(zone)) continue;
    for (const e of zone.querySelectorAll(':is(.eqn-number, .step-number) p')) {
      if (shown(e)) items.push({ what: e.closest('.eqn-number') ? 'number' : 'step number', x: text(e) });
    }
    for (const e of zone.querySelectorAll('.hr-collapse')) {
      if (shown(e)) items.push({ what: 'mark', x: centre(e.getBoundingClientRect()) });
    }
  }
  return { icons, items };
}"""

# (page, block, how): a pinned equation, a pinned calc (its number and the
# reason marks of its rows), a pinned step, and a pinned proof with numbered
# steps in it.
ALIGNED = [
    pytest.param("pinned_wide", "#eq-shrink", "tooltip", id="equation"),
    pytest.param("pinned_wide", "#calc-a", "tooltip", id="calc"),
    pytest.param("calc_preview", "#eq-chain", "tooltip", id="calc-numbered-rows"),
    pytest.param("sidebar", "#st-1", "tooltip", id="step"),
    pytest.param("sidebar", ".proof", "menu", id="proof"),
]


def _pin_block(page, block, how, phone):
    if how == "tooltip":
        return _pin(page, block, how, phone)
    hr = page.locator(f".manuscript {block}.hr").first
    hr.scroll_into_view_if_needed()
    dots = hr.locator(":scope > .hr-border-zone .hr-border-dots")
    if phone:
        _show_dots(hr)
        dots.tap()
    else:
        hr.hover()
        dots.click()
    item = page.locator('#hr-menu-singleton [data-role="pin"]')
    item.tap() if phone else item.click()
    pin = page.locator(PINS).first
    expect(pin).to_be_visible()
    page.evaluate(SETTLED)
    return pin


@pytest.mark.parametrize("name,block,how", ALIGNED)
def test_numbers_and_marks_share_the_axis_of_the_icons(
    device, interactive_server, name, block, how
):
    """Everything in a pin's info zone is centred on one vertical line: the
    Unpin and Go to icons, and every number and reason mark under them."""
    phone, page = device
    page.goto(f"{interactive_server}/{name}.html")
    page.wait_for_function(RSM_READY, timeout=15_000)
    page.evaluate(SETTLED)
    pin = _pin_block(page, block, how, phone)
    if not phone:
        pin.hover()
        page.wait_for_timeout(300)
    centres = pin.evaluate(CENTRES)
    assert len(centres["icons"]) == 2 and centres["items"], centres
    axis = centres["icons"][0]
    assert centres["icons"][1] == pytest.approx(axis, abs=0.5), centres
    for item in centres["items"]:
        assert item["x"] == pytest.approx(axis, abs=0.5), (item, centres)


TABLET = {
    "viewport": {"width": 768, "height": 1024},
    "is_mobile": True,
    "has_touch": True,
}

# How far the Pinned body can scroll sideways. It counts the parts of a pin
# that cannot be seen, such as the 44 px tap area of a reason mark on touch.
SIDEWAYS = """(pin) => {
  const body = pin.closest('.rail-pinned-body');
  return body.scrollWidth - body.clientWidth;
}"""


@pytest.mark.parametrize("ref", TARGETS)
@pytest.mark.parametrize(
    "opts", [PHONE, TABLET, DESKTOP], ids=["phone", "tablet", "desktop"]
)
def test_a_pin_stays_inside_the_pinned_body(browser, interactive_server, opts, ref):
    """Nothing in a pin reaches past the right edge of the Pinned body, so the
    body never scrolls sideways (rsm-t7l4). On touch, the tap area of a
    calc's reason mark used to reach past it."""
    ctx = browser.new_context(**opts)
    page = ctx.new_page()
    try:
        _open(page, interactive_server)
        pin = _pin(page, ref, "tooltip", phone=opts.get("has_touch", False))
        assert pin.evaluate(SIDEWAYS) <= 0
    finally:
        ctx.close()
