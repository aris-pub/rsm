"""A display math block that starts a paragraph in the source is put in a
paragraph that holds it.

The paragraph runs to the next blank line, as a paragraph that starts with text
does, so text right after the equation joins it. A step whose statement starts
with an equation then has one statement paragraph.
"""

import re

import pytest

from rsm import nodes
from rsm.app import ProcessorApp
from rsm.tsparser import RSMParserError, TSParser


def _parse(src: str) -> nodes.Manuscript:
    return TSParser().parse(src)


def _build(src: str) -> str:
    # rsm.render returns an empty string on a parser error, and a build that is
    # not strict keeps going after a syntax error.
    html = ProcessorApp(plain=src, handrails=True, strict=True).run()
    assert html
    return html


def _math_parent(src: str) -> nodes.Node:
    (block,) = _parse(src).traverse(nodeclass=nodes.MathBlock)
    return block.parent


@pytest.mark.parametrize(
    "src,container",
    [
        ("# T\n\n$$ {:label: eq-a}\na = b\n$$\n", nodes.Manuscript),
        (":theorem:\n\nA claim.\n\n$$\na = b\n$$\n\n::\n", nodes.Theorem),
        (
            ":proof:\n\n:step: A step.\n\n  :pf: Because\n\n  $$\n  a = b\n  $$\n\n"
            "  ::\n\n::\n\n::\n",
            nodes.Subproof,
        ),
        (":proof:\n\n:step:\n\n$$\na = b\n$$\n\n::\n\n::\n", nodes.Step),
        (":proof:\n\n:step: $$\na = b\n$$\n::\n\n::\n", nodes.Step),
    ],
    ids=["top-level", "theorem", "pf", "step", "step-same-line"],
)
def test_standalone_equation_is_wrapped_in_a_paragraph(src, container):
    par = _math_parent(src)
    assert type(par) is nodes.Paragraph
    assert par.wraps_block
    assert len(par.children) == 1
    assert isinstance(par.parent, container)


def test_text_right_after_the_equation_joins_its_paragraph():
    par = _math_parent("# T\n\n$$\nc = d\n$$\nso the claim holds.\n")
    assert type(par) is nodes.Paragraph
    assert not par.wraps_block
    kinds = [type(c) for c in par.children]
    assert kinds == [nodes.MathBlock, nodes.Text]
    assert par.children[1].text == " so the claim holds."
    assert len(par.parent.children) == 1


@pytest.mark.parametrize(
    "block,kind",
    [
        ("$$\nb\n$$", nodes.MathBlock),
        (":itemize:\n  :-: one\n\n  :-: two\n\n::", nodes.Itemize),
        (":enumerate:\n  :-: one\n\n  :-: two\n\n::", nodes.Enumerate),
        (":codeblock:\nx = 1\n::", nodes.CodeBlock),
        (":algorithm:\nx\n::", nodes.Algorithm),
    ],
    ids=["equation", "itemize", "enumerate", "codeblock", "algorithm"],
)
@pytest.mark.parametrize("blank", [False, True], ids=["no-blank-line", "blank-line"])
def test_block_right_after_the_equation_joins_its_paragraph(block, kind, blank):
    gap = "\n\n" if blank else "\n"
    tree = _parse(f"# T\n\n$$\na\n$$ {gap}{block}\n\nAfter.\n")
    first = next(iter(tree.traverse(nodeclass=nodes.MathBlock))).parent
    kinds = [type(c) for c in first.children]
    assert kinds == ([nodes.MathBlock] if blank else [nodes.MathBlock, kind])
    _build(f"# T\n\n$$\na\n$$ {gap}{block}\n\nAfter.\n")


def test_text_after_a_comment_line_joins_the_paragraph():
    par = _math_parent("# T\n\n$$\nc = d\n$$\n% a note\nso it holds.\n")
    assert [type(c) for c in par.children] == [nodes.MathBlock, nodes.Text]


def test_text_after_a_blank_line_is_its_own_paragraph():
    tree = _parse("# T\n\n$$\nc = d\n$$\n\nA new paragraph.\n")
    pars = [c for c in tree.children if type(c) is nodes.Paragraph]
    assert len(pars) == 2
    assert pars[0].wraps_block
    assert [type(c) for c in pars[0].children] == [nodes.MathBlock]


def test_inline_markup_after_the_equation_joins_with_a_space():
    par = _math_parent("# T\n\n$$\nc = d\n$$\n$x$ is real.\n")
    kinds = [type(c) for c in par.children]
    assert kinds == [nodes.MathBlock, nodes.Text, nodes.Math, nodes.Text]
    assert par.children[1].text == " "


def test_claim_equation_is_wrapped():
    tree = _parse("# T\n\n$$ {:isclaim:}\na = b\n$$\n")
    (claim,) = tree.traverse(nodeclass=nodes.ClaimBlock)
    assert type(claim.parent) is nodes.Paragraph
    assert claim.parent.wraps_block


def test_preamble_is_not_wrapped():
    par = _math_parent("# T\n\n$$ {:preamble:}\n\\newcommand{\\R}{\\mathbb{R}}\n$$\n")
    assert type(par) is nodes.Manuscript


def test_equation_inside_a_paragraph_is_unchanged():
    par = _math_parent("# T\n\nText before\n$$\na\n$$\ntext after.\n")
    assert not par.wraps_block
    assert len(par.children) == 3


def test_step_whose_statement_starts_with_an_equation_builds():
    src = """\
# T

:proof:

  :step: {:label: st-1}

  $$ {:label: eq-s}
  c = d
  $$
  so the claim holds.

    :pf: By :ref:eq-s::. ::

  ::

::
"""
    tree = _parse(src)
    (step,) = tree.traverse(nodeclass=nodes.Step)
    assert [type(c) for c in step.children] == [nodes.Paragraph, nodes.Subproof]
    _build(src)


def test_step_with_an_equation_then_a_blank_line_then_text_fails():
    src = ":proof:\n\n:step:\n\n$$\na = b\n$$\n\nMore.\n\n::\n\n::\n"
    with pytest.raises(RSMParserError, match="contains a second paragraph"):
        _parse(src)


PLACES = {
    "top-level": "# T\n\nBefore.\n\n{body}\n\nAfter.\n",
    "theorem": "# T\n\n:theorem:\n\nBefore.\n\n{body}\n\n::\n",
    "pf": (
        "# T\n\n:proof:\n\n:step: A step.\n\n:pf: Before.\n\n{body}\n\n::\n\n::\n\n::\n"
    ),
    "step": "# T\n\n:proof:\n\n:step:\n\n{body}\n\n::\n\n::\n",
}


@pytest.mark.parametrize("handrails", [False, True], ids=["plain", "handrails"])
@pytest.mark.parametrize(
    "opening", ["$$", "$$ {:nonum:}", "$$ {:isclaim:}"], ids=["eq", "nonum", "claim"]
)
@pytest.mark.parametrize("place", PLACES)
def test_no_empty_p_around_an_equation_that_starts_a_paragraph(
    place, opening, handrails
):
    body = f"{opening}\na = b\n$$\nso the claim holds."
    src = PLACES[place].format(body=body)
    html = ProcessorApp(plain=src, handrails=handrails, strict=True).run()
    assert html
    assert not re.search(r"<p>\s*</p>", html)
    # A browser closes a <p> at a <div>, and leaves an empty <p> for a stray </p>.
    assert not re.search(r"<p>\s*<div", html)
    assert len(re.findall(r"<p[ >]", html)) == html.count("</p>")
    assert re.search(r"<p>\s*so the claim holds\.</p>", html)
