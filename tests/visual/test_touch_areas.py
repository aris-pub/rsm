"""Visual regression for the floating bars and the rows on a phone (rsm-p8w3).

On a phone the dependency lens bar is above the bottom bar, and the Back pill
is above the sheet while the sheet is open. The rows of the block menu, of
the block tree and of the Contents list are two thirds of a chunk high. A
step's menu that would pass the bottom bar opens upward. Light and dark.

Baselines are generated on Linux CI (run with --update-snapshots there).
"""

from typing import Any

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true && window.__rsmInitialized === true"

SRC = """# Floating bars

## A proof
  {:label: sec-proof}

:theorem: {:label: thm-a} A statement that the proof below proves. ::

:proof:

:step: {:label: stp-one} A first step that stands alone. ::

:step: {:label: stp-two} A second step that uses
:ref:stp-one,the first step::. ::

::

## More text
  {:label: sec-more}

:paragraph: {:label: par-more} A paragraph that refers to
:ref:thm-a,the theorem::, long enough to wrap onto a second line on a phone.
"""

DOTS = " > .hr-border-zone > .hr-border-dots"


# Every run here is on a phone. The page fixture of conftest.py gives a touch
# context only to runs that have a parameter named after a phone.
@pytest.fixture
def page(browser: Any, browser_context_args: dict[str, Any]) -> Any:
    ctx = browser.new_context(
        **{**browser_context_args, "is_mobile": True, "has_touch": True}
    )
    p = ctx.new_page()
    yield p
    ctx.close()


def _load(serve_rsm_html, page: Page, theme: str) -> None:
    page.set_viewport_size({"width": 375, "height": 667})
    serve_rsm_html(SRC, dark_theme=theme == "dark", sidebar=True)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(content="* { transition: none !important; }")


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_lens_bar_above_the_bottom_bar(
    serve_rsm_html, page: Page, assert_snapshot, theme: str
) -> None:
    _load(serve_rsm_html, page, theme)
    page.locator("#stp-two" + DOTS).tap()
    page.wait_for_selector("#hr-menu-singleton .hr-menu", state="visible")
    page.locator('#hr-menu-singleton [data-role="deplens-up"]').tap()
    page.wait_for_selector(".deplens-bar", state="visible", timeout=3000)
    page.wait_for_timeout(500)
    assert_snapshot(page.screenshot(animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_back_pill_above_the_open_sheet(
    serve_rsm_html, page: Page, assert_snapshot, theme: str
) -> None:
    _load(serve_rsm_html, page, theme)
    link = page.locator('#par-more a.reference[href="#thm-a"]')
    link.tap()
    page.wait_for_selector(".tooltipster-base", state="visible", timeout=3000)
    link.tap()
    page.wait_for_selector(".rsm-back-pill.is-visible", timeout=3000)
    page.locator('.rail-strip-btn[data-view="document"]').tap()
    page.wait_for_selector(".proof-rail.open")
    page.wait_for_timeout(500)
    assert_snapshot(page.screenshot(animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_block_menu_with_its_tree(
    serve_rsm_html, page: Page, assert_snapshot, theme: str
) -> None:
    _load(serve_rsm_html, page, theme)
    # The menu of the theorem ends above the bottom bar. The menu of a step is
    # longer, and here it would go past the bottom of the window.
    page.locator("#thm-a" + DOTS).tap()
    page.wait_for_selector("#hr-menu-singleton .hr-menu", state="visible")
    page.locator("#hr-menu-singleton .hr-menu-label.hr-menu-trigger").tap()
    page.wait_for_selector("#hr-menu-singleton .hr-menu-tree", state="visible")
    page.wait_for_timeout(500)
    assert_snapshot(page.screenshot(animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_contents_list_in_the_sheet(
    serve_rsm_html, page: Page, assert_snapshot, theme: str
) -> None:
    _load(serve_rsm_html, page, theme)
    page.locator('.rail-strip-btn[data-view="document"]').tap()
    page.wait_for_selector(".proof-rail.open")
    page.locator('.rail-toc-switch .toc-switch-btn[data-toc-view="list"]').tap()
    page.wait_for_selector(".rail-doc-map ul.contents a", state="visible")
    page.wait_for_timeout(500)
    assert_snapshot(page.screenshot(animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_step_menu_that_opens_upward(
    serve_rsm_html, page: Page, assert_snapshot, theme: str
) -> None:
    _load(serve_rsm_html, page, theme)
    # Opened downward, the menu of this step would go past the bottom of the
    # window.
    page.locator("#stp-two" + DOTS).tap()
    page.wait_for_selector("#hr-menu-singleton .hr-menu.hr-menu-up", state="visible")
    page.wait_for_timeout(500)
    assert_snapshot(page.screenshot(animations="disabled"))
