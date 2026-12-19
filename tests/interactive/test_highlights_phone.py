"""Reader highlights on a phone (rsm/static/highlights.js).

While text is selected, the bottom bar shows the five colors in place of its
buttons. A tap on a highlight shows the same colors there, with the
highlight's color ringed and a trash can after a divider. Escape, or a color, or
the trash can gives the bar its buttons back.
"""

import pytest
from playwright.sync_api import expect

from .test_highlights import EXTEND, SELECT, SELECTED, SRC, STORED, WORD_AT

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


# ---------------------------------------------------------------------------
# Changing a highlight's words
#
# Chrome on Android shows its own selection handles only for a selection set
# while the finger lifts (touchend), so a tap on a highlight selects its words
# then. Dragging the handles changes the selection, and the highlight follows.
# Playwright cannot show the handles: the tests set the selection by script.


def _make_and_tap(pg, color="pink"):
    _select(pg, "#par-four", "enough words")
    _bar_row(pg).locator(f'button[aria-label="Highlight {color}"]').tap()
    expect(_bar_row(pg)).to_be_hidden()
    pg.evaluate(
        """() => {
        window.__atTouchend = null;
        window.addEventListener('touchend', () => {
            window.__atTouchend = getSelection().toString();
        });
    }"""
    )
    pg.locator("main mark.rsm-hl").first.tap()
    expect(_bar_row(pg)).to_be_visible()


def _text(pg):
    return "".join(m["text"] for m in _marks(pg))


def test_a_tap_selects_the_highlights_words_when_the_finger_lifts(phone):
    _make_and_tap(phone)
    assert phone.evaluate("() => window.__atTouchend") == "enough words"
    assert phone.evaluate(SELECTED) == "enough words"
    expect(_bar_row(phone).locator('button[aria-label="Highlight pink"]')).to_have_attribute(
        "aria-pressed", "true"
    )


def test_the_highlight_follows_the_selection_on_a_phone(phone):
    _make_and_tap(phone)
    phone.evaluate(EXTEND, ["#par-four", "select", True])
    phone.wait_for_function(
        "() => [...document.querySelectorAll('main mark.rsm-hl')].map((m) => m.textContent).join('') === 'enough words to select'"
    )
    assert phone.evaluate(STORED)[0]["text"] == "enough words"
    expect(_bar_row(phone)).to_be_visible()


def test_a_tap_outside_saves_the_change(phone):
    _make_and_tap(phone)
    phone.evaluate(EXTEND, ["#par-four", "select", True])
    phone.wait_for_timeout(200)
    phone.locator("#par-top").tap()
    expect(_bar_row(phone)).to_be_hidden()
    assert phone.evaluate(STORED)[0]["text"] == "enough words to select"
    assert phone.evaluate("() => getSelection().isCollapsed")


def test_a_tapped_color_saves_the_change_and_recolors(phone):
    _make_and_tap(phone)
    phone.evaluate(EXTEND, ["#par-four", "select", True])
    phone.wait_for_timeout(200)
    _bar_row(phone).locator('button[aria-label="Highlight green"]').tap()
    expect(_bar_row(phone)).to_be_hidden()
    h = phone.evaluate(STORED)[0]
    assert (h["text"], h["color"]) == ("enough words to select", "green")
    assert phone.evaluate("() => getSelection().isCollapsed")


def test_the_trash_can_removes_a_changed_highlight_on_a_phone(phone):
    _make_and_tap(phone)
    phone.evaluate(EXTEND, ["#par-four", "select", True])
    phone.wait_for_timeout(200)
    _bar_row(phone).locator('button[aria-label="Remove highlight"]').tap()
    assert _marks(phone) == []
    assert phone.evaluate(STORED) == []


def test_an_empty_selection_keeps_the_last_words_on_a_phone(phone):
    _make_and_tap(phone)
    phone.evaluate(EXTEND, ["#par-four", "select", True])
    phone.wait_for_timeout(200)
    phone.evaluate("() => getSelection().removeAllRanges()")
    phone.wait_for_timeout(200)
    assert _text(phone) == "enough words to select"
    phone.keyboard.press("Escape")
    assert phone.evaluate(STORED)[0]["text"] == "enough words to select"


def test_dragging_the_start_handle_moves_the_highlight(phone):
    _make_and_tap(phone)
    # Chrome keeps the end that stays as the anchor while a handle moves.
    phone.evaluate(
        """() => {
        const s = getSelection();
        const r = s.getRangeAt(0);
        s.setBaseAndExtent(r.endContainer, r.endOffset, r.startContainer, r.startOffset);
    }"""
    )
    phone.evaluate(EXTEND, ["#par-four", "paragraph", False])
    phone.wait_for_timeout(200)
    assert _text(phone) == "paragraph with enough words"


def test_a_long_press_elsewhere_ends_the_change(phone):
    _make_and_tap(phone)
    phone.evaluate(EXTEND, ["#par-four", "select", True])
    phone.wait_for_timeout(200)
    # A long press selects a word: both ends of the selection move at once.
    _select(phone, "#par-top", "opening")
    row = _bar_row(phone)
    expect(row.locator('button[aria-label="Remove highlight"]')).to_be_hidden()
    expect(row).to_be_visible()
    assert _text(phone) == "enough words to select"
    assert phone.evaluate(STORED)[0]["text"] == "enough words to select"
    row.locator('button[aria-label="Highlight blue"]').tap()
    assert {h["text"] for h in phone.evaluate(STORED)} == {"enough words to select", "opening"}


# On a touch page the band is the class active: focus paints nothing there.
BAND = "() => [...document.querySelectorAll('main .hr.active')].map((el) => el.id || el.className)"


def test_tapping_a_highlight_gives_its_block_no_focus_band(phone):
    _make_and_tap(phone)
    assert phone.evaluate(BAND) == []


def test_tapping_plain_text_in_the_block_still_gives_the_band(phone):
    _select(phone, "#par-four", "enough words")
    _bar_row(phone).locator('button[aria-label="Highlight pink"]').tap()
    expect(_bar_row(phone)).to_be_hidden()
    phone.evaluate("() => getSelection().removeAllRanges()")
    at = phone.evaluate(WORD_AT, ["#par-four", "phrase"])
    phone.touchscreen.tap(at["x"], at["y"])
    assert phone.evaluate(BAND) == ["par-four"]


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
