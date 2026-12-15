"""Interactive tests: where taps land on a touch page (rsm-p8w3).

A touch page is a page with html.touch: a phone, a tablet, or a page that is
used with a mouse after the docs' Touch switch has set the class.

- On a phone the dependency lens bar, the Back pill and the shared view pill
  are above the bottom bar, and above the sheet while the sheet is open.
- A tap on the affiliation mark of an author shows its tooltip.
- A tap on the drawn box of a control reaches that control, also where the
  unseen tap area of another control covers it.
- Small controls have an unseen tap area that is larger than their drawn box:
  24 px for a mark inside running text and 44 px for a control that stands
  alone. Two controls that are closer than that share the space between them.

The look of the page does not change, so these tests read boxes and ask the
browser which element is at a point.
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
MARK = ".author-names sup[data-affiliation]"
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


def _open(browser: Browser, site: str, run: str, query: str = "", touch: bool | None = None):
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
        a["x"] < b["right"] and b["x"] < a["right"] and a["y"] < b["bottom"] and b["y"] < a["bottom"]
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
        page.evaluate("() => document.querySelector('#stp-two').scrollIntoView({block: 'start'})")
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
            rem = page.evaluate("() => parseFloat(getComputedStyle(document.documentElement).fontSize)")
            assert height - box(page, SHARED_PILL)["bottom"] == pytest.approx(1.25 * rem, abs=0.5)
            bottom = page.evaluate(
                "() => getComputedStyle(document.querySelector('.rsm-back-pill')).bottom"
            )
            assert float(bottom.removesuffix("px")) == pytest.approx(1.25 * rem, abs=0.5)


# ---- 2. The affiliation mark of an author --------------------------------------


class TestAffiliationMark:
    @pytest.mark.parametrize("run", ["braiid-phone", "book-phone", "braiid-computer"])
    def test_a_tap_shows_the_tooltip_and_the_next_tap_only_closes_it(self, make_page, run: str):
        # The computer run is a page that has html.touch and is used with a
        # mouse, as after the docs' Touch switch.
        mouse = run.endswith("computer")
        page = make_page(run, touch=mouse)
        press = (lambda sel: page.locator(sel).first.click()) if mouse else (lambda sel: tap(page, sel))
        if mouse:
            page.mouse.move(1, 1)
        press(MARK)
        expect(page.locator(TIP)).to_be_visible()
        assert open_tips(page) == ["sup"]
        expect(page.locator(TIP)).to_contain_text("Example University")

        # The next tap is on a reference. It closes the tooltip and does
        # nothing else.
        press('#par-one a.reference[href="#thm-a"]')
        page.wait_for_function(f"() => ({_OPEN_TIPS})().length === 0", timeout=3000)
        assert page.evaluate("() => location.hash") == ""
        assert page.evaluate("() => [...document.querySelectorAll('.manuscript .hr.active')].length") == 0

    def test_a_second_tap_on_the_mark_closes_the_tooltip(self, make_page):
        page = make_page("braiid-phone")
        tap(page, MARK)
        expect(page.locator(TIP)).to_be_visible()
        tap(page, MARK)
        page.wait_for_function(f"() => ({_OPEN_TIPS})().length === 0", timeout=3000)

    def test_pointing_still_shows_the_tooltip_on_a_computer(self, make_page):
        page = make_page("braiid-computer")
        page.locator(MARK).first.hover()
        expect(page.locator(TIP)).to_be_visible()
        expect(page.locator(TIP)).to_contain_text("Example University")
        page.mouse.move(600, 500)
        page.wait_for_function(f"() => ({_OPEN_TIPS})().length === 0", timeout=3000)
