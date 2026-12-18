"""Interactive tests: what a tap does on a touch page (rsm-p8w3).

A touch page is a page with html.touch: a phone, a tablet, or a page that is
used with a mouse after the docs' Touch switch has set the class. On such a
page a tap on a block highlights it, a second tap removes the highlight, and a
tap on another block moves it. The highlight is the look that a click or
keyboard focus gives on a computer. handrails.js sets it as the class
``active`` on one block at a time, which is what these tests read.

Each behaviour is tested once on a BRAIID phone page. A test runs again on a
tablet, with a mouse, or on a Book page only where the layout or the code path
is different there.
"""

import functools
import shutil
import threading
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

import rsm

from .conftest import RSM_READY, _chdir, _QuietHandler, _Server

pytestmark = pytest.mark.interactive

FIXTURES = Path(__file__).parent / "fixtures"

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
    # A wide tablet, which has room for the margin column.
    "wide-tablet": {
        "viewport": {"width": 1366, "height": 1024},
        "is_mobile": True,
        "has_touch": True,
    },
    # A computer that shows the page with html.touch, as the docs' Touch
    # switch does.
    "mouse": {"viewport": {"width": 1400, "height": 900}},
}

ASIDES_READY = (
    f"{RSM_READY} && !!document.querySelector('a.aside-phrase[aria-controls]')"
)

DOTS = " > .hr-border-zone > .hr-border-dots"
PLAIN = "#par-two p"
REF = '#par-one a.reference[href="#thm-a"]'
THM_LABEL = "#thm-a > .hr-content-zone > .hr-label .label"

# The blocks that have the highlight, by a name that says which block it is.
_MARKS = """() => {
  const name = (e) => e.id
    || (e.matches('figcaption')
      ? 'caption-of-' + (e.parentElement.id || e.parentElement.querySelector('table').id)
      : e.matches('.table-wrapper') ? 'wrapper-of-' + e.querySelector('table').id
      : e.parentElement.id ? 'hr-of-' + e.parentElement.id : e.className);
  return [...document.querySelectorAll(
      '.manuscript .hr.active, .manuscript figure.active, .manuscript .table-wrapper.active')]
    .map(name);
}"""

# The element and each of its parents that keep it from being seen.
_HIDDEN_BY = """(sel) => {
  const e = document.querySelector(sel);
  if (!e) throw new Error('no element matches ' + sel);
  const out = [];
  for (let n = e; n; n = n.parentElement) {
    const s = getComputedStyle(n);
    if (Number(s.opacity) < 1 || s.display === 'none' || s.visibility !== 'visible') {
      out.push(n.tagName.toLowerCase() + '.' + [...n.classList].join('.'));
    }
  }
  return out;
}"""

# For every menu dots element in the text that is on screen: whether it can be
# seen, and whether a tap at its centre or near it would land on it.
_DOTS_ON_SCREEN = """() => [...document.querySelectorAll('.manuscript .hr-border-dots')].map((e) => {
  let seen = true;
  for (let n = e; n; n = n.parentElement) {
    const s = getComputedStyle(n);
    if (Number(s.opacity) === 0 || s.display === 'none' || s.visibility !== 'visible') seen = false;
  }
  const r = e.getBoundingClientRect();
  if (!r.width || !r.height) seen = false;
  const cx = r.x + r.width / 2, cy = r.y + r.height / 2;
  const inView = cy > 30 && cy < innerHeight - 30 && cx > 0 && cx < innerWidth;
  const points = [[cx, cy], [cx - 12, cy], [cx + 12, cy], [cx, cy - 12], [cx, cy + 12]];
  const hit = points.some(([x, y]) => {
    const el = document.elementFromPoint(x, y);
    return !!(el && el.closest('.hr-border-dots') === e);
  });
  const hr = e.closest('.hr');
  return {block: hr.id || hr.className, seen, hit, inView};
}).filter((d) => d.inView)"""


def _build(folder: Path, theme: str) -> None:
    shutil.copy(FIXTURES / "figure-light.png", folder / "figure-light.png")
    with _chdir(folder):
        rsm.build(
            source=(FIXTURES / "touch_highlight.rsm").read_text(),
            output_dir=str(folder),
            output_filename=f"{theme}.html",
            write_output=True,
            handrails=True,
            lint=False,
            sidebar=True,
            theme=theme,
        )


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """The fixture page in both skins, served over HTTP."""
    folder = tmp_path_factory.mktemp("touch_highlight")
    for theme in ("braiid", "book"):
        _build(folder, theme)
    handler = functools.partial(_QuietHandler, directory=str(folder))
    httpd = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


