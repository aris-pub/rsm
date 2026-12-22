"""The reader's typeface choice in the Reading panel wins over the author's
:typography: serif, and a reader who has chosen nothing gets the author's face
(rsm-nfuc). Checked in BRAIID and in Book."""

import pytest
from playwright.sync_api import Page

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

SRC = """\
# Serif Paper

:config: {
  :typography: serif
}
::

A paragraph of text.
"""

SERIF = {"braiid": "Source Serif 4", "book": "Newsreader"}

FONT = "() => getComputedStyle(document.querySelector('.manuscript p')).fontFamily"


def _open(page: Page, folder_build, theme: str) -> None:
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(folder_build(name=theme, source=SRC, theme=theme, sidebar=True))
    page.wait_for_function(RSM_READY, timeout=10_000)


def _choose(page: Page, value: str) -> None:
    if not page.locator(".proof-rail.open").count():
        page.click('.rail-strip-btn[data-view="reading"]')
        page.wait_for_selector(".proof-rail.open", timeout=5_000)
    page.click(
        f'.reading-row[data-control="typeface"] .reading-opt[data-value="{value}"]'
    )


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_untouched_reader_gets_the_authors_serif(page: Page, folder_build, theme):
    _open(page, folder_build, theme)
    font = page.evaluate(FONT)
    assert font.startswith(f'"{SERIF[theme]}"') or font.startswith(SERIF[theme]), font


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_sans_tile_changes_a_serif_paper(page: Page, folder_build, theme):
    _open(page, folder_build, theme)
    _choose(page, "sans")
    font = page.evaluate(FONT)
    assert "Source Sans 3" in font and "Serif" not in font, font


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_legible_tile_changes_a_serif_paper(page: Page, folder_build, theme):
    _open(page, folder_build, theme)
    _choose(page, "legible")
    font = page.evaluate(FONT)
    assert "Atkinson Hyperlegible" in font, font


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_saved_sans_choice_applies_on_load(page: Page, folder_build, theme):
    page.add_init_script(
        "localStorage.setItem('rsm-reading', JSON.stringify({typeface: 'sans'}))"
    )
    _open(page, folder_build, theme)
    font = page.evaluate(FONT)
    assert "Source Sans 3" in font and "Serif" not in font, font
