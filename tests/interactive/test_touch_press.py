"""Interactive tests: the page follows each press (rsm-p8w3).

A page has two sets of behaviour, the touch set (html.touch) and the mouse
set. The builder's pre-paint script chooses the first one from the device.
After that touch.js follows the reader: a press or a move of a finger or a pen
puts the page in the touch set, and a press or a move of a mouse puts it in
the mouse set. A laptop with a touch screen gets both, and so does a tablet
with a mouse. Leo decided this on 2026-12-16.

An example page of the docs has html[data-touch-fixed]. There the class stays
as the docs' Mouse / Touch switch sets it, whatever the reader presses with.

These tests press with a finger and with a mouse on the same page. A change of
set must leave nothing open or lit that the new set cannot close.
"""

import functools
import re
import shutil
import threading
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

import rsm

from .conftest import _chdir, _QuietHandler, _Server
from .test_touch_highlight import _HIDDEN_BY, _MARKS, _PLAIN_POINT, ASIDES_READY, DOTS
from .test_touch_tooltips import (
    _ALL_TIPS_CLOSED,
    _COUNT_FOLLOWED,
    _FADED,
    _LABEL,
    _OPEN_TIPS,
    CONTENTS,
    HOLD_MS,
    LENS_BAR,
    MAIL,
    PINNED,
    PLAIN,
    READY,
    REF,
    TIP,
)

pytestmark = pytest.mark.interactive

FIXTURES = Path(__file__).parent / "fixtures"

TOUCH_QUERY = "(hover: none) and (pointer: coarse)"

# Chromium reports no hover and a coarse pointer as soon as a context has a
# touch screen. A laptop with a touch screen reports a mouse, so its pages
# answer the builder's query as a computer does.
_REPORTS_A_MOUSE = """(() => {
  const real = window.matchMedia.bind(window);
  window.matchMedia = (q) => real(q === %r ? "not all" : q);
})()""" % TOUCH_QUERY

WIDE = {"width": 1400, "height": 900}
DEVICES = {
    "computer": {"viewport": WIDE},
    "laptop": {"viewport": WIDE, "has_touch": True},
    "tablet": {
        "viewport": {"width": 1366, "height": 1024},
        "is_mobile": True,
        "has_touch": True,
    },
    "phone": {
        "viewport": {"width": 375, "height": 667},
        "is_mobile": True,
        "has_touch": True,
    },
}

# Tooltipster takes a mouse event on a link as made up by the browser when a
# touch on that link ended less than 500 ms before it.
AFTER_TOUCH_MS = 600

MENU = "#hr-menu-singleton .hr-menu"
SHEET = ".proof-rail.open"
NODE = f'{CONTENTS} a.toc-node[href="#sec-two"]'
STEP = "#stp-three"

_LIT_ASIDES = (
    "() => [...document.querySelectorAll('.rsm-aside-lit')].map((e) => e.id).sort()"
)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """The tooltips page, the highlight page (which has asides) and the reorder
    page, served over HTTP."""
    folder = tmp_path_factory.mktemp("touch_press")
    shutil.copy(FIXTURES / "figure-light.png", folder / "figure-light.png")
    pages = (("full", "touch_tooltips"), ("asides", "touch_highlight"), ("reorder", "reorder"))
    for name, fixture in pages:
        with _chdir(folder):
            rsm.build(
                source=(FIXTURES / f"{fixture}.rsm").read_text(),
                output_dir=str(folder),
                output_filename=f"{name}.html",
                write_output=True,
                handrails=True,
                lint=False,
                sidebar=True,
            )
    handler = functools.partial(_QuietHandler, directory=str(folder))
    httpd = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture
