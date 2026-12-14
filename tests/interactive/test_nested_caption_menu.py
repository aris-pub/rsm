"""The menu of a caption inside a theorem, proof or sub-proof can be opened at
every width (rsm-n8f1).

Below 1280px the caption is under its block, and its dots are in the gutter to
the left of the block. The block must not cut them off.
"""

import pytest
from playwright.sync_api import Page, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive


CAPTIONS = {
    "fig-thm": "Figure",
    "tab-thm": "Table",
    "code-thm": "Code",
    "fig-proof": "Figure",
    "fig-pf": "Figure",
}

# The caption of the block with the given id. A table is inside its wrapper.
CAPTION = """(id) => {
  const el = document.getElementById(id);
  const block = el.closest('figure, .table-wrapper');
  const cap = block.querySelector(':scope > figcaption');
  return {block, cap, dots: cap.querySelector(':scope > .hr-border-zone .hr-border-dots')};
}"""

DOTS = f"""(id) => {{
  const {{dots}} = ({CAPTION})(id);
  dots.scrollIntoView({{block: 'center'}});
  const r = dots.getBoundingClientRect();
  const x = r.left + r.width / 2, y = r.top + r.height / 2;
  const hit = document.elementFromPoint(x, y);
  return {{x, y, hit: !!hit && dots.contains(hit)}};
}}"""

CAPTION_POINT = f"""(id) => {{
  const zone = ({CAPTION})(id).cap.querySelector(':scope > .hr-content-zone');
  const r = zone.getBoundingClientRect();
  return {{x: r.left + r.width / 2, y: r.top + r.height / 2}};
}}"""

BLOCK_POINT = f"""(id) => {{
  const r = ({CAPTION})(id).block.getBoundingClientRect();
  return {{x: r.left + r.width / 2, y: r.top + 5}};
}}"""

OPACITY = f"""(id) => +getComputedStyle(({CAPTION})(id).dots).opacity
  * +getComputedStyle(({CAPTION})(id).dots.closest('.hr-border-zone')).opacity"""


def _load(page: Page, server: str, width: int):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{server}/nested_captions.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_timeout(300)


@pytest.mark.parametrize("label,kind", CAPTIONS.items())
@pytest.mark.parametrize("width", [1280, 1024, 700, 375])
def test_caption_dots_open_the_menu(
    page: Page, interactive_server: str, width: int, label: str, kind: str
):
    _load(page, interactive_server, width)
    dots = page.evaluate(DOTS, label)
    assert dots["hit"], dots
    point = page.evaluate(BLOCK_POINT, label)
    page.mouse.move(point["x"], point["y"])
    page.wait_for_timeout(300)
    assert page.evaluate(OPACITY, label) == 1
    page.mouse.click(dots["x"], dots["y"])
    menu = page.locator("#hr-menu-singleton .hr-menu")
    expect(menu).to_be_visible()
    assert menu.locator('[data-role="label"]').inner_text().startswith(kind)


@pytest.mark.parametrize("width", [1024, 700, 375])
def test_no_sideways_scroll(page: Page, interactive_server: str, width: int):
    _load(page, interactive_server, width)
    assert page.evaluate(
        "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


# The dots of the caption and of the paragraph closest to it in the same block.
NEIGHBOUR = {
    "fig-thm": "#thm .paragraph.hr-offset",
    "tab-thm": "#thm .paragraph.hr-offset",
    "fig-proof": ".proof > .hr-content-zone > .paragraph.hr-offset",
    "fig-pf": ".subproof .paragraph.hr-offset",
}

DOTS_X = f"""([id, selector]) => {{
  const x = (el) => el.getBoundingClientRect().left;
  const p = document.querySelector(selector);
  return {{
    cap: x(({CAPTION})(id).dots),
    par: x(p.querySelector(':scope > .hr-border-zone .hr-border-dots')),
  }};
}}"""


class TestTouch:
    @pytest.fixture
    def touch_page(self, browser, interactive_server: str):
        ctx = browser.new_context(
            has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
        )
        pg = ctx.new_page()
        pg.goto(f"{interactive_server}/nested_captions.html")
        pg.wait_for_function(RSM_READY, timeout=10_000)
        pg.wait_for_timeout(300)
        yield pg
        ctx.close()

    @pytest.mark.parametrize("label,selector", NEIGHBOUR.items())
    def test_dots_line_up_with_paragraph(
        self, touch_page: Page, label: str, selector: str
    ):
        x = touch_page.evaluate(DOTS_X, [label, selector])
        assert x["cap"] == pytest.approx(x["par"], abs=0.5)

    @pytest.mark.parametrize("label,kind", CAPTIONS.items())
    def test_tap_opens_the_menu(self, touch_page: Page, label: str, kind: str):
        """The dots of a caption take a tap while they show: at rest in a
        sub-proof, and elsewhere after a tap on the caption highlights it."""
        dots = touch_page.evaluate(DOTS, label)
        assert dots["hit"] == (label == "fig-pf"), dots
        if not dots["hit"]:
            point = touch_page.evaluate(CAPTION_POINT, label)
            touch_page.touchscreen.tap(point["x"], point["y"])
            dots = touch_page.evaluate(DOTS, label)
            assert dots["hit"], dots
        touch_page.touchscreen.tap(dots["x"], dots["y"])
        menu = touch_page.locator("#hr-menu-singleton .hr-menu")
        expect(menu).to_be_visible()
        assert menu.locator('[data-role="label"]').inner_text().startswith(kind)
