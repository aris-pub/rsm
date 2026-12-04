"""Blocks that share one set of dots, and the tree in the menu heading (rsm-xvv0).

A step, its statement paragraph and the equation that starts the paragraph
have their dots in the same place. A click on those dots opens the menu of
the outermost block. The menu heading opens a box with the tree of blocks
around the block, and the blocks below the line in that box (the ones that
share the dots) can be picked.
"""

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

# Under load the page can be shown (after 3 s) before onload.js has set up the
# key and menu handlers, so wait for both.
RSM_READY = "() => window.__rsmShown === true && window.__rsmInitialized === true"
MENU = "#hr-menu-singleton .hr-menu"
HEAD = "#hr-menu-singleton .hr-menu-label"
LABEL = '#hr-menu-singleton [data-role="label"]'
CHEVRON = "#hr-menu-singleton .hr-menu-label .hr-menu-chevron"
TREE = "#hr-menu-singleton .hr-menu-tree"
ROWS = TREE + " .hr-menu-tree-row"

STEP = "#stp-ones"
PARA = "#stp-ones > .hr-content-zone > .statement > .paragraph"
EQ = "#eq-ones"

STEP_TREE = [
    ("Section 1", "above"),
    ("Section 1.1", "above"),
    ("Proof", "above"),
    ("Step ⟨2⟩", "above"),
    ("Step ⟨2.1⟩", "above"),
    ("Step ⟨2.1.1⟩", "current"),
    ("Paragraph", "below"),
    ("Equation (1.2)", "below"),
]

# The rows of the box, in order, with the separator line as "---".
TREE_ROWS = """() => [...document.querySelectorAll('#hr-menu-singleton .hr-menu-tree > *')]
  .map(e => e.matches('.hr-menu-separator') ? ['---', ''] : [
    e.textContent.trim(),
    e.getAttribute('aria-current') === 'true' ? 'current'
      : e.getAttribute('aria-disabled') === 'true' ? 'above' : 'below',
  ])"""

# The block that a paragraph's text starts with, by the start of its text.
MARK = """([text, name]) => {
  const hr = [...document.querySelectorAll('.manuscript .paragraph.hr')]
    .find(p => p.textContent.trim().startsWith(text));
  hr.setAttribute('data-test', name);
}"""


