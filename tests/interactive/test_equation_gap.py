"""An equation with text right after it has the same space above it as an
equation on its own.
"""

import pytest
from playwright.sync_api import Page

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"

GAP = """(sel) => {
  const eq = document.querySelector(sel);
  const before = [...document.querySelectorAll('.manuscript p')].filter(
    p => p.textContent.trim() === 'A paragraph before.'
      && p.compareDocumentPosition(eq) & Node.DOCUMENT_POSITION_FOLLOWING).pop();
  return eq.getBoundingClientRect().top - before.getBoundingClientRect().bottom;
}"""


@pytest.mark.parametrize("width", [1280, 375])
@pytest.mark.parametrize(
    "alone,joined",
    [
        ("#eq-alone", "#eq-joined"),
        ("#eq-claim-alone", "#eq-claim-joined"),
        ("#eq-thm-alone", "#eq-thm-joined"),
    ],
    ids=["top-level", "claim", "theorem"],
)
def test_same_space_above_an_equation_with_and_without_text_after_it(
    page: Page, interactive_server: str, alone: str, joined: str, width: int
):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{interactive_server}/equation_gap.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_timeout(300)
    gaps = page.evaluate(GAP, alone), page.evaluate(GAP, joined)
    print(f"gap above: alone {gaps[0]:.1f}px, joined {gaps[1]:.1f}px")
    assert gaps[0] > 0
    assert gaps[1] == pytest.approx(gaps[0], abs=0.5)


def test_no_empty_paragraph_in_the_page(page: Page, interactive_server: str):
    page.goto(f"{interactive_server}/equation_gap.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    empty = page.evaluate(
        """() => [...document.querySelectorAll('.manuscript p')].filter(
          p => !p.textContent.trim() && !p.children.length).length"""
    )
    assert empty == 0
