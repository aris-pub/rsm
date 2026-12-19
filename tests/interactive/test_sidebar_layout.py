"""Page layout around the reader sidebar.

Wide windows: the strip sits in the left margin and the text column is dead
centre in the window. A view opens in a panel that takes the strip's place, and
the text never goes under it. Below 768px the strip is a bottom bar and a view
opens as a sheet. tests/interactive/test_layout_css.py measures the layout in
detail.
"""

import pytest
from playwright.sync_api import Page, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

DESKTOP = {"width": 1400, "height": 900}
PHONE = {"width": 375, "height": 812}

# contentLeft and contentRight are the text column's edges.
_GEOM = """() => {
    const w = document.querySelector('.manuscript').getBoundingClientRect();
    const s = document.querySelector('.rail-strip').getBoundingClientRect();
    const r = document.querySelector('.proof-rail').getBoundingClientRect();
    const d = document.documentElement;
    return {stripRight: Math.round(s.right), panelRight: Math.round(r.right),
            contentLeft: Math.round(w.left), contentRight: Math.round(w.right),
            vw: d.clientWidth, overflowX: d.scrollWidth - d.clientWidth};
}"""


def _load(
    page: Page, server: str, page_name: str = "sidebar", viewport=DESKTOP
) -> None:
    page.set_viewport_size(viewport)
    page.goto(f"{server}/{page_name}.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.reload()
    page.wait_for_function(RSM_READY, timeout=10_000)


def _open(page: Page, view: str) -> None:
    if page.evaluate("() => document.documentElement.classList.contains('rail-open')"):
        page.click(".proof-rail .rail-head-views")
    page.click(f'.rail-strip-btn[data-view="{view}"]')
    page.wait_for_selector(".proof-rail.open", timeout=5_000)
    page.wait_for_timeout(400)  # the column's transition


def test_closed_column_is_centred_when_wide(page: Page, interactive_server: str):
    _load(page, interactive_server, viewport={"width": 1920, "height": 900})
    g = page.evaluate(_GEOM)
    assert g["contentLeft"] >= g["stripRight"], g
    # Dead centre in the window.
    left, right = g["contentLeft"], g["vw"] - g["contentRight"]
    assert abs(left - right) < 1, f"column not centred when wide: {g}"


def test_closed_column_clears_strip_when_narrow(page: Page, interactive_server: str):
    _load(page, interactive_server, viewport={"width": 900, "height": 900})
    g = page.evaluate(_GEOM)
    assert g["contentLeft"] >= g["stripRight"], g
    assert g["overflowX"] <= 1, g


@pytest.mark.parametrize("width", [800, 1100, 1450])
def test_open_panel_pushes_column(page: Page, interactive_server: str, width):
    _load(page, interactive_server, viewport={"width": width, "height": 900})
    _open(page, "contents")
    g = page.evaluate(_GEOM)
    assert g["contentLeft"] >= g["panelRight"], f"the panel covers the text: {g}"
    assert g["overflowX"] <= 1, g


def test_crossing_the_phone_breakpoint(page: Page, interactive_server: str):
    """Narrowing a desktop window turns the strip into the bottom bar (and
    closes the panel rather than covering the page with a sheet); widening
    turns it back."""
    _load(page, interactive_server)
    _open(page, "contents")
    page.set_viewport_size(PHONE)
    page.wait_for_timeout(300)
    assert page.evaluate(
        "() => document.documentElement.classList.contains('rail-phone')"
    )
    assert not page.evaluate(
        "() => document.documentElement.classList.contains('rail-open')"
    )
    expect(page.locator('.rail-strip-btn[data-view="document"]')).to_be_visible()
    expect(page.locator('.rail-strip-btn[data-view="contents"]')).to_be_hidden()
    page.set_viewport_size(DESKTOP)
    page.wait_for_timeout(300)
    expect(page.locator('.rail-strip-btn[data-view="contents"]')).to_be_visible()
    expect(page.locator('.rail-strip-btn[data-view="document"]')).to_be_hidden()


def test_phone_sheet_sits_above_the_bar(page: Page, interactive_server: str):
    _load(page, interactive_server, viewport=PHONE)
    page.click('.rail-strip-btn[data-view="reading"]')
    page.wait_for_selector(".proof-rail.open", timeout=5_000)
    g = page.evaluate(
        "() => ({sheet: document.querySelector('.proof-rail').getBoundingClientRect().bottom,"
        " bar: document.querySelector('.rail-strip').getBoundingClientRect().top})"
    )
    assert g["sheet"] <= g["bar"], g


_GRAPH_FITS = """() => {
    const panel = document.querySelector('.proof-rail').getBoundingClientRect();
    const svg = document.querySelector('.proof-rail .rail-doc-map svg.toc-tree').getBoundingClientRect();
    return {panelTop: panel.top, panelBottom: panel.bottom, svgTop: svg.top, svgBottom: svg.bottom,
            svgLeft: svg.left, svgRight: svg.right, panelLeft: panel.left, panelRight: panel.right};
}"""


@pytest.mark.parametrize(
    "viewport", [{"width": 1280, "height": 800}, PHONE], ids=["desktop", "phone"]
)
def test_contents_graph_fits_its_panel(page: Page, interactive_server: str, viewport):
    """A tall section graph scales down to fit the panel or sheet; it is never
    cut off at the top or bottom."""
    _load(page, interactive_server, page_name="sidebar_long", viewport=viewport)
    _open(page, "document" if viewport is PHONE else "contents")
    g = page.evaluate(_GRAPH_FITS)
    assert (
        g["svgTop"] >= g["panelTop"] - 1 and g["svgBottom"] <= g["panelBottom"] + 1
    ), g
    assert (
        g["svgLeft"] >= g["panelLeft"] - 1 and g["svgRight"] <= g["panelRight"] + 1
    ), g


def test_phone_sheet_does_not_hide_the_end_of_the_page(
    page: Page, interactive_server: str
):
    # With a sheet open, the reader can still scroll the last block of the page
    # above the sheet: the page leaves room for the sheet at its end.
    _load(page, interactive_server, viewport=PHONE)
    page.click('.rail-strip-btn[data-view="document"]')
    page.wait_for_selector(".proof-rail.open", timeout=5_000)
    page.wait_for_timeout(400)
    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(300)
    g = page.evaluate("""() => {
        const sheet = document.querySelector('.proof-rail.open').getBoundingClientRect();
        const blocks = [...document.querySelectorAll('.manuscript .hr')]
            .filter((b) => b.getBoundingClientRect().height > 0);
        const last = blocks[blocks.length - 1].getBoundingClientRect();
        return {sheetTop: Math.round(sheet.top), lastBottom: Math.round(last.bottom)};
    }""")
    assert g["lastBottom"] <= g["sheetTop"], g


def test_phone_sheet_leaves_no_large_gap_above_a_short_sheet(
    page: Page, interactive_server: str
):
    # The room at the end of the page follows the sheet's real height, so a
    # short sheet does not leave a large empty area between the page and it.
    _load(page, interactive_server, viewport=PHONE)
    page.click('.rail-strip-btn[data-view="pinned"]')
    page.wait_for_selector(".proof-rail.open", timeout=5_000)
    page.wait_for_timeout(400)
    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(300)
    g = page.evaluate("""() => {
        const sheet = document.querySelector('.proof-rail.open').getBoundingClientRect();
        const blocks = [...document.querySelectorAll('.manuscript .hr')]
            .filter((b) => b.getBoundingClientRect().height > 0);
        const last = blocks[blocks.length - 1].getBoundingClientRect();
        return {sheetTop: Math.round(sheet.top), lastBottom: Math.round(last.bottom),
                sheetHeight: Math.round(sheet.height)};
    }""")
    assert g["lastBottom"] <= g["sheetTop"], g
    assert g["sheetTop"] - g["lastBottom"] < 80, g


_GRAPH_ROOM = """(sel) => {
    const rail = document.querySelector('.proof-rail');
    const cs = getComputedStyle(rail);
    const r = rail.getBoundingClientRect();
    const svg = document.querySelector(sel);
    const s = svg.getBoundingClientRect();
    const sec = svg.closest('.rail-section');
    const sr = sec.getBoundingClientRect();
    const box = svg.parentElement.getBoundingClientRect();
    return {
        // The section is a card (rsm-0m3u): its border and padding are
        // inside the panel's content box.
        contentBottom: r.bottom - parseFloat(cs.paddingBottom)
            - parseFloat(cs.borderBottomWidth)
            - parseFloat(getComputedStyle(sec).borderBottomWidth)
            - parseFloat(getComputedStyle(sec).paddingBottom),
        sectionTop: sr.top, sectionBottom: sr.bottom,
        boxTop: box.top, boxWidth: box.width,
        svgTop: s.top, svgBottom: s.bottom, svgWidth: s.width, svgHeight: s.height,
        naturalWidth: +svg.getAttribute('width'),
        naturalHeight: +svg.getAttribute('height'),
        inlineMaxHeight: svg.style.maxHeight,
        panelHeight: r.height, panelMaxHeight: parseFloat(cs.maxHeight),
    };
}"""
_CONTENTS_SVG = ".proof-rail .rail-doc-map svg.toc-tree"
_STEPS_SVG = ".proof-rail .proof-rail-item.shown .rail-map svg.toc-tree"


def _pick_step(page: Page, label: str) -> None:
    page.evaluate(
        """(l) => { const s = document.getElementById(l);
            s.scrollIntoView({block: 'center'}); s.click(); }""",
        label,
    )


def _open_steps(page: Page, label: str) -> None:
    _pick_step(page, label)
    _open(page, "steps")
    _pick_step(page, label)
    page.wait_for_selector(_STEPS_SVG, timeout=5_000)
    page.wait_for_timeout(200)


@pytest.mark.parametrize("view", ["contents", "steps"])
def test_graph_height_is_set_by_css(page: Page, interactive_server: str, view):
    """braiid.css fits the graph to the panel: no script writes its height."""
    _load(
        page,
        interactive_server,
        page_name="sidebar_long" if view == "contents" else "sidebar_state_nested",
        viewport={"width": 1280, "height": 420},
    )
    if view == "contents":
        _open(page, "contents")
        sel = _CONTENTS_SVG
    else:
        _open_steps(page, "lp-10-2")
        sel = _STEPS_SVG
    g = page.evaluate(_GRAPH_ROOM, sel)
    assert g["inlineMaxHeight"] == "", g


def test_tall_contents_graph_fills_the_panel(page: Page, interactive_server: str):
    """In a short window a tall graph shrinks to the room below the head."""
    _load(
        page,
        interactive_server,
        page_name="sidebar_long",
        viewport={"width": 1280, "height": 420},
    )
    _open(page, "contents")
    g = page.evaluate(_GRAPH_ROOM, _CONTENTS_SVG)
    assert g["svgHeight"] < g["naturalHeight"], g
    assert g["svgTop"] >= g["sectionTop"] - 0.5, g
    assert abs(g["svgBottom"] - g["contentBottom"]) <= 1, g
    ratio = g["naturalWidth"] / g["naturalHeight"]
    assert abs(g["svgWidth"] / g["svgHeight"] - ratio) < 0.01, g


def test_tall_steps_graph_fits_with_nothing_cut_off(
    page: Page, interactive_server: str
):
    """A Proof steps graph that is limited by the panel height fits below the
    gap above it, so neither its top nor its bottom is cut off."""
    _load(
        page,
        interactive_server,
        page_name="sidebar_state_nested",
        viewport={"width": 1280, "height": 460},
    )
    _open_steps(page, "lp-10-2")
    g = page.evaluate(_GRAPH_ROOM, _STEPS_SVG)
    assert g["svgHeight"] < g["boxWidth"] * g["naturalHeight"] / g["naturalWidth"] - 1, g
    assert g["svgTop"] >= g["boxTop"] - 0.5, g
    assert g["svgBottom"] <= g["sectionBottom"] + 0.5, g
    assert abs(g["svgBottom"] - g["contentBottom"]) <= 1, g


def test_short_contents_graph_keeps_its_natural_size(
    page: Page, interactive_server: str
):
    _load(page, interactive_server, viewport={"width": 1600, "height": 900})
    _open(page, "contents")
    g = page.evaluate(_GRAPH_ROOM, _CONTENTS_SVG)
    assert abs(g["svgWidth"] - g["naturalWidth"]) < 0.5, g
    assert abs(g["svgHeight"] - g["naturalHeight"]) < 0.5, g


def test_wide_steps_graph_is_limited_by_width_only(
    page: Page, interactive_server: str
):
    """A graph wider than the panel takes the panel's width, and the panel
    stays shorter than the window. At 1312px the panel is 320px wide,
    narrower than the graph."""
    _load(page, interactive_server, viewport={"width": 1312, "height": 900})
    _open_steps(page, "st-1")
    g = page.evaluate(_GRAPH_ROOM, _STEPS_SVG)
    assert abs(g["svgWidth"] - g["boxWidth"]) < 0.5, g
    assert g["panelHeight"] < g["panelMaxHeight"] - 1, g
