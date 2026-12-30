"""Interactive tests: where taps land on a touch page (rsm-p8w3).

A touch page is a page with html.touch: a phone, a tablet, or a page that is
used with a mouse after the docs' Touch switch has set the class.

- On a phone the dependency lens bar, the Back pill and the shared view pill
  are above the bottom bar, and above the sheet while the sheet is open.
- A tap on the affiliation mark of an author shows its tooltip.
- A tap on the drawn box of a control reaches that control, also where the
  unseen tap area of another control covers it.
- Small controls have an unseen tap area that is larger than their drawn box:
  two thirds of a chunk for a mark inside running text and one chunk for a
  control that stands alone. Two controls that are closer than that share the
  space between them.
- The rows of the block menu, of the block tree, of the Contents list and of
  the Proof list are two thirds of a chunk high.

The tap areas do not change the look of the page, so these tests read boxes
and ask the browser which element is at a point.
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
        "viewport": {"width": 390, "height": 844},
        "is_mobile": True,
        "has_touch": True,
    },
    "tablet": {
        "viewport": {"width": 768, "height": 1024},
        "is_mobile": True,
        "has_touch": True,
    },
    "computer": {"viewport": {"width": 1280, "height": 800}},
}
THEMES = ["braiid", "book"]

# A shared view with nothing changed in it: {"v": 1}. A page that is opened
# with it shows the shared view pill.
SHARED_VIEW = "?view=eyJ2IjoxfQ"

DOTS = " > .hr-border-zone > .hr-border-dots"
BAR = ".rail-strip"
SHEET = "#rsm-sidebar"
LENS_BAR = ".deplens-bar"
BACK_PILL = ".rsm-back-pill.is-visible"
SHARED_PILL = ".rsm-shared-pill"
TIP = ".tooltipster-base"
MARK_SUP = ".author-names sup[data-affiliation]"
STEP_REF = '#stp-two a.reference[href="#stp-one"]'

_OPEN_TIPS = """() => jQuery.tooltipster.instances()
  .filter((i) => ['appearing', 'stable'].includes(i.status().state))
  .map((i) => i.elementOrigin().localName)"""


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """The fixture page in both skins, served over HTTP."""
    folder = tmp_path_factory.mktemp("touch_areas")
    shutil.copy(FIXTURES / "figure-light.png", folder / "figure-light.png")
    for theme in THEMES:
        with _chdir(folder):
            rsm.build(
                source=(FIXTURES / "touch_areas.rsm").read_text(),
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


def _open(
    browser: Browser, site: str, run: str, query: str = "", touch: bool | None = None
):
    """Open the fixture page for a run such as "braiid-phone"."""
    theme, device = run.split("-", 1)
    ctx = browser.new_context(**DEVICES[device])
    page = ctx.new_page()
    page.goto(f"{site}/{theme}.html{query}")
    page.wait_for_function(RSM_READY, timeout=10_000)
    if touch:
        page.evaluate("() => document.documentElement.classList.add('touch')")
    page.add_style_tag(content="* { transition: none !important; }")
    return ctx, page


@pytest.fixture
def make_page(browser: Browser, site: str):
    contexts = []

    def _make(run: str, query: str = "", touch: bool | None = None) -> Page:
        ctx, page = _open(browser, site, run, query, touch)
        contexts.append(ctx)
        return page

    yield _make
    for ctx in contexts:
        ctx.close()


def box(page: Page, selector: str) -> dict:
    """The drawn box of the first element that matches and is laid out."""
    found = page.evaluate(
        """(sel) => {
          const el = [...document.querySelectorAll(sel)].find((e) => e.getClientRects().length);
          if (!el) return null;
          const r = el.getBoundingClientRect();
          return {x: r.x, y: r.y, w: r.width, h: r.height, right: r.right, bottom: r.bottom};
        }""",
        selector,
    )
    assert found, f"nothing is drawn for {selector}"
    return found


def overlap(a: dict, b: dict) -> bool:
    return (
        a["x"] < b["right"]
        and b["x"] < a["right"]
        and a["y"] < b["bottom"]
        and b["y"] < a["bottom"]
    )


def tap(page: Page, selector: str) -> None:
    """Tap the centre of the first element that matches."""
    loc = page.locator(selector).first
    loc.scroll_into_view_if_needed()
    loc.tap()


def open_tips(page: Page) -> list[str]:
    return page.evaluate(_OPEN_TIPS)


def start_lens(page: Page, step: str = "#stp-two", role: str = "deplens-up") -> None:
    """Show what the step rests on, or what rests on it, from its menu."""
    tap(page, step + DOTS)
    expect(page.locator("#hr-menu-singleton .hr-menu")).to_be_visible()
    tap(page, f'#hr-menu-singleton [data-role="{role}"]')
    expect(page.locator(LENS_BAR)).to_be_visible()


def jump(page: Page, link: str = STEP_REF) -> None:
    """Follow a reference in the text, which shows the Back pill."""
    tap(page, link)
    expect(page.locator(TIP)).to_be_visible()
    tap(page, link)
    expect(page.locator(BACK_PILL)).to_be_visible()


def open_sheet(page: Page, view: str = "document") -> None:
    tap(page, f'{BAR} .rail-strip-btn[data-view="{view}"]')
    expect(page.locator(f"{SHEET}.open")).to_be_visible()
    # The pills read the sheet's height from --rail-sheet-h, which sidebar.js
    # sets from a ResizeObserver. The browser runs it before the next frame is
    # drawn, so a reader never sees the old value, but a test can measure in
    # between (rsm-q7gt).
    page.wait_for_function(
        """(sel) => getComputedStyle(document.documentElement)
             .getPropertyValue('--rail-sheet-h').trim()
             === document.querySelector(sel).offsetHeight + 'px'""",
        arg=SHEET,
    )


# ---- 1. The lens bar and the pills on a phone ---------------------------------


class TestFloatingBarsOnPhone:
    @pytest.mark.parametrize("theme", THEMES)
    def test_lens_bar_is_above_the_bottom_bar(self, make_page, theme: str):
        page = make_page(f"{theme}-phone")
        start_lens(page)
        assert box(page, LENS_BAR)["bottom"] <= box(page, BAR)["y"]
        # Every button of the bottom bar takes a tap at its centre.
        covered = page.evaluate(
            """(bar) => [...document.querySelectorAll(bar + ' .rail-strip-btn')]
              .filter((b) => b.getClientRects().length)
              .filter((b) => {
                const r = b.getBoundingClientRect();
                const at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
                return !b.contains(at);
              }).map((b) => b.dataset.view)""",
            BAR,
        )
        assert covered == []

    @pytest.mark.parametrize("theme", THEMES)
    def test_pills_are_above_the_open_sheet(self, make_page, theme: str):
        page = make_page(f"{theme}-phone", SHARED_VIEW)
        bar_top = box(page, BAR)["y"]
        assert box(page, SHARED_PILL)["bottom"] <= bar_top
        jump(page)
        assert box(page, BACK_PILL)["bottom"] <= bar_top

        open_sheet(page)
        sheet_top = box(page, SHEET)["y"]
        assert box(page, BACK_PILL)["bottom"] <= sheet_top
        assert box(page, SHARED_PILL)["bottom"] <= sheet_top
        assert box(page, BACK_PILL)["y"] >= 0

    @pytest.mark.parametrize("theme", THEMES)
    def test_lens_bar_is_above_the_open_sheet(self, make_page, theme: str):
        page = make_page(f"{theme}-phone")
        # The step is put at the top of the window, so that the sheet does not
        # cover it.
        page.evaluate(
            "() => document.querySelector('#stp-two').scrollIntoView({block: 'start'})"
        )
        open_sheet(page, "pinned")
        page.locator("#stp-two" + DOTS).tap()
        expect(page.locator("#hr-menu-singleton .hr-menu")).to_be_visible()
        page.locator('#hr-menu-singleton [data-role="deplens-up"]').tap()
        expect(page.locator(LENS_BAR)).to_be_visible()
        expect(page.locator(f"{SHEET}.open")).to_be_visible()
        assert box(page, LENS_BAR)["bottom"] <= box(page, SHEET)["y"]

    @pytest.mark.parametrize("theme", THEMES)
    def test_pills_are_above_the_lens_bar(self, make_page, theme: str):
        page = make_page(f"{theme}-phone", SHARED_VIEW)
        start_lens(page)
        # The reference is in the step that the lens is on, so the taps on it
        # leave the lens on.
        jump(page)
        lens = box(page, LENS_BAR)
        assert lens["bottom"] <= box(page, BAR)["y"]
        for pill in (BACK_PILL, SHARED_PILL):
            assert not overlap(box(page, pill), lens), pill
            assert box(page, pill)["bottom"] <= lens["y"], pill

    def test_nothing_moves_on_a_tablet_or_a_computer(self, make_page):
        # The lens bar and the pills keep their place at the bottom of the
        # window where the sidebar is beside the text.
        for device in ("tablet", "computer"):
            page = make_page(f"braiid-{device}", SHARED_VIEW)
            height = page.viewport_size["height"]
            rem = page.evaluate(
                "() => parseFloat(getComputedStyle(document.documentElement).fontSize)"
            )
            assert height - box(page, SHARED_PILL)["bottom"] == pytest.approx(
                1.25 * rem, abs=0.5
            )
            bottom = page.evaluate(
                "() => getComputedStyle(document.querySelector('.rsm-back-pill')).bottom"
            )
            assert float(bottom.removesuffix("px")) == pytest.approx(
                1.25 * rem, abs=0.5
            )


# ---- 2. The affiliation mark of an author --------------------------------------


class TestAffiliationMark:
    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone", "braiid-computer"])
    def test_a_tap_shows_the_tooltip_and_the_next_tap_only_closes_it(
        self, make_page, run: str
    ):
        # The computer run is a page that has html.touch and is used with a
        # mouse, as after the docs' Touch switch.
        mouse = run.endswith("computer")
        page = make_page(run, touch=mouse)
        press = (
            (lambda sel: page.locator(sel).first.click())
            if mouse
            else (lambda sel: tap(page, sel))
        )
        if mouse:
            page.mouse.move(1, 1)
        press(MARK_SUP)
        expect(page.locator(TIP)).to_be_visible()
        assert open_tips(page) == ["sup"]
        expect(page.locator(TIP)).to_contain_text("Example University")

        # The next tap is on a reference. It closes the tooltip and does
        # nothing else.
        press('#par-one a.reference[href="#thm-a"]')
        page.wait_for_function(f"() => ({_OPEN_TIPS})().length === 0", timeout=3000)
        assert page.evaluate("() => location.hash") == ""
        assert (
            page.evaluate(
                "() => [...document.querySelectorAll('.manuscript .hr.active')].length"
            )
            == 0
        )

    def test_a_second_tap_on_the_mark_closes_the_tooltip(self, make_page):
        page = make_page("braiid-phone")
        tap(page, MARK_SUP)
        expect(page.locator(TIP)).to_be_visible()
        tap(page, MARK_SUP)
        page.wait_for_function(f"() => ({_OPEN_TIPS})().length === 0", timeout=3000)

    def test_pointing_still_shows_the_tooltip_on_a_computer(self, make_page):
        page = make_page("braiid-computer")
        page.locator(MARK_SUP).first.hover()
        expect(page.locator(TIP)).to_be_visible()
        expect(page.locator(TIP)).to_contain_text("Example University")
        page.mouse.move(600, 500)
        page.wait_for_function(f"() => ({_OPEN_TIPS})().length === 0", timeout=3000)


# ---- 3 and 4. Tap areas -------------------------------------------------------

# Checks the tap area of controls. Each row is [name, selector, width, height,
# mode, count]: the first `count` drawn elements that match must take taps on
# every point of their drawn box, and on a centred area of width x height.
#
# A side of the area may be shorter only where the window or the content of a
# scrolling box ends, or where another control is. In the mode "half" the
# control must then reach at least to the middle of the space between the two
# drawn boxes. In the mode "either" any control may take the space between
# them.
_CHECK = r"""(rows) => {
  const BASIC = 'a, button, [role="button"], label, summary, input, select, textarea, '
    + '.hr-border-dots, .author-name-text, .author-names sup';
  const controlOf = (el) => {
    for (let n = el; n && n.closest; n = n.parentElement) {
      if (n.matches(BASIC) || [...n.classList].some((c) => c.startsWith('nt-'))) return n;
    }
    return null;
  };
  const desc = (e) => !e ? 'nothing'
    : e.localName + (e.id ? '#' + e.id : '') + '.' + [...e.classList].slice(0, 3).join('.');
  const seen = (el) => {
    if (!el.getClientRects().length) return false;
    const own = getComputedStyle(el);
    if (own.visibility !== 'visible' || own.pointerEvents === 'none') return false;
    for (let n = el; n; n = n.parentElement) {
      if (Number(getComputedStyle(n).opacity) === 0) return false;
    }
    return true;
  };
  const boxOf = (el) => el.getClientRects()[0];
  const inBox = (b, x, y) => x >= b.left && x <= b.right && y >= b.top && y <= b.bottom;
  // Whether the point is outside the window or outside a box that cuts off
  // what is in it. With `content`, the padding of such a box is outside it:
  // an area that reached into the padding would add to what the box scrolls.
  const cutOff = (el, x, y, content) => {
    if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return true;
    for (let n = el.parentElement; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.overflowX === 'visible' && s.overflowY === 'visible') continue;
      const b = n.getBoundingClientRect();
      const px = (v) => (content ? parseFloat(v) : 0);
      const inner = {
        left: b.left + px(s.paddingLeft), right: b.right - px(s.paddingRight),
        top: b.top + px(s.paddingTop), bottom: b.bottom - px(s.paddingBottom),
      };
      // A point on the edge is already outside: the hit test gives it to
      // what is behind the box.
      if (!(x > inner.left && x < inner.right && y > inner.top && y < inner.bottom)) return true;
    }
    return false;
  };
  const failures = [];
  const sizes = {};
  for (const [name, selector, width, height, mode, count] of rows) {
    const els = [...document.querySelectorAll(selector)].filter(seen).slice(0, count);
    if (!els.length) { failures.push(name + ': nothing is drawn for ' + selector); continue; }
    for (const el of els) {
      el.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'});
      const r = boxOf(el);
      const hits = (x, y) => {
        const at = document.elementFromPoint(x, y);
        return !!at && (at === el || el.contains(at));
      };
      const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      const qx = r.width / 4, qy = r.height / 4;
      const points = [[cx, cy], [r.left + 1, cy], [r.right - 1, cy], [cx, r.top + 1], [cx, r.bottom - 1],
        [cx - qx, cy - qy], [cx + qx, cy - qy], [cx - qx, cy + qy], [cx + qx, cy + qy]];
      for (const [x, y] of points) {
        if (hits(x, y) || cutOff(el, x, y)) continue;
        const at = document.elementFromPoint(x, y);
        const other = controlOf(at);
        // Two drawn boxes that overlap: either control may take the point.
        if (other && other !== el && inBox(boxOf(other), x, y)) continue;
        // Under the area of other dots, handrails.js gives the tap to the dots
        // whose drawn box it is on. TestDrawnBoxTakesTheTap taps such places.
        if (other && [el, other].every((e) => e.matches('.hr-border-dots'))) continue;
        failures.push(`${name}: a point of the drawn box (${Math.round(x - r.left)}, `
          + `${Math.round(y - r.top)} of ${Math.round(r.width)}x${Math.round(r.height)}) goes to ${desc(at)}`);
      }
      const sides = {
        left: [-1, 0, r.left, width - r.width], right: [1, 0, r.right, width - r.width],
        up: [0, -1, r.top, height - r.height], down: [0, 1, r.bottom, height - r.height],
      };
      const reached = {};
      for (const [side, [dx, dy, edge, extra]] of Object.entries(sides)) {
        const need = Math.max(0, extra / 2);
        let reach = 0;
        let x = cx, y = cy;
        for (let d = 0.5; d < need; d += 1) {
          x = dx ? edge + dx * d : cx;
          y = dy ? edge + dy * d : cy;
          if (!hits(x, y)) break;
          reach = d + 0.5;
        }
        reached[side] = reach;
        if (reach >= need - 1 || cutOff(el, x, y, true)) continue;
        const at = document.elementFromPoint(x, y);
        // The next control on this side, within the size that is asked for.
        let other = null;
        for (let d = reach + 0.5; d < need && !other; d += 1) {
          const found = controlOf(document.elementFromPoint(dx ? edge + dx * d : cx, dy ? edge + dy * d : cy));
          if (found && found !== el) other = found;
        }
        if (other) {
          if (mode === 'either') continue;
          const o = boxOf(other);
          // The space on this side belongs to the other control only when
          // its drawn box is on this side.
          const gap = {
            left: r.left - o.right, right: o.left - r.right, up: r.top - o.bottom, down: o.top - r.bottom,
          }[side];
          if (gap >= -1 && reach >= gap / 2 - 1) continue;
          failures.push(gap < -1
            ? `${name}: ${side} reaches ${reach} px of ${need}, then the area of ${desc(other)}, which is not on that side`
            : `${name}: ${side} reaches ${reach} px, less than half of the ${Math.round(gap)} px to ${desc(other)}`);
          continue;
        }
        failures.push(`${name}: ${side} reaches ${reach} px of ${need}, then ${desc(at)}`);
      }
      if (!(name in sizes)) {
        sizes[name] = [Math.round(r.width + reached.left + reached.right),
          Math.round(r.height + reached.up + reached.down)];
      }
    }
  }
  return {failures, sizes};
}"""

# The fold label is drawn by a ::after, so it is found by the points that go to
# the element that it belongs to. Returns the height of that run of points for
# each fold label.
_FOLD_LABEL_HEIGHTS = """() => [...document.querySelectorAll(
    '.manuscript .hr.step.hr-collapsed > .hr-content-zone[data-fold-label], '
    + '.manuscript .hr.hr-labeled.hr-collapsed > .hr-content-zone > .hr-label[data-fold-label]')]
  .map((host) => {
    host.scrollIntoView({block: 'center', behavior: 'instant'});
    const r = host.getBoundingClientRect();
    let n = 0;
    for (let y = r.top - 40; y < r.bottom + 40; y += 1) {
      if (document.elementFromPoint(r.left + 20, y) === host) n += 1;
    }
    return n;
  })"""

# For each fold label: the padding above its words and half the height of its
# letters. The padding is rounded up to a whole pixel.
_FOLD_LABEL_PADS = """() => [...document.querySelectorAll(
    '.manuscript .hr.step.hr-collapsed > .hr-content-zone[data-fold-label], '
    + '.manuscript .hr.hr-labeled.hr-collapsed > .hr-content-zone > .hr-label[data-fold-label]')]
  .map((host) => {
    const label = getComputedStyle(host, '::after');
    return parseFloat(label.paddingTop) + parseFloat(label.fontSize) / 2;
  })"""

# A chunk is 3rem, and the root font size is 14 px on a phone and on a tablet.
CHUNK = 3 * 14
TWO_THIRDS = 2 * CHUNK // 3
MARK = TWO_THIRDS
ALONE = CHUNK

# The unseen area of a control is a pseudo-element. Returns its width and its
# height for the first drawn element that matches.
_AREA = """([selector, pseudo]) => {
  const el = [...document.querySelectorAll(selector)].find((e) => e.getClientRects().length);
  const area = getComputedStyle(el, pseudo);
  return [parseFloat(area.width), parseFloat(area.height)];
}"""

# Controls in the text. A row with no size is checked for its drawn box only.
TEXT_ROWS = [
    ["citation number", ".manuscript a.cite", MARK, MARK, "either", 3],
    ["footnote marker", ".manuscript a.note-marker", MARK, MARK, "either", 1],
    ["notation symbol", ".manuscript mjx-mi.nt-eig", MARK, MARK, "either", 1],
    [
        "affiliation mark",
        ".author-names sup[data-affiliation]",
        MARK,
        MARK,
        "either",
        2,
    ],
    ["bibliography DOI", ".manuscript a.bibitem-doi", MARK, MARK, "either", 1],
    ["bibliography Link", ".manuscript a.bibitem-url", MARK, MARK, "either", 1],
    ["cited arrow", ".manuscript a.backlink", MARK, MARK, "either", 4],
    ["author contact icon", ".manuscript a.author-contact", ALONE, ALONE, "half", 2],
    ["tab label", ".manuscript label.tab-label", ALONE, ALONE, "half", 2],
    ["block dots", ".manuscript .hr-border-dots", ALONE, ALONE, "either", 30],
    ["fold button", ".manuscript .hr-collapse-zone > .hr-collapse", ALONE, ALONE, "either", 1],
    ["calc reason mark", ".manuscript .calc .hr-collapse", ALONE, ALONE, "either", 2],
    ["author name", ".manuscript .author-name-text", 0, 0, "either", 2],
    ["reference", ".manuscript a.reference:not(.cite, .backlink)", 0, 0, "either", 8],
    ["aside phrase", ".manuscript a.aside-phrase", 0, 0, "either", 2],
]

STRIP_ROWS = [["strip button", ".rail-strip .rail-strip-btn", ALONE, ALONE, "half", 9]]
HEAD_ROW = [
    "Close and switch view",
    ".rail-head :is(.rail-head-close, .rail-head-views)",
    ALONE,
    ALONE,
    "half",
    2,
]
SHEET_TAB_ROW = ["sheet tab", ".rail-tab", ALONE, ALONE, "half", 2]
# The rows of each sidebar view, by the name of the view.
VIEW_ROWS = {
    "contents": [
        ["Contents switch", ".toc-switch-btn", ALONE, ALONE, "half", 3],
        ["Contents graph node", ".rail-doc-map a.toc-node", ALONE, ALONE, "half", 3],
    ],
    "notation": [
        ["Notation Rename", ".rail-notation-apply", ALONE, ALONE, "half", 1],
        ["Notation locate", ".rail-notation-locate", ALONE, ALONE, "half", 1],
        ["Notation reset", ".rail-notation-reset", ALONE, ALONE, "half", 1],
    ],
    "steps": [["Proof graph node", ".rail-map a.toc-node", ALONE, ALONE, "half", 14]],
    "state": [["show more", ".rail-goal-toggle", ALONE, ALONE, "half", 1]],
    "reading": [["Reading tile", ".reading-opt", ALONE, ALONE, "half", 30]],
}
PIN_ROWS = [
    ["Unpin", ".rail-pinned-body .pin-unpin", ALONE, ALONE, "half", 3],
    ["Go to", ".rail-pinned-body .pin-goto", ALONE, ALONE, "half", 3],
]
TIP_PIN_ROWS = [["tooltip pin button", f"{TIP} .ref-pin", ALONE, ALONE, "half", 1]]
BACK_PILL_ROWS = [["Back pill", BACK_PILL, ALONE, ALONE, "half", 1]]
LENS_ROWS = [
    ["lens bar Also", f"{LENS_BAR} .deplens-add", ALONE, ALONE, "half", 1],
    ["lens bar Clear", f"{LENS_BAR} .deplens-exit", ALONE, ALONE, "half", 1],
]

TOUCH_RUNS = ["braiid-phone", "braiid-tablet", "book-phone", "book-tablet"]

# The names of a view on the phone: its button in the bottom bar and its tab in
# the sheet.
PHONE_VIEWS = {
    "contents": ("document", "doc-map"),
    "notation": ("document", "notation"),
    "steps": ("proof", "proof-map"),
    "state": ("proof", "state"),
    "reading": ("reading", None),
    "pinned": ("pinned", None),
}


def check(page: Page, rows: list) -> dict:
    """Check the rows on the page as it is. Returns the size of each tap area."""
    result = page.evaluate(_CHECK, rows)
    assert not result["failures"], "\n".join(result["failures"])
    return result["sizes"]


def is_phone(page: Page) -> bool:
    return page.viewport_size["width"] < 768


def panel_open(page: Page) -> bool:
    return page.evaluate("() => document.documentElement.matches('.rail-open')")


def show_view(page: Page, view: str) -> None:
    """Open a view of the sidebar, from any state."""
    if is_phone(page):
        button, tab = PHONE_VIEWS[view]
        in_bar = page.locator(f'{BAR} .rail-strip-btn[data-view="{button}"]')
        if in_bar.get_attribute("aria-pressed") != "true":
            in_bar.tap()
        if tab:
            page.locator(f'{SHEET} .rail-tab[data-view="{tab}"]').tap()
    else:
        if panel_open(page):
            page.locator(".rail-head-close").tap()
        page.locator(f'{BAR} .rail-strip-btn[data-view="{view}"]').tap()
    expect(page.locator(f"{SHEET}.open")).to_be_visible()


def highlight_step(page: Page) -> None:
    """Tap the first word of a step, so that the Proof views have their content."""
    words = page.locator("#stp-two .statement p")
    words.scroll_into_view_if_needed()
    words.tap(position={"x": 8, "y": 8})
    assert page.evaluate(
        "() => !!document.querySelector('#stp-two.active, #stp-two .active')"
    )


def close_panel(page: Page) -> None:
    if is_phone(page):
        page.locator(f'{BAR} .rail-strip-btn[data-view][aria-pressed="true"]').tap()
    else:
        page.locator(".rail-head-close").tap()
    assert not panel_open(page)


def close_tips(page: Page) -> None:
    page.evaluate("() => jQuery.tooltipster.instances().forEach((i) => i.close())")
    page.wait_for_function(
        "() => jQuery.tooltipster.instances().every((i) => i.status().state === 'closed')",
        timeout=5000,
    )


def pin_from_tooltip(page: Page, link: str) -> None:
    tap(page, link)
    expect(page.locator(f"{TIP} .ref-pin")).to_be_visible()
    page.locator(f"{TIP} .ref-pin").tap()
    close_tips(page)


@pytest.fixture
def touch_page(request, make_page) -> Page:
    page = make_page(request.param)
    # On a phone the minimap shows for a moment after each scroll, over the
    # right edge of the text, and these tests scroll to each control.
    page.add_style_tag(content="nav.rsm-minimap { display: none !important; }")
    return page


@pytest.mark.parametrize("touch_page", TOUCH_RUNS, indirect=True)
class TestTapAreas:
    def test_controls_in_the_text(self, touch_page: Page):
        page = touch_page
        check(page, TEXT_ROWS)
        # check() only finds an area that is too small. These areas have no
        # control near them, so they are a chunk, or two thirds of one, and
        # no more.
        assert (
            page.evaluate("() => getComputedStyle(document.documentElement).fontSize")
            == f"{CHUNK // 3}px"
        )
        for selector, pseudo, size in (
            (".manuscript .hr-border-dots", "::before", ALONE),
            (".manuscript .hr-collapse-zone > .hr-collapse", "::after", ALONE),
            (".manuscript .calc .hr-collapse", "::after", ALONE),
            (".manuscript a.cite", "::after", MARK),
        ):
            assert page.evaluate(_AREA, [selector, pseudo]) == pytest.approx(
                [size, size], abs=0.5
            ), selector
        for selector in (".manuscript a.author-contact", ".manuscript label.tab-label"):
            assert page.evaluate(_AREA, [selector, "::after"])[1] == pytest.approx(
                ALONE, abs=0.5
            ), selector
        heights = page.evaluate(_FOLD_LABEL_HEIGHTS)
        assert len(heights) == 2
        assert min(heights) >= ALONE - 1
        for pad in page.evaluate(_FOLD_LABEL_PADS):
            assert ALONE / 2 <= pad < ALONE / 2 + 1

    def test_sidebar_views(self, touch_page: Page):
        page = touch_page
        highlight_step(page)
        if not is_phone(page):
            check(page, STRIP_ROWS)
            # A button of the strip is drawn one chunk wide and high, so its
            # area is its drawn box.
            button = box(page, f"{BAR} .rail-strip-btn")
            assert page.evaluate(
                _AREA, [f"{BAR} .rail-strip-btn", "::after"]
            ) == pytest.approx([button["w"], button["h"]], abs=0.5)
        for view, view_rows in VIEW_ROWS.items():
            show_view(page, view)
            rows = list(view_rows)
            if not is_phone(page):
                rows.append(HEAD_ROW)
            elif PHONE_VIEWS[view][1]:
                rows.append(SHEET_TAB_ROW)
            check(page, rows)

    def test_pins_pills_and_the_lens_bar(self, touch_page: Page):
        page = touch_page
        ref = '#par-one a.reference[href="#thm-a"]'
        tap(page, ref)
        # A tooltip fades in from opacity 0, and check() takes a control at
        # opacity 0 as not drawn.
        page.wait_for_function(
            "() => jQuery.tooltipster.instances().some((i) => i.status().state === 'stable')",
            timeout=5000,
        )
        check(page, TIP_PIN_ROWS)
        close_tips(page)
        for link in (
            ref,
            '#par-one a.reference[href="#eq-one"]',
            "#par-one a.note-marker",
        ):
            pin_from_tooltip(page, link)
        show_view(page, "pinned")
        check(page, PIN_ROWS)
        close_panel(page)

        start_lens(page)
        check(page, LENS_ROWS)
        jump(page)
        check(page, [*BACK_PILL_ROWS, *LENS_ROWS])

    def test_tap_areas_add_no_sideways_scroll(self, touch_page: Page):
        page = touch_page
        highlight_step(page)
        assert page.evaluate(
            "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        )
        for view in (*VIEW_ROWS, "pinned"):
            show_view(page, view)
            scrolls = page.evaluate(
                """(sheet) => [document.querySelector(sheet), ...document.querySelectorAll(sheet + ' *')]
                  .filter((e) => e.getClientRects().length
                    && !['visible', 'clip'].includes(getComputedStyle(e).overflowX)
                    && e.scrollWidth > e.clientWidth)
                  .map((e) => e.className)""",
                SHEET,
            )
            assert scrolls == [], view


# The box of a graph node is the box of what is drawn for it: its tooltip is
# placed from that box.
_NODE_BOXES = """(sel) => [...document.querySelectorAll(sel)]
  .filter((a) => a.getClientRects().length)
  .map((a) => {
    const own = a.getBoundingClientRect();
    const parts = [...a.querySelectorAll('.toc-num')].map((e) => e.getBoundingClientRect());
    const union = [Math.min(...parts.map((r) => r.left)), Math.min(...parts.map((r) => r.top)),
      Math.max(...parts.map((r) => r.right)), Math.max(...parts.map((r) => r.bottom))];
    return [[own.left, own.top, own.right, own.bottom], union];
  })"""


@pytest.mark.parametrize("touch_page", TOUCH_RUNS, indirect=True)
def test_a_graph_node_keeps_the_box_of_its_drawing(touch_page: Page):
    page = touch_page
    # The Proof graph shows the proof of the highlighted step.
    highlight_step(page)
    for view, selector in (("contents", ".rail-doc-map a.toc-node"), ("steps", ".rail-map a.toc-node")):
        show_view(page, view)
        boxes = page.evaluate(_NODE_BOXES, selector)
        assert boxes, view
        for own, union in boxes:
            assert own == pytest.approx(union, abs=0.5), view


def test_graph_nodes_have_no_larger_tap_area_without_touch(make_page):
    page = make_page("braiid-computer")
    page.locator(f'{BAR} .rail-strip-btn[data-view="contents"]').click()
    expect(page.locator(f"{SHEET}.open")).to_be_visible()
    outside = page.evaluate(
        """() => [...document.querySelectorAll('.rail-doc-map a.toc-node')]
          .filter((a) => a.getClientRects().length)
          .map((a) => {
            const r = a.querySelector('.toc-num').getBoundingClientRect();
            const at = document.elementFromPoint(r.left - 3, r.top + r.height / 2);
            return !a.contains(at);
          })"""
    )
    assert outside and all(outside)


def test_reading_tiles_keep_their_drawn_size(make_page):
    # The tiles are drawn larger on a phone than on a tablet, and the tap area
    # is the same on both.
    for device, drawn in (("phone", 44), ("tablet", 31.5)):
        page = make_page(f"braiid-{device}")
        show_view(page, "reading")
        tile = box(page, ".reading-opt")
        assert (tile["w"], tile["h"]) == (drawn, drawn)


def test_a_page_without_touch_has_no_larger_tap_areas(make_page):
    page = make_page("braiid-computer")
    page.mouse.move(1, 1)
    for name, selector, *_ in TEXT_ROWS:
        if name in ("block dots", "calc reason mark"):
            continue
        # A point 3 px left of the drawn box is on something else.
        outside = page.evaluate(
            """(sel) => {
              const el = [...document.querySelectorAll(sel)].find((e) => e.getClientRects().length);
              el.scrollIntoView({block: 'center', behavior: 'instant'});
              const r = el.getClientRects()[0];
              const at = document.elementFromPoint(r.left - 3, r.top + r.height / 2);
              return !at || !(at === el || el.contains(at));
            }""",
            selector,
        )
        assert outside, name


# ---- 5. The height of the rows of the menu and of the lists --------------------

MENU_ROWS = "#hr-menu-singleton .hr-menu > :is(.hr-menu-item, .hr-menu-label)"
TREE_ROWS = "#hr-menu-singleton .hr-menu-tree-row"
CONTENTS_ROWS = ".rail-doc-map ul.contents a"
PROOF_ROWS = ".rail-proof-link"

# For each drawn row: its height, its minimum height, and the space above and
# below the words of the row.
_ROWS = """(selector) => [...document.querySelectorAll(selector)]
  .filter((row) => row.getClientRects().length)
  .map((row) => {
    const box = row.getBoundingClientRect();
    const words = document.createRange();
    words.selectNodeContents(
      row.querySelector('.hr-menu-item-text, .rail-proof-name, .toc-num') || row);
    const text = words.getBoundingClientRect();
    return {
      height: box.height, min: getComputedStyle(row).minHeight,
      above: text.top - box.top, below: box.bottom - text.bottom,
    };
  })"""


def measure_rows(page: Page, press) -> dict:
    """Open the block menu with its tree, the Contents list and the Proof list.

    `press` taps or clicks the first element that matches a selector. Returns
    the rows of each of the four, as _ROWS gives them.
    """
    rows = {}
    press("#par-thm p")
    press("#par-thm" + DOTS)
    expect(page.locator("#hr-menu-singleton .hr-menu")).to_be_visible()
    press("#hr-menu-singleton .hr-menu-label.hr-menu-trigger")
    expect(page.locator("#hr-menu-singleton .hr-menu-tree")).to_be_visible()
    rows["menu"] = page.evaluate(_ROWS, MENU_ROWS)
    rows["tree"] = page.evaluate(_ROWS, TREE_ROWS)
    page.keyboard.press("Escape")
    close_menu(page)

    # With no proof on screen the Proof view lists the proofs.
    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
    phone = is_phone(page)
    press(f'{BAR} .rail-strip-btn[data-view="{"document" if phone else "contents"}"]')
    press('.rail-toc-switch .toc-switch-btn[data-toc-view="list"]')
    rows["contents"] = page.evaluate(_ROWS, CONTENTS_ROWS)
    if not phone:
        press(".rail-head-close")
    press(f'{BAR} .rail-strip-btn[data-view="{"proof" if phone else "steps"}"]')
    expect(page.locator(PROOF_ROWS).first).to_be_visible()
    rows["proof"] = page.evaluate(_ROWS, PROOF_ROWS)
    assert all(rows.values()), rows
    return rows


class TestRowHeights:
    @pytest.mark.parametrize("touch_page", TOUCH_RUNS, indirect=True)
    def test_rows_are_two_thirds_of_a_chunk_high_on_a_touch_page(
        self, touch_page: Page
    ):
        page = touch_page
        rows = measure_rows(page, lambda selector: tap(page, selector))
        for name, found in rows.items():
            # Every row of the fixture has one line of words. A Contents row
            # has a sixth of a chunk above and below its box, so it is a little
            # higher.
            high = 0.75 * CHUNK if name == "contents" else TWO_THIRDS
            assert [row["height"] for row in found] == pytest.approx(
                [high] * len(found), abs=0.1
            ), name
            # The words are in the middle of the row. In the menu and the tree
            # the browser puts a line of text on a whole pixel, so the two
            # spaces can differ by one.
            near = 0.5 if name in ("contents", "proof") else 1.5
            for row in found:
                assert row["above"] == pytest.approx(row["below"], abs=near), name

    @pytest.mark.parametrize("theme", THEMES)
    def test_rows_have_no_minimum_height_on_a_computer(self, make_page, theme: str):
        page = make_page(f"{theme}-computer")
        rows = measure_rows(page, lambda selector: page.locator(selector).first.click())
        # A chunk is 48 px on a computer. Each row is as high as its one line
        # of words, which is less than two thirds of a chunk. A Contents row of
        # a top-level section is as high as its box and the space around it.
        for name, found in rows.items():
            for row in found:
                assert row["min"] in ("auto", "0px"), name
                assert row["height"] < (33 if name == "contents" else 32), name


# ---- 3. A tap on a drawn box reaches its control -------------------------------


def tap_box(page: Page, selector: str, at: str = "centre") -> None:
    """Tap a point of the drawn box of a control: its centre, or just inside an edge."""
    loc = page.locator(selector).first
    loc.scroll_into_view_if_needed()
    b = loc.bounding_box()
    x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    if at == "top":
        y = b["y"] + 2
    elif at == "bottom":
        y = b["y"] + b["height"] - 2
    elif at == "right":
        x = b["x"] + b["width"] - 1
    page.touchscreen.tap(x, y)


def menu_block(page: Page) -> str | None:
    """The block whose menu is open."""
    return page.evaluate(
        "() => { const b = document.querySelector('.manuscript .hr.hr-menu-open'); return b && b.id; }"
    )


def close_menu(page: Page) -> None:
    page.keyboard.press("Escape")
    page.wait_for_function(
        "() => !document.querySelector('.hr-menu-open')", timeout=3000
    )


class TestDrawnBoxTakesTheTap:
    """Pairs of controls whose tap areas overlap, on a phone."""

    @pytest.fixture
    def page(self, make_page) -> Page:
        page = make_page("braiid-phone")
        page.add_style_tag(content="nav.rsm-minimap { display: none !important; }")
        return page

    def test_a_step_and_the_equation_that_is_its_claim(self, page: Page):
        tap(page, "#eq-isclaim mjx-container")
        assert page.evaluate(
            "() => document.querySelector('#eq-isclaim').matches('.active')"
        )
        tap_box(page, "#stp-claim-eq" + DOTS)
        assert menu_block(page) == "stp-claim-eq"
        close_menu(page)
        tap_box(page, "#eq-isclaim" + DOTS, "bottom")
        assert menu_block(page) == "eq-isclaim"

    def test_a_proof_and_its_first_step(self, page: Page):
        tap_box(page, "#pf-a" + DOTS, "bottom")
        assert menu_block(page) == "pf-a"
        close_menu(page)
        tap_box(page, "#stp-one" + DOTS, "top")
        assert menu_block(page) == "stp-one"

    def test_a_list_and_the_short_paragraph_after_it(self, page: Page):
        # The paragraph that holds the list has no label, so it gets an id here.
        page.evaluate(
            """() => {
              document.querySelector('#stp-list .subproof .paragraph:has(#lst-one)').id = 'par-list';
            }"""
        )
        tap_box(page, "#par-list" + DOTS, "bottom")
        assert menu_block(page) == "par-list"
        close_menu(page)
        tap_box(page, "#par-short" + DOTS, "top")
        assert menu_block(page) == "par-short"

    def test_reason_marks_of_two_calc_rows(self, page: Page):
        rows = "#calc-a > .hr-content-zone > .step"
        folded = f"() => [...document.querySelectorAll('{rows}')].map((r) => r.matches('.hr-collapsed'))"
        before = page.evaluate(folded)
        tap_box(page, f"{rows}:nth-child(1) .hr-collapse", "bottom")
        assert page.evaluate(folded) == [not before[0], before[1]]
        tap_box(page, f"{rows}:nth-child(2) .hr-collapse", "top")
        assert page.evaluate(folded) == [not before[0], not before[1]]

    def test_an_affiliation_mark_and_the_mail_icon_next_to_it(self, page: Page):
        # The mail icon is not tapped, since that would leave the page. Its
        # drawn box is checked in TestTapAreas.
        tap_box(page, MARK_SUP, "right")
        expect(page.locator(TIP)).to_be_visible()
        assert open_tips(page) == ["sup"]


# ---- 6. The block menu opens upward when it does not fit below ----------------

MENU = "#hr-menu-singleton .hr-menu"
TREE = "#hr-menu-singleton .hr-menu-tree"
SMALL_PHONE = {"width": 375, "height": 667}

# The boxes of the block, its dots and its menu, and the bottom of the
# visible page: the top of the bottom bar on a phone, else the bottom of the
# window.
_MENU_PLACE = """(id) => {
  const r = (el) => { const b = el.getBoundingClientRect(); return {top: b.top, bottom: b.bottom, left: b.left, right: b.right}; };
  const hr = document.getElementById(id);
  const menu = document.querySelector('#hr-menu-singleton .hr-menu');
  const bar = document.querySelector('.rail-strip');
  const phone = document.documentElement.classList.contains('rail-phone');
  return {
    block: r(hr), dots: r(hr.querySelector(':scope > .hr-border-zone > .hr-border-dots')),
    menu: r(menu), up: menu.classList.contains('hr-menu-up'),
    floor: phone ? bar.getBoundingClientRect().top : innerHeight,
  };
}"""


def put_dots_at(page: Page, block: str, y: float) -> None:
    """Scroll the page so that the top of the block's dots is y px below the top of the window."""
    page.evaluate(
        """([sel, y]) => {
          const dots = document.querySelector(sel);
          window.scrollBy({top: dots.getBoundingClientRect().top - y, behavior: 'instant'});
        }""",
        [f"#{block}{DOTS}", y],
    )
    assert box(page, f"#{block}{DOTS}")["y"] == pytest.approx(y, abs=1)


