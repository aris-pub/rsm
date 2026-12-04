"""The <p> tags of a paragraph that holds equations, lists or code.

A browser closes a <p> before a block, and makes an empty <p> for a </p> that
closes nothing. The HTML therefore has one <p> around each run of text, and no
other <p>.
"""

from html.parser import HTMLParser

import pytest

from rsm.app import ProcessorApp

EQ = "$$\na = b\n$$"
EQ2 = "$$\nc = d\n$$"
CLAIM = "$$ {:isclaim:}\ne = f\n$$"
ITEMS = ":itemize:\n  :-: one\n\n  :-: two\n\n::"
ENUM = ":enumerate:\n  :-: one\n\n  :-: two\n\n::"
CODE = ":codeblock:\nx = 1\n::"
ALGORITHM = ":algorithm:\nx\n::"

PARAGRAPHS = {
    "eq": [EQ],
    "claim": [CLAIM],
    "text-eq": ["One", EQ],
    "text-eq-text": ["One", EQ, "two."],
    "text-eq-eq": ["One", EQ, EQ2],
    "text-eq-itemize": ["One", EQ, ITEMS],
    "text-eq-enumerate": ["One", EQ, ENUM],
    "text-eq-code": ["One", EQ, CODE],
    "text-eq-algorithm": ["One", EQ, ALGORITHM],
    "text-eq-text-eq": ["One", EQ, "two", EQ2],
    "text-eq-eq-text": ["One", EQ, EQ2, "two."],
    "text-eq-eq-text-eq-eq": ["One", EQ, EQ2, "two", EQ, EQ2],
    "text-itemize-eq": ["One", ITEMS, EQ],
    "text-code-eq": ["One", CODE, EQ],
    "text-claim": ["One", CLAIM],
    "text-claim-text": ["One", CLAIM, "two."],
    "text-claim-eq": ["One", CLAIM, EQ],
    "text-eq-claim-text": ["One", EQ, CLAIM, "two."],
    "eq-text": [EQ, "one."],
    "eq-text-eq": [EQ, "one", EQ2],
    "eq-text-eq-text": [EQ, "one", EQ2, "two."],
    "eq-eq": [EQ, EQ2],
    "eq-eq-text": [EQ, EQ2, "one."],
    "eq-itemize": [EQ, ITEMS],
    "eq-enumerate": [EQ, ENUM],
    "eq-code": [EQ, CODE],
    "eq-algorithm": [EQ, ALGORITHM],
    "eq-claim": [EQ, CLAIM],
    "claim-text": [CLAIM, "one."],
    "claim-eq": [CLAIM, EQ],
    "claim-eq-text": [CLAIM, EQ, "one."],
    "itemize-text": [ITEMS, "one."],
    "itemize-eq-text": [ITEMS, EQ, "one."],
}

PLACES = {
    "top-level": "# T\n\nBefore.\n\n{body}\n\nAfter.\n",
    "theorem": "# T\n\n:theorem:\n\nBefore.\n\n{body}\n\n::\n",
    "pf": (
        "# T\n\n:proof:\n\n:step: A step.\n\n:pf: Before.\n\n{body}\n\n::\n\n::\n\n::\n"
    ),
    "step": "# T\n\n:proof:\n\n:step:\n\n{body}\n\n::\n\n::\n",
    "titled": "# T\n\n:paragraph: {{:title: A}}\n{body}\n\nAfter.\n",
    "note": "# T\n\nCall :note:n1::.\n\n:note: {{:label: n1}}\n{body}\n::\n",
    "aside": "# T\n\nSee :aside:as,it::.\n\n:aside: {{:label: as}}\n{body}\n::\n",
    "before-an-aside-call": (
        "# T\n\n{body}\nwith :aside:as,it:: here.\n\n:aside: {{:label: as}} Aside. ::\n"
    ),
    "after-an-aside-call": (
        "# T\n\nSee :aside:as,it:: here\n{body}\n\n:aside: {{:label: as}} Aside. ::\n"
    ),
}

# A step statement cannot start with a list, and the grammar has no :paragraph:
# tag that starts with a block.
CASES = [
    pytest.param(parts, place, id=f"{name}-{place}")
    for name, parts in PARAGRAPHS.items()
    for place in PLACES
    if not (place == "step" and parts[0].startswith(":"))
    and not (place == "titled" and parts[0][0] in "$:")
]

BLOCK_TAGS = {"div", "figure", "ol", "p", "pre", "section", "table", "ul"}


class _PCheck(HTMLParser):
    """Collects the problems of the <p> tags in some HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.inside = False
        self.empty = False
        self.problems: list[str] = []
        self.texts: list[str] = []
        # The step number that opens a step's first line is not part of the
        # paragraph's text (Book shows it, BRAIID hides it).
        self.in_stepnum = False

    def handle_starttag(self, tag, attrs):
        if tag == "span" and ("class", "stepnum-runin") in attrs:
            self.in_stepnum = True
            return
        if self.inside and tag in BLOCK_TAGS:
            self.problems.append(f"<{tag}> inside a <p> at {self.getpos()}")
            # As a browser does.
            self.inside = False
        if tag == "p":
            self.inside = self.empty = True
            self.texts.append("")
        elif self.inside:
            self.empty = False

    def handle_data(self, data):
        if self.inside and not self.in_stepnum:
            self.texts[-1] += data
            if data.strip():
                self.empty = False

    def handle_endtag(self, tag):
        if self.in_stepnum and tag == "span":
            self.in_stepnum = False
            return
        if tag == "p":
            if not self.inside:
                self.problems.append(f"stray </p> at {self.getpos()}")
            elif self.empty:
                self.problems.append(f"empty <p> at {self.getpos()}")
            self.inside = False
        elif self.inside and tag in BLOCK_TAGS:
            self.problems.append(f"</{tag}> inside a <p> at {self.getpos()}")
            self.inside = False


@pytest.mark.parametrize("handrails", [False, True], ids=["plain", "handrails"])
@pytest.mark.parametrize("parts,place", CASES)
def test_one_p_around_each_run_of_text(parts, place, handrails):
    src = PLACES[place].format(body="\n".join(parts))
    html = ProcessorApp(plain=src, handrails=handrails, strict=True).run()
    # A build that fails on a syntax error returns an empty string.
    assert html
    check = _PCheck()
    check.feed(html)
    check.close()
    assert check.problems == []
    if place in ("top-level", "theorem", "pf", "step"):
        written = [text.strip() for text in check.texts]
        for part in parts:
            if part[0] not in "$:":
                assert part in written
