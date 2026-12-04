"""Markup that both design systems read (rsm-orhf).

BRAIID and Book style the same HTML. Punctuation stays real text in elements
of its own, so that copy and paste keeps it: BRAIID shows it and Book hides it.
Numbers and titles sit in spans of their own, and the step number is written
twice, once in the number column and once at the start of the step, so that
each design system can hide one.
"""

import re

import rsm

DOC = """\
# Paper

:toc: ::

## Introduction
  {:label: sec-intro}

A sentence that cites :cite:knuth:: and :cite:knuth,lamport::.

### A subsection
  {:label: sec-sub}

:theorem: {
  :label: thm-a
  :title: Mantel
}

  A statement.

::

:lemma: {:label: lem-b} Another statement. ::

:proof: {:of: lem-b}

  :step: {:label: st-one} A first step. ::

  :step: The bound follows. ::

::

:proof:

  :step: A step of a proof of nothing. ::

::

:sketch:

  An outline.

::

:references:
  @book{knuth,
    title={The Art of Computer Programming},
    author={Knuth, Donald E},
    year={1968},
    publisher={Addison-Wesley}
  }
  @book{lamport,
    title={LaTeX},
    author={Lamport, Leslie},
    year={1986},
    publisher={Addison-Wesley}
  }
::
"""


def _html() -> str:
    return rsm.render(DOC, handrails=True)


def _text(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html)


def _label_of(html: str, block_id: str) -> str:
    start = html.index(f'id="{block_id}"')
    match = re.search(r'<p><span class="span label">.*?</p>', html[start:], re.S)
    assert match, html[start : start + 2000]
    return match.group(0)


# Block labels


def test_theorem_label_puts_the_colon_in_its_own_element():
    label = _label_of(_html(), "thm-a")
    assert '<span class="span label-punct">: </span>' in label
    assert _text(label) == "Theorem 1.1: Mantel"


def test_label_without_title_puts_the_period_in_its_own_element():
    label = _label_of(_html(), "lem-b")
    assert '<span class="span label-punct">.</span>' in label
    assert _text(label) == "Lemma 1.2."


def test_proof_of_label_puts_the_period_in_its_own_element():
    html = _html()
    match = re.search(r'<span class="span label">Proof of .*?</p>', html, re.S)
    assert match
    assert '<span class="span label-punct">.</span>' in match.group(0)
    assert _text(match.group(0)).strip() == "Proof of Lemma 1.2."


def test_proof_and_sketch_labels_put_the_period_in_their_own_element():
    html = _html()
    for name in ("Proof", "Proof sketch"):
        want = f'<span class="span label">{name}<span class="span label-punct">.</span></span>'
        assert want in html, name


# Section headings


def test_section_heading_has_number_and_title_spans():
    html = _html()
    assert (
        '<h2><span class="secnum">1</span><span class="secnum-punct">. </span>'
        '<span class="sectitle">Introduction</span></h2>'
    ) in html
    assert (
        '<h3><span class="secnum">1.1</span><span class="secnum-punct">. </span>'
        '<span class="sectitle">A subsection</span></h3>'
    ) in html


def test_unnumbered_heading_has_a_title_span_only():
    html = rsm.render("# P\n\n## Intro\n  {:nonum:}\n\nText.\n", handrails=True)
    assert '<h2><span class="sectitle">Intro</span></h2>' in html


# Contents


def test_contents_entries_have_number_and_title_spans():
    html = _html()
    entry = re.search(r'<a class="reference" href="#sec-intro">(.*?)</a>', html, re.S)
    assert entry
    inner = entry.group(1)
    assert re.search(r'<span class="[^"]*\btoc-num\b[^"]*">1</span>', inner), inner
    assert re.search(r'<span class="[^"]*\btoc-punct\b[^"]*">\. </span>', inner), inner
    assert re.search(
        r'<span class="[^"]*\btoc-title\b[^"]*">Introduction</span>', inner
    ), inner
    assert _text(inner) == "1. Introduction"


def test_contents_have_both_view_buttons_and_the_graph_switch():
    html = _html()
    head = re.search(r'<div class="toc-head">.*?</div></div>', html, re.S)
    assert head
    head_html = head.group(0)
    assert 'data-toc-view="list"' in head_html
    assert 'data-toc-view="tree"' in head_html
    switch = re.search(r'<button[^>]*class="toc-graph-toggle"[^>]*>', head_html)
    assert switch, head_html
    assert 'role="switch"' in switch.group(0)
    assert 'aria-checked="false"' in switch.group(0)
    assert ">Graph<" in head_html


def test_graph_switch_starts_on_for_a_tree_view():
    html = rsm.render(
        "# P\n\n:toc: {:view: tree} ::\n\n## A\n\nText.\n", handrails=True
    )
    switch = re.search(r'<button[^>]*class="toc-graph-toggle"[^>]*>', html)
    assert switch
    assert 'aria-checked="true"' in switch.group(0)


# Step numbers


def test_step_number_is_also_at_the_start_of_the_step():
    html = _html()
    start = html.index('id="st-one"')
    step = html[start : html.index("</p>", start)]
    assert '<p><span class="stepnum-runin">⟨1⟩</span>' in step
    # The number column keeps its copy.
    assert '<div class="step-number"><p>⟨1⟩</p></div>' in html


def test_each_step_gets_its_own_number_at_its_start():
    html = _html()
    assert html.count('<span class="stepnum-runin">') == 3
    assert '<span class="stepnum-runin">⟨2⟩</span>' in html


def test_step_that_starts_with_display_math_gets_no_runin_number():
    src = "# P\n\n:proof:\n\n  :step:\n\n    $$\n    a = b\n    $$\n\n  ::\n\n::\n"
    html = rsm.render(src, handrails=True)
    assert 'class="stepnum-runin"' not in html
    assert '<div class="step-number"><p>⟨1⟩</p></div>' in html


# Citations


def test_single_citation_brackets_in_their_own_elements():
    html = _html()
    cite = re.search(
        r'<span class="nowrap cite-group">.*?</span></span>', html, re.S
    )
    assert cite, html
    got = cite.group(0)
    assert got.startswith(
        '<span class="nowrap cite-group"><span class="cite-punct">[</span><a '
    )
    assert got.endswith('</a><span class="cite-punct">]</span></span>')
    assert _text(got) == "[1]"


def test_citation_group_brackets_and_comma_in_their_own_elements():
    html = _html()
    group = re.search(r'<span id="cite-1" class="cite-group">.*?</span></span></span>', html, re.S)
    assert group, html
    got = group.group(0)
    assert got.count('<span class="cite-punct">') == 3
    assert '<span class="cite-punct">,</span>' in got
    assert _text(got) == "[1, 2]"


def test_author_year_citations_are_unchanged():
    src = DOC.replace("# Paper\n", "# Paper\n\n:config: {:citation-style: parens-author-year}\n::\n")
    html = rsm.render(src, handrails=True)
    assert "cite-punct" not in html
