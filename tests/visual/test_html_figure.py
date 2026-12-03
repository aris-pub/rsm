"""Visual regression tests for a figure that holds HTML and has no caption,
and for the buttons of a pinned card.

The figure's body handrail carries the figure's menu, so hovering it shows the
handrail line and the menu dots, as on a caption. A pinned card has an Unpin
button and a Go to button. Behaviour is covered by
tests/interactive/test_widget_preview.py and tests/interactive/test_pin.py.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

FIXTURE = Path(__file__).parent / "fixtures" / "html-figure.rsm"
DESKTOP = {"width": 1280, "height": 800}


@pytest.mark.visual
class TestHtmlFigureWithoutCaption:
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_hover_shows_the_menu_dots(
        self, serve_rsm_html, page: Page, assert_snapshot, dark
    ):
        page.set_viewport_size(DESKTOP)
        serve_rsm_html(FIXTURE.read_text(), dark_theme=dark, sidebar=True)
        fig = page.locator(".manuscript figure#fig-html")
        fig.scroll_into_view_if_needed()
        fig.locator(":scope > .hr").hover()
        page.wait_for_timeout(300)
        assert_snapshot(fig.screenshot())


@pytest.mark.visual
class TestPinnedCardGoTo:
    """A pinned card shows its Unpin button and, under it, its Go to button
    while the mouse is on the card."""

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    @pytest.mark.parametrize("href", ["#thm-a", "#fig-html"], ids=["theorem", "figure"])
    def test_pinned_card(
        self, serve_rsm_html, page: Page, assert_snapshot, href, dark
    ):
        page.set_viewport_size(DESKTOP)
        serve_rsm_html(FIXTURE.read_text(), dark_theme=dark, sidebar=True)
        ref = page.locator(f'.manuscript a.reference[href="{href}"]').last
        ref.scroll_into_view_if_needed()
        ref.hover()
        pin = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{href}"]').last
        pin.wait_for(state="visible")
        pin.click()
        # A click on empty page closes the hover preview (its close trigger).
        page.mouse.click(DESKTOP["width"] - 5, DESKTOP["height"] - 5)
        page.wait_for_function(
            "() => [...document.querySelectorAll('.tooltipster-base')]"
            ".every(t => !t.getClientRects().length || getComputedStyle(t).opacity === '0')",
            timeout=5000,
        )
        card = page.locator(f'.rail-pinned-body > [data-pin-target="{href}"]')
        card.hover()
        page.wait_for_timeout(300)
        assert_snapshot(card.screenshot())
