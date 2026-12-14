"""Visual regression for the highlight that a tap gives a block on a touch page (rsm-p8w3).

A tap on a paragraph, an equation and a step, on a phone and on a tablet, in
light and dark. A paragraph and an equation hide their rail and dots at rest,
and the highlight shows them. A highlighted equation and step have a bold
number, and the step and its proof have their end marks.

Baselines are generated on Linux CI (run with --update-snapshots there).
"""

from typing import Any

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"

SRC = """# Touch highlight

## Sums
  {:label: sec-sums}

:paragraph: {:label: par-plain} A paragraph with plain words only, long enough
to wrap onto a second line on a phone, so that its rail has some length.

$$
{:label: eq-sum}
x^2 + y^2 = z^2
$$

:theorem: {:label: thm-even}

  The sum of two even numbers is even.

::

:proof: {:label: pf-even}

  :step: {:label: stp-write} Write the numbers as $2a$ and $2b$. ::

  :step: {:label: stp-sum} Their sum is $2(a + b)$, which is even. ::

::
"""

SIZES = {"phone": (375, 667), "tablet": (768, 1024)}
TARGETS = {
    "paragraph": "#par-plain p",
    "equation": "#eq-sum > .hr-content-zone",
    "step": "#stp-write .statement p",
}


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


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", list(SIZES))
@pytest.mark.parametrize("block", list(TARGETS))
def test_tapped_block(
    serve_rsm_html, page: Page, assert_snapshot, block: str, size: str, theme: str
) -> None:
    width, height = SIZES[size]
    page.set_viewport_size({"width": width, "height": height})
    serve_rsm_html(SRC, dark_theme=theme == "dark")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(content="* { transition: none !important; }")
    page.locator(TARGETS[block]).first.tap()
    assert page.locator(".manuscript .hr.active").count() == 1
    page.wait_for_timeout(300)
    # The handrails are left of the blocks, so the shot is of the page.
    assert_snapshot(page.screenshot(animations="disabled"))
