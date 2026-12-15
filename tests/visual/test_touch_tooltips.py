"""Visual regression for tooltips and button names on a touch page (rsm-p8w3).

The first tap on a node of the Contents graph shows its tooltip and lights the
sections that it depends on, on a tablet and on a phone. A press of half a
second on a button of the tablet's icon strip shows the name of the button
beside it. Light and dark.

Baselines are generated on Linux CI (run with --update-snapshots there).
"""

from typing import Any

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true && window.__rsmInitialized === true"

SRC = """# Touch tooltips

## Sums
  {:label: sec-sums}

:paragraph: {:label: par-sums} A paragraph about sums, long enough to wrap
onto a second line on a phone.

## Products
  {:label: sec-products}

:paragraph: {:label: par-products} Products build on
:ref:sec-sums,the section about sums::, so this section depends on it.

## Limits
  {:label: sec-limits}

:paragraph: {:label: par-limits} A section that no other section uses.
"""

SIZES = {"phone": (375, 667), "tablet": (768, 1024)}


# Every run here is on a touch page. The page fixture of conftest.py gives a
# touch context to phone runs only, and a tablet is a touch page too.
@pytest.fixture
def page(browser: Any, browser_context_args: dict[str, Any]) -> Any:
    ctx = browser.new_context(
        **{**browser_context_args, "is_mobile": True, "has_touch": True}
    )
    p = ctx.new_page()
    yield p
    ctx.close()


def _load(serve_rsm_html, page: Page, size: str, theme: str) -> None:
    width, height = SIZES[size]
    page.set_viewport_size({"width": width, "height": height})
    serve_rsm_html(SRC, dark_theme=theme == "dark", sidebar=True)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_selector("#rsm-ui-tip", state="attached", timeout=10_000)
    page.add_style_tag(content="* { transition: none !important; }")


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", list(SIZES))
def test_graph_node_with_tooltip_and_lit_path(
    serve_rsm_html, page: Page, assert_snapshot, size: str, theme: str
) -> None:
    _load(serve_rsm_html, page, size, theme)
    view = "document" if size == "phone" else "contents"
    page.locator(f'.rail-strip-btn[data-view="{view}"]').tap()
    page.wait_for_selector(".proof-rail.open")
    page.locator('.rail-doc-map a.toc-node[href="#sec-products"]').tap()
    page.wait_for_selector(".tooltipster-base", state="visible", timeout=3000)
    assert page.locator(".rail-doc-map a.toc-node.toc-faded").count() == 1
    page.wait_for_timeout(500)
    assert_snapshot(page.screenshot(animations="disabled"))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_held_button_shows_its_name(
    serve_rsm_html, page: Page, assert_snapshot, theme: str
) -> None:
    _load(serve_rsm_html, page, "tablet", theme)
    box = page.locator('.rail-strip-btn[data-view="reading"]').bounding_box()
    point = {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] / 2}
    cdp = page.context.new_cdp_session(page)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [point]})
    page.wait_for_selector(".ui-tip.on", timeout=3000)
    page.wait_for_timeout(200)
    # The finger is still on the button.
    assert_snapshot(page.screenshot(animations="disabled"))
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
