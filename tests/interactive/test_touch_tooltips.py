"""Interactive tests: tooltips, the lens and button names on a touch page (rsm-p8w3).

On a touch page (html.touch: a phone, a tablet, or a page used with a mouse
after the docs' Touch switch):

- Every link that has a tooltip takes two taps. The first tap shows the
  tooltip and the second tap goes there. A graph node whose tooltip is open has
  its lit path.
- With a tooltip open, a tap outside the tooltip and outside the link that
  opened it only closes the tooltip. The same holds for the dependency lens,
  for the name of a button, and for all of them together with a block menu.
- A press of 500 ms on an icon button shows its name and does not press the
  button. A tap on a disabled button shows the reason.

Each behaviour is tested once on a BRAIID phone page. A test runs again on a
tablet, with a mouse, or on a Book page only where the layout or the code path
is different there.
"""

import functools
import threading
from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

import rsm

from .conftest import RSM_READY, _chdir, _QuietHandler, _Server
from .test_touch_highlight import _PLAIN_POINT, DEVICES, DOTS, Reader, on

pytestmark = pytest.mark.interactive

FIXTURES = Path(__file__).parent / "fixtures"
PAGES = {"full": "touch_tooltips", "plain": "touch_tooltips_plain"}

# uitip.js makes the label element when it is set up.
READY = f"{RSM_READY} && !!document.getElementById('rsm-ui-tip')"

# Longer than the 500 ms after which a press shows the name of a button.
HOLD_MS = 800

REF = '#par-one a.reference[href="#thm-a"]'
NOTE = "#par-one a.note-marker"
EXTERNAL = '#par-one a[href^="https://example.org"]'
PLAIN = "#par-two p"
# The first point of this paragraph is on plain words, not on its reference.
STEP = "#stp-two .statement p"
STEP_REF = '#stp-two a.reference[href="#stp-one"]'
TIP = ".tooltipster-base"
PIN = f"{TIP} .ref-pin"
READING = '.rail-strip-btn[data-view="reading"]'
PINNED = '.rail-strip-btn[data-view="pinned"]'
MAIL = 'a.author-contact[href^="mailto:"]'
DISABLED = '.rail-strip-btn[aria-disabled="true"]'
NO_PROOFS = "This document has no structured proofs"
CONTENTS = ".rail-doc-map"
PROOF_GRAPH = ".proof-rail-item.shown .rail-map"
LENS_BAR = ".deplens-bar"

# The links whose tooltips are open, or the tag of an opener that is no link.
_OPEN_TIPS = """() => jQuery.tooltipster.instances()
  .filter((i) => ['appearing', 'stable'].includes(i.status().state))
  .map((i) => i.elementOrigin().getAttribute('href') || i.elementOrigin().localName)"""

_ALL_TIPS_CLOSED = """() => jQuery.tooltipster.instances()
  .every((i) => i.status().state === 'closed')"""

_LABEL = """() => {
  const tip = document.getElementById('rsm-ui-tip');
  return !tip.hidden && tip.classList.contains('on') ? tip.textContent : null;
}"""

_FADED = """(graph) => [...document.querySelectorAll(graph + ' a.toc-node.toc-faded')]
  .map((n) => n.getAttribute('href'))"""

