"""Captions and code boxes inside a theorem, proof, sub-proof or step start where
the text starts, at every width (rsm-7ynx). Blocks outside them do not move.

The box of a nested block does not scroll sideways when its content fits
(rsm-1yvj).
"""

import pytest
from playwright.sync_api import Page

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"

# Each place in the fixture, with the first words of a paragraph in it.
PLACES = {
    "thm": "Theorem text",
    "prf": "Proof text",
    "pf": "Sub-proof text",
    "deep": "Deep text",
}
TOP = {"top": "Top text"}

# The blocks with a caption. "par" is a code block inside a paragraph.
CAPTIONED = ["fig", "tab", "code", "vid", "html", "par"]
CODE = ["code", "par"]

# The elements that scroll sideways, in a block, its caption and its own children.
SCROLL = """(id) => {
  const el = document.getElementById(id);
  const block = el.closest('figure, .table-wrapper');
  return [block, ...block.children].filter((e) => e.clientWidth && getComputedStyle(e).overflowX !== 'visible')
    .map((e) => [e.className || e.tagName, e.scrollWidth - e.clientWidth])
    .filter(([, extra]) => extra > 0);
}"""

# The left edges of the text of a place, and of the captions and code boxes in it.
EDGES = """([place, start, kinds]) => {
  const x = (el) => el.getBoundingClientRect().left;
  const text = [...document.querySelectorAll('.manuscript .paragraph')]
    .find((p) => p.textContent.trim().startsWith(start));
  const out = {text: x(text.querySelector(':scope > .hr-content-zone'))};
  const margin = getComputedStyle(document.querySelector('main.manuscriptwrapper'))
    .getPropertyValue('--rsm-margin-on').trim() === '1';
  for (const kind of kinds) {
    const el = document.getElementById(place + '-' + kind);
    const block = el.closest('figure, .table-wrapper');
    const cap = block.querySelector(':scope > figcaption');
    const content = cap.querySelector(':scope > .hr-content-zone');
    out[kind] = {
      cap: x(content),
      margin,
      code: kind === 'code' || kind === 'par' ? x(el.querySelector('pre')) : null,
    };
  }
  return out;
}"""


def _load(page: Page, server: str, width: int, name: str = "nested_blocks"):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{server}/{name}.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(300)


def _check_edges(edges: dict):
    text = edges["text"]
    for kind in CAPTIONED:
        if not edges[kind]["margin"]:
            assert edges[kind]["cap"] == pytest.approx(text, abs=0.5), (kind, edges)
    for kind in CODE:
        assert edges[kind]["code"] == pytest.approx(text, abs=0.5), (kind, edges)


@pytest.mark.parametrize("place,start", PLACES.items(), ids=PLACES.keys())
@pytest.mark.parametrize("width", [1400, 1281, 1280, 1024, 700, 375])
def test_caption_and_code_start_at_the_text(
    page: Page, interactive_server: str, width: int, place: str, start: str
):
    _load(page, interactive_server, width)
    _check_edges(page.evaluate(EDGES, [place, start, CAPTIONED]))


@pytest.mark.parametrize("width", [1400, 700])
def test_captions_are_in_the_margin_on_a_wide_page_only(
    page: Page, interactive_server: str, width: int
):
    _load(page, interactive_server, width)
    edges = page.evaluate(EDGES, ["thm", PLACES["thm"], CAPTIONED])
    assert {edges[k]["margin"] for k in CAPTIONED} == {width == 1400}


@pytest.mark.parametrize("width", [1400, 1281, 1280, 1024, 700, 375])
def test_top_level_blocks_start_at_the_text(
    page: Page, interactive_server: str, width: int
):
    _load(page, interactive_server, width)
    edges = page.evaluate(EDGES, ["top", TOP["top"], CAPTIONED])
    _check_edges(edges)


NOTE_EDGES = """() => {
  const x = (el) => el.getBoundingClientRect().left;
  const fig = document.getElementById('note-par');
  return {
    text: x(fig.closest('.note').querySelector('p')),
    cap: x(fig.querySelector(':scope > figcaption > .hr-content-zone')),
    code: x(fig.querySelector('pre')),
    margin: getComputedStyle(document.querySelector('main.manuscriptwrapper'))
      .getPropertyValue('--rsm-margin-on').trim() === '1',
  };
}"""