class Reader:
    """A page and the way its reader presses: a finger or a mouse."""

    def __init__(self, page: Page, theme: str, device: str):
        self.page = page
        self.theme = theme
        self.device = device
        self.finger = device != "mouse"

    def open(self, url: str, ready: str = ASIDES_READY, touch: bool = True) -> None:
        page = self.page
        page.goto(url)
        page.wait_for_function(ready, timeout=10_000)
        if not self.finger:
            if touch:
                page.evaluate("() => document.documentElement.classList.add('touch')")
            page.mouse.move(1, 1)
        assert page.evaluate("() => document.documentElement.matches('.touch')") == touch
        page.add_style_tag(content="* { transition: none !important; }")

    def tap(self, target, position: dict | None = None) -> None:
        loc = self.page.locator(target).first if isinstance(target, str) else target
        loc.scroll_into_view_if_needed()
        if self.finger:
            loc.tap(position=position)
        else:
            loc.click(position=position)

    def tap_at(self, x: float, y: float) -> None:
        if self.finger:
            self.page.touchscreen.tap(x, y)
        else:
            self.page.mouse.click(x, y)

    def marks(self) -> list[str]:
        return self.page.evaluate(_MARKS)

    def hidden_by(self, selector: str) -> list[str]:
        return self.page.evaluate(_HIDDEN_BY, selector)

    def washed(self, selector: str) -> bool:
        """Whether the block's content zone has the highlight's background."""
        return self.page.evaluate(
            """(sel) => {
              const zone = document.querySelector(sel + ' > .hr-content-zone');
              return getComputedStyle(zone).backgroundColor !== 'rgba(0, 0, 0, 0)';
            }""",
            selector,
        )

    def menu_open(self) -> bool:
        return self.page.evaluate("() => !!document.querySelector('.hr-menu-open')")

    def open_menu(self, block: str) -> None:
        """Tap the dots of a block whose dots show at rest."""
        self.tap(block + DOTS)
        expect(self.page.locator("#hr-menu-singleton .hr-menu")).to_be_visible()

    def close_tooltips(self) -> None:
        self.page.evaluate(
            "() => window.jQuery && jQuery.tooltipster.instances().forEach((i) => i.close())"
        )
        self.page.wait_for_function(
            "() => [...document.querySelectorAll('.tooltipster-base')]"
            ".every((t) => !t.getClientRects().length || getComputedStyle(t).opacity === '0')",
            timeout=5000,
        )

    def swipe(self, x: float, y: float, dy: float) -> None:
        """Scroll the page by a drag of the finger, or by the mouse wheel."""
        page = self.page
        if not self.finger:
            page.mouse.move(x, y)
            page.mouse.wheel(0, dy)
            page.wait_for_timeout(300)
            return
        cdp = page.context.new_cdp_session(page)
        cdp.send(
            "Input.dispatchTouchEvent",
            {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]},
        )
        for i in range(1, 9):
            cdp.send(
                "Input.dispatchTouchEvent",
                {"type": "touchMove", "touchPoints": [{"x": x, "y": y - dy * i / 8}]},
            )
            page.wait_for_timeout(20)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(300)


@pytest.fixture
def make_reader(browser: Browser, site: str):
    """Open the fixture page for a run such as "braiid-phone"."""
    contexts = []

    def _make(run: str, hash_: str = "", touch: bool = True) -> Reader:
        theme, device = run.split("-", 1)
        ctx = browser.new_context(
            **DEVICES[device], permissions=["clipboard-read", "clipboard-write"]
        )
        contexts.append(ctx)
        reader = Reader(ctx.new_page(), theme, device)
        reader.open(f"{site}/{theme}.html{hash_}", touch=touch)
        return reader

    yield _make
    for ctx in contexts:
        ctx.close()


@pytest.fixture
def reader(request, make_reader) -> Reader:
    return make_reader(getattr(request, "param", "braiid-phone"))


def on(*runs: str):
    """Run a test on these pages in place of the BRAIID phone page."""
    return pytest.mark.parametrize("reader", runs, indirect=True)


EVERYWHERE = on("braiid-phone", "braiid-tablet", "braiid-mouse", "book-phone", "book-mouse")


def page_has(reader: Reader, selector: str, inside: str) -> bool:
    return reader.page.evaluate(
        "([sel, inside]) => !!document.querySelector(sel).closest(inside)",
        [selector, inside],
    )


# A point on an interface part that is on none of its links or buttons.
_PLAIN_POINT = """(sel) => {
  for (const part of document.querySelectorAll(sel)) {
    const r = part.getBoundingClientRect();
    for (let y = r.top + 3; y < Math.min(r.bottom, innerHeight) - 2; y += 4) {
      for (let x = r.left + 3; x < Math.min(r.right, innerWidth) - 2; x += 4) {
        const el = document.elementFromPoint(x, y);
        if (el && part.contains(el)
            && !el.closest('a, button, input, select, label, [role="button"]')) return [x, y];
      }
    }
  }
  return null;
}"""


def _number_weight(page: Page, block: str) -> int:
    return int(
        page.locator(f"{block} > .hr-info-zone p").first.evaluate(
            "e => getComputedStyle(e).fontWeight"
        )
    )


def _tombstone(page: Page, selector: str) -> bool:
    return page.evaluate(
        """(sel) => {
          const c = getComputedStyle(document.querySelector(sel), '::after');
          return c.content !== 'none' && c.content !== 'normal'
            && c.backgroundColor !== 'rgba(0, 0, 0, 0)' && parseFloat(c.width) > 0;
        }""",
        selector,
    )


# ---- A. Highlight by tap -----------------------------------------------------


