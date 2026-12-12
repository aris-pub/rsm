"""The handrail of a folded block has one thickness at every zoom (rsm-9pdn).

A folded block's rail is a bar that bends at its foot into a line under the
block's label. At a browser zoom such as 110% the bar was one screen pixel
thicker than its foot, because the browser rounds a box's width and a border's
width differently. These tests count the painted pixels, because the fault
does not show in the layout boxes.

The pages are zoomed with CSS `zoom` on the root element. That gives the same
pixels as the browser's own zoom. Playwright's `device_scale_factor` does not:
it draws the bar and its foot with soft edges that no real browser shows.
"""

import io

import pytest
from PIL import Image
from playwright.sync_api import Page

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

SRC = """# Folded rails

:author: {
  :name: Ada Lovelace
  :affiliation: University of London
  :email: ada@example.org
} ::

## Results

:theorem: {:label: thm}
A graph on $n$ vertices with no triangle has at most $n^2/4$ edges.
::

:proof:

:step: First line of the proof. ::

:step: {:label: stp}

  :claim: Second line of the proof. ::

  :pf:

    :step: A line of the inner proof. ::

    :step: Another line of the inner proof. ::

  ::

::

::
"""

# The author block starts folded and has a heading's thick bar. The proof has
# an ordinary block's bar. The step's zones are out of the flow, left of its
# text (.hr-offset), and a step folds from its menu.
BLOCKS = {
    "author": ".author-block > .hr",
    "proof": ".proof.hr",
    "step": "#stp",
}

# The foot's bend, in CSS px: the rail is straight above it and flat after it.
BEND = 16

_COLOUR = """(sel) => {
    const rect = document.querySelector(sel)
        .querySelector(':scope > .hr-border-zone > .hr-border-rect');
    return getComputedStyle(rect, '::before').backgroundColor
        .match(/\\d+/g).slice(0, 3).map(Number);
}"""


def _fold(page: Page, block: str) -> None:
    hr = page.locator(BLOCKS[block])
    if block == "proof":
        hr.locator(":scope > .hr-collapse-zone .hr-collapse").click(force=True)
    if block == "step":
        # Open the proof again, then fold the step from its menu.
        page.locator(BLOCKS["proof"]).locator(
            ":scope > .hr-collapse-zone .hr-collapse"
        ).click(force=True)
        hr.locator(":scope > .hr-border-zone .hr-border-dots").click(force=True)
        page.locator("#hr-menu-singleton [data-role='collapse']").click()
        page.keyboard.press("Escape")
    page.wait_for_function(
        "(s) => document.querySelector(s).classList.contains('hr-collapsed')",
        arg=BLOCKS[block],
    )
    hr.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
    page.mouse.move(3, 3)
    page.evaluate("() => document.activeElement && document.activeElement.blur()")


def _rail(page: Page, block: str, zoom: float) -> dict:
    """The folded block's rail, measured in screen pixels.

    `strokes` has one entry for each different pair (first column, last column)
    of the bar among the rows above the bend. `lines` has one entry for each
    different pair (first row, last row) of the line among the columns past
    the bend. `soft` counts partly painted pixels beside the straight bar.
    """
    hr = page.locator(BLOCKS[block])
    colour = page.evaluate(_COLOUR, BLOCKS[block])
    box = hr.bounding_box()
    zone = hr.locator(":scope > .hr-border-zone").bounding_box()
    # Two zones wide (the bar, the bend, the line) and a little below the
    # block, so that a line on the block's last row of pixels is not cut off.
    below = 3
    clip = {
        "x": zone["x"] - 2,
        "y": box["y"],
        "width": 2 * zone["width"] + 6 * zoom,
        "height": box["height"] + below,
    }
    image = Image.open(io.BytesIO(page.screenshot(clip=clip))).convert("RGB")
    px, (w, h) = image.load(), image.size

    def full(p) -> bool:
        return all(abs(a - b) <= 2 for a, b in zip(p, colour, strict=True))

    def soft(p) -> bool:
        return not full(p) and min(p) < 252 and p[0] > 150

    # The bar is the leftmost column with a long run of the rail's colour.
    need = max(6, int(10 * zoom))
    bar = None
    for x in range(w):
        run = 0
        for y in range(h):
            run = run + 1 if full(px[x, y]) else 0
            if run >= need:
                bar = x
                break
        if bar is not None:
            break
    assert bar is not None, (block, zoom, "no bar in the picture")

    strokes, softened = set(), 0
    near = range(max(0, bar - 3), min(w, bar + int(9 * zoom)))
    for y in range(round(8 * zoom), h - below - round(BEND * zoom) - 2):
        cols = [x for x in near if full(px[x, y])]
        strokes.add((cols[0], cols[-1]) if cols else None)
        softened += sum(soft(px[x, y]) for x in near)

    lines = set()
    length = 0
    for x in range(bar + round((BEND + 1) * zoom), w):
        rows = [y for y in range(h - below - round(12 * zoom), h) if full(px[x, y])]
        if not rows:
            break
        lines.add((rows[0], rows[-1]))
        length += 1
    return {"strokes": strokes, "lines": lines, "soft": softened, "length": length}


@pytest.mark.parametrize("zoom", [0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75])
def test_folded_rail_has_one_thickness(page: Page, folder_build, zoom):
    url = folder_build(name="fold", source=SRC, sidebar=True)
    page.set_viewport_size({"width": 1920, "height": 1000})
    page.goto(url)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(
        content=f"html {{ zoom: {zoom}; }}"
        " *, *::before, *::after { transition: none !important; }"
    )
    for block in BLOCKS:
        _fold(page, block)
        got = _rail(page, block, zoom)
        where = (block, zoom, got)

        # The bar and the top of its foot are the same columns of pixels, all
        # the way down to the bend, and their edges are sharp.
        assert len(got["strokes"]) == 1 and None not in got["strokes"], (
            "the bar changes thickness on its way down",
            where,
        )
        assert got["soft"] == 0, ("the bar's edge is blurred", where)

        # The line under the label is the same rows of pixels from the bend
        # to the text.
        assert len(got["lines"]) == 1, ("the line changes thickness", where)
        assert got["length"] >= 6 * zoom, ("the line stops short", where)

        # In these three blocks the bar and the line have the same CSS width.
        ((first, last),) = got["strokes"]
        ((top, bottom),) = got["lines"]
        assert last - first == bottom - top, (
            "the bar and the line differ in thickness",
            where,
        )
