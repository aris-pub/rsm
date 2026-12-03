"""A theorem-like block cannot sit anywhere inside a :proof:, a :sketch:, a
:step: or a :pf:.

The build stops with a message that gives the line of the block and names it
and the block around it.
"""

import pytest

from rsm.app import ProcessorApp
from rsm.tsparser import RSMParserError, TSParser

RULE = (
    "A theorem-like block cannot be inside a :proof:, a :sketch:, a :step: or a :pf:."
)

KINDS = [
    "theorem",
    "lemma",
    "proposition",
    "corollary",
    "porism",
    "definition",
    "remark",
    "example",
    "exercise",
    "problem",
]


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


def _message(kind: str, line: int, where: str) -> str:
    return f"The :{kind}: on line {line} is inside a :{where}:. {RULE}"


@pytest.mark.parametrize("kind", KINDS)
def test_theorem_like_block_in_a_proof_fails(kind):
    src = f"# T\n\n:proof:\n\n  :{kind}: A statement. ::\n\n  :step: A step. ::\n\n::\n"
    assert _error(src).msg == _message(kind, 5, "proof")


@pytest.mark.parametrize("kind", KINDS)
def test_theorem_like_block_in_a_sketch_fails(kind):
    src = f"# T\n\n:sketch:\n\n  The idea.\n\n  :{kind}: A statement. ::\n\n::\n"
    assert _error(src).msg == _message(kind, 7, "sketch")


def test_theorem_like_block_in_a_step_fails():
    src = "# T\n\n:proof:\n\n  :step: A step.\n\n  :lemma: A lemma. ::\n\n  ::\n\n::\n"
    assert _error(src).msg == _message("lemma", 7, "step")


def test_theorem_like_block_in_a_pf_fails():
    src = (
        "# T\n\n:proof:\n\n  :step: A step.\n\n    :pf: The reason.\n\n"
        "    :remark: A remark. ::\n\n    ::\n\n  ::\n\n::\n"
    )
    assert _error(src).msg == _message("remark", 9, "pf")


def test_theorem_like_block_deep_inside_a_proof_fails():
    src = """\
# T

:proof:

  :step: Outer.

    :pf:

      :step: Inner.

        :pf: The reason.

        :definition: A definition. ::

        ::

      ::

    ::

  ::

::
"""
    assert _error(src).msg == _message("definition", 13, "pf")


def test_theorem_with_a_blockname_in_a_proof_fails():
    src = "# T\n\n:proof:\n\n  :theorem: {:blockname: Claim} A claim. ::\n\n::\n"
    assert _error(src).msg == _message("theorem", 5, "proof")


def test_error_gives_the_position_of_the_block():
    src = "# T\n\n:proof:\n\n  :lemma: A lemma. ::\n\n::\n"
    assert _error(src).position["start_row"] == 5


def test_theorem_like_blocks_outside_a_proof_build():
    src = "# T\n\n" + "\n".join(f":{k}: A statement. ::\n" for k in KINDS)
    src += "\n:proof:\n\n  :step: A step. ::\n\n::\n"
    _build(src)
