"""Reader highlights on desktop (rsm/static/highlights.js).

Selecting text shows a row of five colors above the selection. A color makes
a highlight, and the key m makes one in the last color used. Clicking a
highlight shows the row again with its color ringed and a trash can that removes
it, and m on a highlight removes it. Clicking a highlight also selects its
words, and the highlight follows changes to the selection until the row
closes. Highlights are saved in localStorage for
the page and come back on the next visit. A highlight whose text is gone after
a rebuild is deleted. Where two highlights overlap, the newer one covers the
overlap. A formula that the selection touches is highlighted whole. Each
highlight gets a dot on the minimap.
"""

import json
import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

COLORS = ["yellow", "green", "blue", "pink", "purple"]

SRC = """\
# Highlight Demo

## Results
  {:label: sec-results}

:paragraph: {:label: par-top} The opening paragraph sits at the top of the page.

:paragraph: {:label: par-one} The term $(-1)^n x^{n+1}$ equals $0$ here, as shown in :ref:sec-more::.

:paragraph: {:label: par-two} We have

$$ {:label: eq-main}
a^2 + b^2 = c^2
$$

:paragraph: {:label: par-three} and so the claim holds for every triangle.

## More
  {:label: sec-more}

:paragraph: {:label: par-four} Another paragraph with enough words to select a phrase in it.
"""

SELECT = """([startSel, startText, endSel, endText]) => {
  const point = (sel, text, atEnd) => {
    const el = document.querySelector(sel);
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      if (n.parentElement.closest('.hr-info-zone, .stepnum-runin, .rsm-hl-row')) continue;
      const i = n.textContent.indexOf(text);
      if (i >= 0) return [n, atEnd ? i + text.length : i];
    }
    throw new Error('no ' + text + ' in ' + sel);
  };
  const r = document.createRange();
  r.setStart(...point(startSel, startText, false));
  r.setEnd(...point(endSel, endText, true));
  getSelection().removeAllRanges();
  getSelection().addRange(r);
}"""

STORED = "() => JSON.parse(localStorage.getItem('rsm-highlights:' + location.pathname) || '[]')"

# Moves the end of the page's selection that is not its anchor to the start
# (or the end, when atEnd) of the text in the last visible element that
# matches rootSel, as Shift+click or a phone's selection handle does.
EXTEND = """([rootSel, text, atEnd]) => {
  const roots = [...document.querySelectorAll(rootSel)].filter((el) => el.getClientRects().length);
  const root = roots[roots.length - 1];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    if (n.parentElement.closest('.hr-info-zone, .stepnum-runin, .rsm-hl-row')) continue;
    const i = n.textContent.indexOf(text);
    if (i >= 0) {
      getSelection().extend(n, atEnd ? i + text.length : i);
      return;
    }
  }
  throw new Error('no ' + text + ' in ' + rootSel);
}"""

SELECTED = "() => getSelection().toString().replace(/\\s+/g, ' ').trim()"


@pytest.fixture
def url(folder_build) -> str:
    return folder_build(name="hl", source=SRC)


def _load(page: Page, url: str) -> None:
    page.goto(url)
    page.wait_for_function("() => window.__rsmShown === true", timeout=20_000)
    page.wait_for_function(
        "() => document.querySelectorAll('mjx-container').length >= 3", timeout=20_000
    )


@pytest.fixture
def loaded(page: Page, url: str) -> Page:
    page.set_viewport_size({"width": 1280, "height": 900})
    _load(page, url)
    return page


def _select(page: Page, start_sel, start_text, end_sel=None, end_text=None) -> None:
    page.evaluate(
        SELECT, [start_sel, start_text, end_sel or start_sel, end_text or start_text]
    )


def _row(page: Page):
    return page.locator(".rsm-hl-row")


def _swatch(page: Page, color: str):
    return page.locator(f'.rsm-hl-row button[aria-label="Highlight {color}"]')


def _make(page: Page, color: str, *sel) -> None:
    _select(page, *sel)
    expect(_row(page)).to_be_visible()
    _swatch(page, color).click()
    expect(_row(page)).to_be_hidden()


