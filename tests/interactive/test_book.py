"""Book, the second design system, in a browser (rsm-orhf).

Book and BRAIID style the same markup. These tests check the parts of Book
that need the page scripts, and that BRAIID hides what only Book shows.
"""

import re

import pytest
from playwright.sync_api import Page, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive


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
    graph = toc.locator(".toc-tree")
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
    # The list has Book's plain numbers, and the graph has filled boxes in which
    # the number can be read.
    looks = page.evaluate(
        """() => ['ul.contents > li .toc-num', '.toc-node.level-1 .toc-num'].map((sel) => {
            const s = getComputedStyle(document.querySelector('nav.toc ' + sel));
            return [s.backgroundColor, s.color, s.borderTopStyle];
        })"""
    )
    assert looks[0][0] == "rgba(0, 0, 0, 0)" and looks[0][2] == "none"
    assert looks[1][0] == looks[0][1] and looks[1][1] != looks[1][0]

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
    graph_box = toc.locator(".toc-tree").bounding_box()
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


# Each handrail block with a handrail block around it, with the left edge of
# its rail and of its dots, and the same for the block around it.
_RAILS = """() => {
  const x = (hr, part) => {
    const e = hr.querySelector(`:scope > .hr-border-zone > .hr-border-${part}`);
    if (!e) return null;
    const r = e.getBoundingClientRect();
    return r.height ? r.left : null;
  };
  const name = (h) => h.id || [...h.classList].join('.');
  const out = [];
  for (const hr of document.querySelectorAll('.manuscript .hr')) {
    const parent = hr.parentElement.closest('.manuscript .hr');
    if (!parent) continue;
    out.push({
      block: name(hr), parent: name(parent),
      rail: x(hr, 'rect'), parentRail: x(parent, 'rect'),
      dots: x(hr, 'dots'), parentDots: x(parent, 'dots'),
    });
  }
  return out;
}"""


