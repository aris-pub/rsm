"""Tests for the TOC tree view: edge derivation, build-time layout, markup."""

import logging
import re

import rsm
import rsm.nodes as nodes
from rsm import app

SRC = """:toc: ::

## One
  {:label: sec-one}

:theorem: {:label: thm-a} Something. ::

## Two
  {:label: sec-two}

See :ref:thm-a:: and :ref:thm-a:: again. Also :ref:sec-three::.

### Twosub
  {:label: sec-twosub}

Back to :ref:sec-one::. And to :ref:sec-two::.

## Three
  {:label: sec-three}

Done.
"""


def _toc(src):
    a = app.ProcessorApp(plain=src)
    a.run()
    return next(iter(a.translator.tree.traverse(nodeclass=nodes.Contents)))


def test_edge_derivation():
    toc = _toc(SRC)
    by_pair = {(e["src"], e["dst"]): e for e in toc.toc_edges}
    # Rows in document order: One=0, Two=1, Twosub=2, Three=3.
    assert by_pair[(1, 0)]["count"] == 2  # Two -> thm-a (in One), twice
    assert by_pair[(1, 0)]["kind"] == "dep"
    assert by_pair[(1, 3)]["kind"] == "fwd"  # Two -> Three (forward)
    assert by_pair[(2, 0)]["kind"] == "dep"  # Twosub -> One
    assert by_pair[(2, 1)]["kind"] == "dep"  # Twosub -> Two
    assert len(toc.toc_edges) == 4


def test_intra_section_refs_dropped():
    src = """:toc: ::

## Only
  {:label: s}

:theorem: {:label: t} X. ::

Same section: :ref:t::.
"""
    assert _toc(src).toc_edges == []


def test_tree_nodes_recorded():
    toc = _toc(SRC)
    nums = [(n["num"], n["depth"]) for n in toc.tree_nodes]
    assert nums == [("1", 1), ("2", 1), ("2.1", 2), ("3", 1)]


def test_nonum_section_excluded_from_toc():
    src = """:toc: ::

## One
  {:label: sec-one}

x

## Colophon
  {:label: sec-colophon :nonum:}

Back-matter, out of the TOC.
"""
    titles = [n["title"] for n in _toc(src).tree_nodes]
    assert titles == ["One"]
    assert "Colophon" not in titles


def test_ref_into_nonum_section_drops_edge():
    # A reference whose target is an out-of-TOC (nonum) section contributes no
    # edge and must not raise from the missing row.
    src = """:toc: ::

## One
  {:label: sec-one}

See :ref:sec-colophon::.

## Colophon
  {:label: sec-colophon :nonum:}

Out of the TOC.
"""
    assert _toc(src).toc_edges == []


def test_toc_markup_default_list():
    html = rsm.render(SRC, handrails=False)
    assert '<div class="toc-tree"' in html
    assert 'class="toc"' in html and "toc tree" not in html  # list is default
    # id-agnostic: every block now carries a synthetic id, so the <ul> renders
    # as <ul id="n.." class="contents">.
    assert 'class="contents"' in html  # list still present as fallback


def test_toc_is_navigation_landmark():
    # The TOC container is a <nav> with an accessible name, not a bare div, so it
    # is exposed as a navigation landmark (WCAG 1.3.1) that screen readers can
    # jump to. The rail is a separate (complementary) landmark, hence the name.
    html = rsm.render(SRC, handrails=False)
    assert '<nav class="toc"' in html
    assert 'aria-label="Table of contents"' in html
    assert '<div class="toc">' not in html


def test_view_meta_sets_tree_default():
    src = ":toc: {\n  :view: tree\n}\n::\n\n## A\n\nx\n"
    html = rsm.render(src, handrails=False)
    assert 'class="toc tree"' in html
    assert '<nav class="toc tree"' in html  # nav landmark holds in tree view too


def _graph(html):
    """The first drawing of boxes on the page."""
    return re.search(r'<div class="toc-tree[^"]*".*?</a></div>', html, re.S).group(0)


def _boxes(graph):
    return re.findall(r"<a .*?</a>", graph, re.S)


def test_the_graph_has_a_box_for_each_section():
    boxes = _boxes(_graph(rsm.render(SRC, handrails=False)))
    # No box stands for the paper as a whole.
    assert [re.search(r'data-idx="(\d+)"', b).group(1) for b in boxes] == list("0123")
    numbers = [
        re.search(r'<span class="toc-num">(.*?)</span>', b).group(1) for b in boxes
    ]
    assert numbers == ["1", "2", "2.1", "3"]
    classes = [re.search(r'class="([^"]*)"', b).group(1) for b in boxes]
    assert classes == [f"reference toc-node level-{k}" for k in (1, 1, 2, 1)]
    # Each section link's accessible name is its full "num. title", not just the
    # visible number, so screen readers can tell the links apart (a11y).
    assert 'aria-label="1. One"' in boxes[0]