class TestTapHighlights:
    @EVERYWHERE
    def test_a_tap_sets_removes_and_moves_the_highlight(self, reader: Reader):
        braiid = reader.theme == "braiid"
        assert reader.marks() == []
        assert reader.hidden_by("#par-two" + DOTS)

        reader.tap(PLAIN)
        assert reader.marks() == ["par-two"]
        # A paragraph hides its rail and dots at rest.
        assert reader.hidden_by("#par-two" + DOTS) == []
        assert not braiid or reader.washed("#par-two")

        reader.tap(PLAIN)
        assert reader.marks() == []
        assert reader.hidden_by("#par-two" + DOTS)
        assert not braiid or not reader.washed("#par-two")

        reader.tap(PLAIN)
        assert reader.marks() == ["par-two"]

        reader.tap("#eq-one > .hr-content-zone")
        assert reader.marks() == ["eq-one"]
        assert reader.hidden_by("#par-two" + DOTS)
        assert reader.hidden_by("#eq-one" + DOTS) == []

        # A footnote in the notes list is in the text and has no handrail: the
        # tap is on no block.
        assert page_has(reader, "#fn-a", ".manuscript")
        reader.tap(PLAIN)
        reader.tap("#fn-a .note__number")
        assert reader.marks() == []

    @on("braiid-phone", "braiid-mouse")
    def test_a_tap_outside_the_text_leaves_the_highlight(self, reader: Reader):
        """Only a tap in the text column sets, moves or ends the highlight."""
        page = reader.page
        reader.tap(PLAIN)
        # The strip of the sidebar, the minimap (a phone hides it until the
        # page scrolls), and the margin of the page beside the text column.
        parts = [".rail-strip"] if reader.finger else [".rail-strip", ".rsm-minimap"]
        for part in parts:
            point = page.evaluate(_PLAIN_POINT, part)
            assert point, part
            reader.tap_at(*point)
            assert reader.marks() == ["par-two"], part
        if not reader.finger:
            box = page.locator(".manuscript").bounding_box()
            reader.tap_at(box["x"] + box["width"] + 60, 300)
            assert reader.marks() == ["par-two"]

    @on("braiid-phone", "book-phone")
    def test_the_innermost_block_under_the_finger_is_highlighted(self, reader: Reader):
        page = reader.page
        targets = [
            (THM_LABEL, "thm-a"),
            ("#par-thm p", "par-thm"),
            ("#par-step p", "par-step"),
            ("#stp-two .statement p", None),
            ("#calc-a .step .statement .math", None),
            ("#fig-a > figcaption > .hr-content-zone", "caption-of-fig-a"),
            ("#knuth .bib-title", "hr-of-knuth"),
        ]
        for target, mark in targets:
            if mark is None:
                # The paragraph that holds the statement of the step or row.
                mark = page.locator(target).first.evaluate(
                    "e => e.closest('.hr[tabindex]').id"
                )
                assert mark
            reader.tap(target)
            assert reader.marks() == [mark], target
        # The caption and the bibliography entry hide their rail at rest.
        assert reader.hidden_by("#knuth > .hr" + DOTS) == []
        assert reader.hidden_by("#fig-a > figcaption" + DOTS)

    def test_a_scroll_leaves_the_highlight(self, reader: Reader):
        page = reader.page
        reader.tap(PLAIN)
        box = page.locator(PLAIN).bounding_box()
        before = page.evaluate("() => window.scrollY")
        reader.swipe(box["x"] + 20, box["y"] + 5, 150)
        assert page.evaluate("() => window.scrollY") != before
        assert reader.marks() == ["par-two"]

    def test_the_highlight_does_not_need_focus(self, reader: Reader):
        """With focus taken away from the block, the highlight stays, and
        with focus on a block that has no highlight, nothing is painted."""
        page = reader.page
        reader.tap(PLAIN)
        page.evaluate("() => document.activeElement.blur()")
        assert reader.marks() == ["par-two"]
        assert reader.hidden_by("#par-two" + DOTS) == []
        reader.tap(PLAIN)
        page.evaluate("() => document.getElementById('par-two').focus()")
        assert reader.hidden_by("#par-two" + DOTS)
        assert not reader.washed("#par-two")


class TestTapsThatLeaveTheHighlight:
    """A tap on a control acts on the control only."""

    TARGETS = [
        "#call-fn-a",
        "#par-sym [class*='nt-eig']",
        ".author-name-text",
        "#tabs-a > .tab-label:nth-of-type(2)",
        "#calc-a .step .hr-info-zone .hr-collapse",
        "#wid-btn",
        "#wid-input",
        "#wid-a .live-widget",
        REF,
    ]

    @on("braiid-phone", "braiid-mouse")
    def test_the_tap_does_not_set_move_or_remove_the_highlight(self, reader: Reader):
        page = reader.page
        for target in self.TARGETS:
            reader.tap(target)
            reader.close_tooltips()
            assert reader.marks() == [], target
        reader.tap(PLAIN)
        for target in self.TARGETS:
            reader.tap(target)
            if target != REF:
                reader.close_tooltips()
            assert reader.marks() == ["par-two"], target
        # The last tap, on the reference, opened its tooltip.
        expect(page.locator(".tooltipster-base.tooltipster-show")).to_be_visible(
            timeout=3000
        )

    def test_an_external_link_is_followed_without_a_highlight(self, reader: Reader):
        page = reader.page
        link = '#par-one a[href^="https://example.org"]'
        page.evaluate(
            """(sel) => {
              window.__followed = 0;
              document.querySelector(sel).addEventListener('click', (ev) => {
                window.__followed += ev.defaultPrevented ? 0 : 1;
                ev.preventDefault();
              });
            }""",
            link,
        )
        reader.tap(link)
        assert page.evaluate("() => window.__followed") == 1
        assert reader.marks() == []