def _open(page: Page, width: int = 1280, height: int = 800, url: str = "") -> None:
    page.set_viewport_size({"width": width, "height": height})
    page.goto(url + "/nested_menus.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate(MARK, ["An ordinary paragraph", "plain"])


def _center(page: Page, selector: str) -> tuple[float, float]:
    box = page.locator(selector).first.bounding_box()
    assert box, selector
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def _dots(block: str) -> str:
    return f"{block} > .hr-border-zone .hr-border-dots"


def _click_dots(page: Page, block: str) -> None:
    """Click the dots of a block with the mouse, where they are on screen."""
    page.locator(block).first.scroll_into_view_if_needed()
    page.locator(block).first.hover()
    x, y = _center(page, _dots(block))
    page.mouse.click(x, y)


def _label(page: Page) -> str:
    return page.locator(LABEL).inner_text().strip()


def _open_tree(page: Page) -> None:
    page.locator(HEAD).click()
    expect(page.locator(TREE)).to_be_visible()


def _rect(page: Page, selector: str) -> dict:
    return page.evaluate(
        "(s) => { const r = document.querySelector(s).getBoundingClientRect();"
        " return {x: r.x, y: r.y, w: r.width, h: r.height, r: r.right, b: r.bottom}; }",
        selector,
    )


def _open_from_keys(page: Page, block: str) -> None:
    page.locator(block).first.focus()
    page.keyboard.press(".")
    expect(page.locator(MENU)).to_be_visible()


def _active(page: Page) -> str:
    return page.evaluate(
        "() => { const a = document.querySelector('#hr-menu-singleton .active');"
        " return a ? a.innerText.replace(/\\s+/g, ' ').trim() : null; }"
    )


class TestOutermostBlock:
    def test_click_on_shared_dots_opens_the_outermost_block(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        expect(page.locator(MENU)).to_be_visible()
        assert _label(page) == "Step ⟨2.1.1⟩"
        assert page.locator(f"{STEP}.hr-menu-open").count() == 1

    @pytest.mark.parametrize("block", [EQ, PARA], ids=["equation", "paragraph"])
    def test_inner_dots_open_the_outermost_block(
        self, page: Page, interactive_server: str, block: str
    ):
        # Which dots are on top depends on the paint order, so click each set.
        _open(page, url=interactive_server)
        page.evaluate("(s) => document.querySelector(s).click()", _dots(block))
        expect(page.locator(MENU)).to_be_visible()
        assert _label(page) == "Step ⟨2.1.1⟩"

    def test_tap_on_shared_dots_opens_the_outermost_block(
        self, browser, interactive_server: str
    ):
        ctx = browser.new_context(
            viewport={"width": 375, "height": 667}, has_touch=True, is_mobile=True
        )
        page = ctx.new_page()
        _open(page, 375, 667, interactive_server)
        page.locator(EQ).scroll_into_view_if_needed()
        x, y = _center(page, _dots(EQ))
        page.touchscreen.tap(x, y)
        expect(page.locator(MENU)).to_be_visible()
        assert _label(page) == "Step ⟨2.1.1⟩"
        ctx.close()

    @pytest.mark.parametrize(
        "block,label",
        [(EQ, "Equation (1.2)"), (PARA, "Paragraph"), (STEP, "Step ⟨2.1.1⟩")],
        ids=["equation", "paragraph", "step"],
    )
    def test_period_opens_the_focused_block(
        self, page: Page, interactive_server: str, block: str, label: str
    ):
        _open(page, url=interactive_server)
        _open_from_keys(page, block)
        assert _label(page) == label


class TestHeading:
    def test_heading_with_blocks_around_has_a_chevron(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        expect(page.locator(CHEVRON)).to_be_visible()
        head = page.locator(HEAD)
        assert head.get_attribute("aria-haspopup") == "true"
        assert head.get_attribute("aria-expanded") == "false"
        expect(page.locator(TREE)).to_be_hidden()

    def test_top_level_section_keeps_a_plain_heading(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, ".heading.hr[data-menu-label='Section 1']")
        assert _label(page) == "Section 1"
        expect(page.locator(CHEVRON)).to_be_hidden()
        assert page.locator(HEAD).get_attribute("aria-haspopup") is None
        page.locator(HEAD).click()
        expect(page.locator(TREE)).to_be_hidden()

    def test_title_keeps_a_plain_heading(self, page: Page, interactive_server: str):
        _open(page, url=interactive_server)
        _open_from_keys(page, "section.level-1 > .heading.hr")
        assert _label(page) == "Title"
        expect(page.locator(CHEVRON)).to_be_hidden()

    def test_menu_without_heading_has_no_tree(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _open_from_keys(page, '[data-block="authorblock"]')
        expect(page.locator(HEAD)).to_be_hidden()
        expect(page.locator(TREE)).to_be_hidden()

    def test_click_opens_the_box(self, page: Page, interactive_server: str):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        assert page.locator(HEAD).get_attribute("aria-expanded") == "true"

    def test_resting_on_the_heading_opens_the_box(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        page.locator(HEAD).hover()
        page.wait_for_timeout(100)
        expect(page.locator(TREE)).to_be_hidden()
        page.wait_for_timeout(500)
        expect(page.locator(TREE)).to_be_visible()

    def test_enter_on_the_heading_opens_the_box(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _open_from_keys(page, EQ)
        page.keyboard.press("ArrowDown")
        assert _active(page) == "Equation (1.2)"
        page.keyboard.press("Enter")
        expect(page.locator(TREE)).to_be_visible()

    def test_tap_opens_the_box(self, browser, interactive_server: str):
        ctx = browser.new_context(
            viewport={"width": 375, "height": 667}, has_touch=True, is_mobile=True
        )
        page = ctx.new_page()
        _open(page, 375, 667, interactive_server)
        page.locator(EQ).scroll_into_view_if_needed()
        page.touchscreen.tap(*_center(page, _dots(EQ)))
        page.touchscreen.tap(*_center(page, HEAD))
        expect(page.locator(TREE)).to_be_visible()
        ctx.close()


class TestTree:
    def test_step_tree(self, page: Page, interactive_server: str):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        rows = [tuple(r) for r in page.evaluate(TREE_ROWS)]
        assert rows == STEP_TREE[:5] + [("---", "")] + STEP_TREE[5:]

    def test_each_level_is_indented_one_step(self, page: Page, interactive_server: str):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        starts = page.evaluate(
            """() => [...document.querySelectorAll('#hr-menu-singleton .hr-menu-tree-row')]
              .map(r => parseFloat(getComputedStyle(r).paddingLeft))"""
        )
        steps = [round(b - a, 1) for a, b in zip(starts, starts[1:])]
        assert len(set(steps)) == 1 and steps[0] > 0, starts

    def test_ordinary_paragraph_tree(self, page: Page, interactive_server: str):
        _open(page, url=interactive_server)
        _click_dots(page, "[data-test='plain']")
        assert _label(page) == "Paragraph"
        _open_tree(page)
        rows = [tuple(r) for r in page.evaluate(TREE_ROWS)]
        assert rows == [
            ("Section 1", "above"),
            ("Section 1.1", "above"),
            ("---", ""),
            ("Paragraph", "current"),
        ]

    def test_paragraph_that_starts_with_an_equation(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, "#eq-top")
        assert _label(page) == "Paragraph"
        _open_tree(page)
        rows = [tuple(r) for r in page.evaluate(TREE_ROWS)]
        assert rows[-3:-1] == [("---", ""), ("Paragraph", "current")]
        assert rows[-1][0].startswith("Equation (") and rows[-1][1] == "below"

    def test_rows_above_the_line_cannot_be_picked(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        proof = page.locator(ROWS, has_text="Proof")
        proof.hover()
        bg = proof.evaluate("e => getComputedStyle(e).backgroundColor")
        assert bg == "rgba(0, 0, 0, 0)"
        proof.click()
        page.wait_for_timeout(100)
        assert _label(page) == "Step ⟨2.1.1⟩"
        expect(page.locator(TREE)).to_be_visible()

    def test_rows_below_the_line_highlight_under_the_pointer(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        row = page.locator(ROWS, has_text="Paragraph")
        row.hover()
        bg = row.evaluate("e => getComputedStyle(e).backgroundColor")
        assert bg != "rgba(0, 0, 0, 0)"

    def test_current_row_looks_like_the_selected_reading_choice(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        got = page.locator(ROWS + "[aria-current='true']").evaluate(
            """e => { const s = getComputedStyle(e);
              return [s.color, s.backgroundColor, s.borderTopColor]; }"""
        )
        want = page.evaluate(
            """() => { const p = document.createElement('div');
              p.style.color = 'var(--primary-800)';
              p.style.backgroundColor = 'var(--primary-50)';
              p.style.borderTopColor = 'var(--primary-700)';
              document.body.append(p);
              const s = getComputedStyle(p);
              const out = [s.color, s.backgroundColor, s.borderTopColor];
              p.remove(); return out; }"""
        )
        assert got == want


class TestPick:
    def test_pick_turns_the_menu_into_the_blocks_menu(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        before = _rect(page, MENU)
        _open_tree(page)
        page.locator(ROWS, has_text="Paragraph").click()
        assert _label(page) == "Paragraph"
        expect(page.locator(TREE)).to_be_hidden()
        items = page.locator("#hr-menu-singleton .hr-menu > .hr-menu-item:visible")
        assert [t.strip() for t in items.all_inner_texts()] == ["Pin", "Copy link", "Source"]
        after = _rect(page, MENU)
        assert after["x"] == pytest.approx(before["x"], abs=0.5)
        assert after["y"] == pytest.approx(before["y"], abs=0.5)
        assert after["w"] == pytest.approx(before["w"], abs=0.5)
        assert page.locator(f"{PARA}.hr-menu-open").count() == 1
        assert page.locator(f"{STEP}.hr-menu-open").count() == 0

    def test_after_a_pick_the_tree_marks_the_new_block(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        page.locator(ROWS, has_text="Paragraph").click()
        page.wait_for_timeout(450)
        _open_tree(page)
        rows = [tuple(r) for r in page.evaluate(TREE_ROWS)]
        assert rows[-3:] == [
            ("Step ⟨2.1.1⟩", "below"),
            ("Paragraph", "current"),
            ("Equation (1.2)", "below"),
        ]

    def test_clicks_right_after_a_pick_do_nothing(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        page.evaluate(
            """() => {
              [...document.querySelectorAll('#hr-menu-singleton .hr-menu-tree-row')]
                .find(r => r.textContent.trim() === 'Paragraph').click();
              document.querySelector('#hr-menu-singleton [data-role="code"]').click();
            }"""
        )
        page.wait_for_timeout(100)
        expect(page.locator(".rsm-source-modal")).to_have_count(0)
        page.wait_for_timeout(400)
        page.locator('#hr-menu-singleton [data-role="code"]').click()
        expect(page.locator(".rsm-source-modal")).to_have_count(1)

    def test_menu_stays_open_after_a_pick_until_the_pointer_enters_and_leaves(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        row = page.locator(ROWS, has_text="Paragraph")
        row.click()
        box = _rect(page, MENU)
        page.mouse.move(box["r"] + 150, box["y"] + 20, steps=5)
        page.wait_for_timeout(700)
        expect(page.locator(MENU)).to_be_visible()
        page.mouse.move(*_center(page, HEAD), steps=5)
        page.mouse.move(box["r"] + 400, box["b"] + 200, steps=5)
        page.wait_for_timeout(100)
        expect(page.locator(MENU)).to_be_hidden()

    def test_click_outside_after_a_pick_closes_the_menu(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        page.locator(ROWS, has_text="Paragraph").click()
        box = _rect(page, MENU)
        page.wait_for_timeout(450)
        page.mouse.click(box["r"] + 150, box["y"] + 20)
        expect(page.locator(MENU)).to_be_hidden()

    def test_dots_of_the_open_menu_close_it_after_a_pick(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        page.locator(ROWS, has_text="Paragraph").click()
        page.wait_for_timeout(450)
        page.evaluate(f"() => document.querySelector('{_dots(STEP)}').click()")
        expect(page.locator(MENU)).to_be_hidden()

    def test_menu_width_is_the_same_for_every_block_sharing_the_dots(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        widths = [_rect(page, MENU)["w"]]
        for name in ["Equation (1.2)", "Paragraph", "Step ⟨2.1.1⟩"]:
            page.wait_for_timeout(450)
            _open_tree(page)
            page.locator(ROWS, has_text=name).click()
            widths.append(_rect(page, MENU)["w"])
        assert max(widths) - min(widths) < 0.5, widths
        overflow = page.evaluate(
            "() => { const h = document.querySelector('#hr-menu-singleton .hr-menu-label');"
            " return h.scrollWidth - h.clientWidth; }"
        )
        assert overflow <= 0


class TestPlace:
    def test_box_sits_right_of_the_menu_level_with_the_heading(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        menu, box = _rect(page, MENU), _rect(page, TREE)
        assert box["x"] == pytest.approx(menu["r"], abs=2)
        assert box["y"] == pytest.approx(menu["y"], abs=1)
        head = _rect(page, HEAD)
        first = page.evaluate(
            "() => document.querySelector('#hr-menu-singleton .hr-menu-tree-row')"
            ".getBoundingClientRect().top"
        )
        assert first == pytest.approx(head["y"], abs=1)

    def test_box_opens_on_the_left_without_room_on_the_right(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        page.add_style_tag(
            content="#hr-menu-singleton.hr-menu-portaled .hr-menu { translate: 1000px 0; }"
        )
        _click_dots(page, EQ)
        _open_tree(page)
        menu, box = _rect(page, MENU), _rect(page, TREE)
        assert box["r"] == pytest.approx(menu["x"], abs=2)

    def test_box_moves_up_near_the_bottom_of_the_window(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _open_from_keys(page, EQ)
        menu = _rect(page, MENU)
        page.keyboard.press("Escape")
        # Put the equation's short menu just above the bottom of the window, so
        # that the menu fits and the box, which is taller, does not.
        page.evaluate(
            "(h) => window.scrollBy(0, document.querySelector('#eq-ones > .hr-border-zone')"
            ".getBoundingClientRect().top - (innerHeight - h - 10))",
            menu["h"] + (menu["y"] - _rect(page, _dots(EQ))["y"]),
        )
        _open_from_keys(page, EQ)
        _open_tree(page)
        menu, box = _rect(page, MENU), _rect(page, TREE)
        height = page.evaluate("() => innerHeight")
        assert menu["b"] <= height
        assert box["b"] == pytest.approx(menu["b"], abs=1)
        assert box["b"] <= height

    def test_phone_box_stays_in_the_window(self, browser, interactive_server: str):
        for width in (375, 320):
            ctx = browser.new_context(
                viewport={"width": width, "height": 667}, has_touch=True, is_mobile=True
            )
            page = ctx.new_page()
            _open(page, width, 667, interactive_server)
            page.locator(EQ).scroll_into_view_if_needed()
            page.touchscreen.tap(*_center(page, _dots(EQ)))
            page.touchscreen.tap(*_center(page, HEAD))
            expect(page.locator(TREE)).to_be_visible()
            menu, box = _rect(page, MENU), _rect(page, TREE)
            assert box["x"] >= menu["r"] - 2, width
            assert box["r"] <= width, width
            ctx.close()


class TestClose:
    def test_box_closes_after_the_pointer_moves_to_an_item(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        page.mouse.move(*_center(page, '#hr-menu-singleton [data-role="link"]'), steps=3)
        page.wait_for_timeout(100)
        expect(page.locator(TREE)).to_be_visible()
        page.wait_for_timeout(500)
        expect(page.locator(TREE)).to_be_hidden()
        expect(page.locator(MENU)).to_be_visible()

    def test_menu_closes_after_the_pointer_leaves_menu_and_box(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        box = _rect(page, TREE)
        page.mouse.move(box["r"] + 300, box["b"] + 200, steps=3)
        page.wait_for_timeout(100)
        expect(page.locator(MENU)).to_be_visible()
        page.wait_for_timeout(500)
        expect(page.locator(MENU)).to_be_hidden()

    def test_pointer_can_cross_from_menu_to_box(self, page: Page, interactive_server: str):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        page.mouse.move(*_center(page, ROWS + ":has-text('Paragraph')"), steps=10)
        page.wait_for_timeout(500)
        expect(page.locator(TREE)).to_be_visible()

    def test_heading_click_again_closes_the_box(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        _open_tree(page)
        page.wait_for_timeout(450)
        page.locator(HEAD).click()
        expect(page.locator(TREE)).to_be_hidden()
        assert page.locator(HEAD).get_attribute("aria-expanded") == "false"
        # The pointer is still on the heading, and that does not open it again.
        page.wait_for_timeout(600)
        expect(page.locator(TREE)).to_be_hidden()

    def test_second_heading_click_soon_after_opening_does_nothing(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        page.locator(HEAD).dblclick()
        page.wait_for_timeout(50)
        expect(page.locator(TREE)).to_be_visible()

    def test_click_soon_after_rest_does_nothing(self, page: Page, interactive_server: str):
        _open(page, url=interactive_server)
        _click_dots(page, EQ)
        page.locator(HEAD).hover()
        page.wait_for_function(
            "() => !document.querySelector('#hr-menu-singleton .hr-menu-tree').hidden",
            timeout=2000,
        )
        page.mouse.down()
        page.mouse.up()
        expect(page.locator(TREE)).to_be_visible()

    def test_escape_closes_the_box_then_the_menu(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _open_from_keys(page, EQ)
        _open_tree(page)
        page.keyboard.press("Escape")
        expect(page.locator(TREE)).to_be_hidden()
        expect(page.locator(MENU)).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator(MENU)).to_be_hidden()

    def test_tap_outside_closes_box_and_menu(self, browser, interactive_server: str):
        ctx = browser.new_context(
            viewport={"width": 375, "height": 667}, has_touch=True, is_mobile=True
        )
        page = ctx.new_page()
        _open(page, 375, 667, interactive_server)
        page.locator(EQ).scroll_into_view_if_needed()
        page.touchscreen.tap(*_center(page, _dots(EQ)))
        page.touchscreen.tap(*_center(page, HEAD))
        expect(page.locator(TREE)).to_be_visible()
        menu = _rect(page, MENU)
        page.touchscreen.tap(menu["x"] + 20, menu["b"] + 120)
        expect(page.locator(MENU)).to_be_hidden()
        ctx.close()

    def test_tap_outside_after_a_tap_pick_closes_the_menu(
        self, browser, interactive_server: str
    ):
        ctx = browser.new_context(
            viewport={"width": 375, "height": 667}, has_touch=True, is_mobile=True
        )
        page = ctx.new_page()
        _open(page, 375, 667, interactive_server)
        page.locator(EQ).scroll_into_view_if_needed()
        page.touchscreen.tap(*_center(page, _dots(EQ)))
        page.touchscreen.tap(*_center(page, HEAD))
        page.touchscreen.tap(*_center(page, ROWS + ":has-text('Paragraph')"))
        assert _label(page) == "Paragraph"
        page.wait_for_timeout(450)
        menu = _rect(page, MENU)
        page.touchscreen.tap(menu["x"] + 20, menu["b"] + 120)
        expect(page.locator(MENU)).to_be_hidden()
        ctx.close()


class TestKeys:
    def test_arrows_go_heading_then_rows_then_items(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _open_from_keys(page, EQ)
        page.keyboard.press("ArrowDown")
        assert _active(page) == "Equation (1.2)"
        page.keyboard.press("Enter")
        expect(page.locator(TREE)).to_be_visible()
        seen = []
        for _ in range(4):
            page.keyboard.press("ArrowDown")
            seen.append(_active(page))
        assert seen == ["Step ⟨2.1.1⟩", "Paragraph", "Equation (1.2)", "Pin"]
        expect(page.locator(TREE)).to_be_hidden()
        page.keyboard.press("ArrowUp")
        assert _active(page) == "Equation (1.2)"
        assert page.locator(HEAD + ".active").count() == 1

    def test_arrows_skip_the_rows_when_the_box_is_closed(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _open_from_keys(page, EQ)
        page.keyboard.press("ArrowDown")
        page.keyboard.press("ArrowDown")
        assert _active(page) == "Pin"

    def test_pick_from_keys_moves_focus_to_the_block(
        self, page: Page, interactive_server: str
    ):
        _open(page, url=interactive_server)
        _open_from_keys(page, EQ)
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        page.keyboard.press("ArrowDown")
        assert _active(page) == "Step ⟨2.1.1⟩"
        page.keyboard.press("Enter")
        assert _label(page) == "Step ⟨2.1.1⟩"
        assert page.evaluate("() => document.activeElement.id") == "stp-ones"
        # The keys now act on the step's menu.
        page.keyboard.press("ArrowDown")
        page.keyboard.press("ArrowDown")
        assert _active(page) == "Collapse"
        page.keyboard.press(".")
        expect(page.locator(MENU)).to_be_hidden()
