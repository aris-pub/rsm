"""A tag in the wrong place is a document error: the page has the error and then
the content of the tag, and the rest of the document is built (rsm-5wvl)."""

import logging
import re

import pytest

import rsm
from rsm import cli, nodes
from rsm.transformer import RSMStrictError
from rsm.tsparser import RSMParserError, TSParser

TAB = "is not inside a :tabs:. Move it into one, or delete it."
STEP = (
    "is not inside a :proof:, a :pf: or a :calc:. Move it into one of these "
    "blocks, or delete it."
)
ITEM = (
    "is not inside an :itemize: or an :enumerate:. Move it into one of these "
    "lists, or delete it."
)
IN_TABS = (
    "is inside a :tabs: but not inside a :tab:. Move it into a :tab:, or out of "
    "the :tabs:."
)
IN_CALC = (
    "is inside a :calc: but not inside a :step:. Move it into a :step:, or out of "
    "the :calc:."
)


def _parse(src):
    return TSParser().parse(src)


def _outline(node):
    """The tree below a node as (class name, outline) pairs, down to the blocks
    that hold text, which are given as their text."""
    out = []
    for child in node.children:
        if isinstance(child, nodes.Text):
            out.append(child.text.strip())
        elif type(child) is nodes.Paragraph:
            out.append(" ".join(_words(child)))
        else:
            out.append((type(child).__name__, _outline(child)))
    return out


def _words(node):
    return [t.text.strip() for t in node.traverse(nodeclass=nodes.Text)]


