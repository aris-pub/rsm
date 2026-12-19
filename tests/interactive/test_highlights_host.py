"""Highlights that a host page stores (rsm/static/highlights.js).

Studio puts a paper's HTML into an element of its own page and stores each
reader's highlights itself. Studio passes the highlights to onload as
`highlights`, a list in the format that RSM saves: an id (a string), a color,
two points (`start` and `end`, each a block's source position and an offset)
and the highlighted text. With that option RSM draws the given highlights and
never reads or writes the page's highlights in localStorage.

After each highlight that a reader makes, recolors, moves to other words or
removes, RSM fires the event `rsm:highlight` on main. It bubbles, and its
detail is `{ action, highlight }`: action is "create", "recolor", "move" or
"remove", and highlight is a copy of the whole highlight after the change
(before it, for a removal). A move fires once, when the row closes, and only
if the words changed. The host saves that one change.

A given highlight whose text no longer matches the paper is not drawn, and RSM
never deletes it: no event fires for it, so the host keeps it.

The host page here does what Studio does: it mounts the paper's body into an
element and calls onload with the options.
"""

import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from rsm.app import _parse_html_to_structured

pytestmark = pytest.mark.interactive

SRC = """\
# Host Highlights

## Results
  {:label: sec-results}

:paragraph: {:label: par-top} The opening paragraph sits at the top of the page.

:paragraph: {:label: par-one} The term $(-1)^n x^{n+1}$ equals $0$ here, as shown in :ref:sec-more::.

:paragraph: {:label: par-four} Another paragraph with enough words to select a phrase in it.

## More
  {:label: sec-more}

:paragraph: {:label: par-five} A last paragraph to close the paper.
"""

HOST = """<!DOCTYPE html>
<html>
<head>
{head}
</head>
<body>
<div id="mount"></div>
<script type="module">
  const { onload } = await import("./static/onload.js");
  window.__events = [];
  document.addEventListener("rsm:highlight", (ev) => {
    window.__events.push(JSON.parse(JSON.stringify(ev.detail)));
    if (window.__spoil) ev.detail.highlight.color = "purple";
  });
  window.__mounts = 0;
  window.__body = await (await fetch("body.html")).text();
  window.__mount = async (options) => {
    const mount = document.getElementById("mount");
    mount.innerHTML = window.__body;
    await onload(mount, options);
    window.__mounts += 1;
  };
  const given = new URLSearchParams(location.search).get("given");
  await window.__mount(given === null ? {} : { highlights: JSON.parse(given) });
</script>
</body>
</html>
"""

SELECT = """([sel, text]) => {
  const el = document.querySelector(sel);
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    if (n.parentElement.closest('.hr-info-zone, .stepnum-runin, .rsm-hl-row')) continue;
    const i = n.textContent.indexOf(text);
    if (i >= 0) {
      const r = document.createRange();
      r.setStart(n, i);
      r.setEnd(n, i + text.length);
      getSelection().removeAllRanges();
      getSelection().addRange(r);
      return;
    }
  }
  throw new Error('no ' + text + ' in ' + sel);
}"""

STORE_KEYS = (
    """() => Object.keys(localStorage).filter((k) => k.startsWith('rsm-highlights:'))"""
)


@pytest.fixture
def host_url(folder_build, tmp_path: Path) -> str:
    url = folder_build(name="page", source=SRC)
    parts = _parse_html_to_structured((tmp_path / "page.html").read_text())
    head = re.sub(r'<script type="module">.*?</script>', "", parts["head"], flags=re.S)
    head = re.sub(r'<script src="static/prepaint\.js"[^>]*></script>', "", head)
    (tmp_path / "body.html").write_text(parts["body"])
    (tmp_path / "host.html").write_text(HOST.replace("{head}", head))
    return url.replace("page.html", "host.html")


def _open(page: Page, host_url: str, given: list | None) -> Page:
    page.set_viewport_size({"width": 1280, "height": 900})
    query = "" if given is None else "?given=" + json.dumps(given).replace("#", "%23")
    page.goto(host_url + query)
    _mounted(page, 1)
    return page


def _mounted(page: Page, n: int) -> None:
    page.wait_for_function(f"() => window.__mounts === {n}", timeout=20_000)
    page.wait_for_function(
        "() => document.querySelectorAll('#mount mjx-container').length >= 2",
        timeout=20_000,
    )


def _remount(page: Page, given: list | None) -> None:
    n = page.evaluate("() => window.__mounts")
    page.evaluate(
        "(given) => window.__mount(given === null ? {} : { highlights: given })", given
    )
    _mounted(page, n + 1)