@pytest.mark.parametrize("touch", [False, True], ids=["computer", "phone"])
@pytest.mark.parametrize("fixture", ["nested_menus", "nested_captions"])
def test_book_nested_rails_are_never_left_of_the_rail_around_them(
    browser, folder_build, fixture, touch
):
    """As in BRAIID, a nested block's rail and dots sit on or to the right of
    the rail and dots of the block around it: steps in proofs, :pf: blocks,
    paragraphs in steps and theorems, and captions in theorems."""
    size = {"width": 390, "height": 844} if touch else {"width": 1280, "height": 900}
    ctx = browser.new_context(viewport=size, is_mobile=touch, has_touch=touch)
    page = ctx.new_page()
    page.goto(
        folder_build(
            name=fixture,
            source=_book_source(fixture),
            files=(FIXTURES / "figure-light.png",),
            sidebar=True,
        )
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_timeout(300)
    rows = page.evaluate(_RAILS)
    assert any(r["rail"] is not None and r["parentRail"] is not None for r in rows)
    wrong = [
        r
        for r in rows
        if (r["rail"] is not None and r["parentRail"] is not None
            and r["rail"] < r["parentRail"] - 0.5)
        or (r["dots"] is not None and r["parentDots"] is not None
            and r["dots"] < r["parentDots"] - 0.5)
    ]
    assert wrong == []
    ctx.close()


# The end ticks that can be seen on the thread of a block: the ::after of each
# rail at the same x as the block's own rail whose border zone shows, with the
# y of its bottom. Rails of nested :pf: blocks sit further right.
_TICKS = """(sel) => {
  const box = document.querySelector(sel);
  const railX = (hr) => hr.querySelector(':scope > .hr-border-zone > .hr-border-rect')
    .getBoundingClientRect().left;
  const x = railX(box);
  const out = [];
  for (const hr of [box, ...box.querySelectorAll('.hr')]) {
    const zone = hr.querySelector(':scope > .hr-border-zone');
    const rect = zone && zone.querySelector(':scope > .hr-border-rect');
    if (!rect || getComputedStyle(zone).opacity === '0') continue;
    if (Math.abs(railX(hr) - x) > 0.5) continue;
    const tick = getComputedStyle(rect, '::after');
    if (tick.display === 'none' || tick.content === 'none') continue;
    out.push(Math.round(rect.getBoundingClientRect().bottom));
  }
  return out;
}"""


@pytest.mark.parametrize("touch", [False, True], ids=["computer", "phone"])
def test_book_pf_thread_ends_in_one_tick(browser, folder_build, touch):
    """BRAIID always shows the rail of a paragraph in a :pf:, and in Book that
    rail lies on the :pf:'s own thread. Like a step on its proof's thread, it
    draws no end tick of its own, so the :pf: ends in one tick, not two."""
    size = {"width": 390, "height": 844} if touch else {"width": 1280, "height": 900}
    ctx = browser.new_context(viewport=size, is_mobile=touch, has_touch=touch)
    page = ctx.new_page()
    page.goto(folder_build(name="pf", source=_book_source("nested_menus"), sidebar=True))
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate(
        """() => document.querySelectorAll('.manuscript .subproof.hr').forEach(
          (e, i) => e.setAttribute('data-test-pf', i))"""
    )
    count = page.evaluate("() => document.querySelectorAll('[data-test-pf]').length")
    assert count
    for i in range(count):
        assert len(page.evaluate(_TICKS, f"[data-test-pf='{i}']")) == 1, i
    ctx.close()


def test_book_menu_rows_leave_room_for_the_serif(page: Page, folder_build):
    """Newsreader's letters reach past a line box of the font's normal height,
    so the rows of the menu and of its box are taller than that, as BRAIID's
    are. Otherwise the outline of the current row cuts through the letters."""
    _open_tree(page, folder_build)
    rows = page.evaluate(
        """() => [...document.querySelectorAll(
            '#hr-menu-singleton .hr-menu > .hr-menu-item, #hr-menu-singleton .hr-menu-tree-row')]
          .filter(e => e.getClientRects().length)
          .map(e => { const t = getComputedStyle(e.querySelector('.hr-menu-item-text'));
            return [parseFloat(t.lineHeight) || 0, parseFloat(t.fontSize)]; })"""
    )
    assert rows
    assert all(line >= 1.35 * size for line, size in rows), rows


# Book's menu button and fold chevron (reskin2 part 2): the look of the
# approved mockup, BRAIID's behaviour. The node of a block's handrail is
# where its button appears, and the chevron sits left of the button.


def _book_page(browser, folder_build, touch: bool, name: str = "nested_menus"):
    size = {"width": 390, "height": 844} if touch else {"width": 1280, "height": 900}
    ctx = browser.new_context(viewport=size, is_mobile=touch, has_touch=touch)
    page = ctx.new_page()
    page.goto(
        folder_build(
            name=f"{name}-{'phone' if touch else 'computer'}",
            source=_book_source(name),
            files=(FIXTURES / "figure-light.png",),
            sidebar=True,
        )
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(content="* { transition: none !important; }")
    return ctx, page


# For a block: whether its button shows, the button's box, the x of its rail,
# the y of its node, and the chevron's box and whether it shows.
_CONTROLS = """(sel) => {
  const hr = document.querySelector(sel);
  const dots = hr.querySelector(':scope > .hr-border-zone > .hr-border-dots');
  const rect = hr.querySelector(':scope > .hr-border-zone > .hr-border-rect');
  const chev = hr.querySelector(':scope > .hr-collapse-zone > .hr-collapse');
  const shows = (e) => { if (!e) return false; const s = getComputedStyle(e);
    let z = e.parentElement; const zo = getComputedStyle(z).opacity;
    return s.display !== 'none' && s.visibility !== 'hidden' && Number(s.opacity) > 0.5 && Number(zo) > 0.5; };
  const box = (e) => { const r = e.getBoundingClientRect();
    return {x: r.left, y: r.top, w: r.width, h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2}; };
  const node = getComputedStyle(rect, '::before');
  return {
    shown: shows(dots), dots: dots && box(dots),
    rail: rect.getBoundingClientRect().left + parseFloat(getComputedStyle(rect).borderLeftWidth) / 2,
    nodeY: rect.getBoundingClientRect().top + parseFloat(node.top) + parseFloat(node.height) / 2,
    radius: dots && getComputedStyle(dots).borderTopLeftRadius,
    chevShown: shows(chev), chev: chev && box(chev),
  };
}"""


def _hover(page: Page, selector: str) -> None:
    page.locator(selector).first.evaluate(
        "e => window.scrollBy({top: e.getBoundingClientRect().top - 200, behavior: 'instant'})"
    )
    box = page.locator(selector).first.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + min(box["height"] / 2, 12))
    page.wait_for_timeout(100)


def test_book_button_is_a_circle_on_the_node_and_shows_on_hover(browser, folder_build):
    ctx, page = _book_page(browser, folder_build, False)
    page.mouse.move(0, 0)
    thm = ".manuscript .theorem.hr"
    rest = page.evaluate(_CONTROLS, thm)
    assert not rest["shown"]
    _hover(page, thm + " > .hr-content-zone")
    on = page.evaluate(_CONTROLS, thm)
    assert on["shown"]
    assert on["dots"]["w"] == pytest.approx(on["dots"]["h"], abs=0.5)
    assert on["radius"] in ("50%", "9999px") or float(on["radius"].rstrip("px")) >= on["dots"]["w"] / 2
    assert on["dots"]["cx"] == pytest.approx(on["rail"], abs=1)
    assert on["dots"]["cy"] == pytest.approx(on["nodeY"], abs=1)
    ctx.close()


def test_book_every_block_under_the_pointer_shows_its_button(browser, folder_build):
    """As BRAIID shows the dots of every block under the pointer."""
    ctx, page = _book_page(browser, folder_build, False)
    _hover(page, "#stp-parts .statement .paragraph > .hr-content-zone")
    for sel in (".manuscript .proof.hr", "#stp-parts"):
        assert page.evaluate(_CONTROLS, sel)["shown"], sel
    ctx.close()


def test_book_equation_gets_a_button_on_hover(browser, folder_build):
    """An equation has no node in Book, but it has a menu as in BRAIID, so its
    button shows on hover, on its rail."""
    ctx, page = _book_page(browser, folder_build, False)
    eq = "#eq-top"
    _hover(page, eq)
    state = page.evaluate(_CONTROLS, eq)
    assert state["shown"]
    assert state["dots"]["cx"] == pytest.approx(state["rail"], abs=1)
    ctx.close()


def test_book_chevron_sits_left_of_the_button_on_its_line(browser, folder_build):
    ctx, page = _book_page(browser, folder_build, False)
    proof = ".manuscript .proof.hr"
    _hover(page, proof + " > .hr-content-zone")
    state = page.evaluate(_CONTROLS, proof)
    assert state["shown"] and state["chevShown"]
    assert state["chev"]["cy"] == pytest.approx(state["dots"]["cy"], abs=1)
    assert state["chev"]["x"] + state["chev"]["w"] <= state["dots"]["x"] + 0.5
    ctx.close()


def test_book_button_stays_while_its_menu_is_open(browser, folder_build):
    ctx, page = _book_page(browser, folder_build, False)
    thm = ".manuscript .theorem.hr"
    _hover(page, thm + " > .hr-content-zone")
    dots = page.evaluate(_CONTROLS, thm)["dots"]
    page.mouse.click(dots["cx"], dots["cy"])
    page.locator("#hr-menu-singleton .hr-menu").wait_for(state="visible")
    page.mouse.move(dots["cx"], dots["cy"])
    assert page.evaluate(_CONTROLS, thm)["shown"]
    ctx.close()


def test_book_phone_shows_buttons_at_rest_with_a_big_tap_area(browser, folder_build):
    """BRAIID's touch behaviour: no hover, so the controls show at rest, the
    chevron shows only on a folded block, at the right end of the line, and
    each button has a tap area of one chunk, which is 42 px on a phone."""
    ctx, page = _book_page(browser, folder_build, True)
    for sel in (".manuscript .theorem.hr", ".manuscript .proof.hr", "#stp-parts"):
        state = page.evaluate(_CONTROLS, sel)
        assert state["shown"], sel
        assert state["dots"]["cx"] == pytest.approx(state["rail"], abs=1), sel
        # A box with no width is not drawn.
        assert not (state["chevShown"] and state["chev"]["w"]), sel
    proof = ".manuscript .proof.hr"
    page.locator(proof + DOTS).first.tap()
    page.locator('#hr-menu-singleton [data-role="collapse"]').tap()
    state = page.evaluate(_CONTROLS, proof)
    assert state["chevShown"] and state["chev"]["w"]
    assert state["chev"]["cy"] == pytest.approx(state["dots"]["cy"], abs=1)
    assert state["chev"]["x"] > 300
    area = page.evaluate(
        """() => { const s = getComputedStyle(
            document.querySelector('.manuscript .theorem.hr > .hr-border-zone > .hr-border-dots'), '::before');
          return [parseFloat(s.width), parseFloat(s.height)]; }"""
    )
    assert area == [42, 42]
    ctx.close()


def test_book_hovered_paragraph_marks_its_extent_on_the_line(browser, folder_build):
    """BRAIID shows a paragraph's bar on hover, which marks how far the
    paragraph reaches. In Book the paragraph's rail lies on the line around
    it, so on hover it takes the hover colour, and it draws no end tick."""
    ctx, page = _book_page(browser, folder_build, False)
    para = "#stp-parts .statement .paragraph.hr"
    rest = page.evaluate(
        "(s) => getComputedStyle(document.querySelector(s + ' > .hr-border-zone > .hr-border-rect')).borderLeftColor",
        para,
    )
    _hover(page, para + " > .hr-content-zone")
    rect = para + " > .hr-border-zone > .hr-border-rect"
    on = page.evaluate(
        """(s) => { const r = document.querySelector(s); const a = getComputedStyle(r, '::after');
          return [getComputedStyle(r).borderLeftColor, a.display === 'none' || a.content === 'none',
                  getComputedStyle(r.parentElement).opacity]; }""",
        rect,
    )
    assert on[2] == "1"
    assert on[0] != rest
    assert on[1]
    ctx.close()


def test_book_hovered_step_in_a_pf_is_dark_along_its_whole_length(browser, folder_build):
    """In a :pf: BRAIID always shows the bars of paragraphs and equations,
    and in Book they lie on the thread of the step around them. The hovered
    step's part of the thread must still show the hover colour over its
    whole length, also where an equation's bar lies on it."""
    import io

    from PIL import Image

    ctx, page = _book_page(browser, folder_build, False)
    _hover(page, "#stp-cs > .hr-content-zone > .statement > .paragraph > .hr-content-zone > p")
    rect = "#stp-cs > .hr-border-zone > .hr-border-rect"
    x, top, bottom, want = page.evaluate(
        """(s) => { const r = document.querySelector(s); const b = r.getBoundingClientRect();
          const c = document.createElement('canvas').getContext('2d');
          c.fillStyle = getComputedStyle(r).borderLeftColor; c.fillRect(0, 0, 1, 1);
          return [b.left + parseFloat(getComputedStyle(r).borderLeftWidth) / 2, b.top, b.bottom, Array.from(c.getImageData(0, 0, 1, 1).data.slice(0, 3))]; }""",
        rect,
    )
    eq = page.evaluate(
        "() => document.querySelector('#eq-cs > .hr-border-zone > .hr-border-rect').getBoundingClientRect().bottom"
    )
    shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    scale = shot.width / page.viewport_size["width"]
    for y in (eq - 6, (top + bottom) / 2, bottom - 4):
        got = shot.getpixel((int(x * scale), int(y * scale)))
        assert all(abs(a - b) <= 40 for a, b in zip(got, want, strict=True)), (y, got, want)
    ctx.close()


def test_book_phone_marks_the_button_whose_menu_is_open(browser, folder_build):
    """On a touch page every button shows, so, as in BRAIID, the button whose
    menu is open has a different fill from the others."""
    ctx, page = _book_page(browser, folder_build, True)
    thm = ".manuscript .theorem.hr"
    page.locator(thm).first.scroll_into_view_if_needed()
    fill = "(s) => getComputedStyle(document.querySelector(s + ' > .hr-border-zone > .hr-border-dots')).backgroundColor"
    before = page.evaluate(fill, thm)
    dots = page.evaluate(_CONTROLS, thm)["dots"]
    page.touchscreen.tap(dots["cx"], dots["cy"])
    page.locator("#hr-menu-singleton .hr-menu").wait_for(state="visible")
    assert page.evaluate(fill, thm) != before
    assert page.evaluate(fill, ".manuscript .proof.hr") == before
    ctx.close()


# Book behaves like BRAIID (rsm-9prl): the same controls show, at the same
# time, on the same trigger. Each test below runs on a Book page and on a
# BRAIID page, so that a change to only one of the two stylesheets fails here.

THEMES = ["book", "braiid"]
DOTS = " > .hr-border-zone > .hr-border-dots"
CHEVRON = " > .hr-collapse-zone > .hr-collapse"

# The element and each of its parents that keep it from being seen. A control
# with opacity 1 inside a zone with opacity 0 cannot be seen, so the control
# shows only when this list is empty.
_HIDDEN_BY = """(sel) => {
  const e = document.querySelector(sel);
  if (!e) throw new Error('no element matches ' + sel);
  const out = [];
  for (let n = e; n; n = n.parentElement) {
    const s = getComputedStyle(n);
    if (Number(s.opacity) < 1 || s.display === 'none' || s.visibility !== 'visible') {
      out.push(n.tagName.toLowerCase() + '.' + [...n.classList].join('.')
        + ' opacity ' + s.opacity + ' display ' + s.display + ' visibility ' + s.visibility);
    }
  }
  return out;
}"""


def _theme_page(
    browser, folder_build, theme: str, fixture: str, *, width: int = 1280,
    height: int = 900, touch: bool = False,
):
    ctx = browser.new_context(
        viewport={"width": width, "height": height}, is_mobile=touch, has_touch=touch
    )
    page = ctx.new_page()
    page.goto(
        folder_build(
            name=f"{fixture}-{theme}",
            source=(FIXTURES / f"{fixture}.rsm").read_text(),
            files=(FIXTURES / "figure-light.png",),
            theme=theme,
            sidebar=True,
        )
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(content="* { transition: none !important; }")
    if not touch:
        page.mouse.move(0, 0)
    return ctx, page


@pytest.mark.parametrize("theme", THEMES)
def test_folded_block_shows_its_fold_arrow_at_rest(browser, folder_build, theme):
    """The fold arrow of a folded block shows with the pointer away from it.
    An open block has no fold arrow at rest."""
    ctx, page = _theme_page(browser, folder_build, theme, "collapsed", width=1400)
    folded = ".manuscript .proof.hr.hr-collapsed" + CHEVRON
    unfolded = ".manuscript .proof.hr:not(.hr-collapsed)" + CHEVRON
    assert page.evaluate(_HIDDEN_BY, folded) == []
    assert page.evaluate(_HIDDEN_BY, unfolded) != []
    ctx.close()


@pytest.mark.parametrize("theme", THEMES)
def test_block_with_focus_shows_its_dots_and_fold_arrow(browser, folder_build, theme):
    """A block that has focus shows its own dots and fold arrow, with the
    pointer away from it. The blocks inside it do not. A paragraph has a
    hidden handrail, and focus shows its dots too."""
    ctx, page = _theme_page(browser, folder_build, theme, "nested_menus")
    proof = ".manuscript .proof.hr"
    step = "#stp-parts"
    para = "#stp-parts .statement .paragraph.hr.hr-hidden"

    def hidden(selector: str) -> list:
        return page.evaluate(_HIDDEN_BY, selector)

    assert hidden(proof + DOTS) != []
    assert hidden(proof + CHEVRON) != []

    page.locator(proof).first.focus()
    assert hidden(proof + DOTS) == []
    assert hidden(proof + CHEVRON) == []
    assert hidden(step + DOTS) != []

    page.locator(para).first.focus()
    assert hidden(para + DOTS) == []
    assert hidden(proof + DOTS) != []
    ctx.close()


@pytest.mark.parametrize("theme", THEMES)
def test_pointer_or_focus_in_a_figure_shows_the_dots_of_its_caption(
    browser, folder_build, theme
):
    """The pointer anywhere on a figure or table, or keyboard focus inside it,
    shows the rail and the dots of its caption."""
    ctx, page = _theme_page(browser, folder_build, theme, "nested_menus")
    caption = ".manuscript figure#fig-thm > figcaption.hr.rsm-cap-linked"
    assert page.evaluate(_HIDDEN_BY, caption + DOTS) != []
    image = page.locator(".manuscript figure#fig-thm img").first
    image.scroll_into_view_if_needed()
    image.hover()
    assert page.evaluate(_HIDDEN_BY, caption + DOTS) == []
    ctx.close()

    ctx, page = _theme_page(browser, folder_build, theme, "wide_tables")
    caption = ".manuscript .table-wrapper:has(#tab-thm) > figcaption.hr.rsm-cap-linked"
    assert page.evaluate(_HIDDEN_BY, caption + DOTS) != []
    # mathscroll.js makes the box of a table that overflows a Tab stop.
    box = page.locator(".manuscript .table-scroll:has(#tab-thm)[tabindex='0']")
    box.focus()
    assert box.evaluate("e => e === document.activeElement")
    assert page.evaluate(_HIDDEN_BY, caption + DOTS) == []
    ctx.close()


SETTLED = (
    "async () => { await window.rsm.mathIdle(); await document.fonts.ready;"
    " for (let i = 0; i < 4; i++) await new Promise(r => requestAnimationFrame(r)); }"
)


@pytest.mark.parametrize("theme", THEMES)
def test_pinned_calc_on_a_touch_page_does_not_scroll_the_pinned_panel_sideways(
    browser, folder_build, theme
):
    """On touch, the tap area of a calc's reason mark reaches past the
    right edge of the pin. The pin clips it, so the Pinned panel does not
    scroll sideways (rsm-t7l4)."""
    ctx, page = _theme_page(
        browser, folder_build, theme, "pinned_wide", width=390, height=844, touch=True
    )
    page.evaluate(SETTLED)
    link = page.locator('.manuscript a.reference[href="#calc-a"]').last
    link.scroll_into_view_if_needed()
    link.tap()
    button = page.locator('.tooltipster-base .ref-pin[data-pin-target="#calc-a"]').last
    expect(button).to_be_visible(timeout=5000)
    button.tap()
    pin = page.locator('.rail-pinned-body > [data-pin-target="#calc-a"]')
    expect(pin).to_be_visible()
    page.evaluate(SETTLED)
    sideways = pin.evaluate(
        """(pin) => { const body = pin.closest('.rail-pinned-body');
          return body.scrollWidth - body.clientWidth; }"""
    )
    assert sideways <= 0
    ctx.close()


# The box that scrolls each kind of wide content in a tooltip.
_WIDE = {"#tab-wide": ".table-scroll", "#eq-wide": ".mathblock > .hr-content-zone", "#code-wide": "pre"}

_TOOLTIP = """(sel) => {
  const rect = (e) => { const r = e.getBoundingClientRect(); return {left: r.left, right: r.right}; };
  const base = [...document.querySelectorAll('.tooltipster-base')].pop();
  const scroller = base.querySelector(sel);
  return {
    screen: innerWidth,
    page: document.documentElement.scrollWidth,
    base: rect(base),
    box: rect(base.querySelector('.tooltipster-box')),
    pin: rect(base.querySelector('.ref-pin')),
    scroller: scroller && rect(scroller),
    overflow: scroller ? scroller.scrollWidth - scroller.clientWidth : 0,
  };
}"""


@pytest.mark.parametrize("ref", list(_WIDE))
@pytest.mark.parametrize("touch", [False, True], ids=["computer", "phone"])
def test_book_tooltip_with_wide_content_is_held_to_the_tooltips_width(
    browser, folder_build, touch, ref
):
    """As in BRAIID (rsm-hug1, tests/interactive/test_tooltip_wide.py makes
    the same checks on a BRAIID page): the box of every tooltip is held to the
    tooltip's width, so a wide table, equation or code block scrolls inside
    the tooltip and the pin button stays on screen."""
    size = {"width": 375, "height": 667} if touch else {"width": 1400, "height": 900}
    ctx, page = _theme_page(browser, folder_build, "book", "pinned_wide", touch=touch, **size)
    page.evaluate(SETTLED)
    link = page.locator(f'.manuscript a.reference[href="{ref}"]').last
    link.scroll_into_view_if_needed()
    link.tap() if touch else link.hover()
    button = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{ref}"]').last
    expect(button).to_be_visible(timeout=5000)
    page.evaluate(SETTLED)
    page.wait_for_timeout(300)
    s = page.evaluate(_TOOLTIP, _WIDE[ref])

    assert s["page"] <= s["screen"], s
    assert s["base"]["left"] >= 0 and s["base"]["right"] <= s["screen"], s
    assert s["box"]["left"] >= s["base"]["left"] - 0.5, s
    assert s["box"]["right"] <= s["base"]["right"] + 0.5, s
    assert s["pin"]["left"] >= 0 and s["pin"]["right"] <= s["box"]["right"] + 0.5, s
    assert s["scroller"], s
    assert s["overflow"] > 0, s
    assert s["scroller"]["right"] <= s["box"]["right"] + 0.5, s
    ctx.close()
