"""Tap areas of graph nodes on a touch page (rsm-p8w3).

A node of the Contents graph or of a Proof graph takes taps on an unseen area
of one chunk around its middle (braiid.css). The builder cuts each area to the
part of the graph that is nearer to its own node than to any other, so that a
tap on a drawn node is always for that node.
"""

import re
from pathlib import Path

import pytest

import rsm

FIXTURE = Path(__file__).parent / "interactive" / "fixtures" / "touch_areas.rsm"

NUM = r"(-?[\d.]+)"


def _html():
    return rsm.render(FIXTURE.read_text(), handrails=True, sidebar=True)


def _svgs(html):
    return re.findall(r'<svg class="toc-tree[^"]*".*?</svg>', html, re.S)


def _cells(svg):
    """The cell of each clip path in the graph, by its id."""
    pattern = (
        rf'<clipPath id="([^"]+)"><rect x="{NUM}" y="{NUM}" '
        rf'width="{NUM}" height="{NUM}"'
    )
    return {
        cid: (float(x), float(y), float(x) + float(w), float(y) + float(h))
        for cid, x, y, w, h in re.findall(pattern, svg)
    }


def _nodes(svg):
    """The drawn box and the clip path of each node in the graph."""
    found = []
    for a in re.findall(r'<a [^>]*class="toc-node[^"]*".*?</a>', svg, re.S):
        hits = re.findall(r'<path class="toc-hit" d="[^"]*" clip-path="url\(#([^)]+)\)"', a)
        rect = re.search(rf'<rect x="{NUM}" y="{NUM}" width="{NUM}" height="{NUM}"', a)
        dot = re.search(rf'<circle class="toc-root-dot" cx="{NUM}" cy="{NUM}" r="{NUM}"', a)
        if rect:
            x, y, w, h = map(float, rect.groups())
            drawn = (x, y, x + w, y + h)
        else:
            cx, cy, r = map(float, dot.groups())
            drawn = (cx - r, cy - r, cx + r, cy + r)
        found.append((drawn, hits))
    return found


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def test_every_graph_has_nodes():
    svgs = _svgs(_html())
    # The Contents graph twice (down and across) and one graph for each proof.
    assert len(svgs) >= 3
    assert all(_nodes(svg) for svg in svgs)


def test_each_node_has_one_tap_area_with_its_own_cell():
    html = _html()
    ids = re.findall(r'<clipPath id="([^"]+)"', html)
    assert len(ids) == len(set(ids))
    for svg in _svgs(html):
        cells = _cells(svg)
        for _, hits in _nodes(svg):
            assert len(hits) == 1
            assert hits[0] in cells


def test_a_cell_holds_its_node_and_no_other():
    for svg in _svgs(_html()):
        cells = _cells(svg)
        nodes = [(drawn, cells[hits[0]]) for drawn, hits in _nodes(svg)]
        for i, (drawn, cell) in enumerate(nodes):
            assert cell[0] <= drawn[0] and cell[1] <= drawn[1]
            assert cell[2] >= drawn[2] and cell[3] >= drawn[3]
            for j, (other_drawn, other_cell) in enumerate(nodes):
                if i == j:
                    continue
                assert not _overlap(cell, other_cell)
                assert not _overlap(cell, other_drawn)


def test_a_cell_reaches_halfway_to_the_next_node():
    # Each side of a cell stops halfway to the nearest node on that side, so
    # the space between two nodes is shared out between them.
    for svg in _svgs(_html()):
        cells = _cells(svg)
        nodes = [(drawn, cells[hits[0]]) for drawn, hits in _nodes(svg)]
        for drawn, cell in nodes:
            right = [
                o[0] - drawn[2]
                for o, _ in nodes
                if o[0] >= drawn[2] and o[0] - drawn[2] >= max(o[1] - drawn[3], drawn[1] - o[3])
            ]
            if right:
                assert cell[2] - drawn[2] == pytest.approx(min(right) / 2, abs=0.11)


def test_the_tap_area_is_a_point_in_the_middle_of_its_node():
    # The area is drawn as a stroke around a path of no length, so the node's
    # box, from which its tooltip is placed, does not grow.
    for svg in _svgs(_html()):
        for a in re.findall(r'<a [^>]*class="toc-node[^"]*".*?</a>', svg, re.S):
            d = re.search(r'<path class="toc-hit" d="M ([-\d.]+) ([-\d.]+) h 0"', a)
            assert d