# name: (source, outline of the page, messages with their line and column)
CASES = {
    "tab": (
        "# T\n\nBefore.\n\n:tab: {:title: First}\n\n  One.\n\n  Two.\n\n::\n\nAfter.\n",
        ["Before.", 0, "One.", "Two.", "After."],
        [(f'The :tab: "First" on line 5 {TAB}', 5, 1)],
    ),
    "tab-without-a-title": (
        "# T\n\nBefore.\n\n:tab:\n\n  One.\n\n::\n\nAfter.\n",
        ["Before.", 0, "One.", "After."],
        [(f"The :tab: on line 5 {TAB}", 5, 1)],
    ),
    "tab-title-with-math": (
        "# T\n\n:tab: {:title: The $L^2$ case}\n\n  One.\n\n::\n\nAfter.\n",
        [0, "One.", "After."],
        [(f'The :tab: "The $L^2$ case" on line 3 {TAB}', 3, 1)],
    ),
    "step": (
        "# T\n\nBefore.\n\n:step: One.\n\n::\n\nAfter.\n",
        ["Before.", 0, "One.", "After."],
        [(f"The :step: on line 5 {STEP}", 5, 1)],
    ),
    "step-with-steps-in-it": (
        "# T\n\n:step: One.\n\n:pf:\n\n:step: Two.\n\n:pf: Three. ::\n\n::\n\n"
        ":step: Four. ::\n\n::\n\n::\n\nAfter.\n",
        [0, "One.", "Two.", "Three.", "Four.", "After."],
        [(f"The :step: on line 3 {STEP}", 3, 1)],
    ),
    "step-with-a-proof-in-it": (
        "# T\n\n:step: One.\n\n:pf:\n\n:proof:\n\n:step: Two. ::\n\n::\n\n::\n\n::\n",
        [0, "One.", ("Proof", [("Step", ["Two."])])],
        [(f"The :step: on line 3 {STEP}", 3, 1)],
    ),
    "item": (
        "# T\n\nBefore.\n\n:-: One.\n\nAfter.\n",
        ["Before.", 0, "One.", "After."],
        [(f"The :-: on line 5 {ITEM}", 5, 1)],
    ),
    "deeper-item": (
        "# T\n\n:--: One.\n\nAfter.\n",
        [0, "One.", "After."],
        [(f"The :--: on line 3 {ITEM}", 3, 1)],
    ),
    "two-tabs-in-a-row": (
        "# T\n\n:tab: {:title: A}\n\nOne.\n\n::\n\n:tab: {:title: B}\n\nTwo.\n\n::\n",
        [0, "One.", 1, "Two."],
        [
            (f'The :tab: "A" on line 3 {TAB}', 3, 1),
            (f'The :tab: "B" on line 9 {TAB}', 9, 1),
        ],
    ),
    "two-steps-in-a-row": (
        "# T\n\n:step: One. ::\n\n:step: Two. ::\n",
        [0, "One.", 1, "Two."],
        [
            (f"The :step: on line 3 {STEP}", 3, 1),
            (f"The :step: on line 5 {STEP}", 5, 1),
        ],
    ),
    "two-items-in-a-row": (
        "# T\n\n:-: One.\n\n:-: Two.\n",
        [0, "One.", 1, "Two."],
        [(f"The :-: on line 3 {ITEM}", 3, 1), (f"The :-: on line 5 {ITEM}", 5, 1)],
    ),
    "empty-tab-and-empty-step": (
        "# T\n\n:tab: ::\n\n:step: ::\n\nAfter.\n",
        [0, 1, "After."],
        [(f"The :tab: on line 3 {TAB}", 3, 1), (f"The :step: on line 5 {STEP}", 5, 1)],
    ),
    "step-in-a-theorem": (
        "# T\n\n:theorem:\n\n:step: One. ::\n\n::\n\nAfter.\n",
        [("Theorem", [0, "One."]), "After."],
        [(f"The :step: on line 5 {STEP}", 5, 1)],
    ),
    "tab-in-a-section": (
        "# T\n\n## S\n\n:tab: {:title: A}\n\nOne.\n\n::\n\nAfter.\n",
        [("Section", [0, "One.", "After."])],
        [(f'The :tab: "A" on line 5 {TAB}', 5, 1)],
    ),
    "tab-in-a-step": (
        "# T\n\n:proof:\n\n:step: One.\n\n:tab: {:title: A}\n\nTwo.\n\n::\n\n::\n\n::\n",
        [("Proof", [("Step", ["One.", 0, "Two."])])],
        [(f'The :tab: "A" on line 7 {TAB}', 7, 1)],
    ),
    "tab-in-a-tab": (
        "# T\n\n:tabs:\n\n:tab: {:title: A}\n\nOne.\n\n:tab: {:title: B}\n\nTwo.\n\n"
        "::\n\n::\n\n::\n",
        [("Tabs", [("Tab", ["One.", 0, "Two."])])],
        [
            (
                'The :tab: "B" on line 9 is not directly inside a :tabs:. Move it '
                "into one, or delete it.",
                9,
                1,
            )
        ],
    ),
    "step-in-a-tab-in-a-proof": (
        "# T\n\n:proof:\n\n:tabs:\n\n:tab: {:title: A}\n\n:step: One. ::\n\n::\n\n"
        "::\n\n::\n",
        [("Proof", [("Tabs", [("Tab", [0, "One."])])])],
        [
            (
                "The :step: on line 9 is not directly inside a :proof:, a :pf: or a "
                ":calc:. Move it into one of these blocks, or delete it.",
                9,
                1,
            )
        ],
    ),
    "step-in-a-stray-tab": (
        "# T\n\n:tab: {:title: A}\n\nOne.\n\n:step: Two. ::\n\n::\n",
        [0, "One.", 1, "Two."],
        [
            (f'The :tab: "A" on line 3 {TAB}', 3, 1),
            (f"The :step: on line 7 {STEP}", 7, 1),
        ],
    ),
    "step-in-a-toc": (
        "# T\n\n:toc:\n\n:step: One. ::\n\n::\n\nAfter.\n",
        [("Contents", []), 0, "One.", "After."],
        [(f"The :step: on line 5 {STEP}", 5, 1)],
    ),
    "paragraph-in-tabs": (
        "# T\n\n:tabs:\n\n:tab: {:title: A}\n\nOne.\n\n::\n\nTwo.\n\n"
        ":tab: {:title: B}\n\nThree.\n\n::\n\n::\n\nAfter.\n",
        [("Tabs", [("Tab", ["One."]), ("Tab", ["Three."])]), 0, "Two.", "After."],
        [(f"The paragraph on line 11 {IN_TABS}", 11, 1)],
    ),
    "blocks-in-calc": (
        "# T\n\n:calc:\n\nOne.\n\n:step: $a$ ::\n\n:pf: Two. ::\n\n::\n\nAfter.\n",
        [
            ("Calc", [("Step", ["a"])]),
            0,
            "One.",
            1,
            ("Subproof", ["Two."]),
            "After.",
        ],
        [
            (f"The paragraph on line 5 {IN_CALC}", 5, 1),
            (f"The :pf: on line 9 {IN_CALC}", 9, 1),
        ],
    ),
    "tabs-in-tabs": (
        "# T\n\n:tabs:\n\n:tabs:\n\n:tab: {:title: A}\n\nOne.\n\n::\n\n::\n\n::\n",
        [("Tabs", []), 0, ("Tabs", [("Tab", ["One."])])],
        [(f"The :tabs: on line 5 {IN_TABS}", 5, 1)],
    ),
    "step-in-tabs-in-a-proof": (
        "# T\n\n:proof:\n\n:tabs:\n\n:step: One. ::\n\n::\n\n::\n",
        [("Proof", [("Tabs", []), 0, ("Step", ["One."])])],
        [(f"The :step: on line 7 {IN_TABS}", 7, 1)],
    ),
    "tab-in-calc": (
        "# T\n\n:calc:\n\n:step: $a$ ::\n\n:tab: {:title: A}\n\nOne.\n\n::\n\n::\n",
        [("Calc", [("Step", ["a"])]), 0, "One."],
        [(f'The :tab: "A" on line 7 {TAB}', 7, 1)],
    ),
}