def _marks(page: Page) -> list[dict]:
    return page.evaluate(
        """() => [...document.querySelectorAll('main mark.rsm-hl')]
        .filter((m) => !m.closest('.proof-rail, .tooltipster-base'))
        .map((m) => ({ id: m.dataset.hlId, color: m.dataset.color, text: m.textContent }))"""
    )


def _highlighted_text(page: Page, hl_id: str) -> str:
    return "".join(m["text"] for m in _marks(page) if m["id"] == hl_id)


def test_selection_shows_the_row_above_it(loaded: Page):
    _select(loaded, "#par-four", "enough words")
    row = _row(loaded)
    expect(row).to_be_visible()
    expect(row.locator(".rsm-hl-swatch")).to_have_count(5)
    expect(row.locator('button[aria-label="Remove highlight"]')).to_be_hidden()
    for c in COLORS:
        expect(_swatch(loaded, c)).to_be_visible()
    sel_top = loaded.evaluate("() => getSelection().getRangeAt(0).getBoundingClientRect().top")
    box = row.bounding_box()
    assert box["y"] + box["height"] <= sel_top


def test_row_goes_below_when_there_is_no_room_above(loaded: Page):
    # Room below the paper, so that the paragraph can scroll to the top.
    loaded.add_style_tag(content="main.manuscriptwrapper { padding-bottom: 2000px; }")
    loaded.evaluate("() => document.getElementById('par-four').scrollIntoView({block: 'start'})")
    _select(loaded, "#par-four", "Another")
    row = _row(loaded)
    expect(row).to_be_visible()
    sel_bottom = loaded.evaluate(
        "() => getSelection().getRangeAt(0).getBoundingClientRect().bottom"
    )
    assert row.bounding_box()["y"] >= sel_bottom


def test_a_color_makes_a_highlight(loaded: Page):
    _make(loaded, "green", "#par-four", "enough words")
    marks = _marks(loaded)
    assert {m["color"] for m in marks} == {"green"}
    assert "".join(m["text"] for m in marks) == "enough words"
    assert loaded.evaluate("() => getSelection().isCollapsed")


def test_highlights_come_back_on_the_next_visit(loaded: Page, url: str):
    _make(loaded, "blue", "#par-four", "enough words")
    stored = loaded.evaluate(STORED)
    assert len(stored) == 1
    assert stored[0]["color"] == "blue"
    assert stored[0]["text"] == "enough words"
    _load(loaded, url)
    marks = _marks(loaded)
    assert "".join(m["text"] for m in marks) == "enough words"
    assert marks[0]["color"] == "blue"


def test_key_m_uses_the_last_color(loaded: Page):
    _make(loaded, "pink", "#par-four", "enough")
    _select(loaded, "#par-top", "opening paragraph")
    loaded.keyboard.press("m")
    marks = [m for m in _marks(loaded) if m["text"] == "opening paragraph"]
    assert marks and marks[0]["color"] == "pink"
    expect(_row(loaded)).to_be_hidden()


def test_key_m_without_a_color_used_yet_is_yellow(loaded: Page):
    _select(loaded, "#par-top", "opening paragraph")
    loaded.keyboard.press("m")
    assert [m["color"] for m in _marks(loaded)] == ["yellow"]


def test_a_formula_touched_by_the_selection_is_taken_whole(loaded: Page):
    loaded.evaluate(
        """() => {
        const maths = document.querySelectorAll('#par-one span.math');
        const r = document.createRange();
        r.setStart(maths[0].querySelector('mjx-container'), 0);
        const t = [...document.querySelectorAll('#par-one .hr-content-zone p')][0];
        const walker = document.createTreeWalker(t, NodeFilter.SHOW_TEXT);
        let n; while ((n = walker.nextNode())) if (n.textContent.includes('equals')) break;
        r.setEnd(n, n.textContent.indexOf('equals') + 6);
        getSelection().removeAllRanges(); getSelection().addRange(r);
    }"""
    )
    loaded.keyboard.press("m")
    inside = loaded.evaluate(
        "() => [...document.querySelectorAll('#par-one mark.rsm-hl span.math')].length"
    )
    assert inside == 1
    assert loaded.evaluate(STORED)[0]["text"] == "$(-1)^n x^{n+1}$ equals"