# A point of the element that no tooltip or other box covers.
_FREE_POINT = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) throw new Error('no element matches ' + sel);
  el.scrollIntoView({block: 'nearest'});
  const r = el.getBoundingClientRect();
  for (let y = r.top + 4; y < r.bottom - 2; y += 4) {
    for (let x = r.left + 4; x < r.right - 2; x += 4) {
      const at = document.elementFromPoint(x, y);
      if (at && el.contains(at)) return [x, y];
    }
  }
  return null;
}"""

# Count the taps that reach these links and are not stopped, without leaving
# the page.
_COUNT_FOLLOWED = """(sel) => {
  window.__followed = 0;
  for (const link of document.querySelectorAll(sel)) {
    link.addEventListener('click', (ev) => {
      window.__followed += ev.defaultPrevented ? 0 : 1;
      ev.preventDefault();
    });
  }
}"""


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """Both fixture pages in both skins, served over HTTP."""
    folder = tmp_path_factory.mktemp("touch_tooltips")
    for name, fixture in PAGES.items():
        for theme in ("braiid", "book"):
            with _chdir(folder):
                rsm.build(
                    source=(FIXTURES / f"{fixture}.rsm").read_text(),
                    output_dir=str(folder),
                    output_filename=f"{name}-{theme}.html",
                    write_output=True,
                    handrails=True,
                    lint=False,
                    sidebar=True,
                    theme=theme,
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
def make_reader(browser: Browser, site: str):
    """Open a fixture page for a run such as "braiid-phone"."""
    contexts = []

    def _make(run: str, name: str = "full", touch: bool = True) -> Reader:
        theme, device = run.split("-", 1)
        ctx = browser.new_context(**DEVICES[device])
        contexts.append(ctx)
        reader = Reader(ctx.new_page(), theme, device)
        reader.open(f"{site}/{name}-{theme}.html", ready=READY, touch=touch)
        return reader

    yield _make
    for ctx in contexts:
        ctx.close()


@pytest.fixture
def reader(request, make_reader) -> Reader:
    return make_reader(getattr(request, "param", "braiid-phone"))


def open_tips(page: Page) -> list[str]:
    return page.evaluate(_OPEN_TIPS)


def wait_tips_closed(page: Page) -> None:
    """Wait until a closed tooltip has left the page.

    A tap on a link whose tooltip is still fading out follows the link.
    """
    page.wait_for_function(_ALL_TIPS_CLOSED, timeout=5000)


def label(page: Page) -> str | None:
    return page.evaluate(_LABEL)


def faded(page: Page, graph: str) -> list[str]:
    return page.evaluate(_FADED, graph)


def location_hash(page: Page) -> str:
    return page.evaluate("() => location.hash")


def panel_open(page: Page) -> bool:
    return page.evaluate("() => document.documentElement.matches('.rail-open')")


def lens_on(page: Page) -> bool:
    return page.locator(LENS_BAR).count() == 1


def land(reader: Reader, selector: str) -> None:
    """Tap the element at a point that nothing covers."""
    point = reader.page.evaluate(_FREE_POINT, selector)
    assert point, f"every point of {selector} is covered"
    reader.tap_at(*point)


def land_plain(reader: Reader, part: str) -> None:
    """Tap a part of the interface at a point that is on no link or button."""
    point = reader.page.evaluate(_PLAIN_POINT, part)
    assert point, f"{part} has no plain point"
    reader.tap_at(*point)


def press(reader: Reader, selector: str) -> Callable[[], None]:
    """Put the finger or the mouse button down on the element.

    Returns the function that lifts it.
    """
    page = reader.page
    loc = page.locator(selector).first
    loc.scroll_into_view_if_needed()
    box = loc.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    if not reader.finger:
        page.mouse.move(x, y)
        page.mouse.down()
        return page.mouse.up
    cdp = page.context.new_cdp_session(page)
    cdp.send(
        "Input.dispatchTouchEvent",
        {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]},
    )
    return lambda: cdp.send(
        "Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}
    )


def hold(reader: Reader, selector: str) -> None:
    """Press the element for longer than a tap, then lift."""
    lift = press(reader, selector)
    reader.page.wait_for_timeout(HOLD_MS)
    lift()
    reader.page.wait_for_timeout(150)


def open_view(reader: Reader, view: str) -> None:
    """Open the Contents or the Proof view of the sidebar."""
    page = reader.page
    phone = reader.device == "phone"
    button = {
        "contents": "document" if phone else "contents",
        "proof": "proof" if phone else "steps",
    }[view]
    # On a wide window the open panel hides the strip, and a button in the
    # panel's heading row shows it again.
    if panel_open(page) and not phone:
        reader.tap(".rail-head-views")
    reader.tap(f'.rail-strip-btn[data-view="{button}"]')
    expect(page.locator(".proof-rail.open")).to_be_visible()


def show_contents_as(reader: Reader, view: str) -> None:
    button = f'.rail-toc-switch .toc-switch-btn[data-toc-view="{view}"]'
    if reader.page.locator(button).get_attribute("aria-pressed") != "true":
        reader.tap(button)


def start_lens(reader: Reader, step: str = "#stp-three") -> None:
    """Show what the step rests on, from its menu."""
    reader.open_menu(step)
    reader.tap('#hr-menu-singleton [data-role="deplens-up"]')
    expect(reader.page.locator(LENS_BAR)).to_be_visible()


def open_menu_with_keys(reader: Reader, block: str) -> None:
    """Open the menu of a block with the "." key, which no tap is needed for."""
    page = reader.page
    page.evaluate("(sel) => document.querySelector(sel).focus()", block)
    page.keyboard.press(".")
    assert reader.menu_open()


# ---- A and B. Two taps, and the lit path of a graph node -----------------------


class TestTwoTaps:
    @on("braiid-phone", "braiid-tablet", "braiid-mouse", "book-phone")
    def test_a_contents_graph_node_shows_its_tooltip_then_goes(self, reader: Reader):
        page = reader.page
        node = f'{CONTENTS} a.toc-node[href="#sec-two"]'
        open_view(reader, "contents")
        show_contents_as(reader, "tree")
        assert faded(page, CONTENTS) == []

        reader.tap(node)
        expect(page.locator(TIP)).to_be_visible()
        assert open_tips(page) == ["#sec-two"]
        assert location_hash(page) == ""
        # The second section uses the first, and neither uses the third.
        assert faded(page, CONTENTS) == ["#sec-three"]

        reader.tap(node)
        page.wait_for_function("() => location.hash === '#sec-two'", timeout=3000)
        assert open_tips(page) == []
        assert faded(page, CONTENTS) == []
        # The phone sheet stays open after a jump made from it.
        assert panel_open(page)

    @on("braiid-phone", "braiid-mouse")
    def test_a_proof_graph_node_shows_its_tooltip_then_goes(self, reader: Reader):
        page = reader.page
        node = f'{PROOF_GRAPH} a.toc-node[href="#stp-three"]'
        land(reader, STEP)
        open_view(reader, "proof")
        expect(page.locator(node)).to_be_visible()
        # At rest the graph has the path of the step that was tapped. The Goal
        # ("#") comes after every step, so it is not on the path.
        assert faded(page, PROOF_GRAPH) == ["#stp-three", "#stp-four", "#"]

        reader.tap(node)
        assert open_tips(page) == ["#stp-three"]
        assert location_hash(page) == ""
        assert faded(page, PROOF_GRAPH) == ["#stp-four", "#"]

        # A tap elsewhere in the panel closes the tooltip, and the path goes back.
        land_plain(reader, ".proof-rail")
        assert open_tips(page) == []
        assert faded(page, PROOF_GRAPH) == ["#stp-three", "#stp-four", "#"]
        assert location_hash(page) == ""
        wait_tips_closed(page)

        reader.tap(node)
        assert open_tips(page) == ["#stp-three"]
        reader.tap(node)
        page.wait_for_function("() => location.hash === '#stp-three'", timeout=3000)
        assert open_tips(page) == []

    @on("braiid-phone", "braiid-tablet", "braiid-mouse", "book-phone")
    def test_a_proof_list_entry_shows_its_tooltip_then_goes(self, reader: Reader):
        page = reader.page
        entry = '.rail-proof-list a.rail-proof-link[href="#pf-a"]'
        other = '.rail-proof-list a.rail-proof-link[href="#pf-b"]'
        # With no proof on screen the Proof view lists the proofs.
        page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
        open_view(reader, "proof")
        expect(page.locator(entry)).to_be_visible()

        reader.tap(entry)
        expect(page.locator(TIP)).to_be_visible()
        assert open_tips(page) == ["#pf-a"]
        assert location_hash(page) == ""
        expect(page.locator(entry)).to_be_visible()

        # A tap on another entry only closes the tooltip.
        land(reader, other)
        assert open_tips(page) == []
        assert location_hash(page) == ""
        expect(page.locator(entry)).to_be_visible()
        wait_tips_closed(page)

        reader.tap(entry)
        assert open_tips(page) == ["#pf-a"]
        reader.tap(entry)
        page.wait_for_function("() => location.hash === '#pf-a'", timeout=3000)
        assert open_tips(page) == []
        expect(page.locator(".proof-rail-item.shown")).to_have_count(1)

    @on("braiid-mouse")
    def test_enter_on_a_graph_node_goes_at_once(self, reader: Reader):
        page = reader.page
        open_view(reader, "contents")
        show_contents_as(reader, "tree")
        page.locator(f'{CONTENTS} a.toc-node[href="#sec-two"]').focus()
        page.keyboard.press("Enter")
        page.wait_for_function("() => location.hash === '#sec-two'", timeout=3000)

    @on("braiid-mouse")
    def test_the_pointer_on_a_graph_node_lights_no_path(self, reader: Reader):
        page = reader.page
        open_view(reader, "contents")
        show_contents_as(reader, "tree")
        page.locator(f'{CONTENTS} a.toc-node[href="#sec-two"]').hover()
        page.wait_for_timeout(500)
        assert faded(page, CONTENTS) == []
        assert open_tips(page) == []

    def test_one_click_goes_on_a_computer(self, make_reader):
        """Without html.touch a click on a node or a Proof list entry goes."""
        reader = make_reader("braiid-mouse", touch=False)
        page = reader.page
        open_view(reader, "contents")
        show_contents_as(reader, "tree")
        node = page.locator(f'{CONTENTS} a.toc-node[href="#sec-two"]')
        node.hover()
        page.wait_for_function(
            "(graph) => document.querySelectorAll(graph + ' .toc-node.toc-faded').length === 1",
            arg=CONTENTS,
            timeout=3000,
        )
        node.click()
        page.wait_for_function("() => location.hash === '#sec-two'", timeout=3000)

        page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
        open_view(reader, "proof")
        page.locator('.rail-proof-list a.rail-proof-link[href="#pf-a"]').click()
        page.wait_for_function("() => location.hash === '#pf-a'", timeout=3000)


# ---- C. The tap that closes a tooltip does nothing else ---------------------------


class TestTapThatClosesATooltip:
    @on("braiid-phone", "braiid-tablet", "braiid-mouse", "book-phone", "book-mouse")
    def test_outside_a_reference_tooltip_it_does_nothing_else(self, reader: Reader):
        page = reader.page
        page.evaluate(_COUNT_FOLLOWED, EXTERNAL)

        def show() -> None:
            wait_tips_closed(page)
            reader.tap(REF)
            assert open_tips(page) == ["#thm-a"]

        # On a block: no highlight.
        show()
        land(reader, PLAIN)
        assert open_tips(page) == []
        assert reader.marks() == []

        # On a footnote number: no other tooltip and no jump.
        show()
        land(reader, NOTE)
        assert open_tips(page) == []
        assert location_hash(page) == ""

        # On a link: it is not followed.
        show()
        land(reader, EXTERNAL)
        assert open_tips(page) == []
        assert page.evaluate("() => window.__followed") == 0

        # On dots: no menu.
        show()
        land(reader, "#thm-a" + DOTS)
        assert open_tips(page) == []
        assert not reader.menu_open()

        # On a button: it is not pressed.
        show()
        land(reader, READING)
        assert open_tips(page) == []
        assert not panel_open(page)

        # With the tooltip closed, a tap acts again.
        wait_tips_closed(page)
        reader.tap(PLAIN)
        assert reader.marks() == ["par-two"]

    @on("braiid-phone", "braiid-mouse")
    def test_the_same_for_a_footnote_an_author_name_and_an_affiliation_mark(
        self, reader: Reader
    ):
        page = reader.page
        mark = ".author-names sup[data-affiliation]"
        for opener, name in [(NOTE, "#fn-a"), (".author-name-text", "span"), (mark, "sup")]:
            wait_tips_closed(page)
            if opener == mark:
                # The tooltip of a mark shows while a finger is on the mark, so
                # here the page opens it.
                page.evaluate("(sel) => jQuery(sel).first().tooltipster('open')", mark)
            else:
                reader.tap(opener)
            assert open_tips(page) == [name]
            land(reader, PLAIN)
            assert open_tips(page) == [], opener
            assert reader.marks() == [], opener

            wait_tips_closed(page)
            if opener == mark:
                page.evaluate("(sel) => jQuery(sel).first().tooltipster('open')", mark)
            else:
                reader.tap(opener)
            land(reader, REF)
            assert open_tips(page) == [], opener
            assert location_hash(page) == "", opener

    @on("braiid-phone", "braiid-mouse")
    def test_the_same_for_a_contents_entry_and_a_graph_node(self, reader: Reader):
        page = reader.page
        open_view(reader, "contents")
        for view, opener, other in [
            (
                "list",
                f"{CONTENTS} ul.contents a[href='#sec-two']",
                f"{CONTENTS} ul.contents a[href='#sec-three']",
            ),
            # The tooltip can cover the other two boxes of the phone's graph.
            ("tree", f"{CONTENTS} a.toc-node[href='#sec-two']", None),
        ]:
            show_contents_as(reader, view)
            wait_tips_closed(page)
            reader.tap(opener)
            assert open_tips(page) == ["#sec-two"]
            # On another entry, or elsewhere in the panel: no other tooltip and
            # no jump.
            if other:
                land(reader, other)
            else:
                land_plain(reader, ".proof-rail")
            assert open_tips(page) == [], view
            assert location_hash(page) == "", view
            expect(page.locator(opener)).to_be_visible()

            wait_tips_closed(page)
            reader.tap(opener)
            assert open_tips(page) == ["#sec-two"]
            # On the button of another view, or on a block: the view stays
            # and the block gets no highlight. The phone sheet covers the text.
            land(reader, PINNED if reader.device == "phone" else PLAIN)
            assert open_tips(page) == [], view
            assert page.locator(".proof-rail.open.scope-document").count() == 1
            assert reader.marks() == []

    @on("braiid-tablet")
    def test_on_the_minimap_it_shows_no_title_and_does_not_scroll(self, reader: Reader):
        page = reader.page
        mark = ".rsm-minimap-mark.mm-section >> nth=2"
        box = page.locator(mark).bounding_box()
        centre = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        reader.tap(REF)
        assert open_tips(page) == ["#thm-a"]
        reader.tap_at(*centre)
        assert open_tips(page) == []
        assert page.locator(".rsm-minimap-tip.is-visible").count() == 0
        assert page.evaluate("() => window.scrollY") == 0
        # With the tooltip closed, the first tap on the mark shows its title.
        reader.tap_at(*centre)
        assert page.locator(".rsm-minimap-tip.is-visible").count() == 1

    @on("braiid-phone", "braiid-mouse")
    def test_a_tap_inside_the_tooltip_acts_on_what_is_there(self, reader: Reader):
        page = reader.page
        reader.tap(REF)
        assert open_tips(page) == ["#thm-a"]
        # Plain text: nothing happens and the tooltip stays.
        reader.tap(page.locator(f"{TIP} p").first, position={"x": 6, "y": 6})
        assert open_tips(page) == ["#thm-a"]
        assert reader.marks() == []
        assert location_hash(page) == ""
        # A link that has no tooltip of its own goes on one tap.
        reader.tap(f'{TIP} a[href="#par-two"]')
        page.wait_for_function("() => location.hash === '#par-two'", timeout=3000)

        reader.close_tooltips()
        wait_tips_closed(page)
        reader.tap(REF)
        assert open_tips(page) == ["#thm-a"]
        reader.tap(PIN)
        expect(page.locator('.rail-pinned-body [data-pin-target="#thm-a"]')).to_have_count(1)

    def test_a_swipe_is_not_the_tap_that_closes(self, reader: Reader):
        page = reader.page
        reader.tap(REF)
        assert open_tips(page) == ["#thm-a"]
        box = page.locator(PLAIN).bounding_box()
        reader.swipe(box["x"] + box["width"] - 10, box["y"] + 5, 120)
        assert page.evaluate("() => window.scrollY") > 0
        assert reader.marks() == []
        assert location_hash(page) == ""
        # The swipe left the tooltip open, so the next tap only closes it.
        assert open_tips(page) == ["#thm-a"]
        land(reader, PLAIN)
        assert open_tips(page) == []
        assert reader.marks() == []
        wait_tips_closed(page)
        land(reader, PLAIN)
        assert reader.marks() == ["par-two"]

    @on("braiid-mouse")
    def test_a_click_that_a_key_makes_is_not_stopped(self, reader: Reader):
        page = reader.page
        reader.tap(REF)
        assert open_tips(page) == ["#thm-a"]
        page.locator(NOTE).focus()
        page.keyboard.press("Enter")
        page.wait_for_function("() => location.hash === '#fn-a'", timeout=3000)

    def test_a_click_outside_a_tooltip_acts_on_a_computer(self, make_reader):
        """Without html.touch the click that closes a tooltip selects a block."""
        reader = make_reader("braiid-mouse", touch=False)
        page = reader.page
        page.locator(REF).hover()
        expect(page.locator(TIP)).to_be_visible(timeout=3000)
        page.locator(PLAIN).click()
        assert page.evaluate("() => document.activeElement.id") == "par-two"
        wait_tips_closed(page)


# ---- D. The tap that clears the lens does nothing else ------------------------------


class TestTapThatClearsTheLens:
    @on("braiid-phone", "braiid-mouse", "book-phone")
    def test_outside_the_lit_blocks_it_does_nothing_else(self, reader: Reader):
        page = reader.page
        # On a block: no highlight.
        start_lens(reader)
        land(reader, PLAIN)
        assert not lens_on(page)
        assert reader.marks() == []

        # On a reference: no tooltip and no jump.
        start_lens(reader)
        land(reader, REF)
        assert not lens_on(page)
        assert open_tips(page) == []
        assert location_hash(page) == ""

        # On dots: no menu.
        start_lens(reader)
        land(reader, "#thm-a" + DOTS)
        assert not lens_on(page)
        assert not reader.menu_open()

    def test_a_tap_on_a_lit_block_acts_and_keeps_the_lens(self, reader: Reader):
        page = reader.page
        start_lens(reader)
        land(reader, STEP)
        assert lens_on(page)
        # The words of a step are a paragraph, which is a block of its own.
        block = page.locator(STEP).evaluate("(e) => e.closest('.hr').id")
        assert reader.marks() == [block]
        reader.tap(f"{LENS_BAR} .deplens-exit")
        assert not lens_on(page)

    def test_a_click_outside_the_lens_acts_on_a_computer(self, make_reader):
        """Without html.touch the click that clears the lens selects a block."""
        reader = make_reader("braiid-mouse", touch=False)
        page = reader.page
        page.locator("#stp-three").hover()
        page.locator("#stp-three" + DOTS).click()
        page.locator('#hr-menu-singleton [data-role="deplens-up"]').click()
        expect(page.locator(LENS_BAR)).to_be_visible()
        page.locator(PLAIN).click()
        assert not lens_on(page)
        assert page.evaluate("() => document.activeElement.id") == "par-two"


# ---- E. The names of icon buttons ---------------------------------------------------


class TestButtonNames:
    @on("braiid-phone", "braiid-tablet", "braiid-mouse", "book-phone")
    def test_a_hold_shows_the_name_and_does_not_press(self, reader: Reader):
        page = reader.page
        lift = press(reader, READING)
        page.wait_for_timeout(HOLD_MS)
        assert label(page) == "Reading"
        lift()
        page.wait_for_timeout(200)
        assert not panel_open(page)
        assert label(page) == "Reading"

    @on("braiid-phone", "braiid-mouse")
    def test_a_tap_presses_and_shows_no_name(self, reader: Reader):
        page = reader.page
        if not reader.finger:
            # On a touch page the pointer on a button shows no name.
            page.locator(READING).hover()
            page.wait_for_timeout(700)
            assert label(page) is None
        reader.tap(READING)
        assert panel_open(page)
        page.wait_for_timeout(700)
        assert label(page) is None

    @on("braiid-phone", "braiid-mouse")
    def test_the_next_tap_closes_the_name_and_does_nothing_else(self, reader: Reader):
        page = reader.page
        hold(reader, READING)
        assert label(page) == "Reading"
        land(reader, PLAIN)
        assert label(page) is None
        assert reader.marks() == []

        hold(reader, READING)
        assert label(page) == "Reading"
        reader.tap(PINNED)
        assert label(page) is None
        assert not panel_open(page)

        # Also on the button that has the name.
        hold(reader, READING)
        assert label(page) == "Reading"
        reader.tap(READING)
        assert label(page) is None
        assert not panel_open(page)

        reader.tap(READING)
        assert panel_open(page)

    def test_the_name_closes_after_three_seconds(self, reader: Reader):
        page = reader.page
        hold(reader, READING)
        assert label(page) == "Reading"
        page.wait_for_timeout(2000)
        assert label(page) == "Reading"
        page.wait_for_timeout(1500)
        assert label(page) is None

    @pytest.mark.parametrize("run", ["braiid-phone", "braiid-tablet", "braiid-mouse"])
    def test_a_tap_on_a_disabled_button_shows_its_reason(self, make_reader, run: str):
        reader = make_reader(run, "plain")
        page = reader.page
        # A phone has one Proof button, and a wider window has two.
        mode = "grouped" if reader.device == "phone" else "split"
        button = f'{DISABLED}[data-mode="{mode}"]'
        land(reader, button)
        assert label(page) == NO_PROOFS
        # The next tap closes the reason and does nothing else.
        land(reader, "#par-plain p")
        assert label(page) is None
        assert reader.marks() == []

        land(reader, button)
        assert label(page) == NO_PROOFS
        land(reader, button)
        assert label(page) is None
        assert not panel_open(page)

    @on("braiid-tablet")
    def test_a_hold_names_the_buttons_of_the_panel(self, reader: Reader):
        page = reader.page
        open_view(reader, "contents")
        show_contents_as(reader, "tree")
        hold(reader, '.rail-toc-switch .toc-switch-btn[data-toc-view="list"]')
        assert label(page) == "Show as list"
        assert page.locator(f"{CONTENTS}.tree").count() == 1
        land_plain(reader, ".proof-rail")
        assert label(page) is None

        hold(reader, ".rail-head-close")
        assert label(page) == "Close"
        assert panel_open(page)

    def test_a_hold_names_the_pin_button_of_a_tooltip(self, reader: Reader):
        page = reader.page
        reader.tap(REF)
        assert open_tips(page) == ["#thm-a"]
        hold(reader, PIN)
        assert label(page) == "Pin to the sidebar"
        assert open_tips(page) == ["#thm-a"]
        assert page.locator(".rail-pinned-body [data-pin-target]").count() == 0
        # One tap outside closes the name and the tooltip.
        land(reader, PLAIN)
        assert label(page) is None
        assert open_tips(page) == []
        assert reader.marks() == []

    @on("braiid-phone", "braiid-mouse")
    def test_the_icons_of_an_author_open_on_a_tap_and_show_their_name_on_a_hold(
        self, reader: Reader
    ):
        page = reader.page
        page.evaluate(_COUNT_FOLLOWED, ".author-contact")
        reader.tap(MAIL)
        assert page.evaluate("() => window.__followed") == 1
        assert label(page) is None

        lift = press(reader, MAIL)
        page.wait_for_timeout(HOLD_MS)
        assert label(page) == "Email Ada Example"
        # The browser asks for its own menu with this event. On a phone a long
        # press on a link sends it, and with a mouse the right button does.
        menu_stopped = page.evaluate(
            """(sel) => !document.querySelector(sel).dispatchEvent(
              new MouseEvent('contextmenu', {bubbles: true, cancelable: true}))""",
            MAIL,
        )
        assert menu_stopped == reader.finger
        lift()
        page.wait_for_timeout(200)
        assert page.evaluate("() => window.__followed") == 1
        assert label(page) == "Email Ada Example"

    def test_a_pressed_button_shows_no_name(self, reader: Reader):
        """A mouse gets no label on the button of the open view."""
        page = reader.page
        reader.tap(READING)
        assert panel_open(page)
        lift = press(reader, READING)
        page.wait_for_timeout(HOLD_MS)
        assert label(page) is None
        lift()

    def test_a_swipe_that_starts_on_a_button_shows_no_name(self, reader: Reader):
        page = reader.page
        box = page.locator(MAIL).bounding_box()
        reader.swipe(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, 120)
        assert page.evaluate("() => window.scrollY") > 0
        page.wait_for_timeout(500)
        assert label(page) is None

    def test_a_long_click_presses_the_button_on_a_computer(self, make_reader):
        """Without html.touch the pointer shows the name, and a hold is a click."""
        reader = make_reader("braiid-mouse", touch=False)
        page = reader.page
        page.locator(READING).hover()
        page.wait_for_function(f"() => ({_LABEL})() === 'Reading'", timeout=3000)
        hold(reader, READING)
        assert panel_open(page)


# ---- F. One tap closes all that is open -----------------------------------------


class TestOneTapClosesAll:
    @on("braiid-tablet", "braiid-mouse", "book-mouse")
    def test_a_tooltip_a_name_the_lens_and_a_menu_close_on_one_tap(self, reader: Reader):
        """The sidebar is inside the lens, so one of its buttons can have its
        name while the lens is on. A tap would close the name, so keys open the
        tooltip and the menu."""
        page = reader.page
        open_view(reader, "proof")
        start_lens(reader)
        hold(reader, ".rail-head-close")
        assert label(page) == "Close"
        page.locator(STEP_REF).focus()
        page.keyboard.press("i")
        assert open_tips(page) == ["#stp-one"]
        open_menu_with_keys(reader, "#stp-two")
        assert open_tips(page) == ["#stp-one"]
        assert label(page) == "Close"
        assert lens_on(page)
        marks = reader.marks()

        land(reader, PLAIN)
        assert open_tips(page) == []
        assert label(page) is None
        assert not lens_on(page)
        assert not reader.menu_open()
        assert panel_open(page)
        assert reader.marks() == marks

    @on("braiid-phone", "braiid-mouse")
    def test_a_tap_in_a_lit_block_closes_the_tooltip_and_keeps_the_lens(
        self, reader: Reader
    ):
        page = reader.page
        start_lens(reader)
        reader.tap(STEP_REF)
        assert open_tips(page) == ["#stp-one"]
        land(reader, "#stp-three .statement p")
        assert open_tips(page) == []
        assert lens_on(page)
        assert reader.marks() == []
