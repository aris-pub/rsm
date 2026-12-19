"""Reader highlights in pinned blocks and reference tooltips.

Pins and tooltips are copies of the paper's blocks, and they show the same
highlights. A highlight made, recolored or removed in a copy changes the
paper and every copy, with the same row and keys as in the paper. A tooltip
stays open while its text is selected or the row acts on it. Only the
paper's highlights get dots on the minimap.
"""

import pytest
from playwright.sync_api import Page, expect

from .test_highlights import EXTEND, SELECT, SELECTED, SRC, STORED

pytestmark = pytest.mark.interactive

TIP = ".tooltipster-base:visible"
PIN = ".rail-pinned-body > [data-pin-target]"

SELECT_IN = """([rootSel, text]) => {
  const roots = [...document.querySelectorAll(rootSel)].filter((el) => el.getClientRects().length);
  const root = roots[roots.length - 1];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const i = n.textContent.indexOf(text);
    if (i < 0) continue;
    const r = document.createRange();
    r.setStart(n, i);
    r.setEnd(n, i + text.length);
    getSelection().removeAllRanges();
    getSelection().addRange(r);
    return;
  }
  throw new Error('no ' + text + ' in ' + rootSel);
}"""


@pytest.fixture
def loaded(page: Page, folder_build) -> Page:
    url = folder_build(name="hlcopies", source=SRC, sidebar=True)
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(url)
    page.wait_for_function("() => window.__rsmShown === true", timeout=20_000)
    page.wait_for_function(
        "() => document.querySelectorAll('mjx-container').length >= 3", timeout=20_000
    )
    return page


def _row(page: Page):
    return page.locator(".rsm-hl-row")


def _marks(page: Page, where: str) -> list[dict]:
    return page.evaluate(
        """(where) => [...document.querySelectorAll('mark.rsm-hl')]
        .filter((m) => {
          const tip = m.closest('.tooltipster-base');
          const pin = m.closest('[data-pin-target]');
          if (where === 'paper') return !tip && !m.closest('.proof-rail');
          if (where === 'tip') return tip && tip.getClientRects().length;
          return !!pin;
        })
        .map((m) => ({ color: m.dataset.color, text: m.textContent }))""",
        where,
    )


