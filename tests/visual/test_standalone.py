"""Visual regression tests for standalone pages, which use system fonts in
place of the Google Fonts that the folder build loads (rsm-nyg)."""

from pathlib import Path

import pytest
from playwright.sync_api import Page

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.visual
class TestStandalone:
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_standalone_sans(
        self,
        open_standalone: callable,
        page: Page,
        assert_snapshot: callable,
        dark: bool,
    ) -> None:
        page.set_viewport_size({"width": 1280, "height": 720})
        open_standalone((FIXTURES / "standalone-sans.rsm").read_text(), dark)
        assert_snapshot(page.screenshot(full_page=True))

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_standalone_serif_with_code(
        self,
        open_standalone: callable,
        page: Page,
        assert_snapshot: callable,
        dark: bool,
    ) -> None:
        page.set_viewport_size({"width": 1280, "height": 720})
        open_standalone((FIXTURES / "standalone-serif.rsm").read_text(), dark)
        assert_snapshot(page.screenshot(full_page=True))