def open_menu_at(page: Page, block: str, y: float) -> dict:
    """Open the menu of a block whose dots are y px below the top of the window."""
    put_dots_at(page, block, y)
    dots = box(page, f"#{block}{DOTS}")
    x, y = dots["x"] + dots["w"] / 2, dots["y"] + dots["h"] / 2
    if page.evaluate("() => document.documentElement.matches('.touch')"):
        page.touchscreen.tap(x, y)
    else:
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.up()
    expect(page.locator(MENU)).to_be_visible()
    assert menu_block(page) == block
    return page.evaluate(_MENU_PLACE, block)


def check_opens_upward(place: dict) -> None:
    """The menu is above the bottom of the visible page, and as far below
    the dots as a menu that opens downward is above them."""
    assert place["up"]
    assert place["menu"]["bottom"] <= place["floor"] + 0.5
    assert place["menu"]["top"] >= 0
    gap = place["dots"]["top"] - place["block"]["top"]
    assert place["menu"]["bottom"] - place["dots"]["bottom"] == pytest.approx(gap, abs=0.5)


def check_opens_downward(place: dict) -> None:
    assert not place["up"]
    assert place["menu"]["top"] == pytest.approx(place["block"]["top"], abs=0.5)


def next_to(tree: dict, menu: dict) -> bool:
    """The tree is beside the menu, on one side or the other, and level with part of it."""
    beside = abs(tree["x"] - menu["right"]) <= 1 or abs(tree["right"] - menu["x"]) <= 1
    return beside and tree["y"] < menu["bottom"] and menu["y"] < tree["bottom"]