@pytest.fixture(params=list(CASES), ids=list(CASES))
def case(request):
    src, outline, messages = CASES[request.param]

    # A number in the outline is the index of a message.
    def fill(part):
        if isinstance(part, int):
            return f"[{messages[part][0]}]"
        if isinstance(part, tuple):
            return (part[0], [fill(p) for p in part[1]])
        return part

    return src, [fill(p) for p in outline], messages


def test_the_tree_has_the_error_and_then_the_content(case):
    src, outline, _ = case
    assert _outline(_parse(src)) == outline


def test_each_error_is_logged_once_with_its_position(case, caplog):
    src, _, messages = case
    with caplog.at_level(logging.WARNING):
        _parse(src)
    logged = [(r.getMessage(), r.start_row, r.start_col) for r in caplog.records]
    assert logged == messages
    assert {r.levelno for r in caplog.records} == {logging.ERROR}


@pytest.mark.parametrize("handrails", [False, True], ids=["plain", "handrails"])
def test_the_page_has_every_error(case, handrails):
    src, _, messages = case
    html = rsm.render(src, handrails=handrails)
    assert html.count('<span class="error"') == len(messages)
    for message, _, _ in messages:
        assert message in html


def test_a_structured_build_has_every_error(case):
    src, _, messages = case
    body = rsm.build(source=src, structured=True)["body"]
    for message, _, _ in messages:
        assert message.replace('"', "&quot;") in body or message in body


def test_a_strict_build_stops_and_lists_every_error(case):
    src, _, messages = case
    with pytest.raises(RSMStrictError) as excinfo:
        rsm.build(source=src, strict=True)
    for message, row, col in messages:
        assert re.search(
            rf"  - \({row}, {col}\) - \(\d+, \d+\): {re.escape(message)}",
            str(excinfo.value),
        )


def test_rsm_build_strict_prints_the_error_and_exits_with_1(
    monkeypatch, capsys, tmp_path
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "doc.rsm").write_text(CASES["tab"][0])
    monkeypatch.setattr("sys.argv", ["rsm", "build", "doc.rsm", "--strict"])
    assert cli.main() == 1
    err = capsys.readouterr().err
    assert f'(5, 1) - (11, 3): The :tab: "First" on line 5 {TAB}' in err
    assert "Traceback" not in err
    assert not (tmp_path / "doc.html").exists()