def test_a_highlight_across_blocks_takes_in_the_equation(loaded: Page, url: str):
    _select(loaded, "#par-two", "We have", "#par-three", "the claim")
    loaded.keyboard.press("m")
    expect(loaded.locator(".mathblock[data-hl-color='yellow']")).to_have_count(1)
    bg = loaded.evaluate(
        """() => getComputedStyle(document.querySelector(
            ".mathblock[data-hl-color] mjx-container mjx-math")).backgroundColor"""
    )
    assert bg not in ("rgba(0, 0, 0, 0)", "transparent")
    texts = "".join(m["text"] for m in _marks(loaded))
    assert "We have" in texts and "and so the claim" in texts
    _load(loaded, url)
    expect(loaded.locator(".mathblock[data-hl-color='yellow']")).to_have_count(1)


def test_clicking_a_highlight_shows_its_color_ringed_and_a_trash_can(loaded: Page):
    _make(loaded, "blue", "#par-four", "enough words")
    loaded.locator("main mark.rsm-hl").first.click()
    row = _row(loaded)
    expect(row).to_be_visible()
    expect(_swatch(loaded, "blue")).to_have_attribute("aria-pressed", "true")
    expect(_swatch(loaded, "green")).to_have_attribute("aria-pressed", "false")
    remove = row.locator('button[aria-label="Remove highlight"]')
    expect(remove).to_be_visible()
    # Leo read the old thin cross as "close this row"; the button deletes, so
    # it shows Tabler's trash icon (the lid is the line M4 7l16 0).
    paths = remove.locator("svg path").evaluate_all("ps => ps.map(p => p.getAttribute('d'))")
    assert "M4 7l16 0" in paths


def test_another_color_recolors_the_highlight(loaded: Page, url: str):
    _make(loaded, "blue", "#par-four", "enough words")
    loaded.locator("main mark.rsm-hl").first.click()
    _swatch(loaded, "purple").click()
    expect(_row(loaded)).to_be_hidden()
    assert {m["color"] for m in _marks(loaded)} == {"purple"}
    _load(loaded, url)
    assert {m["color"] for m in _marks(loaded)} == {"purple"}


def test_the_trash_can_removes_the_highlight(loaded: Page, url: str):
    _make(loaded, "blue", "#par-four", "enough words")
    loaded.locator("main mark.rsm-hl").first.click()
    _row(loaded).locator('button[aria-label="Remove highlight"]').click()
    assert _marks(loaded) == []
    assert loaded.evaluate(STORED) == []
    _load(loaded, url)
    assert _marks(loaded) == []


def test_key_m_on_a_highlight_removes_it(loaded: Page):
    _make(loaded, "green", "#par-four", "enough words")
    _select(loaded, "#par-four", "words")
    loaded.keyboard.press("m")
    assert _marks(loaded) == []


def test_key_m_with_the_row_of_a_highlight_open_removes_it(loaded: Page):
    _make(loaded, "green", "#par-four", "enough words")
    loaded.locator("main mark.rsm-hl").first.click()
    expect(_row(loaded)).to_be_visible()
    loaded.keyboard.press("m")
    assert _marks(loaded) == []
    expect(_row(loaded)).to_be_hidden()


def test_escape_closes_the_row(loaded: Page):
    _select(loaded, "#par-four", "enough words")
    expect(_row(loaded)).to_be_visible()
    loaded.keyboard.press("Escape")
    expect(_row(loaded)).to_be_hidden()
    _make(loaded, "green", "#par-four", "enough words")
    loaded.locator("main mark.rsm-hl").first.click()
    expect(_row(loaded)).to_be_visible()
    loaded.keyboard.press("Escape")
    expect(_row(loaded)).to_be_hidden()


