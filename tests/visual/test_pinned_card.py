"""Visual regression tests for pinned cards and for the pin button of a
tooltip.

A pinned card has an Unpin button and, under it, a Go to button. A tooltip has
its pin button at the top right, inside its padding. The behaviour is tested
in tests/interactive/test_pin.py.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

FIXTURE = Path(__file__).parent / "fixtures" / "pinned-card.rsm"
DESKTOP = {"width": 1280, "height": 800}

_TITLE, _REST = FIXTURE.read_text().split("\n", 1)
BOOK_SRC = f"{_TITLE}\n\n:config: {{\n  :theme: book\n}}\n::\n{_REST}"

HREFS = ["#thm-a", "#fig-html", "#knuth", "#sec-blocks"]
HREF_IDS = ["theorem", "figure", "reference", "section"]


def _pin_button(page: Page, href: str):
    ref = page.locator(f'.manuscript a.reference[href="{href}"]').last
    ref.scroll_into_view_if_needed()
    ref.hover()
    pin = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{href}"]').last
    pin.wait_for(state="visible")
    return pin


def _pinned_card(page: Page, href: str):
    _pin_button(page, href).click()
    # A click on empty page closes the tooltip (its close trigger).
    page.mouse.click(DESKTOP["width"] - 5, DESKTOP["height"] - 5)
    page.wait_for_function(
        "() => [...document.querySelectorAll('.tooltipster-base')]"
        ".every(t => !t.getClientRects().length || getComputedStyle(t).opacity === '0')",
        timeout=5000,
    )
    card = page.locator(f'.rail-pinned-body > [data-pin-target="{href}"]')
    # The mouse is on the card's handrail, so that the picture has its bar. A
    # figure's handrail is its caption, which is not at the card's centre.
    card.locator(
        "xpath=descendant-or-self::*[contains(@class, 'pin-hr')]"
    ).first.hover()
    page.wait_for_timeout(300)
    return card


@pytest.mark.visual
class TestPinnedCardGoTo:
    """A pinned card shows its Unpin button and, under it, its Go to button
    while the mouse is on the card. A pinned bibliography entry has its text
    across the panel, and a pinned section has its heading and first block
    (rsm-45q5)."""

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    @pytest.mark.parametrize("href", HREFS, ids=HREF_IDS)
    def test_pinned_card(self, serve_rsm_html, page: Page, assert_snapshot, href, dark):
        page.set_viewport_size(DESKTOP)
        serve_rsm_html(FIXTURE.read_text(), dark_theme=dark, sidebar=True)
        assert_snapshot(_pinned_card(page, href).screenshot())

    @pytest.mark.parametrize("href", HREFS[2:], ids=HREF_IDS[2:])
    def test_pinned_card_book(self, serve_rsm_html, page: Page, assert_snapshot, href):
        page.set_viewport_size(DESKTOP)
        serve_rsm_html(BOOK_SRC, sidebar=True)
        assert_snapshot(_pinned_card(page, href).screenshot())


@pytest.mark.visual
class TestTooltipPinButton:
    """The pin button of a tooltip is inside the tooltip's padding, level
    with the first line (rsm-45q5)."""

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    @pytest.mark.parametrize(
        "href", [HREFS[0], *HREFS[2:]], ids=[HREF_IDS[0], *HREF_IDS[2:]]
    )
    def test_tooltip(self, serve_rsm_html, page: Page, assert_snapshot, href, dark):
        page.set_viewport_size(DESKTOP)
        serve_rsm_html(FIXTURE.read_text(), dark_theme=dark, sidebar=True)
        pin = _pin_button(page, href)
        tip = pin.locator("xpath=ancestor::*[contains(@class, 'tooltipster-base')]")
        page.wait_for_timeout(500)
        assert_snapshot(tip.screenshot(animations="disabled"))
