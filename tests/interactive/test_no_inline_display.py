"""The handrail menu and the static/live figure swap hide elements with the
hidden attribute, never with an inline display style, so the stylesheet keeps
control of how hidden elements look (print, for one, shows the static copy)."""

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"

INLINE_DISPLAY = """() => [...document.querySelectorAll(
    '#hr-menu-singleton, #hr-menu-singleton *, .hr-menu-zone, figure .hr-content-zone > *'
  )].filter(e => (e.getAttribute('style') || '').includes('display'))
   .map(e => e.outerHTML.slice(0, 120))"""


def test_menu_and_figure_swap_leave_no_inline_display(page: Page, interactive_server: str):
    page.goto(f"{interactive_server}/figure-static.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    assert page.evaluate(INLINE_DISPLAY) == []

    figure = page.locator("figure").first
    figure.locator("figcaption .hr-border-dots").click()
    toggle = page.locator('#hr-menu-singleton [data-role="static-toggle"]')
    expect(toggle).to_be_visible()
    assert page.evaluate(INLINE_DISPLAY) == []

    toggle.click()
    expect(figure.locator(".static-fallback")).to_be_visible()
    assert page.evaluate(INLINE_DISPLAY) == []

    figure.locator("figcaption .hr-border-dots").click()
    page.locator('#hr-menu-singleton [data-role="static-toggle"]').click()
    expect(figure.locator(".static-fallback")).to_be_hidden()
    page.keyboard.press("Escape")
    assert page.evaluate(INLINE_DISPLAY) == []
