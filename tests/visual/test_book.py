"""Visual guard for Book, the second design system (rsm-orhf).

The fixture sets :theme: book. A handful of states: the top of the paper, a
lemma with its proof, and the contents with the graph on, on a desktop and a
phone, in light and dark. Baselines are generated on Linux CI.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

from .conftest import move_mouse_away

RSM_READY = "() => window.__rsmShown === true"
FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE = FIXTURES / "book.rsm"

VIEWPORTS = [("phone", 390, 844), ("desktop", 1440, 900)]


def _load(serve_rsm_html, page: Page, width: int, height: int, theme: str) -> None:
    page.set_viewport_size({"width": width, "height": height})
    serve_rsm_html(
        FIXTURE.read_text(), dark_theme=theme == "dark", image_dir=FIXTURES, sidebar=True
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(
        content="main.manuscriptwrapper { transition: none !important; }"
    )
    move_mouse_away(page)


def _settle(page: Page) -> None:
    page.evaluate(
        """async () => {
            await document.fonts.ready;
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        }"""
    )
    page.wait_for_timeout(300)


@pytest.mark.visual
class TestBook:
    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", VIEWPORTS)
    def test_top_of_the_paper(
        self, serve_rsm_html, page: Page, assert_snapshot, viewport_name, width, height, theme
    ) -> None:
        """Title, authors with their details, abstract and contents."""
        _load(serve_rsm_html, page, width, height, theme)
        page.evaluate("() => scrollTo(0, 0)")
        _settle(page)
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", VIEWPORTS)
    def test_lemma_and_proof(
        self, serve_rsm_html, page: Page, assert_snapshot, viewport_name, width, height, theme
    ) -> None:
        """Labels on a hairline, step numbers leading their steps, the closing
        rules, and the sketch with no closing mark."""
        _load(serve_rsm_html, page, width, height, theme)
        page.evaluate(
            "() => { document.querySelector('#lem-bound').scrollIntoView(); scrollBy(0, -40); }"
        )
        _settle(page)
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize("viewport_name,width,height", VIEWPORTS)
    def test_contents_with_the_graph(
        self, serve_rsm_html, page: Page, assert_snapshot, viewport_name, width, height
    ) -> None:
        """The Graph switch on: the graph beside the list, or under it on a
        phone."""
        _load(serve_rsm_html, page, width, height, "light")
        toggle = page.locator("nav.toc .toc-graph-toggle")
        if viewport_name == "phone":
            toggle.tap()
        else:
            toggle.click()
        move_mouse_away(page)
        _settle(page)
        assert_snapshot(page.locator("nav.toc").screenshot(animations="disabled"))

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_citations_notes_and_bibliography(
        self, serve_rsm_html, page: Page, assert_snapshot, theme
    ) -> None:
        """Citation plates, footnote circles, the notes list and the
        bibliography numerals."""
        _load(serve_rsm_html, page, 1440, 900, theme)
        page.evaluate("() => scrollTo(0, document.body.scrollHeight)")
        _settle(page)
        assert_snapshot(page.screenshot(animations="disabled"))


# The menu of blocks that share one set of dots (rsm-xvv0) in Book: the same
# fixture and states as tests/visual/test_nested_menus.py.
MENU_FIXTURES = Path(__file__).parents[1] / "interactive" / "fixtures"
_TITLE, _REST = (MENU_FIXTURES / "nested_menus.rsm").read_text().split("\n", 1)
MENU_SRC = f"{_TITLE}\n\n:config: {{\n  :theme: book\n}}\n::\n{_REST}"
MENU = "#hr-menu-singleton .hr-menu"
HEAD = "#hr-menu-singleton .hr-menu-label"
TREE = "#hr-menu-singleton .hr-menu-tree"
ROWS = TREE + " .hr-menu-tree-row"
EQ = "#eq-ones"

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


def _open_menu(serve_rsm_html, page: Page, phone: bool, theme: str) -> None:
    if phone:
        page.set_viewport_size({"width": 375, "height": 667})
    else:
        page.set_viewport_size({"width": 1280, "height": 720})
    serve_rsm_html(MENU_SRC, image_dir=MENU_FIXTURES, dark_theme=theme == "dark", sidebar=True)
    page.wait_for_function(RSM_READY, timeout=10_000)
    dots = f"{EQ} > .hr-border-zone .hr-border-dots"
    if phone:
        page.locator(EQ).scroll_into_view_if_needed()
        page.touchscreen.tap(*_center(page, dots))
    else:
        # Near the top of the window, so that the menu and the box fit under it.
        page.locator(EQ).evaluate(
            "e => window.scrollBy({top: e.getBoundingClientRect().top - 120, behavior: 'instant'})"
        )
        page.locator(EQ).hover()
        page.mouse.click(*_center(page, dots))
    page.locator(MENU).wait_for(state="visible")


def _press(page: Page, selector: str, phone: bool) -> None:
    if phone:
        page.touchscreen.tap(*_center(page, selector))
    else:
        page.mouse.move(*_center(page, selector), steps=4)
        page.locator(selector).first.click()


def _menu_shot(page: Page, assert_snapshot) -> None:
    page.wait_for_timeout(200)
    assert_snapshot(page.screenshot(clip=page.evaluate(CLIP), animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", ["phone", "desktop"])
class TestBookMenus:
    """A "phone" run gets a touch page (see the page fixture in conftest.py)."""

    def test_menu_heading(self, serve_rsm_html, page: Page, assert_snapshot, size, theme):
        """The heading with its chevron, the pointer on it on a desktop."""
        phone = size == "phone"
        _open_menu(serve_rsm_html, page, phone, theme)
        if not phone:
            page.mouse.move(*_center(page, HEAD), steps=4)
        _menu_shot(page, assert_snapshot)

    def test_tree_open(self, serve_rsm_html, page: Page, assert_snapshot, size, theme):
        """The box beside the menu: rows above the line look disabled, rows
        below look like items, and the current block looks selected."""
        phone = size == "phone"
        _open_menu(serve_rsm_html, page, phone, theme)
        _press(page, HEAD, phone)
        page.locator(TREE).wait_for(state="visible")
        _menu_shot(page, assert_snapshot)

    def test_row_picked(self, serve_rsm_html, page: Page, assert_snapshot, size, theme):
        """After picking Paragraph, the box opened again marks it current."""
        phone = size == "phone"
        _open_menu(serve_rsm_html, page, phone, theme)
        _press(page, HEAD, phone)
        page.locator(TREE).wait_for(state="visible")
        _press(page, ROWS + ":has-text('Paragraph')", phone)
        page.wait_for_timeout(450)
        _press(page, HEAD, phone)
        page.locator(TREE).wait_for(state="visible")
        _menu_shot(page, assert_snapshot)


# Book's menu button and fold chevron, with BRAIID's behaviour: the buttons of
# every block under the pointer, an equation's button, a folded block, and a
# phone, where the buttons show at rest.
PROOF = ".manuscript .proof.hr"


def _controls_page(serve_rsm_html, page: Page, phone: bool, theme: str) -> None:
    if phone:
        page.set_viewport_size({"width": 390, "height": 844})
    else:
        page.set_viewport_size({"width": 1280, "height": 900})
    serve_rsm_html(MENU_SRC, image_dir=MENU_FIXTURES, dark_theme=theme == "dark", sidebar=True)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(content="* { transition: none !important; }")
    move_mouse_away(page)


def _to_top(page: Page, selector: str) -> None:
    page.locator(selector).first.evaluate(
        "e => window.scrollBy({top: e.getBoundingClientRect().top - 60, behavior: 'instant'})"
    )


def _block_shot(page: Page, assert_snapshot, selector: str, height: int = 320) -> None:
    _settle(page)
    box = page.locator(selector).first.bounding_box()
    x = max(0, box["x"] - 48)
    clip = {
        "x": x,
        "y": max(0, box["y"] - 16),
        "width": min(page.viewport_size["width"] - x, box["width"] + 64),
        "height": min(height, box["height"] + 32),
    }
    assert_snapshot(page.screenshot(clip=clip, animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
class TestBookControls:
    def test_hover_on_a_step(self, serve_rsm_html, page: Page, assert_snapshot, theme):
        """The pointer on the first step of the proof: the proof, the step and
        the paragraph show their buttons, and the proof shows its chevron."""
        _controls_page(serve_rsm_html, page, False, theme)
        _to_top(page, PROOF)
        page.mouse.move(*_center(page, "#stp-parts .statement .paragraph > .hr-content-zone"))
        _block_shot(page, assert_snapshot, PROOF)

    def test_hover_on_an_equation(self, serve_rsm_html, page: Page, assert_snapshot, theme):
        """An equation has no node, and its button shows on hover."""
        _controls_page(serve_rsm_html, page, False, theme)
        para = ".paragraph.hr:has(#eq-top)"
        _to_top(page, "#eq-top")
        page.mouse.move(*_center(page, "#eq-top > .hr-content-zone"))
        _block_shot(page, assert_snapshot, para, height=160)

    def test_folded_proof(self, serve_rsm_html, page: Page, assert_snapshot, theme):
        """A folded proof with the pointer on it: the chevron points right."""
        _controls_page(serve_rsm_html, page, False, theme)
        _to_top(page, PROOF)
        page.mouse.move(*_center(page, f"{PROOF} > .hr-content-zone"))
        page.locator(f"{PROOF} > .hr-collapse-zone .hr-collapse").click()
        page.wait_for_timeout(450)
        page.mouse.move(*_center(page, f"{PROOF} > .hr-content-zone"))
        _block_shot(page, assert_snapshot, PROOF, height=160)

    def test_folded_proof_at_rest(self, serve_rsm_html, page: Page, assert_snapshot, theme):
        """A folded proof with the pointer away from it and no focus: the
        chevron still shows, and the menu button does not."""
        _controls_page(serve_rsm_html, page, False, theme)
        _to_top(page, PROOF)
        page.mouse.move(*_center(page, f"{PROOF} > .hr-content-zone"))
        page.locator(f"{PROOF} > .hr-collapse-zone .hr-collapse").click()
        page.wait_for_timeout(450)
        page.mouse.move(0, 0)
        page.evaluate("() => document.activeElement.blur()")
        _block_shot(page, assert_snapshot, PROOF, height=160)

    def test_proof_with_focus(self, serve_rsm_html, page: Page, assert_snapshot, theme):
        """A proof that has focus, with the pointer away from it: the proof
        shows its menu button and its chevron, and its steps show neither."""
        _controls_page(serve_rsm_html, page, False, theme)
        _to_top(page, PROOF)
        page.locator(PROOF).first.evaluate("e => e.focus({preventScroll: true})")
        _block_shot(page, assert_snapshot, PROOF)

    def test_hover_on_a_figure(self, serve_rsm_html, page: Page, assert_snapshot, theme):
        """The pointer on the image of a figure: the caption shows its rail
        and its menu button."""
        _controls_page(serve_rsm_html, page, False, theme)
        theorem = ".manuscript .theorem.hr"
        _to_top(page, theorem)
        page.mouse.move(*_center(page, ".manuscript figure#fig-thm img"))
        _block_shot(page, assert_snapshot, theorem)

    # A "phone" parameter gives the run a touch page (see conftest.py).
    @pytest.mark.parametrize("size", ["phone"])
    def test_phone_at_rest(self, serve_rsm_html, page: Page, assert_snapshot, theme, size):
        """A touch page has no hover, so every button shows at rest, and
        folding is in the menu, so there is no chevron."""
        _controls_page(serve_rsm_html, page, True, theme)
        _to_top(page, PROOF)
        _block_shot(page, assert_snapshot, PROOF, height=420)