def test_clicking_elsewhere_closes_the_row_of_a_highlight(loaded: Page):
    _make(loaded, "green", "#par-four", "enough words")
    loaded.locator("main mark.rsm-hl").first.click()
    expect(_row(loaded)).to_be_visible()
    loaded.locator("#par-top").click()
    expect(_row(loaded)).to_be_hidden()


def test_the_newer_highlight_covers_an_overlap(loaded: Page):
    _make(loaded, "blue", "#par-four", "Another paragraph with")
    _make(loaded, "pink", "#par-four", "with", "#par-four", "enough")
    top = loaded.evaluate(
        """() => {
        const marks = [...document.querySelectorAll('#par-four mark.rsm-hl')];
        const inner = marks.filter((m) => m.textContent === 'with' && m.dataset.color === 'pink');
        return inner.length && !inner[0].querySelector('mark') ? inner[0].dataset.color : null;
    }"""
    )
    assert top == "pink"
    loaded.locator("#par-four mark.rsm-hl[data-color='pink']").first.click()
    expect(_swatch(loaded, "pink")).to_have_attribute("aria-pressed", "true")


def test_a_link_inside_a_highlight_still_works(loaded: Page):
    loaded.evaluate(
        """() => {
        const link = document.querySelector('#par-one a.reference');
        const p = link.closest('p');
        const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
        let n; while ((n = walker.nextNode())) if (n.textContent.includes('as shown')) break;
        const r = document.createRange();
        r.setStart(n, n.textContent.indexOf('as shown'));
        r.setEndAfter(link);
        getSelection().removeAllRanges(); getSelection().addRange(r);
    }"""
    )
    loaded.keyboard.press("m")
    expect(loaded.locator("#par-one a.reference mark.rsm-hl, #par-one mark.rsm-hl a.reference")).not_to_have_count(0)
    loaded.locator("#par-one a.reference").first.click()
    loaded.wait_for_function("() => location.hash === '#sec-more'")
    expect(_row(loaded)).to_be_hidden()


def test_a_highlight_whose_text_is_gone_is_deleted(loaded: Page, url: str):
    _make(loaded, "green", "#par-four", "enough words")
    loaded.evaluate(
        """() => {
        const key = 'rsm-highlights:' + location.pathname;
        const list = JSON.parse(localStorage.getItem(key));
        list[0].text = 'words that the author removed';
        localStorage.setItem(key, JSON.stringify(list));
    }"""
    )
    _load(loaded, url)
    assert _marks(loaded) == []
    assert loaded.evaluate(STORED) == []


def test_each_highlight_gets_one_dot_on_the_minimap(loaded: Page):
    _make(loaded, "green", "#par-top", "opening paragraph")
    _make(loaded, "purple", "#par-two", "We have", "#par-three", "the claim")
    loaded.wait_for_function(
        "() => document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark').length === 2"
    )
    marks = loaded.evaluate(
        "() => [...document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark')].map((m) => m.dataset.mark)"
    )
    assert sorted(marks) == ["green", "purple"]


def test_tab_reaches_the_swatches_and_arrows_move_between_them(loaded: Page):
    _select(loaded, "#par-four", "enough words")
    expect(_row(loaded)).to_be_visible()
    loaded.keyboard.press("Tab")
    expect(_swatch(loaded, "yellow")).to_be_focused()
    loaded.keyboard.press("ArrowRight")
    expect(_swatch(loaded, "green")).to_be_focused()
    loaded.keyboard.press("Enter")
    assert {m["color"] for m in _marks(loaded)} == {"green"}


def test_stored_highlights_are_valid_json_records(loaded: Page):
    _make(loaded, "yellow", "#par-four", "enough words")
    rec = loaded.evaluate(STORED)[0]
    assert set(rec) >= {"id", "color", "start", "end", "text", "created"}
    assert set(rec["start"]) == {"src", "offset"}
    assert re.fullmatch(r"\d+", str(rec["start"]["src"]))
    json.dumps(rec)


