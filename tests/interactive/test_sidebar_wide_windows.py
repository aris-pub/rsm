"""The strip and the panel on wide windows (rsm-0oyf, rsm-bye2).

The open panel is at most as wide as the side limit (20rem, and up to 28rem on
a wide window, see layout_rules.py), like the margin column, and its right
edge is one gap left of the text column at every window width. So on a wide
window the panel is next to the text and the room left of it stays empty. The
closed strip is at the open panel's left edge, so the panel opens in the
strip's place and the strip unfolds from the panel's head button. BRAIID and
Book behave the same.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

from .conftest import RSM_READY
from .layout_rules import side_max, text_max

pytestmark = pytest.mark.interactive

# Shared with tests/visual/test_wide_windows.py.
FIXTURES = Path(__file__).parents[1] / "visual" / "fixtures"
SRC = (FIXTURES / "wide-windows.rsm").read_text()
IMAGE = FIXTURES / "figure-light.png"

WIDTHS = [1400, 1920, 2560, 3440]
MEASURES = ["narrow", "normal", "wide"]
HEAD_BTN = ".proof-rail .rail-head .rail-head-views"
FOLD_BTN = ".rail-strip .rail-strip-fold"

_GEOM = """() => {
    const box = (s) => { const e = document.querySelector(s);
        if (!e) return null;
        const b = e.getBoundingClientRect();
        return b.width ? {l: b.left, r: b.right, t: b.top, w: b.width, h: b.height} : null; };
    const html = document.documentElement;
    return {
        vw: html.clientWidth,
        rem: parseFloat(getComputedStyle(html).fontSize),
        text: box('.manuscript'),
        strip: box('.rail-strip'),
        panel: box('.proof-rail.open'),
        aside: box('#bip'),
    };
}"""


def _load(page: Page, url: str, width: int) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(url)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.reload()
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(
        content="*, *::before, *::after { transition: none !important; }"
    )
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(300)


def _open(page: Page) -> None:
    page.click('.rail-strip-btn[data-view="contents"]')
    page.wait_for_selector(".proof-rail.open", timeout=5_000)
    page.wait_for_timeout(300)


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_strip_and_panel_are_next_to_the_text(page: Page, folder_build, theme, width):
    url = folder_build(
        name=theme, source=SRC, theme=theme, sidebar=True, files=(IMAGE,)
    )
    _load(page, url, width)
    closed = page.evaluate(_GEOM)
    _open(page)
    opened = page.evaluate(_GEOM)
    where = (theme, width, closed, opened)
    rem = opened["rem"]
    panel, text = opened["panel"], opened["text"]

    assert opened["strip"] is None, where
    assert panel["w"] <= side_max(opened["vw"], rem) + 0.5, where
    # One gap (1/3 chunk, 1rem) between the panel and the text column.
    assert abs(text["l"] - panel["r"] - rem) <= 1, where
    # Equal sides: the panel is as wide as an item in the margin column.
    assert abs(panel["w"] - opened["aside"]["w"]) <= 1, where
    # The text stays dead centre.
    assert abs((text["l"] + text["r"]) / 2 - opened["vw"] / 2) <= 1, where
    # The panel opens in the strip's place.
    assert abs(closed["strip"]["l"] - panel["l"]) <= 1, where
    assert panel["l"] >= rem - 0.5, where


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_strip_unfolds_from_the_head_button_on_a_wide_window(
    page: Page, folder_build, theme
):
    url = folder_build(
        name=theme, source=SRC, theme=theme, sidebar=True, files=(IMAGE,)
    )
    _load(page, url, 2560)
    _open(page)

    def rect(sel):
        return page.locator(sel).first.evaluate(
            "e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; }"
        )

    head = rect(HEAD_BTN)
    page.click(HEAD_BTN)
    page.wait_for_selector(FOLD_BTN, state="visible", timeout=5_000)
    fold = rect(FOLD_BTN)
    # The fold button sits over the head button. In BRAIID the head button is
    # smaller than the strip's buttons (rsm-0m3u), so their centres match.
    for i in (0, 1):
        assert abs(head[i] + head[i + 2] / 2 - fold[i] - fold[i + 2] / 2) < 0.6, (head, fold)


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_columns_grow_with_a_wide_window(page: Page, folder_build, theme):
    """Up to about 1920px the text column has its Reading width and the sides
    are at most 20rem wide. Above that the three columns grow with the window,
    and they stop growing at about 2560px."""
    url = folder_build(
        name=theme, source=SRC, theme=theme, sidebar=True, files=(IMAGE,)
    )
    _load(page, url, 1600)
    _open(page)
    for width in [1600, 1920, 2240, 2560, 3440]:
        page.set_viewport_size({"width": width, "height": 900})
        for measure in MEASURES:
            page.evaluate(
                "(m) => document.documentElement.setAttribute('data-reading-measure', m)",
                measure,
            )
            page.wait_for_timeout(150)
            got = page.evaluate(_GEOM)
            where = (theme, width, measure, got)
            vw, rem, text = got["vw"], got["rem"], got["text"]
            side = side_max(vw, rem)
            assert abs(text["w"] - text_max(vw, rem, measure, theme)) <= 1, where
            assert abs((text["l"] + text["r"]) / 2 - vw / 2) <= 1, where
            assert abs(got["panel"]["w"] - side) <= 1, where
            assert abs(got["aside"]["w"] - side) <= 1, where
            assert abs(text["l"] - got["panel"]["r"] - rem) <= 1, where
            assert abs(got["aside"]["l"] - text["r"] - rem) <= 1, where