def test_the_places_of_the_boxes_are_plain_numbers():
    graph = _graph(rsm.render(SRC, handrails=False))
    assert 'style="--g-rows: ' in graph
    for style in re.findall(r'style="([^"]*)"', graph):
        for rule in style.split(";"):
            assert re.fullmatch(r"\s*--g[a-z-]+: \d+(\.\d+)?", rule), rule


def test_the_graph_says_how_wide_it_is_by_itself():
    # In chunks. braiid.css makes the drawing no wider, and puts it in the middle.
    graph = _graph(rsm.render("## One\n\nx\n\n## Two\n\ny\n", handrails=True, sidebar=True))
    assert re.search(r'style="--g-rows: 1; --g-natural: 1\.\d+"', graph), graph[:200]


def test_the_lines_of_the_graph():
    graph = _graph(rsm.render(SRC, handrails=False))
    lines = re.findall(
        r'<path class="toc-edge (\w+)" d="M [^"]*" data-from="(\d+)" data-to="(\d+)">',
        graph,
    )
    # 2.1 refers to its own section, so it has no containment line as well.
    assert set(lines) == {
        ("dep", "1", "0"),
        ("dep", "2", "0"),
        ("dep", "2", "1"),
        ("fwd", "1", "3"),
    }
    assert "marker" not in graph


def test_the_graph_is_the_same_for_every_manuscript_title():
    plain = _graph(rsm.render(SRC, handrails=False))
    assert _graph(rsm.render("# My Paper\n\n" + SRC, handrails=False)) == plain
    assert "My Paper" not in plain


def test_an_unnumbered_section_has_no_box_and_keeps_its_place_in_the_list():
    src = "## One\n\nx\n\n## Thanks\n  {:nonum:}\n\ny\n"
    html = rsm.render(src, handrails=True, sidebar=True)
    assert len(_boxes(_graph(html))) == 1
    items = _rail_items(html)
    assert items[1] == '<span class="span toc-title">Thanks</span>'


def _rail_items(html):
    """What is inside each link of the sidebar's list."""
    rail = html[html.index('<div class="rail-panel rail-doc-map') :]
    rail = rail[rail.index('<ul class="contents">') : rail.index("rail-proof-where")]
    return re.findall(r'<a class="reference" href="[^"]*">(.*?)</a>', rail, re.S)


def test_the_sidebar_list_has_the_markup_of_the_list_in_the_paper():
    html = rsm.render(SRC, handrails=True, sidebar=True)
    nav = re.search(r'<nav class="toc".*?</nav>', html, re.S).group(0)
    items = _rail_items(html)
    assert items == re.findall(
        r'<a class="reference" href="[^"]*">(.*?)</a>', nav, re.S
    )
    assert items[2] == (
        '<span class="span toc-num">2.1</span><span class="span toc-punct">. </span>'
        '<span class="span toc-title">Twosub</span>'
    )


def test_the_sidebar_list_has_the_math_of_a_title():
    # rsm-nv2q: the list showed the LaTeX source of the math.
    src = "## Estimation of $\\omega_\\alpha$\n\nx\n"
    html = rsm.render(src, handrails=True, sidebar=True)
    heading = re.search(r'<span class="sectitle">(.*?)</h2>', html, re.S).group(1)
    assert '<span class="math">' in heading
    (item,) = _rail_items(html)
    title = item.split('<span class="span toc-title">')[1]
    assert title == heading


def test_handrails_menu_wiring():
    html = rsm.render(SRC, handrails=True)
    assert 'data-menu-toc-view="true"' in html
    assert 'data-role="toc-view"' in html
    assert "View as tree" in html


def test_toc_view_attr_absent_on_other_blocks():
    html = rsm.render("## A\n\n:theorem: {:label: t} X. ::\n", handrails=True)
    assert "data-menu-toc-view" not in html


def test_toc_author_content_warned_and_dropped(caplog):
    src = ":toc: UNWANTED-CONTENT ::\n\n## A\n  {:label: s}\n\nx\n"
    with caplog.at_level(logging.WARNING, logger="RSM"):
        html = rsm.render(src, handrails=False)
    assert "UNWANTED-CONTENT" not in html
    assert any(
        "content" in r.getMessage().lower() and "toc" in r.getMessage().lower()
        for r in caplog.records
    )


def test_unlabelled_section_nodes_link_to_the_section_ids():
    # A section without a label has an id on the page (sec-1, ...), and the
    # Contents graph links to it, as the list view of the table of contents does.
    src = ":toc: {\n  :view: tree\n}\n::\n\n## One\n\nA.\n\n## Two\n\nB.\n"
    html = rsm.render(src, handrails=False)
    hrefs = re.findall(
        r'<a href="([^"]*)" class="reference toc-node level-1"', _graph(html)
    )
    assert hrefs == ["#sec-1", "#sec-2"]
    for href in hrefs:
        assert f'id="{href[1:]}"' in html
