"""Book, the second design system, in a browser (rsm-orhf).

Book and BRAIID style the same markup. These tests check the parts of Book
that need the page scripts, and that BRAIID hides what only Book shows.
"""

import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"

SRC = """\
# Graphs without triangles

:author: {
  :name: Ada Lovelace
  :affiliation: University of London
  :email: ada@example.org
} ::

:author: {
  :name: Bo Chen
  :affiliation: ETH Zurich
} ::

:abstract:

  A short abstract.

::

:toc: ::

## Introduction
  {:label: sec-intro}

Mantel answered this in 1907 :cite:mantel::.

:theorem: {
  :label: thm-a
  :title: Mantel
}

  A statement.

::

:proof:

  :step: {:label: st-one} A first step. ::

  :step: A second step. ::

::

## More

Text.

:references:
  @article{mantel,
    title={Problem 28},
    author={Mantel, W.},
    journal={Wiskundige Opgaven},
    year={1907}
  }
::
"""


def _open(page: Page, folder_build, theme: str, width: int = 1440, **kw) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    url = folder_build(name=theme, source=SRC, theme=theme, **kw)
    page.goto(url)
    page.wait_for_function(RSM_READY, timeout=10_000)


def test_book_page_loads_book_css_only(page: Page, folder_build):
    _open(page, folder_build, "book")
    sheets = page.evaluate(
        "() => [...document.styleSheets].map(s => s.href || '').filter(Boolean)"
    )
    assert any(s.endswith("static/book.css") for s in sheets), sheets
    assert not any(s.endswith("braiid.css") for s in sheets), sheets
    assert page.evaluate("document.documentElement.dataset.theme") == "book"


def test_book_graph_switch_adds_the_graph_beside_the_list(page: Page, folder_build):
    _open(page, folder_build, "book")
    toc = page.locator("nav.toc")
    switch = toc.locator(".toc-graph-toggle")
    the_list = toc.locator("ul.contents")
    graph = toc.locator("svg.toc-tree")
    expect(switch).to_be_visible()
    expect(switch).to_have_attribute("aria-checked", "false")
    expect(toc.locator(".toc-switch-btn").first).to_be_hidden()
    expect(the_list).to_be_visible()
    expect(graph).to_be_hidden()

    switch.click()
    expect(switch).to_have_attribute("aria-checked", "true")
    expect(the_list).to_be_visible()
    expect(graph).to_be_visible()
    list_box = the_list.bounding_box()
    graph_box = graph.bounding_box()
    assert graph_box["x"] > list_box["x"] + list_box["width"] - 1

    switch.click()
    expect(switch).to_have_attribute("aria-checked", "false")
    expect(graph).to_be_hidden()
    expect(the_list).to_be_visible()


def test_book_graph_switch_on_a_phone_puts_the_graph_under_the_list(
    page: Page, folder_build
):
    _open(page, folder_build, "book", width=390)
    toc = page.locator("nav.toc")
    toc.locator(".toc-graph-toggle").click()
    list_box = toc.locator("ul.contents").bounding_box()
    graph_box = toc.locator("svg.toc-tree").bounding_box()
    assert graph_box["y"] >= list_box["y"] + list_box["height"] - 1


def test_handrail_menu_and_graph_switch_stay_in_step(page: Page, folder_build):
    _open(page, folder_build, "book")
    toc = page.locator("nav.toc")
    page.evaluate(
        "async () => (await import('./static/tocarcs.js'))"
        ".setTocView(document.querySelector('nav.toc'), true)"
    )
    expect(toc.locator(".toc-graph-toggle")).to_have_attribute("aria-checked", "true")


def test_braiid_hides_the_graph_switch_and_the_runin_step_number(
    page: Page, folder_build
):
    _open(page, folder_build, "braiid")
    expect(page.locator(".toc-graph-toggle")).to_be_hidden()
    expect(page.locator(".toc-switch-btn").first).to_be_visible()
    expect(page.locator(".stepnum-runin").first).to_be_hidden()
    expect(page.locator(".step-number").first).to_be_visible()
    expect(page.locator(".label-punct").first).to_be_visible()
    expect(page.locator(".cite-punct").first).to_be_visible()


