"""Tests for the :orientation: option of the :toc: tree view."""

import logging
import re

import pytest

import rsm
import rsm.nodes as nodes
from rsm import app
from rsm.tsparser import TSParser

BODY = """
## One
  {:label: s1}

:theorem: {:label: t1} X. ::

## Two
  {:label: s2}

See :ref:t1::.

### Twosub
  {:label: s2a}

Again :ref:s1::.

## Three
  {:label: s3}

Done.
"""


def _src(meta):
    # Block meta takes one key per line.
    lines = "".join(f"  {m.strip()}\n" for m in meta.split(","))
    return f"# My Paper\n\n:toc: {{\n{lines}}}\n::\n" + BODY


def _toc(src):
    a = app.ProcessorApp(plain=src)
    a.run()
    return next(iter(a.translator.tree.traverse(nodeclass=nodes.Contents)))


def _text_toc(html):
    return re.search(r'<nav class="toc[^"]*".*?</nav>', html, re.S).group(0)


def _graphs(fragment):
    return re.findall(r'<div class="toc-tree[^"]*".*?</a></div>', fragment, re.S)


def _places(graph):
    """Row and place in the row of each box, by its number."""
    return {
        text: (int(row), float(x))
        for x, row, text in re.findall(
            r'--gx: ([\d.]+); --gy: (\d+);[^"]*"><span class="toc-num">([^<]*)<', graph
        )
    }


def test_orientation_parsed():
    assert (
        _toc(_src(":view: tree, :orientation: horizontal")).orientation == "horizontal"
    )
    assert _toc(_src(":view: tree, :orientation: vertical")).orientation == "vertical"


def test_orientation_defaults_to_vertical():
    assert _toc(_src(":view: tree")).orientation == "vertical"
    html = rsm.render(_src(":view: tree"), handrails=False)
    graphs = _graphs(_text_toc(html))
    assert len(graphs) == 1
    assert graphs[0].startswith('<div class="toc-tree" ')


def test_explicit_vertical_matches_default():
    default = rsm.render(_src(":view: tree"), handrails=False)
    vertical = rsm.render(_src(":view: tree, :orientation: vertical"), handrails=False)
    assert _graphs(_text_toc(default)) == _graphs(_text_toc(vertical))


def test_horizontal_emits_both_layouts_in_the_text():
    # The left-to-right graph is for wide windows. Phones fall back to the
    # vertical one, so both are in the page and CSS shows one of them.
    html = rsm.render(_src(":view: tree, :orientation: horizontal"), handrails=False)
    graphs = _graphs(_text_toc(html))
    assert len(graphs) == 2
    classes = sorted(re.match(r'<div class="([^"]+)"', s).group(1) for s in graphs)
    assert classes == ["toc-tree toc-tree-h", "toc-tree toc-tree-v"]


def test_horizontal_graph_has_the_layers_of_the_vertical_one():
    html = rsm.render(_src(":view: tree, :orientation: horizontal"), handrails=False)
    v, h = _graphs(_text_toc(html))
    rows = {text: row for text, (row, _) in _places(v).items()}
    assert rows == {"1": 0, "2": 1, "2.1": 2, "3": 0}
    assert {text: row for text, (row, _) in _places(h).items()} == rows


def test_horizontal_lines_run_left_to_right():
    # The first number of a point is its layer in the horizontal graph, and its
    # place in the layer in the vertical one.
    html = rsm.render(_src(":view: tree, :orientation: horizontal"), handrails=False)
    v, h = _graphs(_text_toc(html))
    assert 'viewBox="0 0 1000 3"' in v
    assert 'viewBox="0 0 3 1000"' in h

    def ends(graph):
        d = re.search(r'd="([^"]+)" data-from="1" data-to="0"', graph).group(1)
        nums = [float(n) for n in re.findall(r"[\d.]+", d)]
        return nums[:2], nums[-2:]

    (x0, y0), (x1, y1) = ends(v)
    assert (y0, y1) == (0.5, 1.5)
    (x0, y0), (x1, y1) = ends(h)
    assert (x0, x1) == (0.5, 1.5)


def test_horizontal_graph_has_the_number_of_places_in_its_fullest_layer():
    html = rsm.render(_src(":view: tree, :orientation: horizontal"), handrails=False)
    v, h = _graphs(_text_toc(html))
    assert "--g-slots: 1.67" in h
    assert "--g-slots" not in v


def test_a_layer_of_the_horizontal_graph_has_room_for_a_long_number():
    # A layer is at least one chunk wide, and wider for a number such as 10.10.10.
    head = ":toc: {\n  :orientation: horizontal\n}\n::\n\n"
    short = "".join(f"## P{k}\n\nx\n\n" for k in range(1, 4))
    assert "--g-need" not in rsm.render(head + short, handrails=False)
    long = (
        "".join(f"## P{k}\n\nx\n\n" for k in range(1, 11))
        + "".join(f"### S{k}\n\nx\n\n" for k in range(1, 11))
        + "".join(f"#### T{k}\n\nx\n\n" for k in range(1, 11))
    )
    h = _graphs(_text_toc(rsm.render(head + long, handrails=False)))[1]
    assert ">10.10.10<" in h
    rows, need = re.search(r"--g-rows: (\d+); .*?--g-need: ([\d.]+)", h).groups()
    assert float(need) / int(rows) > 1.3


# The sidebar's Contents panel. It starts with the empty host of the Map view.
PANEL = r'<div class="rail-panel rail-doc-map[^"]*"><div class="rsm-map"></div>(.*?)</ul></div>'


def test_sidebar_copy_stays_vertical():
    html = rsm.render(
        _src(":view: tree, :orientation: horizontal"), handrails=True, sidebar=True
    )
    m = re.search(PANEL, html, re.S)
    rail = _graphs(m.group(1))
    assert len(rail) == 1
    assert rail[0].startswith('<div class="toc-tree" ')
    default = rsm.render(_src(":view: tree"), handrails=True, sidebar=True)
    m2 = re.search(PANEL, default, re.S)
    assert _graphs(m2.group(1)) == rail


def test_orientation_independent_of_view():
    # :orientation: is kept on a list view too, so switching to the graph from
    # the handrail menu shows the chosen layout.
    html = rsm.render(_src(":orientation: horizontal"), handrails=False)
    nav = _text_toc(html)
    assert nav.startswith('<nav class="toc"')
    assert len(_graphs(nav)) == 2


@pytest.mark.parametrize("bad", ["diagonal", "Horizontal", "left-to-right"])
def test_invalid_orientation_is_logged_and_vertical_used(caplog, bad):
    tree = TSParser().parse(_src(f":view: tree, :orientation: {bad}"))
    toc = next(iter(tree.traverse(nodeclass=nodes.Contents)))
    assert toc.orientation == "vertical"
    assert f"Invalid value for :orientation: on line 5: '{bad}'" in caplog.text


def test_invalid_orientation_message_names_the_choices(caplog):
    # The build goes on, as for the other invalid meta values.
    with caplog.at_level(logging.ERROR, logger="RSM"):
        html = rsm.render(_src(":orientation: sideways"), handrails=False)
    assert html != ""
    assert "Allowed values: horizontal, vertical" in caplog.text
