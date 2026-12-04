"""Visual regression for the tree in a block menu's heading (rsm-xvv0).

A step, its paragraph and the equation that starts the paragraph share one set
of dots. The menu heading opens a box beside the menu with the blocks around
the block, and below a line the blocks that share the dots. The frames follow
the approved mockup (job tmp menus/final12/S3.png).

Baselines are generated on Linux CI (run with --update-snapshots there). The
fixture is shared with tests/interactive/test_nested_menus.py.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

FIXTURES = Path(__file__).parents[1] / "interactive" / "fixtures"
SRC = (FIXTURES / "nested_menus.rsm").read_text()

MENU = "#hr-menu-singleton .hr-menu"
HEAD = "#hr-menu-singleton .hr-menu-label"
TREE = "#hr-menu-singleton .hr-menu-tree"
ROWS = TREE + " .hr-menu-tree-row"
EQ = "#eq-ones"
SECTION = ".heading.hr[data-menu-label='Section 1']"

# The menu, the box and a margin around them.
CLIP = """() => {
  const rects = ['#hr-menu-singleton .hr-menu', '#hr-menu-singleton .hr-menu-tree']
    .map(s => document.querySelector(s))
    .filter(e => e && !e.hidden)
    .map(e => e.getBoundingClientRect());
  const m = 16;
  const x = Math.max(0, Math.min(...rects.map(r => r.left)) - m);
  const y = Math.max(0, Math.min(...rects.map(r => r.top)) - m);
  const r = Math.min(innerWidth, Math.max(...rects.map(r => r.right)) + m);
  const b = Math.min(innerHeight, Math.max(...rects.map(r => r.bottom)) + m);
  return {x, y, width: r - x, height: b - y};
}"""


def _center(page: Page, selector: str) -> tuple[float, float]:
    box = page.locator(selector).first.bounding_box()
    assert box, selector
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def _load(serve_rsm_html, page: Page, width: int, height: int, dark: bool) -> None:
    page.set_viewport_size({"width": width, "height": height})
    serve_rsm_html(SRC, image_dir=FIXTURES, dark_theme=dark, sidebar=True)


def _open_menu(page: Page, block: str) -> None:
    # Near the top of the window, so that the menu and the box fit under it.
    page.locator(block).first.evaluate(
        "e => window.scrollBy({top: e.getBoundingClientRect().top - 120, behavior: 'instant'})"
    )
    page.locator(block).first.hover()
    dots = f"{block} > .hr-border-zone .hr-border-dots"
    page.mouse.click(*_center(page, dots))
    page.locator(MENU).wait_for(state="visible")


def _open_tree(page: Page) -> None:
    page.mouse.move(*_center(page, HEAD), steps=4)
    page.locator(HEAD).click()
    page.locator(TREE).wait_for(state="visible")


def _shot(page: Page, assert_snapshot) -> None:
    page.wait_for_timeout(200)
    assert_snapshot(page.screenshot(clip=page.evaluate(CLIP), animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
class TestNestedMenus:
    def test_step_tree_open(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _load(serve_rsm_html, page, 1280, 720, dark)
        _open_menu(page, EQ)
        _open_tree(page)
        _shot(page, assert_snapshot)

    def test_pointer_on_a_row_below_the_line(
        self, serve_rsm_html, page: Page, assert_snapshot, dark
    ):
        _load(serve_rsm_html, page, 1280, 720, dark)
        _open_menu(page, EQ)
        _open_tree(page)
        page.mouse.move(*_center(page, ROWS + ":has-text('Paragraph')"), steps=6)
        _shot(page, assert_snapshot)

    def test_after_picking_paragraph(
        self, serve_rsm_html, page: Page, assert_snapshot, dark
    ):
        _load(serve_rsm_html, page, 1280, 720, dark)
        _open_menu(page, EQ)
        _open_tree(page)
        page.locator(ROWS, has_text="Paragraph").click()
        page.wait_for_timeout(450)
        _open_tree(page)
        _shot(page, assert_snapshot)

    def test_ordinary_paragraph_tree_open(
        self, serve_rsm_html, page: Page, assert_snapshot, dark
    ):
        _load(serve_rsm_html, page, 1280, 720, dark)
        page.evaluate(
            """() => [...document.querySelectorAll('.manuscript .paragraph.hr')]
              .find(p => p.textContent.trim().startsWith('An ordinary paragraph'))
              .setAttribute('data-test', 'plain')"""
        )
        _open_menu(page, "[data-test='plain']")
        _open_tree(page)
        _shot(page, assert_snapshot)

    def test_top_level_section_has_no_chevron(
        self, serve_rsm_html, page: Page, assert_snapshot, dark
    ):
        _load(serve_rsm_html, page, 1280, 720, dark)
        _open_menu(page, SECTION)
        page.mouse.move(*_center(page, HEAD), steps=4)
        _shot(page, assert_snapshot)

    @pytest.mark.parametrize("size", ["phone"])
    def test_phone_tree_open(
        self, serve_rsm_html, page: Page, assert_snapshot, dark, size
    ):
        _load(serve_rsm_html, page, 375, 667, dark)
        page.locator(EQ).scroll_into_view_if_needed()
        page.touchscreen.tap(*_center(page, f"{EQ} > .hr-border-zone .hr-border-dots"))
        page.locator(MENU).wait_for(state="visible")
        page.touchscreen.tap(*_center(page, HEAD))
        page.locator(TREE).wait_for(state="visible")
        _shot(page, assert_snapshot)
