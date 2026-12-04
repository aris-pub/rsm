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


FIXTURES = __import__("pathlib").Path(__file__).parent / "fixtures"


def _book_source(name: str) -> str:
    """An interactive fixture with :theme: book after its title line."""
    title, rest = (FIXTURES / f"{name}.rsm").read_text().split("\n", 1)
    return f"{title}\n\n:config: {{\n  :theme: book\n}}\n::\n{rest}"


def _center(page: Page, selector: str) -> tuple[float, float]:
    box = page.locator(selector).first.bounding_box()
    assert box, selector
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def _open_tree(page: Page, folder_build) -> None:
    page.set_viewport_size({"width": 1280, "height": 720})
    page.goto(
        folder_build(
            name="menus",
            source=_book_source("nested_menus"),
            files=(FIXTURES / "figure-light.png",),
            sidebar=True,
        )
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.locator("#eq-ones").evaluate(
        "e => window.scrollBy({top: e.getBoundingClientRect().top - 160, behavior: 'instant'})"
    )
    page.locator("#eq-ones").hover()
    page.mouse.click(*_center(page, "#eq-ones > .hr-border-zone .hr-border-dots"))
    page.locator("#hr-menu-singleton .hr-menu").wait_for(state="visible")
    page.locator("#hr-menu-singleton .hr-menu-label").click()
    page.locator("#hr-menu-singleton .hr-menu-tree").wait_for(state="visible")


_BOX = """(sel) => {
  const s = getComputedStyle(document.querySelector(sel));
  return [s.borderTopWidth, s.borderTopColor, s.borderTopLeftRadius, s.boxShadow,
          s.backgroundColor];
}"""


def test_book_tree_box_is_drawn_like_the_menu(page: Page, folder_build):
    """The box of the menu heading imitates BRAIID, where it has the menu's
    border, corners, shadow and fill. In Book the menu is a flat panel."""
    _open_tree(page, folder_build)
    menu = page.evaluate(_BOX, "#hr-menu-singleton .hr-menu")
    tree = page.evaluate(_BOX, "#hr-menu-singleton .hr-menu-tree")
    assert tree == menu
    assert menu[3] == "none"


_LOOK = """(sel) => {
  const e = document.querySelector(sel);
  const s = getComputedStyle(e);
  const text = getComputedStyle(e.querySelector('.hr-menu-item-text') || e);
  return [text.color, s.backgroundColor, s.borderTopColor, s.boxShadow,
          s.borderTopLeftRadius];
}"""


def test_book_current_row_looks_like_the_selected_reading_option(
    page: Page, folder_build
):
    """As in BRAIID, the current block in the box looks like the selected
    choice in the Reading panel, here in Book's colours."""
    _open_tree(page, folder_build)
    row = page.evaluate(_LOOK, "#hr-menu-singleton .hr-menu-tree-row.current")
    tile = page.evaluate(_LOOK, ".proof-rail .reading-opt.active")
    assert row == tile


def test_book_rows_above_the_line_look_like_disabled_items(page: Page, folder_build):
    _open_tree(page, folder_build)
    color = (
        "(sel) => getComputedStyle(document.querySelector(sel)"
        ".querySelector('.hr-menu-item-text')).color"
    )
    above = page.evaluate(color, "#hr-menu-singleton .hr-menu-tree-row.disabled")
    disabled = page.evaluate(color, "#hr-menu-singleton .hr-menu > .hr-menu-item.disabled")
    below = page.evaluate(
        color, "#hr-menu-singleton .hr-menu-tree-row:not(.disabled, .current)"
    )
    item = page.evaluate(
        color, "#hr-menu-singleton .hr-menu > .hr-menu-item:not(.disabled, .active)"
    )
    assert above == disabled
    assert below == item


def test_book_wide_table_scrolls_in_its_own_box(page: Page, folder_build):
    """As in BRAIID (rsm-n8f1): only the table scrolls, and its caption stays
    in place."""
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(
        folder_build(name="tables", source=_book_source("wide_tables"), sidebar=True)
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    box = page.locator(".table-scroll:has(#tab-top)")
    assert box.evaluate("e => getComputedStyle(e).overflowX") == "auto"
    assert box.evaluate("e => e.scrollWidth > e.clientWidth")
    caption = page.locator(".table-wrapper:has(#tab-top) > figcaption").bounding_box()
    box.evaluate("e => { e.scrollLeft = 9999; }")
    page.wait_for_timeout(200)
    assert page.locator(".table-wrapper:has(#tab-top) > figcaption").bounding_box() == caption
    assert page.evaluate(
        "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


@pytest.mark.parametrize("touch", [False, True], ids=["computer", "phone"])
def test_book_pinned_copy_has_no_dots(browser, folder_build, touch):
    """Pinned copies have no menus and no dots on any device (rsm-fbgw)."""
    size = {"width": 375, "height": 667} if touch else {"width": 1400, "height": 900}
    ctx = browser.new_context(viewport=size, is_mobile=touch, has_touch=touch)
    page = ctx.new_page()
    page.goto(folder_build(name="pins", source=SRC, theme="book", sidebar=True))
    page.wait_for_function(RSM_READY, timeout=10_000)
    dots = page.locator("#thm-a > .hr-border-zone .hr-border-dots")
    dots.scroll_into_view_if_needed()
    if touch:
        dots.tap()
    else:
        page.locator("#thm-a").hover()
        dots.click()
    pin = page.locator('#hr-menu-singleton [data-role="pin"]')
    pin.tap() if touch else pin.click()
    page.locator(".rail-pinned-body > [data-pin-target]").first.wait_for(state="attached")
    shown = page.evaluate(
        """() => [...document.querySelectorAll('.rail-pinned-body .hr-border-dots')]
          .map(e => getComputedStyle(e).visibility)"""
    )
    assert shown and set(shown) == {"hidden"}
    ctx.close()
