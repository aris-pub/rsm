"""A wide table scrolls sideways in its own box, and its caption and the
caption's dots stay in place (rsm-n8f1).

A wide table in a theorem is cut off at the theorem's text, so it never covers
the rail to the left of the text.
"""

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"
CAPTIONED = ["tab-top", "tab-thm"]
BARE = ["tab-top-bare", "tab-thm-bare"]

# The box that scrolls the table, whichever element it is.
SCROLLER = """(id) => {
  let el = document.getElementById(id).parentElement;
  while (getComputedStyle(el).overflowX !== 'auto') el = el.parentElement;
  return el;
}"""

STATE = f"""(id) => {{
  const table = document.getElementById(id);
  const box = ({SCROLLER})(id);
  const wrapper = table.closest('.table-wrapper');
  const cap = wrapper.querySelector(':scope > figcaption');
  const rect = (e) => {{
    if (!e) return null;
    const r = e.getBoundingClientRect();
    return {{x: r.left, y: r.top, w: r.width, h: r.height}};
  }};
  const text = document.querySelector('.theorem .paragraph > .hr-content-zone');
  return {{
    box: rect(box), table: rect(table), wrapper: rect(wrapper),
    range: box.scrollWidth - box.clientWidth,
    text: text.getBoundingClientRect().left,
    caption: cap && rect(cap.querySelector(':scope > .hr-content-zone')),
    dots: cap && rect(cap.querySelector(':scope > .hr-border-zone .hr-border-dots')),
  }};
}}"""

# The elements of the table that a pointer finds left of the theorem's text.
TABLE_IN_GUTTER = """(id) => {
  const table = document.getElementById(id);
  table.scrollIntoView({block: 'center'});
  const r = table.getBoundingClientRect();
  const text = document.querySelector('.theorem .paragraph > .hr-content-zone')
    .getBoundingClientRect().left;
  let n = 0;
  for (let x = text - 60; x < text - 1; x += 2)
    if (document.elementsFromPoint(x, r.top + r.height / 2).some(e => table.contains(e))) n++;
  return n;
}"""

SCROLL_TO_END = f"(id) => {{ ({SCROLLER})(id).scrollLeft = 9999; }}"


def _load(page: Page, server: str, width: int):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{server}/wide_tables.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_timeout(300)


def _scroll(page: Page, label: str):
    page.evaluate(SCROLL_TO_END, label)
    page.wait_for_timeout(200)