def open_page(browser: Browser, site: str):
    """Open a fixture page on a device. The page is as the device loads it."""
    contexts = []

    def _open(device: str, name: str = "full") -> Page:
        ctx = browser.new_context(**DEVICES[device])
        contexts.append(ctx)
        if device == "laptop":
            ctx.add_init_script(_REPORTS_A_MOUSE)
        page = ctx.new_page()
        page.goto(f"{site}/{name}.html")
        page.wait_for_function(ASIDES_READY if name == "asides" else READY, timeout=10_000)
        page.add_style_tag(content="* { transition: none !important; }")
        page.evaluate(_COUNT_FOLLOWED, REF)
        return page

    yield _open
    for ctx in contexts:
        ctx.close()


def in_touch(page: Page) -> bool:
    return page.evaluate("() => document.documentElement.matches('.touch')")


def marks(page: Page) -> list[str]:
    return page.evaluate(_MARKS)


def dots_seen(page: Page, block: str) -> bool:
    return page.evaluate(_HIDDEN_BY, block + DOTS) == []


def menu_open(page: Page) -> bool:
    return page.evaluate("() => !!document.querySelector('.hr-menu-open')")


def open_tips(page: Page) -> list[str]:
    return page.evaluate(_OPEN_TIPS)


def wait_tips_closed(page: Page) -> None:
    page.wait_for_function(_ALL_TIPS_CLOSED, timeout=5000)


def followed(page: Page) -> int:
    return page.evaluate("() => window.__followed")


def label(page: Page) -> str | None:
    return page.evaluate(_LABEL)


def faded(page: Page) -> list[str]:
    return page.evaluate(_FADED, CONTENTS)


def lens_on(page: Page) -> bool:
    return page.locator(LENS_BAR).count() == 1


def focused(page: Page) -> str:
    return page.evaluate("() => document.activeElement.id")


def tap(page: Page, selector: str) -> None:
    """A finger."""
    page.locator(selector).first.tap()


def click(page: Page, selector: str) -> None:
    """A mouse."""
    page.locator(selector).first.click()


def centre(page: Page, selector: str) -> tuple[float, float]:
    loc = page.locator(selector).first
    loc.scroll_into_view_if_needed()
    box = loc.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def pen(page: Page, selector: str) -> None:
    """A press of a pen. CDP sends a pen as a mouse event with pointerType "pen"."""
    x, y = centre(page, selector)
    cdp = page.context.new_cdp_session(page)
    at = {"x": x, "y": y, "pointerType": "pen", "button": "left", "clickCount": 1}
    cdp.send("Input.dispatchMouseEvent", {**at, "type": "mousePressed", "buttons": 1})
    cdp.send("Input.dispatchMouseEvent", {**at, "type": "mouseReleased"})
    cdp.detach()


def hold(page: Page, selector: str) -> None:
    """Press a finger on the element for longer than a tap, then lift it."""
    x, y = centre(page, selector)
    cdp = page.context.new_cdp_session(page)
    cdp.send(
        "Input.dispatchTouchEvent",
        {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]},
    )
    page.wait_for_timeout(HOLD_MS)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    cdp.detach()
    page.wait_for_timeout(150)


def plain_point(page: Page, part: str) -> tuple[float, float]:
    point = page.evaluate(_PLAIN_POINT, part)
    assert point, f"{part} has no plain point"
    return point[0], point[1]


def fix(page: Page, touch: bool) -> None:
    """What an example page of the docs has, and what the docs' switch does."""
    page.evaluate(
        """(touch) => {
          document.documentElement.setAttribute('data-touch-fixed', '');
          document.documentElement.classList.toggle('touch', touch);
        }""",
        touch,
    )


def open_contents_graph(page: Page, press) -> None:
    press(page, '.rail-strip-btn[data-view="contents"]')
    expect(page.locator(SHEET)).to_be_visible()
    tree = '.rail-toc-switch .toc-switch-btn[data-toc-view="tree"]'
    if page.locator(tree).get_attribute("aria-pressed") != "true":
        press(page, tree)
    expect(page.locator(NODE)).to_be_visible()


# ---- The first value, and the set after each press ------------------------------