# ---------------------------------------------------------------------------
# Changing a highlight's words
#
# Clicking a highlight selects its words with the browser's selection. The
# reader changes the selection with Shift+click or Shift and the arrow keys,
# and the highlight follows it. The highlight is saved when the row closes.


def _edit(page: Page, color: str = "green") -> str:
    """Makes a highlight on "enough words", clicks it and returns its id."""
    _make(page, color, "#par-four", "enough words")
    hl_id = _marks(page)[0]["id"]
    page.locator("main mark.rsm-hl").first.click()
    expect(_row(page)).to_be_visible()
    return hl_id


def _stored_text(page: Page) -> list[str]:
    return [h["text"] for h in page.evaluate(STORED)]


def _selection_gone(page: Page) -> bool:
    return page.evaluate("() => getSelection().isCollapsed")


def test_clicking_a_highlight_selects_its_words(loaded: Page):
    _edit(loaded)
    assert loaded.evaluate(SELECTED) == "enough words"
    expect(_swatch(loaded, "green")).to_have_attribute("aria-pressed", "true")


def test_the_highlight_follows_the_selection(loaded: Page):
    hl_id = _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_function(
        "() => [...document.querySelectorAll('main mark.rsm-hl')].map((m) => m.textContent).join('') === 'enough words to select'"
    )
    assert _highlighted_text(loaded, hl_id) == "enough words to select"
    assert loaded.evaluate(SELECTED) == "enough words to select"
    expect(_row(loaded)).to_be_visible()


def test_the_highlight_can_shrink(loaded: Page):
    hl_id = _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "enough", True])
    loaded.wait_for_function(
        "() => [...document.querySelectorAll('main mark.rsm-hl')].map((m) => m.textContent).join('') === 'enough'"
    )
    assert _highlighted_text(loaded, hl_id) == "enough"


def test_shift_click_moves_the_highlight(loaded: Page):
    hl_id = _edit(loaded)
    box = loaded.evaluate(
        """() => {
        const p = document.querySelector('#par-four');
        const w = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
        let n; while ((n = w.nextNode())) if (n.textContent.includes('select')) break;
        const i = n.textContent.indexOf('select');
        const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 6);
        const b = r.getBoundingClientRect();
        return { x: b.right - 1, y: b.top + b.height / 2 };
    }"""
    )
    loaded.keyboard.down("Shift")
    loaded.mouse.click(box["x"], box["y"])
    loaded.keyboard.up("Shift")
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id).startswith("enough words to sel")
    expect(_row(loaded)).to_be_visible()
    loaded.keyboard.press("Escape")
    assert _stored_text(loaded)[0].startswith("enough words to sel")


def test_shift_and_the_arrow_keys_move_the_highlight(loaded: Page):
    hl_id = _edit(loaded)
    for _ in range(3):
        loaded.keyboard.press("Shift+ArrowRight")
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id) == "enough words to"
    for _ in range(9):
        loaded.keyboard.press("Shift+ArrowLeft")
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id) == "enough"


def test_the_change_is_saved_when_the_row_closes(loaded: Page, url: str):
    _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    assert _stored_text(loaded) == ["enough words"]
    loaded.keyboard.press("Escape")
    expect(_row(loaded)).to_be_hidden()
    assert _stored_text(loaded) == ["enough words to select"]
    assert _selection_gone(loaded)
    _load(loaded, url)
    assert "".join(m["text"] for m in _marks(loaded)) == "enough words to select"


def test_clicking_elsewhere_ends_the_change(loaded: Page):
    _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    loaded.locator("#par-top").click()
    expect(_row(loaded)).to_be_hidden()
    assert _stored_text(loaded) == ["enough words to select"]
    assert _selection_gone(loaded)


def test_a_color_ends_the_change_and_recolors(loaded: Page):
    _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    _swatch(loaded, "pink").click()
    expect(_row(loaded)).to_be_hidden()
    stored = loaded.evaluate(STORED)
    assert [(h["text"], h["color"]) for h in stored] == [("enough words to select", "pink")]
    assert {m["color"] for m in _marks(loaded)} == {"pink"}
    assert _selection_gone(loaded)