def test_book_hides_the_punctuation_and_the_number_column_step_number(
    page: Page, folder_build
):
    _open(page, folder_build, "book")
    expect(page.locator(".stepnum-runin").first).to_be_visible()
    expect(page.locator("#st-one .step-number")).to_be_hidden()
    expect(page.locator("#thm-a .label-punct")).to_be_hidden()
    expect(page.locator(".cite-punct").first).to_be_hidden()
    expect(page.locator(".secnum-punct").first).to_be_hidden()
    expect(page.locator(".toc-punct").first).to_be_hidden()


def test_book_copy_keeps_the_punctuation(page: Page, folder_build):
    """The punctuation that Book hides is still in the text of the page."""
    _open(page, folder_build, "book")
    text = page.locator("#thm-a .hr-label").inner_text()
    assert "Theorem 1.1" in text
    assert page.locator("#thm-a .label-punct").text_content() == ": "


def test_book_author_block_never_folds(page: Page, folder_build):
    _open(page, folder_build, "book")
    block = page.locator(".author-block")
    assert block.get_attribute("data-authors") is None
    expect(block.locator(".author-details")).to_be_visible()


def test_book_author_details_sit_in_the_margin_on_a_wide_screen(
    page: Page, folder_build
):
    _open(page, folder_build, "book", width=1440)
    details = page.locator(".author-block .author-details")
    expect(details).to_have_class(re.compile(r"\brsm-margin-item\b"))
    # margin.js places its items on the next frame.
    page.wait_for_function(
        """() => document.querySelector('.author-details').getBoundingClientRect().left
            >= document.querySelector('.manuscript').getBoundingClientRect().right - 1""",
        timeout=5_000,
    )


def test_book_author_details_stay_under_the_names_on_a_phone(
    page: Page, folder_build
):
    _open(page, folder_build, "book", width=390)
    names = page.locator(".author-block .author-names").bounding_box()
    box = page.locator(".author-block .author-details").bounding_box()
    assert box["y"] >= names["y"] + names["height"] - 1


def test_braiid_author_block_still_folds(page: Page, folder_build):
    _open(page, folder_build, "braiid")
    assert page.locator(".author-block").get_attribute("data-authors") == "closed"


def test_book_typeface_tile_rests_on_serif(page: Page, folder_build):
    """Book's text face is a serif, so with no stored choice the Reading
    panel's Serif tile is pressed and no other face is applied."""
    _open(page, folder_build, "book", sidebar=True)
    tile = page.locator('.reading-row[data-control="typeface"] .reading-opt[data-value="serif"]')
    expect(tile).to_have_attribute("aria-pressed", "true")
    assert page.evaluate(
        "document.documentElement.getAttribute('data-reading-typeface')"
    ) in (None, "serif")


def test_book_footnote_marks_stay_circles_for_any_number_of_digits(
    page: Page, folder_build
):
    calls = " ".join(f"Word :note:n{i}::" for i in range(1, 101))
    notes = "\n\n".join(f":note: {{:label: n{i}}} Note {i}. ::" for i in range(1, 101))
    src = f"# Notes\n\n:config: {{\n  :theme: book\n}}\n::\n\n{calls}.\n\n{notes}\n"
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(folder_build(name="notes", source=src))
    page.wait_for_function(RSM_READY, timeout=10_000)
    for number in ("1", "10", "100"):
        mark = page.locator(f'a.note-marker[data-note-number="{number}"]')
        box = mark.bounding_box()
        assert abs(box["width"] - box["height"]) < 0.5, (number, box)
        assert mark.evaluate("e => e.scrollWidth <= e.clientWidth"), number
    one = page.locator('a.note-marker[data-note-number="1"]').bounding_box()
    two = page.locator('a.note-marker[data-note-number="10"]').bounding_box()
    assert abs(one["width"] - two["width"]) < 0.5
