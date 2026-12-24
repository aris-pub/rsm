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


# The card's scrolling box and its graph, before and after the reader scrolls the
# box to its end. inside: whether the last box of the graph is in the card.
_GRAPH_REACH = """(sel) => {
    const panel = document.querySelector('.proof-rail').getBoundingClientRect();
    const graph = document.querySelector(sel);
    const card = graph.parentElement;
    const c = card.getBoundingClientRect();
    const boxes = [...graph.querySelectorAll('.toc-num')].map((n) => n.getBoundingClientRect());
    const first = Math.min(...boxes.map((r) => r.top));
    card.scrollTop = card.scrollHeight;
    const last = Math.max(...[...graph.querySelectorAll('.toc-num')]
        .map((n) => n.getBoundingClientRect().bottom));
    card.scrollTop = 0;
    const y = scrollY;
    return {panelTop: panel.top, panelBottom: panel.bottom, cardTop: c.top, cardBottom: c.bottom,
            first, last, scrolls: card.scrollHeight - card.clientHeight,
            sideways: card.scrollWidth - card.clientWidth, page: scrollY - y};
}"""


@pytest.mark.parametrize(
    "viewport", [{"width": 1280, "height": 800}, PHONE], ids=["desktop", "phone"]
)
def test_contents_graph_fits_its_panel(page: Page, interactive_server: str, viewport):
    """The whole section graph can be seen in the panel or sheet: a graph that is
    taller than the room scrolls in its card."""
    _load(page, interactive_server, page_name="sidebar_long", viewport=viewport)
    _open(page, "document" if viewport is PHONE else "contents")
    g = page.evaluate(_GRAPH_REACH, _CONTENTS_GRAPH)
    assert g["panelTop"] <= g["cardTop"] and g["cardBottom"] <= g["panelBottom"], g
    assert g["first"] >= g["cardTop"] and g["last"] <= g["cardBottom"], g
    assert g["sideways"] <= 0, g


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


_CONTENTS_GRAPH = ".proof-rail .rail-doc-map .toc-tree"
_STEPS_GRAPH = ".proof-rail .proof-rail-item.shown .rail-map .toc-tree"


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
    page.wait_for_selector(_STEPS_GRAPH, timeout=5_000)
    page.wait_for_timeout(200)


def _row_height(page: Page, graph: str) -> float:
    """The distance between two rows of a graph, in chunks."""
    return page.evaluate(
        """(sel) => {
            const tops = [...new Set([...document.querySelectorAll(sel + ' .toc-num')]
                .map((n) => Math.round(n.getBoundingClientRect().top)))].sort((a, b) => a - b);
            const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
            return (tops[1] - tops[0]) / (3 * rem);
        }""",
        graph,
    )


@pytest.mark.parametrize("view", ["contents", "steps"])
def test_a_tall_graph_scrolls_in_a_short_window(
    page: Page, interactive_server: str, view
):
    """In a short window a tall graph keeps its size, and its card scrolls from
    the first box to the last. No script writes its height."""
    _load(
        page,
        interactive_server,
        page_name="sidebar_long" if view == "contents" else "sidebar_state_nested",
        viewport={"width": 1280, "height": 420},
    )
    if view == "contents":
        _open(page, "contents")
        graph = _CONTENTS_GRAPH
    else:
        _open_steps(page, "lp-10-2")
        graph = _STEPS_GRAPH
    g = page.evaluate(_GRAPH_REACH, graph)
    assert g["scrolls"] > 0, g
    assert g["first"] >= g["cardTop"] and g["last"] <= g["cardBottom"], g
    assert g["cardBottom"] <= g["panelBottom"], g
    assert _row_height(page, graph) == pytest.approx(1, abs=0.03)
    style = page.locator(graph).get_attribute("style")
    assert all(rule.strip().startswith("--g-") for rule in style.split(";")), style


def test_a_short_contents_graph_does_not_scroll(page: Page, interactive_server: str):
    _load(page, interactive_server, viewport={"width": 1600, "height": 900})
    _open(page, "contents")
    g = page.evaluate(_GRAPH_REACH, _CONTENTS_GRAPH)
    assert g["scrolls"] <= 0 and g["sideways"] <= 0, g
    box = page.locator(f"{_CONTENTS_GRAPH} .toc-num").first.bounding_box()
    assert box["height"] == pytest.approx(20, abs=0.5)


def test_a_steps_graph_fits_in_its_card(page: Page, interactive_server: str):
    """The graph is in the middle of the card and no wider than it, and the panel
    is no taller than the graph needs."""
    _load(page, interactive_server, viewport={"width": 1312, "height": 900})
    _open_steps(page, "st-1")
    g = page.evaluate(_GRAPH_REACH, _STEPS_GRAPH)
    assert g["sideways"] <= 0, g
    graph = page.locator(_STEPS_GRAPH).bounding_box()
    card = page.locator(".proof-rail-item.shown .rail-map").bounding_box()
    assert graph["width"] <= card["width"] + 0.5
    middles = [b["x"] + b["width"] / 2 for b in (graph, card)]
    assert abs(middles[0] - middles[1]) < 1
    limit = page.evaluate(
        "() => { const s = getComputedStyle(document.querySelector('.proof-rail'));"
        " return innerHeight - parseFloat(s.top) - parseFloat(s.paddingBottom); }"
    )
    assert g["panelBottom"] - g["panelTop"] < limit - 1, g