class TestSelectionAndLongPress:
    def test_a_tap_while_text_is_selected_changes_no_block(self, reader: Reader):
        page = reader.page
        select = "(sel) => getSelection().selectAllChildren(document.querySelector(sel))"
        page.evaluate(select, "#par-cite p")
        reader.tap(PLAIN)
        assert reader.marks() == []
        assert page.evaluate("() => getSelection().isCollapsed")
        reader.tap(PLAIN)
        assert reader.marks() == ["par-two"]
        page.evaluate(select, PLAIN)
        reader.tap(PLAIN)
        assert reader.marks() == ["par-two"]

    def test_a_long_press_changes_no_block(self, reader: Reader):
        page = reader.page
        page.locator(PLAIN).scroll_into_view_if_needed()
        box = page.locator(PLAIN).bounding_box()
        cdp = page.context.new_cdp_session(page)
        cdp.send(
            "Input.dispatchTouchEvent",
            {
                "type": "touchStart",
                "touchPoints": [{"x": box["x"] + 30, "y": box["y"] + 8}],
            },
        )
        page.wait_for_timeout(900)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(200)
        assert reader.marks() == []

    @on("braiid-mouse")
    def test_a_drag_that_selects_text_changes_no_block(self, reader: Reader):
        page = reader.page
        box = page.locator(PLAIN).bounding_box()
        page.mouse.move(box["x"] + 5, box["y"] + 8)
        page.mouse.down()
        page.mouse.move(box["x"] + 120, box["y"] + 8, steps=5)
        page.mouse.up()
        assert not page.evaluate("() => getSelection().isCollapsed")
        assert reader.marks() == []


class TestKeyboardAndTapAreOneMark:
    @on("braiid-tablet")
    def test_leaving_the_touch_page_removes_the_mark(self, reader: Reader):
        """The docs' Mouse / Touch switch takes html.touch away on an open page.
        Focus then paints the block again, so the block keeps no second mark."""
        page = reader.page
        focused = "() => document.activeElement.matches('.manuscript .hr')"
        for _ in range(40):
            page.keyboard.press("Tab")
            if page.evaluate(focused):
                break
        assert len(reader.marks()) == 1
        page.evaluate("() => document.documentElement.classList.remove('touch')")
        page.wait_for_function("() => !document.querySelector('.manuscript .hr.active')")

    @on("braiid-tablet", "braiid-mouse", "book-mouse")
    def test_keyboard_focus_and_the_tap_highlight_are_one_mark(self, reader: Reader):
        page = reader.page
        focused = "() => document.activeElement.matches('.manuscript .hr')"
        focus_marked = "() => document.activeElement.classList.contains('active')"

        # Tab stops at links and buttons too: go on until a block has focus.
        for _ in range(40):
            page.keyboard.press("Tab")
            if page.evaluate(focused):
                break
        assert page.evaluate(focused)
        assert page.evaluate(focus_marked)
        first = reader.marks()
        assert len(first) == 1

        # The block navigation keys of keyboard.js move the mark with the focus.
        page.keyboard.press("j")
        assert page.evaluate(focus_marked)
        second = reader.marks()
        assert len(second) == 1 and second != first

        # A tap on another block: only that block is marked.
        reader.tap(PLAIN)
        assert reader.marks() == ["par-two"]
        assert reader.hidden_by("#par-two" + DOTS) == []

        # Keyboard focus after the tap: the mark moves with the focus again.
        page.keyboard.press("j")
        assert page.evaluate(focus_marked)
        third = reader.marks()
        assert len(third) == 1 and third != ["par-two"]
        assert reader.hidden_by("#par-two" + DOTS)

        # A tap on the block that the keyboard marked removes the mark.
        assert third == ["eq-one"]
        reader.tap("#eq-one > .hr-content-zone")
        assert reader.marks() == []


class TestJump:
    def test_a_page_opened_with_a_hash_highlights_the_block(self, make_reader):
        reader = make_reader("braiid-phone", "#par-two")
        assert reader.marks() == ["par-two"]
        reader.tap(PLAIN)
        assert reader.marks() == []

    def test_the_block_where_a_jump_lands_is_highlighted(self, reader: Reader):
        page = reader.page
        reader.tap(PLAIN)
        reader.tap(REF)
        expect(page.locator(".tooltipster-base")).to_be_visible(timeout=3000)
        page.wait_for_timeout(300)
        reader.tap(REF)
        page.wait_for_function("() => location.hash === '#thm-a'", timeout=3000)
        page.wait_for_function(
            "() => document.getElementById('thm-a').classList.contains('active')",
            timeout=3000,
        )
        assert reader.marks() == ["thm-a"]
        # A tap on the block where the jump landed removes its highlight.
        reader.close_tooltips()
        reader.tap(THM_LABEL)
        assert reader.marks() == []


