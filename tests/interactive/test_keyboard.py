"""The reader's single-key shortcuts (keyboard.js)."""

import re

import pytest
from playwright.sync_api import Page, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

SRC = """\
# Keys

## First section
  {:label: sec-a}

:theorem: {:label: thm-a} The first theorem.::

:theorem: {:label: thm-b} The second theorem, see :ref:thm-a::.::

:proof: {:label: prf-a}

  :step: {:label: st-outer}

    :claim: An outer step with substeps. ::

    :pf:

      :step: {:label: st-inner}

        :claim: An inner step. ::

        :pf: Reason. :: ::

      :step:

        :qed:

        :pf: Done. :: ::

    :: ::

::

## Second section
  {:label: sec-b}

Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.
Filler that pushes the last theorem below the bottom of the window.

:theorem: {:label: thm-far} A theorem far down the page.::

More filler so that the far theorem can be scrolled to the middle.
More filler so that the far theorem can be scrolled to the middle.
More filler so that the far theorem can be scrolled to the middle.
More filler so that the far theorem can be scrolled to the middle.
More filler so that the far theorem can be scrolled to the middle.
More filler so that the far theorem can be scrolled to the middle.
More filler so that the far theorem can be scrolled to the middle.
More filler so that the far theorem can be scrolled to the middle.
"""


@pytest.fixture
def keys(page: Page, folder_build) -> Page:
    page.set_viewport_size({"width": 1280, "height": 600})
    page.goto(folder_build(name="keys", source=SRC))
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    return page


def _focus(page: Page, selector: str) -> None:
    page.locator(selector).evaluate("el => el.focus({ preventScroll: true })")


def _active_id(page: Page) -> str:
    return page.evaluate("() => document.activeElement.id")


def test_j_and_k_move_to_the_next_and_previous_item(keys: Page):
    _focus(keys, "#thm-a")
    keys.keyboard.press("j")
    assert _active_id(keys) != "thm-a"
    keys.keyboard.press("k")
    assert _active_id(keys) == "thm-a"


def test_l_and_h_move_between_sibling_blocks(keys: Page):
    _focus(keys, "#thm-a")
    keys.keyboard.press("l")
    assert _active_id(keys) == "thm-b"
    keys.keyboard.press("h")
    assert _active_id(keys) == "thm-a"


def test_shift_h_goes_to_the_top(keys: Page):
    _focus(keys, "#thm-b")
    keys.keyboard.press("H")
    assert keys.evaluate("() => location.hash") == "#top"
    assert keys.evaluate(
        "() => document.activeElement === document.querySelector('.manuscriptwrapper .hr[id]')"
    )


def test_period_opens_the_menu_and_escape_closes_it(keys: Page):
    _focus(keys, "#thm-a")
    keys.keyboard.press(".")
    menu = keys.locator("#hr-menu-singleton .hr-menu")
    expect(menu).to_be_visible()
    keys.keyboard.press("Escape")
    expect(menu).to_be_hidden()


def test_arrows_and_enter_pick_a_menu_item(keys: Page):
    _focus(keys, "#st-outer")
    keys.keyboard.press(".")
    for _ in range(12):
        keys.keyboard.press("ArrowDown")
        if keys.locator('#hr-menu-singleton .active[data-role="collapse"]').count():
            break
    expect(keys.locator('#hr-menu-singleton .active[data-role="collapse"]')).to_have_count(1)
    keys.keyboard.press("Enter")
    expect(keys.locator("#st-outer")).to_have_class(re.compile(r"\bhr-collapsed\b"))


def test_comma_folds_and_opens_the_block(keys: Page):
    _focus(keys, "#thm-a")
    keys.keyboard.press(",")
    expect(keys.locator("#thm-a")).to_have_class(re.compile(r"\bhr-collapsed\b"))
    keys.keyboard.press(",")
    expect(keys.locator("#thm-a")).not_to_have_class(re.compile(r"\bhr-collapsed\b"))


def test_semicolon_folds_every_step_that_has_substeps(keys: Page):
    _focus(keys, "#prf-a")
    keys.keyboard.press(";")
    expect(keys.locator("#st-outer")).to_have_class(re.compile(r"\bhr-collapsed\b"))


def test_z_scrolls_the_block_to_the_middle(keys: Page):
    _focus(keys, "#thm-far")
    before = keys.evaluate("() => window.scrollY")
    keys.keyboard.press("z")
    keys.wait_for_function(f"() => window.scrollY > {before} + 50", timeout=5_000)


def test_i_opens_and_closes_the_reference_tooltip(keys: Page):
    _focus(keys, "#thm-b a.reference")
    keys.keyboard.press("i")
    tip = keys.locator(".tooltipster-base")
    expect(tip).to_be_visible()
    keys.keyboard.press("i")
    expect(tip).to_have_count(0)


def test_enter_on_a_folded_block_opens_it(keys: Page):
    keys.locator("#thm-a").hover()
    keys.locator("#thm-a > .hr-collapse-zone > .hr-collapse").click()
    expect(keys.locator("#thm-a")).to_have_class(re.compile(r"\bhr-collapsed\b"))
    _focus(keys, "#thm-a")
    keys.keyboard.press("Enter")
    expect(keys.locator("#thm-a")).not_to_have_class(re.compile(r"\bhr-collapsed\b"))
    assert _active_id(keys) == "thm-a"