@pytest.mark.parametrize(
    "device, touch", [("computer", False), ("laptop", False), ("tablet", True)]
)
def test_the_first_set_comes_from_the_device(open_page, device, touch):
    assert in_touch(open_page(device)) == touch


class TestLaptopWithATouchScreen:
    def test_the_highlight_follows_the_finger_then_the_mouse_then_the_finger(
        self, open_page
    ):
        page = open_page("laptop")
        page.hover(PLAIN)
        assert dots_seen(page, "#par-two")

        # A finger: a tap highlights and a second tap removes the highlight.
        tap(page, PLAIN)
        assert in_touch(page)
        assert marks(page) == ["par-two"]
        tap(page, PLAIN)
        assert marks(page) == []
        assert not dots_seen(page, "#par-two")

        # A mouse: pointing shows the dots, and a second click removes nothing.
        page.hover(PLAIN)
        assert not in_touch(page)
        assert dots_seen(page, "#par-two")
        click(page, PLAIN)
        click(page, PLAIN)
        assert marks(page) == []
        assert focused(page) == "par-two"

        # A finger again.
        tap(page, PLAIN)
        assert in_touch(page)
        assert marks(page) == ["par-two"]
        tap(page, PLAIN)
        assert marks(page) == []

    def test_the_menu_follows_the_finger_then_the_mouse_then_the_finger(self, open_page):
        page = open_page("laptop")
        menu = page.locator(MENU)

        # A finger: a tap outside closes the menu and does nothing else.
        tap(page, PLAIN)
        tap(page, "#thm-a" + DOTS)
        expect(menu).to_be_visible()
        tap(page, REF)
        assert not menu_open(page)
        assert open_tips(page) == []
        assert followed(page) == 0
        assert marks(page) == ["par-two"]

        # A mouse: the menu closes when the pointer leaves it.
        page.hover("#par-thm p")
        click(page, "#thm-a" + DOTS)
        expect(menu).to_be_visible()
        menu.hover()
        page.hover(PLAIN)
        assert not menu_open(page)

        # A finger again.
        tap(page, "#thm-a" + DOTS)
        expect(menu).to_be_visible()
        tap(page, PLAIN)
        assert not menu_open(page)
        assert marks(page) == []

    def test_a_reference_follows_the_finger_then_the_mouse_then_the_finger(
        self, open_page
    ):
        page = open_page("laptop")

        # A finger: two taps.
        tap(page, REF)
        assert open_tips(page) == ["#thm-a"]
        assert followed(page) == 0
        tap(page, REF)
        assert followed(page) == 1
        wait_tips_closed(page)

        # A mouse: pointing shows the tooltip and one click follows. The
        # pointer is in the mouse set from its first move on, so it first
        # moves outside the reference.
        page.wait_for_timeout(AFTER_TOUCH_MS)
        page.mouse.move(700, 880)
        page.hover(REF)
        expect(page.locator(TIP)).to_be_visible()
        assert not in_touch(page)
        click(page, REF)
        assert followed(page) == 2
        page.hover(PLAIN)
        wait_tips_closed(page)

        # A finger again.
        tap(page, REF)
        assert open_tips(page) == ["#thm-a"]
        assert followed(page) == 2
        tap(page, REF)
        assert followed(page) == 3

    def test_a_button_shows_its_name_to_the_pointer_and_to_a_held_finger(self, open_page):
        page = open_page("laptop")
        page.hover(MAIL)
        page.wait_for_function(_LABEL, timeout=3000)
        page.hover(PLAIN)
        assert label(page) is None

        hold(page, PINNED)
        assert in_touch(page)
        assert label(page) == "Pinned"
        assert not page.evaluate("() => document.documentElement.matches('.rail-open')")

    def test_the_minimap_takes_two_taps_and_one_click(self, open_page):
        page = open_page("laptop")
        tip = page.locator(".rsm-minimap-tip.is-visible")
        first = centre(page, ".rsm-minimap-mark.mm-section >> nth=0")
        last = centre(page, ".rsm-minimap-mark.mm-section >> nth=2")

        page.touchscreen.tap(*last)
        assert tip.count() == 1
        assert page.evaluate("() => window.scrollY") == 0
        page.touchscreen.tap(*last)
        page.wait_for_function("() => window.scrollY > 0", timeout=3000)

        page.mouse.click(*first)
        assert not in_touch(page)
        page.wait_for_function("() => window.scrollY === 0", timeout=3000)

    def test_the_tap_area_of_the_dots_follows_the_set(self, open_page):
        page = open_page("laptop")

        def area() -> float:
            """The width of the unseen area on which the dots take taps."""
            return page.evaluate(
                """(sel) => {
                  const c = getComputedStyle(document.querySelector(sel), '::before');
                  return c.content === 'none' ? 0 : parseFloat(c.width);
                }""",
                "#thm-a" + DOTS,
            )

        assert area() == 0
        tap(page, PLAIN)
        assert area() > 16
        page.mouse.move(700, 880)
        assert area() == 0

    @pytest.mark.parametrize("device", ["laptop", "computer"])
    def test_a_tap_on_a_disabled_menu_item_shows_its_reason(self, open_page, device):
        """With a finger, and with a mouse where the docs' switch says Touch."""
        page = open_page(device)
        press = tap if device == "laptop" else click
        if device == "computer":
            fix(page, True)
        press(page, PLAIN)
        press(page, "#stp-four" + DOTS)
        # Playwright presses no element that is disabled, so press its point.
        point = centre(page, '#hr-menu-singleton [data-role="deplens-up"]')
        (page.touchscreen.tap if device == "laptop" else page.mouse.click)(*point)
        expect(page.locator(".tooltipster-box .rail-tip")).to_contain_text(
            "depends on nothing"
        )
        assert menu_open(page)
        assert not lens_on(page)

        press(page, "#par-four p")
        assert open_tips(page) == []
        assert not menu_open(page)
        assert marks(page) == ["par-two"]

    def test_a_key_changes_no_set(self, open_page):
        page = open_page("laptop")
        page.keyboard.press("Tab")
        assert not in_touch(page)
        tap(page, PLAIN)
        page.keyboard.press("Tab")
        assert in_touch(page)


