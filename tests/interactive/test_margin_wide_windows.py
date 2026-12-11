"""The margin column on wide windows (rsm-0oyf).

An item in the margin column (a caption, an aside, and in Book the author
details) is at most 20rem wide. Its left edge is one gap right of the text
column at every window width, so on a wide window the room right of the item
stays empty. BRAIID and Book behave the same, on a page with the sidebar (panel
closed or open) and on a page without it.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

# Shared with tests/visual/test_wide_windows.py.
FIXTURES = Path(__file__).parents[1] / "visual" / "fixtures"
SRC = (FIXTURES / "wide-windows.rsm").read_text()
IMAGE = FIXTURES / "figure-light.png"

BASE_WIDTH = 1400
WIDE_WIDTHS = [1920, 2560, 3440]
MAX_REM = 20

_GEOM = """() => {
    const box = (e) => { const b = e.getBoundingClientRect();
        return {l: b.left, r: b.right, w: b.width}; };
    const html = document.documentElement;
    const items = {
        aside: document.getElementById('bip'),
        caption: document.querySelector('figure#fig-a > figcaption'),
    };
    const details = document.querySelector('.author-details.rsm-margin-item');
    if (details) items.details = details;
    const out = {
        vw: html.clientWidth,
        sw: html.scrollWidth,
        rem: parseFloat(getComputedStyle(html).fontSize),
        on: getComputedStyle(document.querySelector('main.manuscriptwrapper'))
            .getPropertyValue('--rsm-margin-on').trim(),
        text: box(document.querySelector('.manuscript')),
        items: {},
    };
    for (const [name, el] of Object.entries(items)) out.items[name] = box(el);
    return out;
}"""


def _settle(page: Page, ms: int = 500):
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(ms)


def _measure(page: Page, url: str, width: int, panel: bool) -> dict:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(url)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.reload()
    page.wait_for_function(RSM_READY, timeout=10_000)
    if panel:
        page.click('.rail-strip-btn[data-view="contents"]')
        page.wait_for_selector(".proof-rail.open", timeout=5_000)
    _settle(page)
    return page.evaluate(_GEOM)


def _check(g: dict, names: set[str]):
    assert g["on"] == "1", g
    assert set(g["items"]) == names, g
    limit = MAX_REM * g["rem"]
    for name, item in g["items"].items():
        gap = item["l"] - g["text"]["r"]
        room = g["vw"] - item["l"] - g["rem"]
        assert abs(gap - g["rem"]) <= 1, f"{name} is not one gap from the text: {g}"
        assert item["w"] <= limit + 0.5, f"{name} is wider than {MAX_REM}rem: {g}"
        assert abs(item["w"] - min(limit, room)) <= 1, (
            f"{name} is not as wide as the column: {g}"
        )
        assert item["r"] <= g["vw"], f"{name} is outside the window: {g}"
    assert g["sw"] <= g["vw"], g


STATES = {
    "no-sidebar": {"sidebar": False, "panel": False},
    "sidebar": {"sidebar": True, "panel": False},
    "panel-open": {"sidebar": True, "panel": True},
}


@pytest.mark.parametrize("width", WIDE_WIDTHS)
@pytest.mark.parametrize("state", list(STATES))
@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_margin_items_are_at_most_20rem_wide(
    page: Page, folder_build, theme, state, width
):
    sidebar, panel = STATES[state]["sidebar"], STATES[state]["panel"]
    url = folder_build(
        name=theme, source=SRC, theme=theme, sidebar=sidebar, files=(IMAGE,)
    )
    names = {"aside", "caption"} | ({"details"} if theme == "book" else set())

    base = _measure(page, url, BASE_WIDTH, panel)
    _check(base, names)
    wide = _measure(page, url, width, panel)
    _check(wide, names)

    for name in names:
        base_gap = base["items"][name]["l"] - base["text"]["r"]
        wide_gap = wide["items"][name]["l"] - wide["text"]["r"]
        assert abs(base_gap - wide_gap) <= 1, (
            f"{name} is {wide_gap}px from the text at {width}px"
            f" and {base_gap}px at {BASE_WIDTH}px"
        )
        assert abs(base["items"][name]["w"] - wide["items"][name]["w"]) <= 1, (
            f"{name} is {wide['items'][name]['w']}px wide at {width}px"
            f" and {base['items'][name]['w']}px at {BASE_WIDTH}px"
        )