def _no_page_scroll(page: Page):
    return page.evaluate(
        "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


@pytest.mark.parametrize("width", [1280, 1024, 700, 375])
@pytest.mark.parametrize("label", ["tab-thm", "tab-thm-bare"])
def test_table_in_theorem_is_cut_off_at_the_text(
    page: Page, interactive_server: str, label: str, width: int
):
    _load(page, interactive_server, width)
    _scroll(page, label)
    state = page.evaluate(STATE, label)
    assert state["range"] > 0
    assert state["table"]["x"] < state["text"]
    assert state["box"]["x"] == pytest.approx(state["text"], abs=0.5)
    assert page.evaluate(TABLE_IN_GUTTER, label) == 0
    assert _no_page_scroll(page)


@pytest.mark.parametrize("width", [1280, 1024, 700, 375])
@pytest.mark.parametrize("label", ["tab-top", "tab-top-bare"])
def test_top_level_table_scrolls_in_the_wrapper(
    page: Page, interactive_server: str, label: str, width: int
):
    _load(page, interactive_server, width)
    before = page.evaluate(STATE, label)
    _scroll(page, label)
    state = page.evaluate(STATE, label)
    assert state["range"] > 0
    assert state["table"]["x"] == pytest.approx(
        before["table"]["x"] - state["range"], abs=1
    )
    assert state["box"]["x"] == pytest.approx(state["wrapper"]["x"], abs=0.5)
    assert state["box"]["w"] == pytest.approx(state["wrapper"]["w"], abs=0.5)
    assert _no_page_scroll(page)


@pytest.mark.parametrize("width", [1280, 1024, 700, 375])
@pytest.mark.parametrize("label", CAPTIONED)
def test_caption_and_dots_stay_in_place(
    page: Page, interactive_server: str, label: str, width: int
):
    _load(page, interactive_server, width)
    before = page.evaluate(STATE, label)
    _scroll(page, label)
    after = page.evaluate(STATE, label)
    assert after["caption"] == pytest.approx(before["caption"], abs=0.5)
    assert after["dots"] == pytest.approx(before["dots"], abs=0.5)


@pytest.mark.parametrize("width", [1280, 1024, 700, 375])
@pytest.mark.parametrize("label", CAPTIONED)
def test_dots_open_the_menu_after_scrolling(
    page: Page, interactive_server: str, label: str, width: int
):
    _load(page, interactive_server, width)
    _scroll(page, label)
    page.locator(f"#{label}").scroll_into_view_if_needed()
    # A block's rail shows on hover.
    dots = page.evaluate(STATE, label)["dots"]
    x, y = dots["x"] + dots["w"] / 2, dots["y"] + dots["h"] / 2
    page.mouse.move(x, y)
    page.wait_for_timeout(200)
    page.mouse.click(x, y)
    menu = page.locator("#hr-menu-singleton .hr-menu")
    expect(menu).to_be_visible()
    assert menu.locator('[data-role="label"]').inner_text().startswith("Table")
    # The table is still what the menu's Pin acts on.
    expect(menu.locator('[data-role="pin"]')).to_be_visible()


@pytest.mark.parametrize("label", CAPTIONED + BARE)
def test_scrolling_box_is_a_tab_stop_without_focusable_content(
    page: Page, interactive_server: str, label: str
):
    """Chromium makes a scrolling box a Tab stop when nothing in it can be
    focused, and the arrow keys then scroll it."""
    _load(page, interactive_server, 1024)
    page.keyboard.press("Tab")
    for _ in range(60):
        if page.evaluate(f"(id) => document.activeElement === ({SCROLLER})(id)", label):
            break
        page.keyboard.press("Tab")
    else:
        pytest.fail(f"Tab never reached the box that scrolls {label}")
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(400)
    assert page.evaluate(f"(id) => ({SCROLLER})(id).scrollLeft", label) > 0


ATTRS = """(id) => {
  const box = document.querySelector(`.table-scroll:has(#${id})`);
  return ['tabindex', 'role', 'aria-label'].map((a) => box.getAttribute(a));
}"""


@pytest.mark.parametrize("label", CAPTIONED + BARE)
def test_wide_table_is_a_labelled_tab_stop(
    page: Page, interactive_server: str, label: str
):
    """As for a wide equation (test_wide_math_scroll.py)."""
    _load(page, interactive_server, 1024)
    tabindex, role, name = page.evaluate(ATTRS, label)
    # Without a caption the name is the same for every table, so it is no
    # landmark (rsm-zyse).
    assert (tabindex, role) == ("0", "region" if label in CAPTIONED else "group")
    assert name.startswith("Table")
    assert name.endswith(", scrolls horizontally")
    assert (name != "Table, scrolls horizontally") == (label in CAPTIONED)


def test_table_that_fits_is_not_a_tab_stop(page: Page, interactive_server: str):
    _load(page, interactive_server, 1280)
    page.goto(f"{interactive_server}/nested_captions.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_timeout(300)
    assert page.evaluate(ATTRS, "tab-thm") == [None, None, None]


def test_tab_stop_follows_the_width(page: Page, interactive_server: str):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(f"{interactive_server}/nested_captions.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate(
        "() => { document.querySelector('#tab-thm td').style.minWidth = '300px'; }"
    )
    for width, expected in ((375, "0"), (1280, None)):
        page.set_viewport_size({"width": width, "height": 900})
        page.wait_for_timeout(500)
        assert page.evaluate(ATTRS, "tab-thm")[0] == expected