def test_the_trash_can_removes_a_changed_highlight(loaded: Page):
    _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    _row(loaded).locator('button[aria-label="Remove highlight"]').click()
    assert _marks(loaded) == []
    assert loaded.evaluate(STORED) == []
    assert _selection_gone(loaded)


def test_key_m_removes_a_changed_highlight(loaded: Page):
    _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    loaded.keyboard.press("m")
    assert _marks(loaded) == []
    assert loaded.evaluate(STORED) == []
    expect(_row(loaded)).to_be_hidden()


def test_an_empty_selection_keeps_the_last_words(loaded: Page):
    hl_id = _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    loaded.evaluate("() => getSelection().collapseToEnd()")
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id) == "enough words to select"
    loaded.evaluate("() => getSelection().removeAllRanges()")
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id) == "enough words to select"
    loaded.keyboard.press("Escape")
    assert _stored_text(loaded) == ["enough words to select"]


def test_a_selection_outside_the_paper_keeps_the_last_words(loaded: Page):
    hl_id = _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    loaded.evaluate(
        """() => {
        const div = document.createElement('div');
        div.id = 'outside';
        div.textContent = 'Words outside the paper.';
        document.body.appendChild(div);
        getSelection().extend(div.firstChild, 5);
    }"""
    )
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id) == "enough words to select"
    loaded.evaluate(
        """() => {
        const input = document.createElement('input');
        input.value = 'typed words';
        document.body.appendChild(input);
        input.focus();
        input.select();
    }"""
    )
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id) == "enough words to select"
    loaded.keyboard.press("Escape")
    assert _stored_text(loaded) == ["enough words to select"]


def test_a_highlight_can_grow_over_another(loaded: Page):
    _make(loaded, "blue", "#par-four", "Another paragraph")
    _make(loaded, "pink", "#par-four", "enough words")
    loaded.locator("#par-four mark.rsm-hl[data-color='pink']").first.click()
    expect(_swatch(loaded, "pink")).to_have_attribute("aria-pressed", "true")
    loaded.evaluate(
        """() => {
        const s = getSelection();
        const r = s.getRangeAt(0);
        s.setBaseAndExtent(r.endContainer, r.endOffset, r.startContainer, r.startOffset);
    }"""
    )
    loaded.evaluate(EXTEND, ["#par-four", "paragraph", False])
    loaded.keyboard.press("Escape")
    stored = {h["color"]: h["text"] for h in loaded.evaluate(STORED)}
    assert stored == {"blue": "Another paragraph", "pink": "paragraph with enough words"}


def test_a_key_right_after_a_change_saves_the_change(loaded: Page):
    # Chrome runs input before the selectionchange task, so Escape can arrive
    # before the page has seen the last change of the selection. Here the key
    # is sent in the same task as the change.
    _edit(loaded)
    loaded.evaluate(
        f"""() => {{
        ({EXTEND})(['#par-four', 'select', true]);
        document.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Escape', bubbles: true }}));
    }}"""
    )
    expect(_row(loaded)).to_be_hidden()
    assert _stored_text(loaded) == ["enough words to select"]


def test_clicking_another_highlight_ends_the_change(loaded: Page):
    _make(loaded, "blue", "#par-top", "opening paragraph")
    _make(loaded, "pink", "#par-four", "enough words")
    loaded.locator("#par-four mark.rsm-hl").first.click()
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    loaded.locator("#par-top mark.rsm-hl").first.click()
    expect(_swatch(loaded, "blue")).to_have_attribute("aria-pressed", "true")
    assert loaded.evaluate(SELECTED) == "opening paragraph"
    stored = {h["color"]: h["text"] for h in loaded.evaluate(STORED)}
    assert stored == {"blue": "opening paragraph", "pink": "enough words to select"}