class TestCopiesHaveNoHighlight:
    @on("braiid-phone", "book-phone")
    def test_a_pinned_copy_has_no_highlight(self, reader: Reader):
        page = reader.page
        reader.tap(THM_LABEL)
        assert reader.marks() == ["thm-a"]
        reader.tap("#thm-a" + DOTS)
        reader.tap('#hr-menu-singleton [data-role="pin"]')
        copy = page.locator('.rail-pinned-body > [data-pin-target="#thm-a"]')
        expect(copy).to_be_visible(timeout=3000)
        page.wait_for_timeout(400)
        look = """(e) => ({
          wash: getComputedStyle(e.querySelector(':scope > .hr-content-zone')).backgroundColor,
          dots: [...e.querySelectorAll('.hr-border-dots')]
            .filter((d) => getComputedStyle(d).visibility === 'visible').length,
          rail: getComputedStyle(e.querySelector('.hr-border-rect'), '::before').backgroundColor,
        })"""
        # A copy of a highlighted block looks like a copy of any block.
        lit_copy = copy.evaluate(look)
        assert lit_copy["wash"] == "rgba(0, 0, 0, 0)"
        assert lit_copy["dots"] == 0
        # A tap in the copy highlights nothing in it, opens no menu and
        # leaves the highlight in the text.
        reader.tap(copy.locator("p").last)
        assert copy.evaluate(look) == lit_copy
        assert not reader.menu_open()
        assert reader.marks() == ["thm-a"]

    def test_a_tap_in_a_tooltip_highlights_nothing_in_it(self, reader: Reader):
        page = reader.page
        reader.tap("#par-thm p")
        reader.tap(REF)
        tip = page.locator(".tooltipster-base")
        expect(tip).to_be_visible(timeout=3000)
        page.wait_for_timeout(300)
        wash = """(e) => [...e.querySelectorAll('*')]
          .filter((n) => getComputedStyle(n).backgroundColor !== 'rgba(0, 0, 0, 0)'
            && !n.closest('.ref-pin-bar') && !n.matches('.tooltipster-box, .tooltipster-arrow *'))
          .map((n) => n.className)"""
        before = tip.evaluate(wash)
        reader.tap(tip.locator("p").last)
        assert tip.evaluate(wash) == before
        assert page.locator(".tooltipster-base .hr-menu-open").count() == 0
        # The tap is outside the text, so the highlight stays.
        assert reader.marks() == ["par-thm"]


# ---- B. Hidden dots cannot be tapped ------------------------------------------


class TestHiddenDots:
    @EVERYWHERE
    def test_dots_that_cannot_be_seen_cannot_be_tapped(self, reader: Reader):
        page = reader.page
        for anchor in ["#par-one", "#par-step", "#fig-a", "#calc-a", "#knuth"]:
            page.locator(anchor).scroll_into_view_if_needed()
            dots = page.evaluate(_DOTS_ON_SCREEN)
            assert dots
            assert [d["block"] for d in dots if d["hit"] and not d["seen"]] == [], anchor

    @on("braiid-phone", "book-phone")
    def test_hidden_dots_open_no_menu_and_shown_dots_do(self, reader: Reader):
        page = reader.page
        page.locator("#par-two").scroll_into_view_if_needed()
        box = page.locator("#par-two" + DOTS).bounding_box()
        centre = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        reader.tap_at(*centre)
        assert not reader.menu_open()
        # The tap landed on the block, so the block is highlighted and its
        # dots show. Now the same tap opens the menu.
        assert reader.marks() == ["par-two"]
        reader.tap_at(*centre)
        assert page.locator("#par-two.hr-menu-open").count() == 1
        assert reader.marks() == ["par-two"]


# ---- C. No hover on a touch page ----------------------------------------------


class TestNoHover:
    @on("braiid-mouse", "book-mouse")
    def test_the_pointer_on_a_block_lights_nothing(self, reader: Reader):
        page = reader.page
        for block, target in [
            ("#par-two", PLAIN),
            ("#eq-one", "#eq-one > .hr-content-zone"),
            ("#fig-a > figcaption", "#fig-a img"),
            ("#knuth > .hr", "#knuth .bib-title"),
        ]:
            page.locator(target).first.scroll_into_view_if_needed()
            page.locator(target).first.hover()
            page.wait_for_timeout(100)
            assert reader.hidden_by(block + DOTS), block

        dots = page.locator("#thm-a" + DOTS)
        dots.scroll_into_view_if_needed()
        page.mouse.move(1, 1)
        rest = dots.evaluate("e => getComputedStyle(e).backgroundColor")
        dots.hover()
        page.wait_for_timeout(100)
        assert dots.evaluate("e => getComputedStyle(e).backgroundColor") == rest

        if reader.theme == "braiid":
            page.locator("#stp-two .statement p").hover()
            page.wait_for_timeout(100)
            assert _number_weight(page, "#stp-two") < 600
            assert not _tombstone(page, "#stp-two")
            assert not _tombstone(page, "#pf-a > .hr-content-zone")

    def test_nothing_stays_lit_after_the_highlight_is_removed(self, reader: Reader):
        """A phone keeps :hover on the block that was tapped last."""
        page = reader.page
        target = "#stp-two .statement p"
        reader.tap(target)
        reader.tap(target)
        assert reader.marks() == []
        assert _number_weight(page, "#stp-two") < 600
        assert not _tombstone(page, "#stp-two")


