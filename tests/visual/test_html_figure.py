"""Visual regression tests for a figure that holds HTML and has no caption.

Its body handrail carries the figure's menu, so hovering it shows the handrail
line and the menu dots, as on a caption. Behaviour is covered by
tests/interactive/test_widget_preview.py.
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