def test_moving_one_end_past_the_other_still_moves_the_highlight(loaded: Page):
    hl_id = _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "Another", False])
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id) == "Another paragraph with "
    expect(_row(loaded).locator('button[aria-label="Remove highlight"]')).to_be_visible()


def test_a_new_selection_elsewhere_ends_the_change(loaded: Page):
    hl_id = _edit(loaded)
    loaded.evaluate(EXTEND, ["#par-four", "select", True])
    loaded.wait_for_timeout(200)
    _select(loaded, "#par-top", "opening paragraph")
    expect(_row(loaded).locator('button[aria-label="Remove highlight"]')).to_be_hidden()
    expect(_row(loaded)).to_be_visible()
    expect(_swatch(loaded, "green")).to_have_attribute("aria-pressed", "false")
    assert _highlighted_text(loaded, hl_id) == "enough words to select"
    assert _stored_text(loaded) == ["enough words to select"]
    assert loaded.evaluate(SELECTED) == "opening paragraph"
    _swatch(loaded, "blue").click()
    stored = {h["color"]: h["text"] for h in loaded.evaluate(STORED)}
    assert stored == {"green": "enough words to select", "blue": "opening paragraph"}


def test_a_mouse_drag_elsewhere_ends_the_change(loaded: Page):
    hl_id = _edit(loaded)
    loaded.keyboard.press("Shift+ArrowRight")
    loaded.wait_for_timeout(200)
    assert _highlighted_text(loaded, hl_id) == "enough words "
    box = loaded.evaluate(
        """() => {
        const p = document.querySelector('#par-top');
        const w = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
        let n; while ((n = w.nextNode())) if (n.textContent.includes('opening paragraph')) break;
        const i = n.textContent.indexOf('opening paragraph');
        const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 17);
        const b = r.getBoundingClientRect();
        return { x0: b.left + 1, x1: b.right - 1, y: b.top + b.height / 2 };
    }"""
    )
    loaded.mouse.move(box["x0"], box["y"])
    loaded.mouse.down()
    loaded.mouse.move(box["x1"], box["y"], steps=5)
    loaded.mouse.up()
    expect(_row(loaded).locator('button[aria-label="Remove highlight"]')).to_be_hidden()
    expect(_row(loaded)).to_be_visible()
    assert _highlighted_text(loaded, hl_id) == "enough words "
    assert loaded.evaluate(SELECTED).startswith("opening paragrap")


BAND = "() => [...document.querySelectorAll('main .hr:focus, main .hr.active')].map((el) => el.id || el.className)"

# The middle of a word in the paper, for a click or a tap there.
WORD_AT = """([sel, word]) => {
  const el = document.querySelector(sel);
  const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let n; while ((n = w.nextNode())) if (n.textContent.includes(word)) break;
  const i = n.textContent.indexOf(word);
  const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + word.length);
  const b = r.getBoundingClientRect();
  return { x: b.left + b.width / 2, y: b.top + b.height / 2 };
}"""


def test_clicking_a_highlight_gives_its_block_no_focus_band(loaded: Page):
    _make(loaded, "green", "#par-four", "enough words")
    loaded.locator("main mark.rsm-hl").first.click()
    expect(_row(loaded)).to_be_visible()
    assert loaded.evaluate(BAND) == []


def test_clicking_plain_text_in_the_block_still_gives_the_band(loaded: Page):
    _make(loaded, "green", "#par-four", "enough words")
    at = loaded.evaluate(WORD_AT, ["#par-four", "phrase"])
    loaded.mouse.click(at["x"], at["y"])
    assert loaded.evaluate(BAND) == ["par-four"]


def test_no_highlights_when_the_build_turns_them_off(page: Page, folder_build):
    page.set_viewport_size({"width": 1280, "height": 900})
    url = folder_build(name="off", source=SRC, highlights=False)
    _load(page, url)
    _select(page, "#par-four", "enough words")
    page.wait_for_timeout(400)
    expect(_row(page)).to_have_count(0)
    page.keyboard.press("m")
    assert _marks(page) == []
