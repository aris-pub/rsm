"""Visual regression for captioned blocks inside a theorem and a sub-proof (rsm-n8f1).

Below 1280px the caption is under its block, and its dots are in the gutter to
the left of the block. Captions and code boxes start where the text starts
(rsm-7ynx). At rest on a phone the dots of a caption in a theorem or
a proof are hidden, as paragraphs' dots are. In a sub-proof they show.

Baselines are generated on Linux CI (run with --update-snapshots there). The
fixture is shared with tests/interactive/test_nested_caption_menu.py.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

FIXTURES = Path(__file__).parents[1] / "interactive" / "fixtures"
SRC = (FIXTURES / "nested_captions.rsm").read_text()

SIZES = [("desktop", 1280, 720), ("narrow", 700, 900), ("phone", 375, 667)]
WIDE = ("wide", 1440, 900)
FIGURES = {"theorem": "fig-thm", "subproof": "fig-pf"}


def _load(serve_rsm_html, page: Page, size: str, width: int, height: int, dark: bool):
    page.set_viewport_size({"width": width, "height": height})
    serve_rsm_html(SRC, image_dir=FIXTURES, dark_theme=dark)
    # On a phone a mouse move would keep a later tap from showing the dots.
    if size != "phone":
        page.mouse.move(1, 1)
    page.wait_for_timeout(300)


@pytest.mark.visual
@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
class TestNestedCaptions:
    @pytest.mark.parametrize(
        "viewport_name,width,height", [*SIZES, WIDE], ids=[s[0] for s in [*SIZES, WIDE]]
    )
    def test_at_rest(
        self,
        serve_rsm_html,
        page: Page,
        assert_snapshot,
        viewport_name,
        width,
        height,
        dark,
    ):
        _load(serve_rsm_html, page, viewport_name, width, height, dark)
        assert_snapshot(page.screenshot(full_page=True, animations="disabled"))

    @pytest.mark.parametrize("label", FIGURES.values(), ids=FIGURES.keys())
    @pytest.mark.parametrize(
        "viewport_name,width,height", SIZES[:2], ids=[s[0] for s in SIZES[:2]]
    )
    def test_figure_hovered(
        self,
        serve_rsm_html,
        page: Page,
        assert_snapshot,
        viewport_name,
        width,
        height,
        label,
        dark,
    ):
        _load(serve_rsm_html, page, viewport_name, width, height, dark)
        figure = page.locator(f"#{label}")
        figure.scroll_into_view_if_needed()
        figure.locator("img").hover()
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize(
        "viewport_name,width,height",
        [WIDE, SIZES[1]],
        ids=[WIDE[0], SIZES[1][0]],
    )
    def test_code_hovered(
        self,
        serve_rsm_html,
        page: Page,
        assert_snapshot,
        viewport_name,
        width,
        height,
        dark,
    ):
        _load(serve_rsm_html, page, viewport_name, width, height, dark)
        code = page.locator("#code-thm")
        code.scroll_into_view_if_needed()
        code.locator("pre").hover()
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(animations="disabled"))

    # Code in a paragraph and in a note, outside a theorem or proof.
    @pytest.mark.parametrize("label", ["code-par", "code-note"])
    @pytest.mark.parametrize(
        "viewport_name,width,height",
        [WIDE, SIZES[1]],
        ids=[WIDE[0], SIZES[1][0]],
    )
    def test_code_outside_a_theorem_hovered(
        self,
        serve_rsm_html,
        page: Page,
        assert_snapshot,
        viewport_name,
        width,
        height,
        label,
        dark,
    ):
        _load(serve_rsm_html, page, viewport_name, width, height, dark)
        code = page.locator(f"#{label}")
        code.scroll_into_view_if_needed()
        code.locator("pre").hover()
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize("label", FIGURES.values(), ids=FIGURES.keys())
    @pytest.mark.parametrize(
        "viewport_name,width,height", SIZES[2:], ids=[s[0] for s in SIZES[2:]]
    )
    def test_menu_open_on_phone(
        self,
        serve_rsm_html,
        page: Page,
        assert_snapshot,
        viewport_name,
        width,
        height,
        label,
        dark,
    ):
        _load(serve_rsm_html, page, viewport_name, width, height, dark)
        dots = page.locator(f"#{label} > figcaption > .hr-border-zone .hr-border-dots")
        dots.scroll_into_view_if_needed()
        dots.tap()
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize("label", FIGURES.values(), ids=FIGURES.keys())
    @pytest.mark.parametrize(
        "viewport_name,width,height",
        [SIZES[0], SIZES[2]],
        ids=[SIZES[0][0], SIZES[2][0]],
    )
    def test_menu_open_not_hovered(
        self,
        serve_rsm_html,
        page: Page,
        assert_snapshot,
        viewport_name,
        width,
        height,
        label,
        dark,
    ):
        _load(serve_rsm_html, page, viewport_name, width, height, dark)
        dots = page.locator(f"#{label} > figcaption > .hr-border-zone .hr-border-dots")
        dots.evaluate("(el) => el.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(200)
        box = dots.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        # A tap on empty space, or a pointer that has not been in the menu,
        # ends the hover and leaves the menu open (rsm-2ht2).
        if viewport_name == "phone":
            page.touchscreen.tap(x, y)
            page.touchscreen.tap(width - 5, 5)
        else:
            page.mouse.click(x, y)
            page.mouse.move(1, height / 2)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(animations="disabled"))