# ---- D. What lights up with the highlight ---------------------------------------


class TestLitWithTheHighlight:
    def test_a_highlighted_equation_or_calc_row_has_a_bold_number(self, reader: Reader):
        page = reader.page
        rest = _number_weight(page, "#eq-one")
        reader.tap("#eq-one > .hr-content-zone")
        assert _number_weight(page, "#eq-one") > rest
        reader.tap("#eq-one > .hr-content-zone")
        assert _number_weight(page, "#eq-one") == rest

        number = page.locator("#calc-a .hr-info-stack .eqn-number p")
        weight = "e => Number(getComputedStyle(e).fontWeight)"
        rest = number.evaluate(weight)
        reader.tap("#calc-a .step .statement .math")
        assert number.evaluate(weight) > rest

    def test_steps_and_the_proof_around_the_highlight_light_up(self, reader: Reader):
        page = reader.page
        rest = _number_weight(page, "#stp-two")
        assert not _tombstone(page, "#stp-two")
        reader.tap("#stp-two .statement p")
        assert _number_weight(page, "#stp-two") > rest
        assert _tombstone(page, "#stp-two")

        reader.tap("#stp-inner .statement p")
        for step in ("#stp-inner", "#stp-one"):
            assert _number_weight(page, step) > rest, step
            assert _tombstone(page, step), step
        assert _tombstone(page, "#pf-a > .hr-content-zone")
        # A step that is not around the highlighted block is as it was.
        assert _number_weight(page, "#stp-two") == rest
        assert not _tombstone(page, "#stp-two")

    @on("braiid-phone", "book-phone")
    def test_a_tap_on_a_figure_or_table_shows_the_rail_of_its_caption(
        self, reader: Reader
    ):
        braiid = reader.theme == "braiid"
        for body, mark, caption in [
            ("#fig-a img", "fig-a", "#fig-a > figcaption"),
            ("#tab-a td", "wrapper-of-tab-a", ".table-wrapper:has(#tab-a) > figcaption"),
        ]:
            assert reader.hidden_by(caption + DOTS), body
            reader.tap(body)
            assert reader.marks() == [mark]
            assert reader.hidden_by(caption + DOTS) == [], body
            # The caption is not highlighted: it has no background.
            assert not braiid or not reader.washed(caption)
            reader.tap(body)
            assert reader.marks() == []
            assert reader.hidden_by(caption + DOTS), body
        # A tap on the caption moves the mark from the figure to the caption.
        reader.tap("#fig-a img")
        reader.tap("#fig-a > figcaption > .hr-content-zone")
        assert reader.marks() == ["caption-of-fig-a"]


# ---- E. The block menu ----------------------------------------------------------


