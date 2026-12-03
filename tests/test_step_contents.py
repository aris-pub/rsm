"""A :step: holds one statement paragraph and an optional :pf: with its proof.

Anything else inside a step stops the build with a message that gives the
step's line and names the block that is not allowed.
"""

from textwrap import dedent

import pytest

from rsm import nodes
from rsm.app import ProcessorApp
from rsm.tsparser import RSMParserError, TSParser

RULE = "A :step: holds one statement paragraph and an optional :pf: with its proof."


def _proof(body: str) -> str:
    return "# T\n\n:proof:\n\n" + dedent(body) + "\n::\n"


def _build(src: str) -> str:
    # rsm.render returns an empty string on a parser error, and a build that is
    # not strict keeps going after a syntax error.
    html = ProcessorApp(plain=src, handrails=True, strict=True).run()
    assert html
    return html


def _error(src: str) -> RSMParserError:
    with pytest.raises(RSMParserError) as info:
        TSParser().parse(src)
    return info.value


def test_step_with_statement_only_builds():
    html = _build(_proof(":step: {:label: s} :let: $x = 1$ ::. ::\n"))
    assert 'id="s"' in html


def test_step_with_statement_and_pf_builds():
    src = _proof(
        """\
        :step: :claim: $a = b$ ::.

          :pf: Because. ::

        ::
        """
    )
    tree = TSParser().parse(src)
    step = next(tree.traverse(nodeclass=nodes.Step))
    assert [type(c) for c in step.children] == [nodes.Paragraph, nodes.Subproof]
    _build(src)


def test_statement_may_hold_inline_constructs_and_display_math():
    src = _proof(
        """\
        :step: :assume: $x > 0$ ::, :let: $y = x^2$ :: and
        $$
        y > 0
        $$
        so :suffices: $y \\ne 0$ :: and :claim: $y > 0$ ::.
        ::
        """
    )
    _build(src)


def test_pf_may_hold_steps_calc_and_display_math():
    src = _proof(
        """\
        :step: :claim: $a = c$ ::.

          :pf: First a paragraph.

          $$
          a = b
          $$

          :calc:

            :step: $a = b$

              :pf: Reason. ::

            ::

            :step: $= c$

              :pf: Reason. ::

            ::

          ::

          :step: A sub-step.

            :pf: Its proof.

            :step: A sub-sub-step. ::

            ::

          ::

          ::

        ::
        """
    )
    _build(src)


def test_calc_row_follows_the_same_rule():
    src = "# T\n\n:calc:\n\n  :step: $a = b$\n\n  More.\n\n    :pf: Reason. ::\n\n  ::\n\n::\n"
    err = _error(src)
    assert err.msg == f"The :step: on line 5 contains a second paragraph. {RULE}"


@pytest.mark.parametrize(
    "extra,what",
    [
        ("Another paragraph.", "a second paragraph"),
        ("$$\na = b\n$$", "a second paragraph"),
        ("$$ {:isclaim:}\na = b\n$$", "a second paragraph"),
        (":calc:\n\n  :step: $a = b$ ::\n\n::", "a :calc:"),
        (":itemize:\n:-: one\n:-: two\n::", "an :itemize:"),
        (":enumerate:\n:-: one\n::", "an :enumerate:"),
        (":step: A sub-step. ::", "a :step:"),
        (":codeblock:\nx = 1\n::", "a :codeblock:"),
        (":algorithm:\nx\n::", "an :algorithm:"),
    ],
)
def test_extra_block_after_statement_fails(extra, what):
    src = _proof(":step: The statement.\n\n" + extra + "\n\n::\n")
    err = _error(src)
    assert err.msg == f"The :step: on line 5 contains {what}. {RULE}"


def test_block_after_pf_fails():
    src = _proof(":step: The statement.\n\n  :pf: Reason. ::\n\nAfter.\n\n::\n")
    err = _error(src)
    assert err.msg == f"The :step: on line 5 contains a second paragraph. {RULE}"


def test_second_pf_fails():
    src = _proof(":step: The statement.\n\n  :pf: One. ::\n\n  :pf: Two. ::\n\n::\n")
    err = _error(src)
    assert err.msg == f"The :step: on line 5 contains a second :pf:. {RULE}"


@pytest.mark.parametrize(
    "body,what",
    [
        (":itemize:\n:-: one\n::", "an :itemize:"),
        ("\n  :pf: Reason. ::\n\nThe statement.", "a :pf:"),
    ],
)
def test_step_that_starts_with_a_block_fails(body, what):
    src = _proof(":step: " + body + "\n::\n")
    err = _error(src)
    assert err.msg == (
        f"The :step: on line 5 starts with {what} instead of its statement "
        f"paragraph. {RULE}"
    )


def test_empty_step_fails():
    err = _error(_proof(":step: ::\n"))
    assert err.msg == f"The :step: on line 5 has no statement paragraph. {RULE}"


def test_error_gives_the_position_of_the_block():
    src = _proof(":step: The statement.\n\nAnother paragraph.\n\n::\n")
    err = _error(src)
    assert err.position["start_row"] == 7


def test_step_with_a_syntax_error_is_left_to_the_syntax_error_report():
    # The statement must end with a blank line before :pf:, so it parses as an
    # error node. The build stops with the CST error, not with this rule.
    src = _proof(":step: Outer.\n  :pf:\n  :step: Inner. ::\n  ::\n::\n")
    TSParser().parse(src)


def test_nested_step_is_checked():
    src = _proof(
        """\
        :step: Outer.

          :pf: Reason.

          :step: Inner.

          Extra.

          ::

          ::

        ::
        """
    )
    err = _error(src)
    assert err.msg == f"The :step: on line 9 contains a second paragraph. {RULE}"
