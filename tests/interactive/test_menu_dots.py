"""A block's dots show while its menu is open, also when the block is not hovered
(rsm-2ht2).

Paragraphs and captions hide their handrail (.hr-hidden) until they are hovered.
A menu can stay open when the block is no longer hovered. On a touch page a tap
on the block shows the handrail, and a tap outside the menu closes it.
"""

import pytest
from playwright.sync_api import Page, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive


# A paragraph in a theorem, the caption of a figure in a theorem, the theorem.
BLOCKS = {
    "paragraph": "#thm .paragraph.hr-offset",
    "caption": "#fig-thm > figcaption",
    "theorem": "#thm",
}

DOTS = """(selector) => {
  const hr = document.querySelector(selector);
  const dots = hr.querySelector(':scope > .hr-border-zone .hr-border-dots');
  const r = dots.getBoundingClientRect();
  return {
    x: r.left + r.width / 2,
    y: r.top + r.height / 2,
    opacity: +getComputedStyle(dots).opacity
      * +getComputedStyle(dots.closest('.hr-border-zone')).opacity,
    open: hr.classList.contains('hr-menu-open'),
    hovered: hr.matches(':hover'),
  };
}"""


def _scroll_to(page: Page, selector: str):
    page.locator(selector).evaluate("(el) => el.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(200)


@pytest.mark.parametrize("selector", BLOCKS.values(), ids=BLOCKS.keys())
@pytest.mark.parametrize("width", [1280, 700])
def test_mouse(page: Page, interactive_server: str, width: int, selector: str):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{interactive_server}/nested_captions.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    _scroll_to(page, selector)
    page.mouse.move(1, 1)
    page.wait_for_timeout(300)
    rest = page.evaluate(DOTS, selector)
    assert rest["opacity"] == 0, rest

    page.mouse.move(rest["x"], rest["y"])
    page.mouse.click(rest["x"], rest["y"])
    menu = page.locator("#hr-menu-singleton .hr-menu")
    expect(menu).to_be_visible()

    # A pointer that has not been in the menu leaves it open.
    page.mouse.move(1, 450)
    page.wait_for_timeout(300)
    expect(menu).to_be_visible()
    away = page.evaluate(DOTS, selector)
    assert away["open"], away
    assert not away["hovered"], away
    assert away["opacity"] == 1, away

    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    closed = page.evaluate(DOTS, selector)
    assert not closed["open"], closed
    assert closed["opacity"] == 0, closed


@pytest.mark.parametrize("selector", BLOCKS.values(), ids=BLOCKS.keys())
def test_touch(browser, interactive_server: str, selector: str):
    ctx = browser.new_context(
        has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
    )
    pg = ctx.new_page()
    pg.goto(f"{interactive_server}/nested_captions.html")
    pg.wait_for_function(RSM_READY, timeout=10_000)
    _scroll_to(pg, selector)
    rest = pg.evaluate(DOTS, selector)
    if rest["opacity"] == 0:
        # Hidden dots take no tap. A tap on the block highlights it and shows
        # them.
        pg.locator(selector + " > .hr-content-zone").first.tap()
        rest = pg.evaluate(DOTS, selector)
    assert rest["opacity"] == 1, rest
    pg.touchscreen.tap(rest["x"], rest["y"])
    menu = pg.locator("#hr-menu-singleton .hr-menu")
    expect(menu).to_be_visible()
    opened = pg.evaluate(DOTS, selector)
    assert opened["open"], opened
    assert opened["opacity"] == 1, opened

    # A tap on empty space closes the menu.
    pg.touchscreen.tap(380, 5)
    expect(menu).to_be_hidden()
    assert not pg.evaluate(DOTS, selector)["open"]
    ctx.close()