def _marks(page: Page) -> list[dict]:
    return page.evaluate(
        """() => [...document.querySelectorAll('main mark.rsm-hl')]
        .filter((m) => !m.closest('.proof-rail, .tooltipster-base'))
        .map((m) => ({ id: m.dataset.hlId, color: m.dataset.color, text: m.textContent }))"""
    )


def _events(page: Page) -> list[dict]:
    return page.evaluate("() => window.__events")


def _select(page: Page, sel: str, text: str) -> None:
    page.evaluate(SELECT, [sel, text])


def _row(page: Page):
    return page.locator(".rsm-hl-row")


def _make(page: Page, color: str, sel: str, text: str) -> None:
    _select(page, sel, text)
    expect(_row(page)).to_be_visible()
    page.locator(f'.rsm-hl-row button[aria-label="Highlight {color}"]').click()
    expect(_row(page)).to_be_hidden()


def _click_mark(page: Page, hl_id: str) -> None:
    page.locator(f'main mark.rsm-hl[data-hl-id="{hl_id}"]').first.click()
    expect(_row(page)).to_be_visible()


def _made(page: Page, host_url: str, sel: str, text: str, color: str = "green") -> dict:
    """A highlight in RSM's format, made by a reader on a plain host page."""
    _open(page, host_url, [])
    _make(page, color, sel, text)
    return _events(page)[-1]["highlight"]


@pytest.fixture
def saved(page: Page, host_url: str) -> dict:
    return _made(page, host_url, "#par-four", "enough words")


# ---------------------------------------------------------------------------
# Given highlights


def test_given_highlights_are_drawn(page: Page, host_url: str, saved: dict):
    _open(page, host_url, [saved])
    marks = _marks(page)
    assert {m["id"] for m in marks} == {saved["id"]}
    assert {m["color"] for m in marks} == {"green"}
    assert "".join(m["text"] for m in marks) == "enough words"