@pytest.mark.parametrize("width", [1400, 1280, 1024, 700, 375])
def test_code_in_a_note_starts_at_the_text(
    page: Page, interactive_server: str, width: int
):
    _load(page, interactive_server, width)
    edges = page.evaluate(NOTE_EDGES)
    assert edges["code"] == pytest.approx(edges["text"], abs=0.5), edges
    if not edges["margin"]:
        assert edges["cap"] == pytest.approx(edges["text"], abs=0.5), edges


@pytest.mark.parametrize(
    "place,start", [*TOP.items(), *PLACES.items()], ids=[*TOP, *PLACES]
)
def test_touch(browser, interactive_server: str, place: str, start: str):
    ctx = browser.new_context(
        has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
    )
    pg = ctx.new_page()
    pg.goto(f"{interactive_server}/nested_blocks.html")
    pg.wait_for_function(RSM_READY, timeout=10_000)
    pg.wait_for_timeout(300)
    _check_edges(pg.evaluate(EDGES, [place, start, CAPTIONED]))
    ctx.close()


@pytest.mark.parametrize("place", [*TOP, *PLACES])
@pytest.mark.parametrize("width", [1400, 1024, 700, 375])
def test_block_that_fits_does_not_scroll(
    page: Page, interactive_server: str, width: int, place: str
):
    _load(page, interactive_server, width)
    scrolls = {kind: page.evaluate(SCROLL, f"{place}-{kind}") for kind in CAPTIONED}
    assert not {k: v for k, v in scrolls.items() if v}


@pytest.mark.parametrize("width", [1400, 1024, 700, 375])
def test_too_wide_html_figure_still_scrolls(
    page: Page, interactive_server: str, width: int
):
    _load(page, interactive_server, width)
    reach = page.evaluate(
        """() => {
          const fig = document.getElementById('thm-wide');
          const box = [fig, ...fig.querySelectorAll('*')].find((el) => {
            el.scrollLeft = 1e6;
            return el.scrollLeft > 0;
          });
          const wide = fig.querySelector('div[style*="2500px"]');
          return box && box.getBoundingClientRect().right - wide.getBoundingClientRect().right;
        }"""
    )
    assert reach is not None
    assert reach >= -1


# Code blocks in list items, outside and inside a remark, with the item whose
# text they follow.
LISTS = ["ul-item", "ul-sub", "ol-item", "ol-sub", "tul-item", "tul-sub"]

LIST_EDGES = """(id) => {
  const x = (el) => el.getBoundingClientRect().left;
  const fig = document.getElementById(id);
  const item = fig.parentElement;
  const range = document.createRange();
  range.selectNodeContents(item.firstChild);
  const cap = fig.querySelector(':scope > figcaption');
  return {
    text: range.getBoundingClientRect().left,
    code: x(fig.querySelector('pre')),
    cap: x(cap.querySelector(':scope > .hr-content-zone')),
    dots: x(cap.querySelector(':scope > .hr-border-zone .hr-border-dots')),
    margin: getComputedStyle(document.querySelector('main.manuscriptwrapper'))
      .getPropertyValue('--rsm-margin-on').trim() === '1',
  };
}"""


def _check_list(page: Page):
    edges = {i: page.evaluate(LIST_EDGES, i) for i in LISTS}
    for i, e in edges.items():
        assert e["code"] == pytest.approx(e["text"], abs=0.5), (i, e)
        if not e["margin"]:
            assert e["cap"] == pytest.approx(e["text"], abs=0.5), (i, e)
    # The dots of a caption in a list item are as far left of the text outside
    # a remark as inside one.
    gap = {i: e["text"] - e["dots"] for i, e in edges.items()}
    for i in LISTS[:4]:
        assert gap[i] == pytest.approx(gap["tul" + i[2:]], abs=0.5), gap


@pytest.mark.parametrize("width", [1400, 1024, 700, 375])
def test_code_in_a_list_item_starts_at_the_text(
    page: Page, interactive_server: str, width: int
):
    _load(page, interactive_server, width)
    _check_list(page)


def test_code_in_a_list_item_on_touch(browser, interactive_server: str):
    ctx = browser.new_context(
        has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
    )
    pg = ctx.new_page()
    pg.goto(f"{interactive_server}/nested_blocks.html")
    pg.wait_for_function(RSM_READY, timeout=10_000)
    pg.wait_for_timeout(300)
    _check_list(pg)
    ctx.close()
