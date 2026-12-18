"""Copying text from a page (rsm/static/copy.js).

The browser's own copy drops typeset math and keeps numbers and labels that
RSM draws around blocks. RSM handles the copy event and puts plain text on the
clipboard: inline math as $latex$, display math on lines of its own between $$
without its number, notation as the reader sees it, and blocks separated by a
blank line. A formula that the selection touches is copied whole.
"""

import pytest
from playwright.sync_api import Page

pytestmark = pytest.mark.interactive

SRC = """\
# Copy Demo

:notation:
  \\eig $\\lambda$ eigenvalue
::

## Results
  {:label: sec-results}

:paragraph: {:label: par-one} The term $(-1)^n x^{n+1}$ equals $0$ here.

:paragraph: {:label: par-two} We have

$$ {:label: eq-main}
a^2 + b^2 = c^2
$$

:paragraph: {:label: par-three} and so $\\eig$ is real, by :ref:eq-main::.

:proof: {:label: prf}
  :step: {:label: st-1} First, $x = 1$.

    :pf: Because it is. :: ::

  :step: It is :qed:.

    :pf: Done by :ref:st-1::. :: ::
::

:codeblock: {:label: code-1}
def f(x):
    return x  * 2
::
"""


@pytest.fixture
def page_url(folder_build) -> str:
    return folder_build(name="copy", source=SRC)


@pytest.fixture
def loaded(page: Page, page_url: str) -> Page:
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(page_url)
    page.wait_for_function("() => window.__rsmShown === true", timeout=20_000)
    page.wait_for_function(
        "() => document.querySelectorAll('mjx-container').length >= 5", timeout=20_000
    )
    return page


SELECT = """([startSel, startText, endSel, endText]) => {
  // Select from the first occurrence of startText inside startSel to the end of
  // endText inside endSel. An empty text means the start or end of the element.
  const point = (sel, text, atEnd) => {
    const el = document.querySelector(sel);
    if (!text) return atEnd ? [el, el.childNodes.length] : [el, 0];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      const i = n.textContent.indexOf(text);
      if (i >= 0) return [n, atEnd ? i + text.length : i];
    }
    throw new Error('no ' + text + ' in ' + sel);
  };
  const r = document.createRange();
  r.setStart(...point(startSel, startText, false));
  r.setEnd(...point(endSel, endText, true));
  getSelection().removeAllRanges();
  getSelection().addRange(r);
}"""


def _copy(page: Page, start_sel, start_text, end_sel, end_text) -> str:
    page.evaluate(SELECT, [start_sel, start_text, end_sel, end_text])
    page.evaluate("() => navigator.clipboard.writeText('')")
    page.keyboard.press("ControlOrMeta+c")
    page.wait_for_function("async () => (await navigator.clipboard.readText()) !== ''")
    return page.evaluate("() => navigator.clipboard.readText()")


def test_inline_math_is_copied_as_latex(loaded: Page):
    got = _copy(loaded, "#par-one", "The term", "#par-one", "here.")
    assert got == "The term $(-1)^n x^{n+1}$ equals $0$ here."


def test_a_formula_touched_by_the_selection_is_copied_whole(loaded: Page):
    # The selection starts and ends inside typeset math.
    got = loaded.evaluate(
        """() => {
        const p = document.getElementById('par-one');
        const maths = p.querySelectorAll('span.math');
        const first = maths[0].querySelector('mjx-container');
        const last = maths[1].querySelector('mjx-container');
        const r = document.createRange();
        r.setStart(first, 0);
        r.setEnd(last, 0);
        getSelection().removeAllRanges();
        getSelection().addRange(r);
    }"""
    )
    loaded.evaluate("() => navigator.clipboard.writeText('')")
    loaded.keyboard.press("ControlOrMeta+c")
    loaded.wait_for_function("async () => (await navigator.clipboard.readText()) !== ''")
    got = loaded.evaluate("() => navigator.clipboard.readText()")
    assert got == "$(-1)^n x^{n+1}$ equals $0$"


def test_display_math_on_its_own_lines_without_its_number(loaded: Page):
    got = _copy(loaded, "#par-two", "We have", "#par-three", "is real,")
    assert got == "We have\n\n$$a^2 + b^2 = c^2$$\n\nand so $\\lambda$ is real,"


def test_notation_follows_the_readers_rename(loaded: Page):
    loaded.evaluate(
        """async () => {
        const m = await import('./static/notation.js');
        m.setMacro('\\\\eig', '\\\\mu');
    }"""
    )
    got = _copy(loaded, "#par-three", "and so", "#par-three", "is real,")
    assert got == "and so $\\mu$ is real,"


def test_references_keep_their_text(loaded: Page):
    ref = loaded.locator("#par-three a.reference").inner_text()
    got = _copy(loaded, "#par-three", "is real", "#par-three", "")
    assert got == f"is real, by {ref}."


def test_step_numbers_and_handrails_are_left_out(loaded: Page):
    got = _copy(loaded, "#st-1", "First", "#prf", "Done by")
    assert got.startswith("First, $x = 1$.\n\nBecause it is.\n\nIt is ")
    assert got.endswith(".\n\nDone by")
    assert "\u27e8" not in got and "\n\n\n" not in got


def test_code_keeps_its_spaces_and_lines(loaded: Page):
    got = _copy(loaded, "#code-1", "def f", "#code-1", "* 2")
    assert got == "def f(x):\n    return x  * 2"


def test_copy_in_a_text_field_is_left_alone(loaded: Page):
    loaded.evaluate(
        """() => {
        const t = document.createElement('textarea');
        t.id = 'field';
        t.value = 'plain   $x$ text';
        document.body.appendChild(t);
        t.focus();
        t.select();
    }"""
    )
    loaded.evaluate("() => navigator.clipboard.writeText('')")
    loaded.keyboard.press("ControlOrMeta+c")
    loaded.wait_for_function("async () => (await navigator.clipboard.readText()) !== ''")
    assert loaded.evaluate("() => navigator.clipboard.readText()") == "plain   $x$ text"