class TestMenu:
    @EVERYWHERE
    def test_a_tap_outside_closes_the_menu_and_does_nothing_else(self, reader: Reader):
        page = reader.page
        reader.tap(PLAIN)
        reader.tap("#par-two" + DOTS)
        assert reader.menu_open()
        # On another block: the highlight does not move.
        reader.tap("#par-cite p", position={"x": 8, "y": 8})
        assert not reader.menu_open()
        assert reader.marks() == ["par-two"]

        # On a reference: no tooltip opens and the link is not followed.
        reader.tap("#par-two" + DOTS)
        assert reader.menu_open()
        reader.tap(REF)
        assert not reader.menu_open()
        page.wait_for_timeout(400)
        assert page.locator(".tooltipster-base").count() == 0
        assert page.evaluate("() => location.hash") == ""

        # On the dots of another block: its menu does not open.
        reader.tap("#par-two" + DOTS)
        assert reader.menu_open()
        reader.tap("#thm-a" + DOTS)
        assert not reader.menu_open()
        assert reader.marks() == ["par-two"]

    def test_a_second_tap_on_the_dots_closes_the_menu(self, reader: Reader):
        reader.open_menu("#thm-a")
        reader.tap("#thm-a" + DOTS)
        assert not reader.menu_open()

    @on("braiid-phone", "book-phone")
    def test_the_menu_closes_after_an_item_is_picked(self, reader: Reader):
        page = reader.page
        # A disabled item is not picked.
        reader.open_menu("#pf-a")
        item = page.locator('#hr-menu-singleton [data-role="reorder"]')
        assert "disabled" in item.get_attribute("class")
        box = item.bounding_box()
        reader.tap_at(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        assert reader.menu_open()
        reader.tap("#pf-a" + DOTS)

        for role in ("link", "collapse", "code"):
            reader.open_menu("#thm-a")
            reader.tap(f'#hr-menu-singleton [data-role="{role}"]')
            assert not reader.menu_open(), role
            expect(page.locator("#hr-menu-singleton")).to_be_hidden()
            if role == "collapse":
                assert page.locator("#thm-a.hr-collapsed").count() == 1

    def test_a_scroll_leaves_the_menu_open(self, reader: Reader):
        page = reader.page
        reader.open_menu("#thm-a")
        box = page.locator("#par-thm p").bounding_box()
        before = page.evaluate("() => window.scrollY")
        reader.swipe(box["x"] + box["width"] - 10, box["y"] + 5, 120)
        assert page.evaluate("() => window.scrollY") != before
        assert reader.menu_open()

    @on("braiid-mouse")
    def test_the_pointer_leaving_the_menu_leaves_it_open(self, reader: Reader):
        page = reader.page
        reader.open_menu("#thm-a")
        page.locator("#hr-menu-singleton .hr-menu").hover()
        page.mouse.move(1300, 800)
        page.wait_for_timeout(500)
        assert reader.menu_open()

    @on("braiid-mouse", "book-mouse")
    def test_the_pointer_gives_the_menu_no_hover_colour(self, reader: Reader):
        page = reader.page
        look = """(e) => [getComputedStyle(e).backgroundColor,
          getComputedStyle(e.querySelector('.hr-menu-item-text') || e).color]"""
        reader.tap("#par-thm p")
        reader.tap("#par-thm" + DOTS)
        assert reader.menu_open()
        for part in (
            '#hr-menu-singleton [data-role="link"]',
            "#hr-menu-singleton .hr-menu-label.hr-menu-trigger",
        ):
            target = page.locator(part)
            assert "disabled" not in (target.get_attribute("class") or "")
            page.mouse.move(1, 1)
            rest = target.evaluate(look)
            target.hover()
            page.wait_for_timeout(100)
            assert target.evaluate(look) == rest, part

    def test_a_row_of_the_block_tree_keeps_the_menu_and_the_highlight(
        self, reader: Reader
    ):
        page = reader.page
        heading = "#hr-menu-singleton .hr-menu-label.hr-menu-trigger"
        reader.tap("#par-thm p")
        assert reader.marks() == ["par-thm"]
        reader.tap("#par-thm" + DOTS)
        assert reader.menu_open()
        reader.tap(heading)
        rows = page.locator("#hr-menu-singleton .hr-menu-tree-row")
        expect(rows.first).to_be_visible()
        # A row above the line names a block around this one.
        reader.tap(rows.first)
        assert reader.menu_open()
        assert reader.marks() == ["par-thm"]
        # A row below the line can be picked.
        reader.tap(page.locator("#hr-menu-singleton .hr-menu-tree-row:not(.disabled)").last)
        assert reader.menu_open()
        assert reader.marks() == ["par-thm"]

    def test_copy_link_leaves_the_menu_open_on_a_computer(self, make_reader):
        """Without html.touch the menu closes when the pointer leaves it."""
        reader = make_reader("braiid-mouse", touch=False)
        page = reader.page
        page.locator("#thm-a").hover()
        page.locator("#thm-a" + DOTS).click()
        page.locator('#hr-menu-singleton [data-role="link"]').click()
        assert reader.menu_open()


# ---- F. Folded blocks -------------------------------------------------------------

# A point on the fold label of a folded block. CSS draws the label in ::after
# of `host`, on a line below the last child of the host that takes space. On a
# touch page the label takes taps above and below its words too, so the point
# is in the middle of the run of points that go to the host.
_FOLD_LABEL_POINT = """(sel) => {
  const host = document.querySelector(sel);
  host.scrollIntoView({block: 'center'});
  const box = host.getBoundingClientRect();
  let floor = box.top;
  for (const child of host.children) {
    const r = child.getBoundingClientRect();
    if (r.height) floor = Math.max(floor, r.bottom);
  }
  const x = box.left + 12;
  const ys = [];
  for (let y = floor + 1; y < box.bottom + 40; y += 1) {
    if (document.elementFromPoint(x, y) === host) ys.push(y);
    else if (ys.length) break;
  }
  return ys.length ? [x, (ys[0] + ys[ys.length - 1]) / 2] : null;
}"""

PROOF_LABEL = "#pf-folded > .hr-content-zone > .hr-label"


class TestFoldedBlocks:
    @on("braiid-phone", "braiid-mouse", "book-phone")
    def test_a_tap_on_the_fold_label_opens_the_block(self, reader: Reader):
        page = reader.page
        # A touch page has no fold arrow.
        assert page.evaluate(
            """() => [...document.querySelectorAll(
                '.manuscript .hr > .hr-collapse-zone > .hr-collapse')]
              .filter((e) => e.getClientRects().length).length"""
        ) == 0

        # A tap elsewhere on the folded block highlights it.
        reader.tap(PROOF_LABEL + " .label")
        assert reader.marks() == ["pf-folded"]
        assert page.locator("#pf-folded.hr-collapsed").count() == 1
        reader.tap(PROOF_LABEL + " .label")

        # A tap on the line of the fold label, to the right of its words.
        point = page.evaluate(_FOLD_LABEL_POINT, PROOF_LABEL)
        assert point, "no fold label found"
        box = page.locator(PROOF_LABEL).bounding_box()
        reader.tap_at(box["x"] + box["width"] - 6, point[1])
        assert page.locator("#pf-folded.hr-collapsed").count() == 1
        if reader.marks():
            reader.tap_at(box["x"] + box["width"] - 6, point[1])

        for block, host in [
            ("#pf-folded", PROOF_LABEL),
            ("#stp-fold", "#stp-fold > .hr-content-zone"),
        ]:
            assert page.locator(block + ".hr-collapsed").count() == 1
            point = page.evaluate(_FOLD_LABEL_POINT, host)
            assert point, "no fold label found"
            reader.tap_at(*point)
            assert page.locator(block + ".hr-collapsed").count() == 0, block
            assert reader.marks() == [], block

    def test_the_fold_label_does_not_open_the_block_on_a_computer(self, make_reader):
        reader = make_reader("braiid-mouse", touch=False)
        page = reader.page
        point = page.evaluate(_FOLD_LABEL_POINT, PROOF_LABEL)
        assert point
        page.mouse.click(*point)
        assert page.locator("#pf-folded.hr-collapsed").count() == 1


# ---- G. Asides ----------------------------------------------------------------------


def _lit(page: Page) -> list[str]:
    return page.evaluate(
        "() => [...document.querySelectorAll('.rsm-aside-lit')].map((e) => e.id).sort()"
    )


def _margin_on(page: Page) -> bool:
    return page.evaluate(
        """() => getComputedStyle(document.querySelector('main.manuscriptwrapper'))
          .getPropertyValue('--rsm-margin-on').trim() === '1'"""
    )


PAIR = ["a-one", "call-a-one"]


class TestAsides:
    @on("braiid-wide-tablet", "braiid-mouse", "book-wide-tablet")
    def test_a_tap_lights_the_pair_and_a_second_tap_ends_it(self, reader: Reader):
        page = reader.page
        assert _margin_on(page)
        reader.tap(PLAIN)

        reader.tap("#call-a-one")
        assert _lit(page) == PAIR
        reader.tap("#call-a-one")
        assert _lit(page) == []

        reader.tap("#a-one")
        assert _lit(page) == PAIR
        reader.tap("#a-one")
        assert _lit(page) == []

        # The phrase and the aside switch the same state.
        reader.tap("#call-a-one")
        reader.tap("#a-one")
        assert _lit(page) == []

        # One pair at a time: a tap on another pair moves the light to it.
        reader.tap("#call-a-one")
        reader.tap("#call-a-two")
        assert _lit(page) == ["a-two", "call-a-two"]
        reader.tap("#a-one")
        assert _lit(page) == PAIR

        # None of these taps touched the highlight of the paragraph.
        assert reader.marks() == ["par-two"]

        # A tap elsewhere leaves the pair lit.
        reader.tap(PLAIN)
        assert reader.marks() == []
        assert _lit(page) == PAIR
        reader.tap("#a-one")
        assert _lit(page) == []

    @on("braiid-mouse")
    def test_the_pointer_lights_nothing_and_keyboard_focus_lights_the_pair(
        self, reader: Reader
    ):
        page = reader.page
        assert _margin_on(page)
        page.locator("#call-a-one").scroll_into_view_if_needed()
        page.locator("#call-a-one").hover()
        page.wait_for_timeout(200)
        assert _lit(page) == []
        page.locator("#a-one").hover()
        page.wait_for_timeout(200)
        assert _lit(page) == []

        for _ in range(60):
            page.keyboard.press("Tab")
            if page.evaluate("() => document.activeElement.id === 'call-a-one'"):
                break
        assert _lit(page) == PAIR
        page.keyboard.press("Tab")
        assert _lit(page) == []

        # Keyboard focus on the phrase of another pair moves the light to it.
        reader.tap("#call-a-one")
        assert _lit(page) == PAIR
        for _ in range(60):
            page.keyboard.press("Tab")
            if page.evaluate("() => document.activeElement.id === 'call-a-two'"):
                break
        assert _lit(page) == ["a-two", "call-a-two"]

    @on("braiid-phone", "book-phone")
    def test_on_a_phone_the_pair_is_lit_while_the_aside_is_open(
        self, reader: Reader
    ):
        page = reader.page
        assert not _margin_on(page)
        reader.tap("#call-a-one")
        assert page.locator("#a-one.rsm-aside-open").count() == 1
        assert _lit(page) == ["a-one", "call-a-one"]
        # A tap on the open aside changes nothing.
        reader.tap("#a-one")
        assert _lit(page) == ["a-one", "call-a-one"]
        assert reader.marks() == []
        # The light is on the aside that was opened last.
        reader.tap("#call-a-two")
        assert _lit(page) == ["a-two", "call-a-two"]
        reader.tap("#call-a-two")
        assert page.locator("#a-two.rsm-aside-open").count() == 0
        assert _lit(page) == []