def test_a_tablet_that_gets_a_mouse_gets_the_mouse_set(open_page):
    page = open_page("tablet")
    tap(page, PLAIN)
    assert marks(page) == ["par-two"]

    page.hover("#par-one p")
    assert not in_touch(page)
    assert marks(page) == []
    assert dots_seen(page, "#par-one")
    click(page, REF)
    assert followed(page) == 1
    page.hover(PLAIN)
    wait_tips_closed(page)

    tap(page, PLAIN)
    assert in_touch(page)
    assert marks(page) == ["par-two"]


def test_a_pen_counts_as_a_finger(open_page):
    page = open_page("computer")
    pen(page, PLAIN)
    assert in_touch(page)
    assert marks(page) == ["par-two"]
    pen(page, PLAIN)
    assert marks(page) == []

    pen(page, REF)
    assert open_tips(page) == ["#thm-a"]
    assert followed(page) == 0
    pen(page, REF)
    assert followed(page) == 1

    page.mouse.move(700, 880)
    assert not in_touch(page)


# ---- The docs' Mouse / Touch switch ---------------------------------------------


class TestTheDocsSwitchKeepsItsChoice:
    def test_a_mouse_in_touch_gets_the_touch_set(self, open_page):
        page = open_page("computer")
        fix(page, True)
        page.mouse.move(700, 880)
        assert in_touch(page)

        click(page, PLAIN)
        assert marks(page) == ["par-two"]
        click(page, PLAIN)
        assert marks(page) == []

        click(page, REF)
        assert open_tips(page) == ["#thm-a"]
        assert followed(page) == 0
        click(page, REF)
        assert followed(page) == 1
        assert in_touch(page)

    @pytest.mark.parametrize("device", ["computer", "laptop"])
    def test_a_mouse_and_a_finger_in_mouse_get_the_mouse_set(self, open_page, device):
        page = open_page(device)
        fix(page, False)
        press = tap if device == "laptop" else click
        press(page, PLAIN)
        press(page, PLAIN)
        assert not in_touch(page)
        assert marks(page) == []
        press(page, REF)
        assert followed(page) == 1

    def test_an_example_page_follows_the_switch_and_not_the_mouse(
        self, page: Page, docs_build
    ):
        handler = functools.partial(_QuietHandler, directory=str(docs_build))
        httpd = _Server(("127.0.0.1", 0), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            page.set_viewport_size(WIDE)
            page.goto(f"http://127.0.0.1:{httpd.server_address[1]}/guides/page.html")
            page.wait_for_selector(".rsm-iframe-wrap.loaded")
            frame = page.frame_locator(".rsm-example-iframe")
            html = frame.locator("html")
            block = frame.locator(".manuscript .paragraph.hr").first
            expect(html).to_have_attribute("data-touch-fixed", "")
            touch = re.compile(r"(^|\s)touch(\s|$)")
            active = re.compile(r"(^|\s)active(\s|$)")

            page.locator('.rsm-viewswitch button[data-input="touch"]').click()
            expect(html).to_have_class(touch)
            block.click()
            expect(block).to_have_class(active)
            expect(html).to_have_class(touch)
            block.click()
            expect(block).not_to_have_class(active)

            page.locator('.rsm-viewswitch button[data-input="mouse"]').click()
            block.click()
            expect(html).not_to_have_class(touch)
            expect(block).not_to_have_class(active)
        finally:
            httpd.shutdown()
            httpd.server_close()


# ---- Nothing is stuck after a change of set -------------------------------------


class TestNothingIsStuckAfterAChange:
    def test_a_menu_that_a_tap_opened_closes_for_the_mouse(self, open_page):
        page = open_page("laptop")
        menu = page.locator(MENU)
        tap(page, PLAIN)
        tap(page, "#thm-a" + DOTS)
        expect(menu).to_be_visible()
        # As for a menu that a click opened: it stays while the pointer has not
        # been in it, and closes when the pointer leaves it.
        page.mouse.move(700, 880)
        assert not in_touch(page)
        assert menu_open(page)
        menu.hover()
        page.hover(PLAIN)
        assert not menu_open(page)

    def test_a_menu_that_a_click_opened_closes_on_a_tap_outside(self, open_page):
        page = open_page("laptop")
        page.hover("#par-thm p")
        click(page, "#thm-a" + DOTS)
        expect(page.locator(MENU)).to_be_visible()
        tap(page, PLAIN)
        assert not menu_open(page)
        assert marks(page) == []

    def test_a_tooltip_closes_in_the_other_set(self, open_page):
        page = open_page("laptop")
        tap(page, REF)
        assert open_tips(page) == ["#thm-a"]
        click(page, PLAIN)
        assert open_tips(page) == []
        wait_tips_closed(page)

        page.wait_for_timeout(AFTER_TOUCH_MS)
        page.hover(REF)
        expect(page.locator(TIP)).to_be_visible()
        tap(page, "#par-four p")
        assert open_tips(page) == []
        assert marks(page) == []

    def test_the_path_of_a_graph_node_goes_out_in_the_other_set(self, open_page):
        page = open_page("laptop")
        open_contents_graph(page, click)
        assert faded(page) == []

        # Lit by the tooltip that a tap opened, then a mouse.
        tap(page, NODE)
        assert open_tips(page) == ["#sec-two"]
        assert faded(page) == ["#sec-three"]
        page.mouse.click(*plain_point(page, ".proof-rail"))
        assert open_tips(page) == []
        assert faded(page) == []
        wait_tips_closed(page)

        # Lit by the pointer, then a finger.
        page.hover(NODE)
        assert faded(page) == ["#sec-three"]
        page.touchscreen.tap(*plain_point(page, ".proof-rail"))
        assert in_touch(page)
        assert faded(page) == []

    def test_the_name_of_a_button_goes_away_in_the_other_set(self, open_page):
        page = open_page("laptop")
        hold(page, PINNED)
        assert label(page) == "Pinned"
        page.hover(PLAIN)
        assert label(page) is None

        page.hover(MAIL)
        page.wait_for_function(_LABEL, timeout=3000)
        tap(page, PLAIN)
        assert label(page) is None

    def test_the_lens_ends_in_the_other_set(self, open_page):
        page = open_page("laptop")
        up = '#hr-menu-singleton [data-role="deplens-up"]'

        tap(page, STEP + DOTS)
        tap(page, up)
        assert lens_on(page)
        click(page, PLAIN)
        assert not lens_on(page)

        page.hover(STEP + " .statement")
        click(page, STEP + DOTS)
        click(page, up)
        assert lens_on(page)
        tap(page, PLAIN)
        assert not lens_on(page)
        assert marks(page) == []

    def test_a_lit_aside_goes_out_in_the_other_set(self, open_page):
        page = open_page("laptop", "asides")
        phrase = "#call-a-one"

        tap(page, phrase)
        assert page.evaluate(_LIT_ASIDES) == ["a-one", "call-a-one"]
        page.hover(PLAIN)
        assert page.evaluate(_LIT_ASIDES) == []

        page.hover(phrase)
        assert page.evaluate(_LIT_ASIDES) == ["a-one", "call-a-one"]
        tap(page, PLAIN)
        assert page.evaluate(_LIT_ASIDES) == []

    def test_the_phone_sheet_opens_and_closes_for_both(self, open_page):
        page = open_page("phone")
        sheet = page.locator(SHEET)
        button = '.rail-strip-btn[data-view="document"]'

        # The button of the open view closes the sheet.
        tap(page, button)
        expect(sheet).to_be_visible()
        click(page, button)
        expect(sheet).to_be_hidden()
        assert not in_touch(page)

        click(page, button)
        expect(sheet).to_be_visible()
        tap(page, button)
        expect(sheet).to_be_hidden()
        assert in_touch(page)

    def test_reorder_mode_ends_in_the_touch_set(self, open_page):
        """The touch set has no reorder, so its menu item cannot end the mode."""
        page = open_page("laptop", "reorder")
        proof = page.locator(".proof.hr").first
        steps = "() => [...document.querySelectorAll('.proof.hr .step')].map((s) => s.id)"
        order = page.evaluate(steps)
        proof.hover()
        click(page, ".proof.hr .hr-border-dots")
        click(page, '#hr-menu-singleton [data-role="reorder"]')
        expect(proof).to_have_class(re.compile(r"\breorder-active\b"))
        expect(page.locator(".reorder-handle").first).to_be_attached()

        # The empty margin right of the text.
        page.touchscreen.tap(1300, 850)
        assert in_touch(page)
        expect(proof).not_to_have_class(re.compile(r"\breorder-active\b"))
        expect(page.locator(".reorder-handle")).to_have_count(0)
        assert page.evaluate(steps) == order

    def test_a_resting_mouse_cursor_opens_no_box_in_the_touch_set(self, open_page):
        """A menu that opens under the cursor gets a mouseover that no move made."""
        page = open_page("laptop")
        tap(page, PLAIN)
        x, y = centre(page, "#thm-a" + DOTS)
        # Where the heading of the menu will be. This move puts the page in the
        # mouse set, and the tap after it puts it back in the touch set.
        page.mouse.move(x + 70, y)
        tap(page, PLAIN)
        assert in_touch(page)
        tap(page, "#thm-a" + DOTS)
        heading = page.locator("#hr-menu-singleton .hr-menu-label").bounding_box()
        assert heading["x"] < x + 70 < heading["x"] + heading["width"]
        page.wait_for_timeout(1000)
        expect(page.locator("#hr-menu-singleton .hr-menu-tree")).to_be_hidden()
        assert in_touch(page)
