"""Interactive: the fold button on a touch page.

On a computer the fold button is in the gutter, left of the dots. On a touch page
(html.touch) the gutter has no room for a second control that a finger can hit, so
the button is in the block's info zone, on the line of the dots. One tap on it folds
or opens the block. The dots still open the menu.

The button shows on a block that is folded, and on a block that the author folds from
the start, also after the reader has opened it. Any other block is folded from its menu.
The author block has a pill for this and no button.
"""

import functools
import threading

import pytest
from playwright.sync_api import Browser, Page, expect

import rsm

from .conftest import RSM_READY, _chdir, _QuietHandler, _Server

pytestmark = pytest.mark.interactive

SOURCE = r"""# Blocks that fold

:author: {:name: Ada Author :affiliation: Somewhere} ::

:abstract:
  An abstract.
::

:toc: ::

## A section {:label: sec-a}

A paragraph with $x$ in it, and references to :ref:thm-a:: and to :ref:rem-icon-folded::.

:theorem: {:label: thm-a :title: With a title}

  A statement with an equation.
  $$ {:label: eq-a}
  x = 1
  $$

::

:proof: {:label: prf-a :collapsed:}

  :step: {:label: st-a} :claim: First. ::

    :pf: Clear. :: ::

  :step: :qed:

    :pf: By :ref:st-a::. :: ::

::

:remark: {:label: rem-folded :blockname: Hints :nonum: :collapsed:}

  A hint.

::

:remark: {:label: rem-icon :icon: star}

  A remark with an icon.

::

:remark: {:label: rem-icon-folded :icon: star :collapsed:}

  A folded remark with an icon.

::

:remark: {:label: rem-outer :title: A title that is so long that it needs more than one line on a phone}

  Some words first.

  :theorem: {:label: thm-inner}

    A theorem in a remark.

  ::

  :sketch: {:label: skt-inner :collapsed:}

    A folded sketch in a remark.

  ::

::

### A subsection {:label: sec-b}

Its text.
"""

DEVICES = {
    "phone": {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True},
    "narrow": {"viewport": {"width": 320, "height": 640}, "is_mobile": True, "has_touch": True},
    "tablet": {"viewport": {"width": 768, "height": 1024}, "is_mobile": True, "has_touch": True},
    "computer": {"viewport": {"width": 1280, "height": 900}},
}
TOUCH_RUNS = [f"{t}-{d}" for t in ("braiid", "book") for d in ("phone", "narrow", "tablet")]
ZONE = " > .hr-collapse-zone"
BUTTON = ZONE + " > button.hr-collapse"
DOTS = " > .hr-border-zone > .hr-border-dots"
STARTS_FOLDED = {"prf-a", "rem-folded", "rem-icon-folded", "skt-inner"}
# A chunk is 3rem, and the root font size is 14 px on a touch page.
CHUNK = 42

