"""Reader highlights on a phone (rsm/static/highlights.js).

While text is selected, the bottom bar shows the five colors in place of its
buttons. A tap on a highlight shows the same colors there, with the
highlight's color ringed and a trash can after a divider. Escape, or a color, or
the trash can gives the bar its buttons back.
"""

import pytest
from playwright.sync_api import expect

from .test_highlights import SELECT, SRC, STORED

pytestmark = pytest.mark.interactive


@pytest.fixture
def phone(browser, folder_build):
    url = folder_build(name="hlphone", source=SRC, sidebar=True)
    ctx = browser.new_context(
        has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
    )
    pg = ctx.new_page()
    pg.goto(url)
    pg.wait_for_function("() => window.__rsmShown === true", timeout=20_000)
    pg.wait_for_function(
        "() => document.querySelectorAll('mjx-container').length >= 3", timeout=20_000
    )
    yield pg
    ctx.close()


def _select(pg, sel, text):
    pg.evaluate(SELECT, [sel, text, sel, text])


def _bar_row(pg):
    return pg.locator(".rail-strip > .rsm-hl-row")


def _marks(pg):
    return pg.evaluate(
        """() => [...document.querySelectorAll('main mark.rsm-hl')]
        .filter((m) => !m.closest('.proof-rail, .tooltipster-base'))
        .map((m) => ({ color: m.dataset.color, text: m.textContent }))"""
    )


def test_selection_puts_the_colors_in_the_bar(phone):
    _select(phone, "#par-four", "enough words")
    row = _bar_row(phone)
    expect(row).to_be_visible()
    expect(row.locator(".rsm-hl-swatch")).to_have_count(5)
    expect(row.locator('button[aria-label="Remove highlight"]')).to_be_hidden()
    expect(phone.locator(".rail-strip > .rail-strip-btn").first).to_be_hidden()
    box = row.bounding_box()
    strip = phone.locator(".rail-strip").bounding_box()
    assert strip["y"] <= box["y"] and box["y"] + box["height"] <= strip["y"] + strip["height"]
    assert strip["x"] <= box["x"] and box["x"] + box["width"] <= strip["x"] + strip["width"]


def test_a_tapped_color_makes_a_highlight_and_gives_the_buttons_back(phone):
    _select(phone, "#par-four", "enough words")
    _bar_row(phone).locator('button[aria-label="Highlight green"]').tap()
    assert {m["color"] for m in _marks(phone)} == {"green"}
    assert phone.evaluate(STORED)[0]["text"] == "enough words"
    expect(_bar_row(phone)).to_be_hidden()
    expect(phone.locator(".rail-strip > .rail-strip-btn:visible").first).to_be_visible()


def test_a_color_still_works_when_the_tap_cleared_the_selection(phone):
    _select(phone, "#par-four", "enough words")
    expect(_bar_row(phone)).to_be_visible()
    phone.evaluate("() => getSelection().removeAllRanges()")
    _bar_row(phone).locator('button[aria-label="Highlight blue"]').tap()
    assert {m["color"] for m in _marks(phone)} == {"blue"}


def test_tapping_a_highlight_shows_its_row_in_the_bar(phone):
    _select(phone, "#par-four", "enough words")
    _bar_row(phone).locator('button[aria-label="Highlight pink"]').tap()
    phone.locator("main mark.rsm-hl").first.tap()
    row = _bar_row(phone)
    expect(row).to_be_visible()
    expect(row.locator('button[aria-label="Highlight pink"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    row.locator('button[aria-label="Remove highlight"]').tap()
    assert _marks(phone) == []
    expect(row).to_be_hidden()


def test_escape_gives_the_bar_its_buttons_back(phone):
    _select(phone, "#par-four", "enough words")
    expect(_bar_row(phone)).to_be_visible()
    phone.keyboard.press("Escape")
    expect(_bar_row(phone)).to_be_hidden()
    expect(phone.locator(".rail-strip > .rail-strip-btn:visible").first).to_be_visible()


def test_without_a_bar_the_row_floats_by_the_selection(browser, folder_build):
    url = folder_build(name="hlnobar", source=SRC, sidebar=False)
    ctx = browser.new_context(
        has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
    )
    pg = ctx.new_page()
    pg.goto(url)
    pg.wait_for_function("() => window.__rsmShown === true", timeout=20_000)
    _select(pg, "#par-four", "enough words")
    row = pg.locator("body > .rsm-hl-row")
    expect(row).to_be_visible()
    row.locator('button[aria-label="Highlight yellow"]').tap()
    assert {m["color"] for m in _marks(pg)} == {"yellow"}
    ctx.close()
