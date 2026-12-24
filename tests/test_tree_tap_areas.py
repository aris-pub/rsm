"""Tap areas of graph boxes on a touch page (rsm-p8w3).

A box of the graph of sections or of a proof's steps takes taps on an unseen
area of one chunk around its middle (braiid.css). The builder writes how far
the area can reach on each side, so that the areas of two boxes of a row do
not overlap. A row is one chunk high, so the areas of two rows do not either.
"""

import re
from pathlib import Path

import rsm
from rsm.toc_layout import box_width

FIXTURE = Path(__file__).parent / "interactive" / "fixtures" / "touch_areas.rsm"
BOX = re.compile(
    r'style="--gx: ([\d.]+); --gy: (\d+); --g-before: ([\d.]+); '
    r'--g-after: ([\d.]+)"><span class="toc-num">([^<]*)</span>'
)


def _rows():
    """The boxes of each row of each graph of the page, from left to right."""
    html = rsm.render(FIXTURE.read_text(), handrails=True, sidebar=True)
    graphs = re.findall(r'<div class="toc-tree[^"]*".*?</a></div>', html, re.S)
    # The graph of sections in the sidebar, and one graph for each proof.
    assert len(graphs) >= 3
    rows = []
    for graph in graphs:
        by_row = {}
        for x, row, before, after, text in BOX.findall(graph):
            by_row.setdefault(row, []).append(
                (float(x), float(before), float(after), text)
            )
        assert by_row
        rows += [sorted(row) for row in by_row.values()]
    return rows


def test_the_areas_of_two_boxes_of_a_row_do_not_overlap():
    pairs = 0
    for row in _rows():
        for (x0, _, after, _), (x1, before, _, _) in zip(row, row[1:], strict=False):
            assert x0 + after <= x1 - before + 0.0002
            pairs += 1
    assert pairs


def test_an_area_is_at_least_as_wide_as_its_box():
    for row in _rows():
        for _, before, after, text in row:
            half = box_width(text) / 2 / 250
            assert before >= half and after >= half