def _open_tooltip(page: Page):
    ref = page.locator('#par-one a.reference[href="#sec-more"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    expect(page.locator(TIP)).to_be_visible(timeout=3000)
    expect(page.locator(f"{TIP} >> text=enough words")).to_be_visible()


def _make_in_paper(page: Page, color: str) -> None:
    page.evaluate(SELECT, ["#par-four", "enough words", "#par-four", "enough words"])
    expect(_row(page)).to_be_visible()
    page.locator(f'.rsm-hl-row button[aria-label="Highlight {color}"]').click()
    expect(_row(page)).to_be_hidden()


def _pin_section(page: Page) -> None:
    _open_tooltip(page)
    page.locator(f'{TIP} .ref-pin[data-pin-target="#sec-more"]').click()
    expect(page.locator(PIN)).to_have_count(1)
    expect(page.locator(PIN)).to_be_visible()


def test_a_tooltip_shows_the_papers_highlights(loaded: Page):
    _make_in_paper(loaded, "green")
    _open_tooltip(loaded)
    assert _marks(loaded, "tip") == [{"color": "green", "text": "enough words"}]


def test_a_highlight_made_in_a_tooltip_appears_in_the_paper(loaded: Page):
    _open_tooltip(loaded)
    loaded.evaluate(SELECT_IN, [".tooltipster-base", "Another paragraph"])
    expect(_row(loaded)).to_be_visible()
    row_box = _row(loaded).bounding_box()
    loaded.mouse.move(row_box["x"] + 4, row_box["y"] + row_box["height"] / 2)
    loaded.wait_for_timeout(600)
    expect(loaded.locator(TIP)).to_be_visible()
    loaded.locator('.rsm-hl-row button[aria-label="Highlight blue"]').click()
    expect(loaded.locator(TIP)).to_be_visible()
    assert _marks(loaded, "paper") == [{"color": "blue", "text": "Another paragraph"}]
    assert _marks(loaded, "tip") == [{"color": "blue", "text": "Another paragraph"}]


def test_the_row_shows_above_the_tooltip(loaded: Page):
    _open_tooltip(loaded)
    loaded.evaluate(SELECT_IN, [".tooltipster-base", "Another paragraph"])
    expect(_row(loaded)).to_be_visible()
    box = _row(loaded).bounding_box()
    on_top = loaded.evaluate(
        "([x, y]) => !!document.elementFromPoint(x, y)?.closest('.rsm-hl-row')",
        [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2],
    )
    assert on_top


def test_key_m_in_a_tooltip_makes_a_highlight(loaded: Page):
    _open_tooltip(loaded)
    loaded.evaluate(SELECT_IN, [".tooltipster-base", "enough words"])
    loaded.keyboard.press("m")
    assert _marks(loaded, "paper") == [{"color": "yellow", "text": "enough words"}]


def test_a_pin_shows_highlights_and_takes_changes_both_ways(loaded: Page):
    _make_in_paper(loaded, "green")
    _pin_section(loaded)
    assert _marks(loaded, "pin") == [{"color": "green", "text": "enough words"}]

    loaded.locator(f"{PIN} mark.rsm-hl").first.click()
    expect(_row(loaded)).to_be_visible()
    expect(loaded.locator('.rsm-hl-row button[aria-label="Highlight green"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    loaded.locator('.rsm-hl-row button[aria-label="Highlight purple"]').click()
    assert _marks(loaded, "paper") == [{"color": "purple", "text": "enough words"}]
    assert _marks(loaded, "pin") == [{"color": "purple", "text": "enough words"}]

    loaded.evaluate(SELECT_IN, [PIN, "Another"])
    expect(_row(loaded)).to_be_visible()
    loaded.locator('.rsm-hl-row button[aria-label="Highlight pink"]').click()
    assert {"color": "pink", "text": "Another"} in _marks(loaded, "paper")

    loaded.locator(f"{PIN} mark.rsm-hl[data-color='purple']").first.click()
    loaded.locator('.rsm-hl-row button[aria-label="Remove highlight"]').click()
    assert _marks(loaded, "paper") == [{"color": "pink", "text": "Another"}]
    assert _marks(loaded, "pin") == [{"color": "pink", "text": "Another"}]


def test_the_words_of_a_highlight_change_in_a_pin(loaded: Page):
    _make_in_paper(loaded, "green")
    _pin_section(loaded)
    loaded.locator(f"{PIN} mark.rsm-hl").first.click()
    expect(_row(loaded)).to_be_visible()
    assert loaded.evaluate(SELECTED) == "enough words"
    in_pin = loaded.evaluate(
        f"() => !!getSelection().anchorNode.parentElement.closest('{PIN}')"
    )
    assert in_pin
    loaded.evaluate(EXTEND, [PIN, "select", True])
    loaded.wait_for_timeout(200)
    assert _marks(loaded, "pin") == [{"color": "green", "text": "enough words to select"}]
    assert _marks(loaded, "paper") == [{"color": "green", "text": "enough words to select"}]
    loaded.keyboard.press("Escape")
    expect(_row(loaded)).to_be_hidden()
    stored = loaded.evaluate(STORED)
    assert [h["text"] for h in stored] == ["enough words to select"]


def test_the_words_of_a_highlight_change_in_a_tooltip(loaded: Page):
    _make_in_paper(loaded, "green")
    _open_tooltip(loaded)
    loaded.locator(f"{TIP} mark.rsm-hl").first.click()
    expect(_row(loaded)).to_be_visible()
    assert loaded.evaluate(SELECTED) == "enough words"
    loaded.evaluate(EXTEND, [".tooltipster-base", "select", True])
    loaded.wait_for_timeout(200)
    expect(loaded.locator(TIP)).to_be_visible()
    assert _marks(loaded, "tip") == [{"color": "green", "text": "enough words to select"}]
    loaded.keyboard.press("Escape")
    assert [h["text"] for h in loaded.evaluate(STORED)] == ["enough words to select"]


def test_copies_get_no_minimap_dots(loaded: Page):
    _make_in_paper(loaded, "green")
    _pin_section(loaded)
    loaded.wait_for_timeout(300)
    marks = loaded.evaluate(
        "() => [...document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark')].map((m) => m.dataset.mark)"
    )
    assert marks.count("green") == 1
    assert loaded.locator(f"{PIN} [data-minimap-mark]").count() == 0


STATE_GOAL = ".proof-rail.open .rail-state .rail-goal-body [data-hl-copy]"


@pytest.fixture
def state(page: Page, interactive_server: str) -> Page:
    from .conftest import RSM_READY

    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(f"{interactive_server}/sidebar_state_nested.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.reload()
    page.wait_for_function(RSM_READY, timeout=10_000)
    return page


def _open_state(page: Page) -> None:
    page.evaluate(
        "() => { const s = document.getElementById('lp-10-2');"
        " s.scrollIntoView({block: 'center'}); s.click(); }"
    )
    page.click('.rail-strip-btn[data-view="state"]')
    expect(page.locator(STATE_GOAL)).to_be_visible(timeout=5_000)
    page.mouse.move(0, 0)


def test_the_state_view_shows_highlights_and_takes_changes(state: Page):
    # The State view of step 10.2 shows the claim of step 10 as its goal.
    state.evaluate(SELECT, ["#lp-10", "ten uses", "#lp-10", "ten uses"])
    expect(_row(state)).to_be_visible()
    state.locator('.rsm-hl-row button[aria-label="Highlight green"]').click()
    _open_state(state)
    goal_mark = state.locator(f"{STATE_GOAL} mark.rsm-hl")
    expect(goal_mark).to_have_count(1)
    assert goal_mark.get_attribute("data-color") == "green"

    scroll = state.evaluate("() => scrollY")
    goal_mark.click()
    expect(_row(state)).to_be_visible()
    assert state.evaluate("() => scrollY") == scroll
    state.locator('.rsm-hl-row button[aria-label="Highlight blue"]').click()
    expect(state.locator("#lp-10 mark.rsm-hl").first).to_have_attribute("data-color", "blue")

    state.evaluate(SELECT_IN, [STATE_GOAL, "Step"])
    state.keyboard.press("m")
    expect(state.locator("#lp-10 mark.rsm-hl", has_text="Step")).to_have_count(1)
    assert state.evaluate("() => scrollY") == scroll


def test_the_words_of_a_highlight_change_in_the_state_view(state: Page):
    state.evaluate(SELECT, ["#lp-10", "ten uses", "#lp-10", "ten uses"])
    expect(_row(state)).to_be_visible()
    state.locator('.rsm-hl-row button[aria-label="Highlight green"]').click()
    _open_state(state)
    state.locator(f"{STATE_GOAL} mark.rsm-hl").first.click()
    expect(_row(state)).to_be_visible()
    assert state.evaluate(SELECTED) == "ten uses"
    state.evaluate(
        """(goal) => {
        const root = document.querySelector(goal);
        const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
        let n; while ((n = w.nextNode())) if (n.textContent.includes('ten uses')) break;
        const i = n.textContent.indexOf('ten uses');
        getSelection().setBaseAndExtent(n, i, n, i + 7);
    }""",
        STATE_GOAL,
    )
    state.wait_for_timeout(200)
    expect(state.locator(f"{STATE_GOAL} mark.rsm-hl")).to_have_text("ten use")
    expect(state.locator("#lp-10 mark.rsm-hl")).to_have_text("ten use")
    state.keyboard.press("Escape")
    expect(_row(state)).to_be_hidden()
