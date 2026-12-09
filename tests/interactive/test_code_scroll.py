"""A code block that is wider than the text column scrolls sideways, and while
it does it is a Tab stop with a role and a name (rsm-jmwc), as a wide equation
or table is (rsm-dvb). Code blocks that fit get none of these."""

import pytest
from playwright.sync_api import Page

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

WIDE = " + ".join(str(i) for i in range(1, 40))
# Fits the column at 1280 px but not at 375 px.
MEDIUM = "total = first_value + second_value + third"

DOC = f"""# Code

## Section

Some text.

:codeblock: {{:lang: python, :label: code-wide}}
x = {WIDE}
::

:codeblock: {{:lang: python, :label: code-cap}}
y = {WIDE}
:caption: A caption.
::

:codeblock: {{:label: code-narrow}}
z = 1
::

:codeblock: {{:label: code-medium}}
{MEDIUM}
::
"""

ATTRS = """(id) => {
  const pre = document.getElementById(id).querySelector('pre');
  return {
    tabindex: pre.getAttribute('tabindex'),
    role: pre.getAttribute('role'),
    label: pre.getAttribute('aria-label'),
    overflow: pre.scrollWidth - pre.clientWidth,
  };
}"""


def _open(page: Page, folder_build, width: int) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(folder_build(source=DOC))
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate(
        "async () => { await document.fonts.ready;"
        " await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }"
    )


def test_a_wide_code_block_is_a_named_tab_stop(page: Page, folder_build):
    _open(page, folder_build, 1280)
    wide = page.evaluate(ATTRS, "code-wide")
    assert wide["overflow"] > 0, "fixture: code-wide must be wider than the column"
    # Every code block without a caption has this name, so it is no landmark
    # (rsm-zyse).
    assert (wide["tabindex"], wide["role"], wide["label"]) == (
        "0",
        "group",
        "Code Block, scrolls horizontally",
    )
    captioned = page.evaluate(ATTRS, "code-cap")
    assert captioned["overflow"] > 0
    assert (captioned["tabindex"], captioned["role"], captioned["label"]) == (
        "0",
        "region",
        "Code Block 1.2, scrolls horizontally",
    )


def test_a_code_block_that_fits_is_not_a_tab_stop(page: Page, folder_build):
    _open(page, folder_build, 1280)
    for block in ("code-narrow", "code-medium"):
        a = page.evaluate(ATTRS, block)
        assert a["overflow"] <= 0, f"fixture: {block} must fit at 1280 px"
        assert (a["tabindex"], a["role"], a["label"]) == (None, None, None), a


def test_tab_reaches_a_wide_code_block_and_the_arrows_scroll_it(
    page: Page, folder_build
):
    _open(page, folder_build, 1280)
    pre = page.locator("#code-wide pre")
    page.locator("#code-wide").focus()
    page.keyboard.press("Tab")
    assert pre.evaluate("el => document.activeElement === el")
    page.keyboard.press("ArrowRight")
    page.wait_for_function(
        "el => el.scrollLeft > 0", arg=pre.element_handle(), timeout=3_000
    )


def test_the_tab_stop_follows_the_width_of_the_window(page: Page, folder_build):
    _open(page, folder_build, 1280)
    pre = page.locator("#code-medium pre").element_handle()
    assert page.evaluate(ATTRS, "code-medium")["tabindex"] is None

    page.set_viewport_size({"width": 375, "height": 900})
    page.wait_for_function(
        "el => el.getAttribute('tabindex') === '0'", arg=pre, timeout=3_000
    )
    assert page.evaluate(ATTRS, "code-medium")["label"] == (
        "Code Block, scrolls horizontally"
    )

    page.set_viewport_size({"width": 1280, "height": 900})
    page.wait_for_function(
        "el => !el.hasAttribute('tabindex') && !el.hasAttribute('role')"
        " && !el.hasAttribute('aria-label')",
        arg=pre,
        timeout=3_000,
    )