@pytest.mark.parametrize(
    "tag, label_owner",
    [
        (":tab: {:title: A, :label: x}\n\nOne.\n\n::", ":tab:"),
        (":step: {:label: x} One. ::", ":step:"),
        (":-: {:label: x} One.", ":-:"),
    ],
    ids=["tab", "step", "item"],
)
def test_a_reference_to_a_misplaced_tag_is_an_unknown_label(tag, label_owner):
    html = rsm.render(f"# T\n\nSee :ref:x::.\n\n{tag}\n\nAfter.\n")
    assert f"The {label_owner}" in html
    assert '[unknown label "x"]' in html
    assert "One." in html


def test_the_title_in_the_error_is_escaped():
    html = rsm.render("# T\n\n:tab: {:title: a <b>c</b> & d}\n\nOne.\n\n::\n")
    assert 'The :tab: "a &lt;b&gt;c&lt;/b&gt; &amp; d" on line 3' in html


@pytest.mark.parametrize(
    "src, container, line",
    [
        (
            "# T\n\n:tabs:\n\n:tab: {:title: A}\n\nOne.\n\n::\n\n:foo:\n\n::\n\nAfter.\n",
            nodes.Tabs,
            11,
        ),
        (
            "# T\n\n:calc:\n\n:step: $a$ ::\n\n:foo:\n\n::\n\nAfter.\n",
            nodes.Calc,
            7,
        ),
    ],
    ids=["tabs", "calc"],
)
def test_a_syntax_error_is_reported_right_after_the_container(src, container, line):
    tree = _parse(src)
    kinds = [type(c) for c in tree.children]
    assert kinds == [container, nodes.Error, nodes.Paragraph]
    assert len(tree.children[0].children) == 1
    assert tree.children[1].text.startswith(f"[CST error at ({line}, 1)")
    assert "After." in rsm.render(src)


@pytest.mark.parametrize(
    "src, container",
    [
        ("# T\n\n:tabs:\n\n:tab: {:title: A}\n\nOne.\n\n::\n", nodes.Tabs),
        ("# T\n\n:calc:\n\n:step: $a$\n\n::\n", nodes.Calc),
    ],
    ids=["tabs", "calc"],
)
def test_a_missing_halmos_is_reported_after_the_container(src, container):
    tree = _parse(src)
    first, *rest = tree.children
    assert type(first) is container
    assert rest and all(isinstance(c, nodes.Error) for c in rest)
    assert "CST error" in rsm.render(src)


@pytest.mark.parametrize(
    "inside",
    [
        ":tab: {:title: A}\n\nTwo.\n\n::\n\n:step: Three. ::",
        ":tabs:\n\n:step: Three. ::\n\n::",
    ],
    ids=["after-a-stray-tab", "in-tabs"],
)
def test_a_step_directly_in_a_step_that_has_an_error_stops_the_build(inside):
    with pytest.raises(RSMParserError, match="on line 5 contains a :step:"):
        _parse(f"# T\n\n:proof:\n\n:step: One.\n\n{inside}\n\n::\n\n::\n")


def test_a_stray_caption_in_tabs_does_not_raise():
    tree = _parse(
        "# T\n\n:tabs:\n\n:tab: {:title: A}\n\nOne.\n\n::\n\n:caption: C.\n\n::\n"
    )
    assert [type(c) for c in tree.children] == [nodes.Tabs, nodes.Error]
    assert ":caption: on line 11" in tree.children[1].text


@pytest.mark.parametrize(
    "src",
    [
        "# T\n\n:tabs:\n\n:tab: {:title: A} One. ::\n\n::\n",
        "# T\n\n:proof:\n\n:step: One.\n\n:pf:\n\n:step: Two. ::\n\n::\n\n::\n\n::\n",
        "# T\n\n:calc:\n\n:step: $a$ ::\n\n::\n",
        "# T\n\n:enumerate:\n\n:-: One.\n\n:--: Two.\n\n::\n",
    ],
    ids=["tabs", "proof", "calc", "list"],
)
def test_a_tag_in_its_place_logs_nothing(src, caplog):
    with caplog.at_level(logging.WARNING):
        rsm.build(source=src, strict=True)
    assert not caplog.records