@pytest.mark.parametrize("theme", THEMES)
class TestMenuOpensUpward:
    def test_a_step_near_the_bottom_bar_of_a_phone(self, make_page, theme: str):
        page = make_page(f"{theme}-phone")
        page.set_viewport_size(SMALL_PHONE)
        # Placed as before, the menu would end 13px past the bottom of the
        # window.
        place = open_menu_at(page, "stp-two", 450)
        check_opens_upward(place)
        # A scroll does not move the menu again.
        page.evaluate("() => window.scrollBy({top: 100, behavior: 'instant'})")
        assert box(page, MENU)["bottom"] == pytest.approx(place["menu"]["bottom"] - 100, abs=1)

    def test_a_menu_with_room_below_opens_downward(self, make_page, theme: str):
        page = make_page(f"{theme}-phone")
        page.set_viewport_size(SMALL_PHONE)
        check_opens_downward(open_menu_at(page, "stp-two", 150))

    def test_a_menu_with_room_on_neither_side_opens_downward(
        self, make_page, theme: str
    ):
        page = make_page(f"{theme}-phone")
        page.set_viewport_size({"width": 375, "height": 420})
        place = open_menu_at(page, "stp-two", 120)
        assert place["menu"]["bottom"] > place["floor"]
        check_opens_downward(place)

    def test_a_tablet(self, make_page, theme: str):
        page = make_page(f"{theme}-tablet")
        check_opens_upward(open_menu_at(page, "stp-two", 900))

    def test_the_tree_beside_a_menu_that_opened_upward(self, make_page, theme: str):
        page = make_page(f"{theme}-phone")
        page.set_viewport_size(SMALL_PHONE)
        check_opens_upward(open_menu_at(page, "stp-two", 450))
        page.locator("#hr-menu-singleton .hr-menu-label.hr-menu-trigger").tap()
        expect(page.locator(TREE)).to_be_visible()
        tree, menu = box(page, TREE), box(page, MENU)
        assert next_to(tree, menu)
        assert 0 <= tree["y"] and tree["bottom"] <= SMALL_PHONE["height"]

    def test_a_computer_with_a_mouse(self, make_page, theme: str):
        page = make_page(f"{theme}-computer")
        place = open_menu_at(page, "stp-two", 700)
        check_opens_upward(place)
        # The pointer goes from the dots into the menu, and rests on its
        # heading, which opens the tree.
        dots, head = box(page, "#stp-two" + DOTS), box(page, "#hr-menu-singleton .hr-menu-label")
        page.mouse.move(dots["x"] + dots["w"] / 2, dots["y"] + dots["h"] / 2)
        page.mouse.move(head["x"] + head["w"] / 2, head["y"] + head["h"] / 2, steps=12)
        expect(page.locator(TREE)).to_be_visible()
        assert menu_block(page) == "stp-two"
        tree, menu = box(page, TREE), box(page, MENU)
        assert next_to(tree, menu)
        # The tree goes up, as before, when it would pass the bottom of the window.
        assert tree["bottom"] <= 800