def test_given_highlights_get_dots_on_the_minimap(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    expect(page.locator('main mark.rsm-hl[data-minimap-mark="green"]')).to_have_count(1)


def test_an_empty_list_draws_no_highlights(page: Page, host_url: str):
    _open(page, host_url, [])
    assert _marks(page) == []


def test_invalid_entries_are_skipped(page: Page, host_url: str, saved: dict):
    bad = [
        {**saved, "id": 7},
        {**saved, "id": "x-color", "color": "orange"},
        {**saved, "id": "x-start", "start": None},
        {
            **saved,
            "id": "x-src",
            "start": {**saved["start"], "src": int(saved["start"]["src"])},
        },
        {
            **saved,
            "id": "x-offset",
            "end": {**saved["end"], "offset": str(saved["end"]["offset"])},
        },
        {"id": "x-empty"},
        None,
    ]
    _open(page, host_url, bad + [saved])
    assert {m["id"] for m in _marks(page)} == {saved["id"]}


def test_a_new_mount_replaces_the_given_highlights(
    page: Page, host_url: str, saved: dict
):
    other = _made(page, host_url, "#par-top", "opening paragraph", "blue")
    _open(page, host_url, [saved])
    _remount(page, [other])
    assert {m["id"] for m in _marks(page)} == {other["id"]}


def test_the_given_list_is_not_changed(page: Page, host_url: str, saved: dict):
    _open(page, host_url, [])
    got = page.evaluate(
        """async (saved) => {
        const given = [saved];
        const before = JSON.stringify(given);
        const n = window.__mounts;
        const mount = document.getElementById('mount');
        mount.innerHTML = window.__body;
        const { onload } = await import('./static/onload.js');
        await onload(mount, { highlights: given });
        const id = saved.id;
        document.querySelector(`main mark.rsm-hl[data-hl-id="${id}"]`).click();
        await new Promise((r) => setTimeout(r, 300));
        document.querySelector('.rsm-hl-row button[aria-label="Highlight pink"]').click();
        await new Promise((r) => setTimeout(r, 100));
        return { before, after: JSON.stringify(given) };
    }""",
        saved,
    )
    assert got["before"] == got["after"]


# ---------------------------------------------------------------------------
# localStorage


def test_given_highlights_ignore_localStorage(page: Page, host_url: str, saved: dict):
    other = _made(page, host_url, "#par-top", "opening paragraph", "blue")
    page.evaluate(
        "(h) => localStorage.setItem('rsm-highlights:' + location.pathname, JSON.stringify([h]))",
        other,
    )
    _remount(page, [saved])
    assert {m["id"] for m in _marks(page)} == {saved["id"]}


def test_changes_never_write_localStorage(page: Page, host_url: str, saved: dict):
    _open(page, host_url, [saved])
    page.evaluate("() => localStorage.clear()")
    _make(page, "blue", "#par-top", "opening paragraph")
    made = _events(page)[-1]["highlight"]["id"]
    _click_mark(page, made)
    page.locator('.rsm-hl-row button[aria-label="Highlight pink"]').click()
    _click_mark(page, saved["id"])
    page.locator('.rsm-hl-row button[aria-label="Remove highlight"]').click()
    assert page.evaluate(STORE_KEYS) == []


def test_a_mismatched_highlight_never_writes_localStorage(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [])
    page.evaluate("() => localStorage.clear()")
    _remount(page, [{**saved, "text": "words that are not there"}])
    assert page.evaluate(STORE_KEYS) == []


def test_a_plain_mount_still_uses_localStorage(page: Page, host_url: str):
    _open(page, host_url, None)
    _make(page, "blue", "#par-top", "opening paragraph")
    stored = page.evaluate(
        "() => JSON.parse(localStorage.getItem('rsm-highlights:' + location.pathname) || '[]')"
    )
    assert [h["text"] for h in stored] == ["opening paragraph"]
    _remount(page, None)
    assert "".join(m["text"] for m in _marks(page)) == "opening paragraph"


# ---------------------------------------------------------------------------
# Events


def test_making_a_highlight_fires_one_create_event(page: Page, host_url: str):
    _open(page, host_url, [])
    _make(page, "green", "#par-four", "enough words")
    events = _events(page)
    assert [e["action"] for e in events] == ["create"]
    h = events[0]["highlight"]
    assert h["color"] == "green"
    assert h["text"] == "enough words"
    assert isinstance(h["id"], str) and h["id"]
    assert isinstance(h["created"], int)
    for point in (h["start"], h["end"]):
        assert set(point) == {"src", "offset"}
    assert {m["id"] for m in _marks(page)} == {h["id"]}


def test_the_event_bubbles_from_main(page: Page, host_url: str):
    _open(page, host_url, [])
    page.evaluate(
        """() => {
        window.__targets = [];
        document.addEventListener('rsm:highlight', (ev) => {
            window.__targets.push(ev.target.matches('main.manuscriptwrapper'));
        });
    }"""
    )
    _make(page, "green", "#par-four", "enough words")
    assert page.evaluate("() => window.__targets") == [True]


def test_key_m_fires_a_create_event(page: Page, host_url: str):
    _open(page, host_url, [])
    _select(page, "#par-top", "opening paragraph")
    page.keyboard.press("m")
    events = _events(page)
    assert [e["action"] for e in events] == ["create"]
    assert events[0]["highlight"]["text"] == "opening paragraph"
    assert events[0]["highlight"]["color"] == "yellow"


def test_a_created_highlight_comes_back_when_given(page: Page, host_url: str):
    _open(page, host_url, [])
    _make(page, "pink", "#par-one", "equals")
    h = _events(page)[-1]["highlight"]
    _remount(page, [h])
    marks = _marks(page)
    assert {m["id"] for m in marks} == {h["id"]}
    assert "".join(m["text"] for m in marks) == "equals"
    assert {m["color"] for m in marks} == {"pink"}


def test_a_highlight_with_a_formula_comes_back_when_given(page: Page, host_url: str):
    _open(page, host_url, [])
    _select(page, "#par-one", "equals")
    page.evaluate(
        """() => {
        const r = getSelection().getRangeAt(0);
        r.setStartBefore(document.querySelector('#par-one span.math'));
        getSelection().removeAllRanges(); getSelection().addRange(r);
    }"""
    )
    page.keyboard.press("m")
    h = _events(page)[-1]["highlight"]
    assert h["text"].startswith("$") and h["text"].endswith("equals")
    _remount(page, [h])
    n = page.evaluate(
        f"""() => document.querySelectorAll('#par-one mark.rsm-hl[data-hl-id="{h["id"]}"] span.math').length"""
    )
    assert n == 1


def test_recoloring_fires_one_recolor_event(page: Page, host_url: str, saved: dict):
    _open(page, host_url, [saved])
    _click_mark(page, saved["id"])
    page.locator('.rsm-hl-row button[aria-label="Highlight pink"]').click()
    events = _events(page)
    assert [e["action"] for e in events] == ["recolor"]
    assert events[0]["highlight"] == {**saved, "color": "pink"}
    assert {m["color"] for m in _marks(page)} == {"pink"}


def test_removing_fires_one_remove_event(page: Page, host_url: str, saved: dict):
    _open(page, host_url, [saved])
    _click_mark(page, saved["id"])
    page.locator('.rsm-hl-row button[aria-label="Remove highlight"]').click()
    events = _events(page)
    assert [e["action"] for e in events] == ["remove"]
    assert events[0]["highlight"] == saved
    assert _marks(page) == []


def test_key_m_on_a_highlight_fires_a_remove_event(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    _select(page, "#par-four", "enough words")
    page.keyboard.press("m")
    events = _events(page)
    assert [e["action"] for e in events] == ["remove"]
    assert events[0]["highlight"]["id"] == saved["id"]


def test_key_m_with_the_row_open_fires_a_remove_event(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    _click_mark(page, saved["id"])
    page.keyboard.press("m")
    assert [e["action"] for e in _events(page)] == ["remove"]


EXTEND = """(text) => {
  const el = document.querySelector('#par-four');
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const i = n.textContent.indexOf(text);
    if (i >= 0) { getSelection().extend(n, i + text.length); return; }
  }
  throw new Error('no ' + text);
}"""


def _move(page: Page, saved: dict) -> None:
    _click_mark(page, saved["id"])
    page.evaluate(EXTEND, "select")
    page.wait_for_function(
        "() => [...document.querySelectorAll('main mark.rsm-hl')].map((m) => m.textContent).join('') === 'enough words to select'"
    )


def test_changing_the_words_fires_one_move_event_when_the_row_closes(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    page.evaluate("() => localStorage.clear()")
    _move(page, saved)
    assert _events(page) == []
    page.keyboard.press("Escape")
    events = _events(page)
    assert [e["action"] for e in events] == ["move"]
    h = events[0]["highlight"]
    assert h["text"] == "enough words to select"
    assert h["id"] == saved["id"] and h["color"] == saved["color"]
    assert h["created"] == saved["created"]
    assert h["start"] == saved["start"]
    assert h["end"]["src"] == saved["end"]["src"]
    assert h["end"]["offset"] == saved["end"]["offset"] + len(" to select")
    assert page.evaluate(STORE_KEYS) == []


def test_a_moved_highlight_comes_back_when_given(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    _move(page, saved)
    page.keyboard.press("Escape")
    moved = _events(page)[-1]["highlight"]
    _remount(page, [moved])
    assert "".join(m["text"] for m in _marks(page)) == "enough words to select"


def test_a_color_after_a_move_fires_move_then_recolor(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    _move(page, saved)
    page.locator('.rsm-hl-row button[aria-label="Highlight pink"]').click()
    events = _events(page)
    assert [e["action"] for e in events] == ["move", "recolor"]
    assert events[0]["highlight"]["color"] == "green"
    assert events[1]["highlight"]["color"] == "pink"
    assert events[1]["highlight"]["text"] == "enough words to select"


def test_the_trash_after_a_move_fires_only_remove(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    _move(page, saved)
    page.locator('.rsm-hl-row button[aria-label="Remove highlight"]').click()
    assert [e["action"] for e in _events(page)] == ["remove"]


def test_closing_the_row_without_a_change_fires_no_event(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    _click_mark(page, saved["id"])
    page.keyboard.press("Escape")
    expect(_row(page)).to_be_hidden()
    assert _events(page) == []


def test_a_new_selection_elsewhere_fires_move_when_the_words_changed(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    _move(page, saved)
    _select(page, "#par-top", "opening paragraph")
    expect(page.locator('.rsm-hl-row button[aria-label="Remove highlight"]')).to_be_hidden()
    events = _events(page)
    assert [e["action"] for e in events] == ["move"]
    assert events[0]["highlight"]["text"] == "enough words to select"


def test_a_new_selection_elsewhere_without_a_change_fires_nothing(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [saved])
    _click_mark(page, saved["id"])
    _select(page, "#par-top", "opening paragraph")
    expect(page.locator('.rsm-hl-row button[aria-label="Remove highlight"]')).to_be_hidden()
    expect(_row(page)).to_be_visible()
    assert _events(page) == []


def test_drawing_fires_no_events(page: Page, host_url: str, saved: dict):
    _open(page, host_url, [saved])
    _remount(page, [saved])
    assert _events(page) == []


def test_a_listener_cannot_change_the_highlight(page: Page, host_url: str):
    _open(page, host_url, [])
    page.evaluate("() => { window.__spoil = true; }")
    _make(page, "green", "#par-four", "enough words")
    h = _events(page)[-1]["highlight"]
    assert {m["color"] for m in _marks(page)} == {"green"}
    _click_mark(page, h["id"])
    expect(
        page.locator('.rsm-hl-row button[aria-label="Highlight green"]')
    ).to_have_attribute("aria-pressed", "true")


# ---------------------------------------------------------------------------
# Highlights whose text does not match


def test_a_mismatched_highlight_is_not_drawn(page: Page, host_url: str, saved: dict):
    _open(page, host_url, [{**saved, "text": "words that are not there"}])
    assert _marks(page) == []


def test_a_mismatched_highlight_is_never_removed(
    page: Page, host_url: str, saved: dict
):
    wrong = {**saved, "id": "wrong", "text": "words that are not there"}
    _open(page, host_url, [wrong, saved])
    assert {m["id"] for m in _marks(page)} == {saved["id"]}
    _make(page, "blue", "#par-top", "opening paragraph")
    _click_mark(page, saved["id"])
    page.locator('.rsm-hl-row button[aria-label="Remove highlight"]').click()
    removed = [e["highlight"]["id"] for e in _events(page) if e["action"] == "remove"]
    assert removed == [saved["id"]]


def test_a_highlight_whose_block_is_gone_is_never_removed(
    page: Page, host_url: str, saved: dict
):
    gone = {**saved, "id": "gone", "start": {"src": "999999", "offset": 0}}
    _open(page, host_url, [gone])
    assert _marks(page) == []
    _make(page, "blue", "#par-top", "opening paragraph")
    assert [e["action"] for e in _events(page)] == ["create"]


def test_a_mismatched_highlight_shows_when_its_text_matches_again(
    page: Page, host_url: str, saved: dict
):
    _open(page, host_url, [{**saved, "text": "words that are not there"}])
    assert _marks(page) == []
    page.evaluate(
        "() => { window.__body = window.__body.replaceAll('enough words', 'plenty words'); }"
    )
    _remount(page, [{**saved, "text": "plenty words"}])
    assert "".join(m["text"] for m in _marks(page)) == "plenty words"


# ---------------------------------------------------------------------------
# Copies: reference tooltips

TIP = ".tooltipster-base:visible"


def _open_tooltip(page: Page) -> None:
    ref = page.locator('#par-one a.reference[href="#sec-more"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    expect(page.locator(TIP)).to_be_visible(timeout=3000)
    expect(page.locator(f"{TIP} >> text=last paragraph")).to_be_visible()


def _tip_marks(page: Page) -> list[dict]:
    return page.evaluate(
        """() => [...document.querySelectorAll('.tooltipster-base mark.rsm-hl')]
        .filter((m) => m.closest('.tooltipster-base').getClientRects().length)
        .map((m) => ({ id: m.dataset.hlId, color: m.dataset.color, text: m.textContent }))"""
    )


def test_a_tooltip_shows_the_given_highlights(page: Page, host_url: str):
    h = _made(page, host_url, "#par-five", "last paragraph", "blue")
    _open(page, host_url, [h])
    _open_tooltip(page)
    marks = _tip_marks(page)
    assert {m["id"] for m in marks} == {h["id"]}
    assert "".join(m["text"] for m in marks) == "last paragraph"


def test_a_highlight_made_in_a_tooltip_fires_one_create_event(
    page: Page, host_url: str
):
    _open(page, host_url, [])
    _open_tooltip(page)
    page.evaluate(
        """() => {
        const tip = [...document.querySelectorAll('.tooltipster-base')]
            .filter((el) => el.getClientRects().length).pop();
        const walker = document.createTreeWalker(tip, NodeFilter.SHOW_TEXT);
        let n;
        while ((n = walker.nextNode())) {
            const i = n.textContent.indexOf('last paragraph');
            if (i < 0) continue;
            const r = document.createRange();
            r.setStart(n, i); r.setEnd(n, i + 'last paragraph'.length);
            getSelection().removeAllRanges(); getSelection().addRange(r);
            return;
        }
    }"""
    )
    expect(_row(page)).to_be_visible()
    page.locator('.rsm-hl-row button[aria-label="Highlight pink"]').click()
    events = _events(page)
    assert [e["action"] for e in events] == ["create"]
    assert events[0]["highlight"]["text"] == "last paragraph"
    assert "".join(m["text"] for m in _marks(page)) == "last paragraph"