# Every foldable block in the text: what is drawn of its button, its dots and its
# info zone. A control is drawn when it has a box and nothing around it is transparent.
_BLOCKS = """() => {
  const seen = (e) => {
    if (!e || !e.getClientRects().length) return false;
    for (let n = e; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (Number(s.opacity) < 0.5 || s.visibility === 'hidden') return false;
    }
    return true;
  };
  const box = (e) => {
    if (!e || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect();
    return {left: r.left, right: r.right, top: r.top + scrollY, bottom: r.bottom + scrollY,
            x: r.left + r.width / 2, y: r.top + scrollY + r.height / 2, w: r.width, h: r.height};
  };
  return [...document.querySelectorAll('.manuscript .hr')]
    .filter((h) => h.querySelector(':scope > .hr-collapse-zone > button.hr-collapse') && h.getClientRects().length)
    .map((h) => {
      const at = (s) => h.querySelector(':scope > ' + s);
      const button = at('.hr-collapse-zone > button.hr-collapse');
      const dots = at('.hr-border-zone > .hr-border-dots');
      const icon = at('.hr-info-zone .icon');
      return {
        id: h.id || h.parentElement.id || h.className,
        starts: h.hasAttribute('data-start-collapsed'),
        folded: h.classList.contains('hr-collapsed'),
        block: box(h), content: box(at('.hr-content-zone')), info: box(at('.hr-info-zone')),
        button: box(button), drawn: seen(button), glyph: box(button.querySelector('svg')),
        dots: box(dots), dotsDrawn: seen(dots), icon: box(icon && icon.querySelector('svg')),
      };
    });
}"""


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    folder = tmp_path_factory.mktemp("touch_fold_button")
    for theme in ("braiid", "book"):
        with _chdir(folder):
            rsm.build(
                source=SOURCE,
                output_dir=str(folder),
                output_filename=f"{theme}.html",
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
def make_page(browser: Browser, site: str):
    contexts = []

    def _make(run: str) -> Page:
        theme, device = run.split("-", 1)
        ctx = browser.new_context(**DEVICES[device])
        contexts.append(ctx)
        page = ctx.new_page()
        page.goto(f"{site}/{theme}.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        page.add_style_tag(content="* { transition: none !important; }")
        return page

    yield _make
    for ctx in contexts:
        ctx.close()


def blocks(page: Page) -> list[dict]:
    found = page.evaluate(_BLOCKS)
    assert len(found) >= 10
    return found


def tap(page: Page, selector: str) -> None:
    loc = page.locator(selector)
    loc.scroll_into_view_if_needed()
    loc.tap()


def folded(page: Page, block: str) -> bool:
    return page.locator(f"{block}.hr-collapsed").count() == 1


def marks(page: Page) -> int:
    return page.locator(".manuscript .active").count()


class TestPlace:
    @pytest.mark.parametrize("run", TOUCH_RUNS)
    def test_only_the_blocks_that_start_folded_have_the_button(self, make_page, run: str):
        found = blocks(make_page(run))
        assert {b["id"] for b in found if b["drawn"]} == STARTS_FOLDED
        assert {b["id"] for b in found if b["starts"]} == STARTS_FOLDED

    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    def test_the_author_block_has_no_button(self, make_page, run: str):
        button = make_page(run).locator(".author-block > .hr > .hr-collapse-zone > button")
        assert button.count() == 1
        expect(button).to_be_hidden()

    @pytest.mark.parametrize("run", TOUCH_RUNS)
    def test_the_button_stays_in_place_when_the_block_opens(self, make_page, run: str):
        page = make_page(run)
        before = {b["id"]: b for b in blocks(page)}
        for name in STARTS_FOLDED:
            tap(page, f"#{name}{BUTTON}")
        after = {b["id"]: b for b in blocks(page)}
        assert {n for n, b in after.items() if b["drawn"]} == STARTS_FOLDED
        for name in STARTS_FOLDED:
            assert not after[name]["folded"]
            assert after[name]["button"]["x"] == pytest.approx(before[name]["button"]["x"], abs=0.5)
            offset = [b["button"]["y"] - b["block"]["top"] for b in (before[name], after[name])]
            assert offset[0] == pytest.approx(offset[1], abs=0.5), name

    @pytest.mark.parametrize("run", TOUCH_RUNS)
    def test_the_button_is_in_the_info_zone(self, make_page, run: str):
        for b in blocks(make_page(run)):
            if not b["drawn"]:
                continue
            assert b["button"]["left"] >= b["content"]["right"] - 0.5, b["id"]
            assert b["button"]["left"] >= b["info"]["left"] - 0.5, b["id"]
            assert b["button"]["right"] <= b["info"]["right"] + 0.5, b["id"]
            assert b["button"]["x"] == pytest.approx(b["info"]["x"], abs=1), b["id"]

    @pytest.mark.parametrize("run", TOUCH_RUNS)
    def test_the_button_is_on_the_line_of_the_dots(self, make_page, run: str):
        for b in blocks(make_page(run)):
            if b["drawn"]:
                assert b["glyph"]["y"] == pytest.approx(b["dots"]["y"], abs=1.5), b["id"]

    @pytest.mark.parametrize("run", TOUCH_RUNS)
    def test_all_buttons_are_in_one_column(self, make_page, run: str):
        """Also the button of a block in another block."""
        xs = [b["button"]["x"] for b in blocks(make_page(run)) if b["drawn"]]
        assert max(xs) - min(xs) <= 1, xs

    @pytest.mark.parametrize("run", TOUCH_RUNS)
    def test_the_button_and_the_icon_of_a_block_do_not_overlap(self, make_page, run: str):
        with_icon = [b for b in blocks(make_page(run)) if b["icon"]]
        by_id = {b["id"]: b for b in with_icon}
        assert set(by_id) == {"rem-icon", "rem-icon-folded"}
        shown = by_id["rem-icon-folded"]
        assert shown["drawn"]
        assert shown["icon"]["top"] >= shown["glyph"]["bottom"]
        assert shown["icon"]["bottom"] <= shown["block"]["bottom"] + 0.5
        # Without the button, the icon is on the first line.
        alone = by_id["rem-icon"]
        assert not alone["drawn"]
        assert alone["icon"]["top"] - alone["block"]["top"] < shown["icon"]["top"] - shown["block"]["top"] - 14

    @pytest.mark.parametrize("run", TOUCH_RUNS)
    def test_the_button_moves_nothing(self, make_page, run: str):
        """The text keeps its width, and a block without an icon keeps its height."""
        page = make_page(run)
        with_button = blocks(page)
        width = page.evaluate("() => document.documentElement.scrollWidth")
        assert width == page.viewport_size["width"]
        page.add_style_tag(content=".hr-collapse-zone { display: none !important; }")
        without = blocks(page)
        for a, b in zip(with_button, without, strict=True):
            assert a["content"]["left"] == pytest.approx(b["content"]["left"], abs=0.1), a["id"]
            assert a["content"]["w"] == pytest.approx(b["content"]["w"], abs=0.1), a["id"]
            if not a["icon"] and a["id"] != "rem-outer":
                assert a["block"]["h"] == pytest.approx(b["block"]["h"], abs=0.1), a["id"]


class TestTap:
    @pytest.mark.parametrize("run", TOUCH_RUNS)
    @pytest.mark.parametrize("block", ["#rem-folded", "#prf-a", "#rem-icon-folded", "#skt-inner"])
    def test_one_tap_opens_a_folded_block_and_one_tap_folds_it(self, make_page, run, block):
        page = make_page(run)
        button = page.locator(block + BUTTON)
        assert folded(page, block)
        expect(button).to_have_attribute("aria-expanded", "false")
        tap(page, block + BUTTON)
        assert not folded(page, block)
        expect(button).to_have_attribute("aria-expanded", "true")
        # The tap does only this: no block is selected and no menu is open.
        assert marks(page) == 0
        expect(page.locator("#hr-menu-singleton .hr-menu")).to_be_hidden()
        tap(page, block + BUTTON)
        assert folded(page, block)

    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    @pytest.mark.parametrize("block", ["#sec-a > .heading", "#thm-a", "#thm-inner"])
    def test_a_block_that_the_reader_folds_has_the_button_until_it_opens(
        self, make_page, run: str, block: str
    ):
        page = make_page(run)
        button = page.locator(block + BUTTON)
        expect(button).to_be_hidden()
        if block == "#thm-inner":
            # Its dots show once it is selected. The button does not.
            tap(page, block + " > .hr-content-zone > .hr-label .label")
            expect(button).to_be_hidden()
        tap(page, block + DOTS)
        page.locator('#hr-menu-singleton [data-role="collapse"]').tap()
        assert folded(page, block)
        expect(button).to_be_visible()
        tap(page, block + BUTTON)
        assert not folded(page, block)
        expect(button).to_be_hidden()

    @pytest.mark.parametrize("run", TOUCH_RUNS)
    def test_the_button_takes_taps_on_one_chunk(self, make_page, run: str):
        """A tap up to half a chunk from the middle, above, below and to the left,
        reaches the button. On the right the screen may end first."""
        page = make_page(run)
        selector = "#rem-folded" + BUTTON
        page.locator(selector).evaluate(
            "(e) => e.scrollIntoView({block: 'center', behavior: 'instant'})"
        )
        page.wait_for_timeout(1500)  # the minimap of a phone hides after a scroll
        missed = page.locator(selector).evaluate(
            """(button, half) => {
              const r = button.getBoundingClientRect();
              const x = r.left + r.width / 2, y = r.top + r.height / 2;
              return [[0, 0], [-half, 0], [0, -half], [0, half], [Math.min(half, innerWidth - 1 - x), 0]]
                .filter(([dx, dy]) => {
                  const at = document.elementFromPoint(x + dx, y + dy);
                  return !at || at.closest('button.hr-collapse') !== button;
                });
            }""",
            CHUNK / 2 - 1,
        )
        assert missed == []

    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    def test_the_dots_still_open_the_menu(self, make_page, run: str):
        page = make_page(run)
        tap(page, "#rem-folded" + DOTS)
        expect(page.locator("#hr-menu-singleton .hr-menu")).to_be_visible()
        assert folded(page, "#rem-folded")

    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    def test_a_tap_on_the_title_still_selects_the_block(self, make_page, run: str):
        page = make_page(run)
        tap(page, "#rem-folded > .hr-content-zone > .hr-label .label")
        assert folded(page, "#rem-folded")
        assert page.locator("#rem-folded.active").count() == 1

    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    def test_a_button_that_is_not_drawn_takes_no_tap(self, make_page, run: str):
        page = make_page(run)
        inner = "#thm-inner"
        page.locator(inner).scroll_into_view_if_needed()
        assert page.locator(inner + BUTTON).evaluate(
            """(b) => { const z = b.closest('.hr').querySelector(':scope > .hr-info-zone').getBoundingClientRect();
              const at = document.elementFromPoint(z.left + z.width / 2, z.top + 20);
              return !(at && at.closest('button.hr-collapse')); }"""
        )


class TestLook:
    @pytest.mark.parametrize("scheme", ["light", "dark"])
    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    def test_the_chevron_stands_out_from_the_page(self, make_page, run: str, scheme: str):
        """At least 3:1, on an open and on a folded block (WCAG 1.4.11)."""
        page = make_page(run)
        page.emulate_media(color_scheme=scheme)
        page.wait_for_timeout(200)
        for block in ("#prf-a", "#rem-folded"):
            if block == "#prf-a":
                tap(page, block + BUTTON)
            ratio = page.locator(f"{block}{BUTTON} svg").evaluate(
                """(svg) => {
                  const c = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
                  const lum = (color) => {
                    c.clearRect(0, 0, 1, 1); c.fillStyle = color; c.fillRect(0, 0, 1, 1);
                    const [r, g, b] = [...c.getImageData(0, 0, 1, 1).data].slice(0, 3)
                      .map((v) => v / 255).map((v) => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
                    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
                  };
                  const s = getComputedStyle(svg);
                  const ink = lum(s.stroke === 'none' ? s.color : s.stroke);
                  const probe = document.createElement('span');
                  probe.style.color = 'var(--surface-page)';
                  document.querySelector('.manuscriptwrapper').append(probe);
                  const page = lum(getComputedStyle(probe).color);
                  probe.remove();
                  return (Math.max(ink, page) + 0.05) / (Math.min(ink, page) + 0.05);
                }"""
            )
            assert ratio >= 3, (block, ratio)

    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    def test_the_chevron_is_not_smaller_than_the_dots(self, make_page, run: str):
        for b in blocks(make_page(run)):
            if b["drawn"]:
                assert min(b["glyph"]["w"], b["glyph"]["h"]) >= 14, b["id"]


class TestElsewhere:
    @pytest.mark.parametrize("theme", ["braiid", "book"])
    def test_a_computer_keeps_the_button_left_of_the_dots(self, make_page, theme: str):
        page = make_page(f"{theme}-computer")
        for b in blocks(page):
            if b["button"] and b["dots"]:
                assert b["button"]["x"] < b["dots"]["x"], b["id"]

    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    def test_no_button_is_printed(self, make_page, run: str):
        page = make_page(run)
        page.emulate_media(media="print")
        assert not any(b["button"] for b in blocks(page))

    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone"])
    def test_a_tooltip_and_a_pinned_copy_have_no_button(self, make_page, run: str):
        page = make_page(run)
        tap(page, 'p a.reference[href="#rem-icon-folded"]')
        tip = page.locator(".tooltipster-base")
        expect(tip).to_be_visible()
        shown = """(e) => [...e.querySelectorAll('.hr-collapse-zone button.hr-collapse')]
          .filter((b) => b.getClientRects().length).length"""
        assert tip.evaluate(shown) == 0
        tip.locator(".ref-pin").tap()
        # Pinning opens the sheet with the pinned blocks.
        expect(page.locator("#rsm-sidebar.open")).to_be_visible()
        expect(page.locator(".rail-pinned-body [data-pin-target]")).to_be_visible()
        assert page.locator(".rail-pinned-body").evaluate(shown) == 0
