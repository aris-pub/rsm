"""The numbered boxes of the Contents card, the :toc: block and the Proof card
(rsm-5j6f).

List, Graph and Map show the same sections, each with a small box that has its
number. The box is filled for a top-level section and outlined for the others.
Looks are covered by tests/visual/test_contents_views.py, the places of the
boxes by tests/test_toc_layout.py, and the rest of the Map by
tests/interactive/test_map_view.py. The fixture (fixtures/contents_views.rsm)
is a short paper with three levels of sections, math in titles, a section with
no number and a proof with substeps.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from rsm.app import _parse_html_to_structured

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

DESKTOP = {"width": 1440, "height": 900}
SHORT = {"width": 1440, "height": 420}
PHONE = {"width": 390, "height": 844}
URL = "/contents_views.html"
FIXTURE = Path(__file__).parent / "fixtures" / "contents_views.rsm"

PANEL = ".proof-rail .rail-doc-map"
LIST = f"{PANEL} ul.contents a"
GRAPH = f"{PANEL} .toc-tree"
NODE = f"{GRAPH} a.toc-node"
ROW = ".rsm-map-row"
VIEWS = {"list": LIST, "tree": NODE, "map": ROW}
TIP = ".tooltipster-base"

NUMBERS = "1 2 2.1 2.2 2.2.1 3 3.1 3.2 4 4.1 4.2 5".split()


def _load(page: Page, url: str, size: dict = DESKTOP) -> None:
    page.set_viewport_size(size)
    page.emulate_media(reduced_motion="reduce")
    page.goto(url)
    page.wait_for_function(RSM_READY, timeout=10_000)


def _is_phone(page: Page) -> bool:
    return page.evaluate(
        "() => document.documentElement.classList.contains('rail-phone')"
    )


def _open(page: Page, view: str) -> None:
    """Open the Contents card and choose List, Graph or Map."""
    name = "document" if _is_phone(page) else "contents"
    if not page.locator(".proof-rail.open").count():
        page.click(f'.rail-strip-btn[data-view="{name}"]')
        page.wait_for_selector(".proof-rail.open")
    page.click(f'.rail-toc-switch .toc-switch-btn[data-toc-view="{view}"]')
    page.wait_for_selector(VIEWS[view] + " .toc-num", state="visible")
    page.wait_for_timeout(300)


def _boxes(page: Page, selector: str) -> dict[str, dict]:
    """What each box of a view looks like, by its number."""
    return page.evaluate(
        """(selector) => {
        const colour = (name) => {
            const probe = document.createElement('span');
            probe.style.color = `var(${name})`;
            document.querySelector('.manuscriptwrapper').appendChild(probe);
            const c = getComputedStyle(probe).color;
            probe.remove();
            return c;
        };
        const names = {};
        for (const n of ['--link-default', '--surface-page', '--text-body', '--text-subtle',
                         '--gray-300', '--border-primary', '--border-action', '--surface-hint',
                         '--yellow-600'])
            (names[colour(n)] ??= []).push(n);
        const out = {};
        for (const a of document.querySelectorAll(selector)) {
            const box = a.querySelector('.toc-num');
            if (!box) continue;
            const r = box.getBoundingClientRect();
            const s = getComputedStyle(box);
            out[box.textContent.trim()] = {
                left: r.left, right: r.right, top: r.top, bottom: r.bottom, height: r.height,
                x: r.left + r.width / 2, y: r.top + r.height / 2,
                bg: names[s.backgroundColor] || [s.backgroundColor],
                fg: names[s.color] || [s.color],
                border: names[s.borderTopColor] || [s.borderTopColor],
                style: s.borderTopStyle,
            };
        }
        return out;
    }""",
        selector,
    )


def _chunk(page: Page) -> float:
    return 3 * page.evaluate(
        "() => parseFloat(getComputedStyle(document.documentElement).fontSize)"
    )


def _check_filled(box: dict) -> None:
    assert "--link-default" in box["bg"], box
    assert "--surface-page" in box["fg"], box


def _check_outlined(box: dict) -> None:
    assert "--surface-page" in box["bg"], box
    assert "--link-default" in box["fg"], box
    assert "--gray-300" in box["border"], box


def _check_muted(box: dict) -> None:
    assert "--surface-page" in box["bg"], box
    assert "--text-subtle" in box["fg"], box
    assert "--border-primary" in box["border"], box


# ---------------------------------------------------------------------------
# The boxes


@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_every_numbered_section_has_a_box_in_all_three_views(
    page: Page, interactive_server: str, size
):
    _load(page, interactive_server + URL, size)
    chunk = _chunk(page)
    for view, height in (("list", 5 / 12), ("tree", 5 / 12), ("map", 1 / 3)):
        _open(page, view)
        page.mouse.move(size["width"] - 5, 5)
        boxes = _boxes(page, VIEWS[view])
        assert sorted(boxes) == sorted(NUMBERS), view
        for number, box in boxes.items():
            assert abs(box["height"] - height * chunk) < 0.6, (view, number)
            (_check_outlined if "." in number else _check_filled)(box)


def test_the_list_is_one_column_of_boxes_with_names(
    page: Page, interactive_server: str
):
    _load(page, interactive_server + URL)
    _open(page, "list")
    rows = page.evaluate(
        """(sel) => [...document.querySelectorAll(sel)].map((a) => {
            const num = a.querySelector('.toc-num');
            const name = a.querySelector('.toc-title');
            const s = getComputedStyle(name);
            return { left: num && num.getBoundingClientRect().left,
                     name: name.getBoundingClientRect().left,
                     lines: name.getBoundingClientRect().height / parseFloat(s.lineHeight),
                     weight: s.fontWeight, colour: s.color,
                     text: getComputedStyle(document.body).color };
        })""",
        LIST,
    )
    assert len(rows) == len(NUMBERS) + 1
    assert len({r["left"] for r in rows if r["left"] is not None}) == 1
    # The section with no number has no box, and its name is in line.
    assert rows[-1]["left"] is None
    assert len({round(r["name"]) for r in rows}) == 1
    assert max(r["lines"] for r in rows) <= 2.01
    top = [r["weight"] for r, n in zip(rows, NUMBERS, strict=False) if "." not in n]
    sub = [r["weight"] for r, n in zip(rows, NUMBERS, strict=False) if "." in n]
    assert set(top) == {"600"} and set(sub) == {"400"}


@pytest.mark.parametrize("view", ["list", "map"])
def test_math_in_a_title_is_drawn_as_math(
    page: Page, interactive_server: str, view
):
    _load(page, interactive_server + URL)
    _open(page, view)
    math = page.locator(f'{VIEWS[view]}[href="#sec-bound"] mjx-container')
    expect(math).to_have_count(1)
    assert math.bounding_box()["width"] > 4
    # Copies have no ids, so that the ids of the page stay unique.
    assert page.locator(f"{VIEWS[view]} [id]").count() == 0


def test_the_map_keeps_the_dash_of_a_figure_and_of_a_section_with_no_number(
    page: Page, interactive_server: str
):
    _load(page, interactive_server + URL)
    _open(page, "map")
    rows = page.evaluate(
        """() => [...document.querySelectorAll('.rsm-map-row')].map((a) => ({
            text: a.textContent.trim(), box: !!a.querySelector('.toc-num'),
            dash: getComputedStyle(a, '::before').display !== 'none',
            left: a.querySelector('.toc-num')?.getBoundingClientRect().left,
            line: a.closest('.rsm-map-col').getBoundingClientRect().left
                + parseFloat(getComputedStyle(a.closest('.rsm-map-col'), '::before').left),
        }))"""
    )
    for r in rows:
        assert r["box"] != r["dash"], r
    assert [r["text"] for r in rows if r["dash"]] == ["Figure 2.1", "Acknowledgements"]
    # The boxes are on the column's line.
    for r in rows:
        if r["box"]:
            assert r["left"] < r["line"] < r["left"] + 12, r


def test_the_graph_is_drawn_in_layers(page: Page, interactive_server: str):
    _load(page, interactive_server + URL)
    _open(page, "tree")
    chunk = _chunk(page)
    boxes = _boxes(page, NODE)
    rows = {round((b["y"] - boxes["1"]["y"]) / chunk, 2) for b in boxes.values()}
    assert rows == set(range(len(rows))), "the rows are one chunk apart"
    for above, below in (("2", "2.1"), ("2.1", "2.2"), ("3.1", "3.2"), ("3.2", "4.2")):
        assert boxes[above]["y"] < boxes[below]["y"], (above, below)
    panel = page.locator(PANEL).bounding_box()
    for number, b in boxes.items():
        assert b["left"] >= panel["x"], number
        assert b["right"] <= panel["x"] + panel["width"], number
        for other, o in boxes.items():
            apart = (
                b["right"] < o["left"] or o["right"] < b["left"]
                or b["bottom"] < o["top"] or o["bottom"] < b["top"]
            )
            assert other == number or apart, (number, other)
    # Each line starts and ends in the middle of its boxes.
    ends = page.evaluate(
        """(sel) => [...document.querySelectorAll(sel + ' .toc-edge')].map((p) => {
            const m = p.getScreenCTM();
            const at = (t) => p.getPointAtLength(t).matrixTransform(m);
            const box = (i) => {
                const r = p.closest('.toc-tree').querySelector(`[data-idx="${i}"] .toc-num`)
                    .getBoundingClientRect();
                return [r.left + r.width / 2, r.top + r.height / 2];
            };
            const [a, b] = [at(0), at(p.getTotalLength())];
            const [f, t] = [box(p.dataset.from), box(p.dataset.to)];
            const off = (q, c) => Math.hypot(q.x - c[0], q.y - c[1]);
            return Math.min(off(a, t) + off(b, f), off(a, f) + off(b, t));
        })""",
        GRAPH,
    )
    assert ends and max(ends) < 2, ends


SMALL = """# Small

{config}:toc: {{
  :view: tree
}}
::

## One
  {{:label: s-one}}

:theorem: {{:label: thm}} A claim. ::

:proof: {{:label: prf}}

  :step: {{:label: st-1}} The first step. ::

  :step: {{:label: st-2}} The second step uses :ref:st-1::. ::

::

## Two
  {{:label: s-two}}

{two}
"""

# The middle of each box and of the element around the drawing, and the width of
# a chunk.
_PLACES = """([graph, around]) => {
    const middle = (e) => { const r = e.getBoundingClientRect(); return r.left + r.width / 2; };
    const g = [...document.querySelectorAll(graph)].find((e) => e.getClientRects().length);
    return { boxes: [...g.querySelectorAll('.toc-num')].map(middle),
             tops: [...g.querySelectorAll('.toc-num')].map((n) => n.getBoundingClientRect().top),
             middle: middle(document.querySelector(around)),
             chunk: 3 * parseFloat(getComputedStyle(document.documentElement).fontSize) };
}"""


@pytest.mark.parametrize("theme", ["braiid", "book"])
@pytest.mark.parametrize("size", [{"width": 1920, "height": 1000}, PHONE], ids=["wide", "phone"])
@pytest.mark.parametrize("refs", [True, False], ids=["one-column", "one-row"])
def test_a_small_graph_is_in_the_middle_with_its_boxes_near_each_other(
    page: Page, folder_build, theme, size, refs
):
    config = ":config: {\n  :theme: book\n}\n::\n\n" if theme == "book" else ""
    two = "It uses :ref:s-one::." if refs else "No reference."
    _load(page, folder_build(source=SMALL.format(config=config, two=two), sidebar=True), size)
    if theme == "book":
        page.locator("nav.toc .toc-graph-toggle").scroll_into_view_if_needed()
    places = []
    if theme == "braiid":
        # Book places the graph beside the list.
        places.append(page.evaluate(_PLACES, ["nav.toc .toc-tree", "nav.toc .toc-head"]))
    _open(page, "tree")
    places.append(page.evaluate(_PLACES, [GRAPH, PANEL]))
    page.keyboard.press("Escape")
    _read_step(page, "st-2")
    if _is_phone(page):
        page.click('.rail-strip-btn[data-view="proof"]')
    else:
        page.click('.rail-strip-btn[data-view="steps"]')
    page.wait_for_selector(STEP, state="visible")
    steps = page.evaluate(_PLACES, [STEPS, ".proof-rail-item.shown .rail-map"])
    # The steps and the goal are one below the other.
    assert max(steps["boxes"]) - min(steps["boxes"]) < 1, steps
    places.append(steps)
    for p in places:
        # On a phone the text ends 4 px before the room for the graph does.
        assert abs((min(p["boxes"]) + max(p["boxes"])) / 2 - p["middle"]) < 2.5, p
        assert max(p["boxes"]) - min(p["boxes"]) < 1.1 * p["chunk"], p
        if len(set(map(round, p["tops"]))) == 1:
            assert max(p["boxes"]) - min(p["boxes"]) > 0.6 * p["chunk"], p


def test_a_graph_that_is_too_wide_scrolls_sideways_in_the_card(
    page: Page, folder_build
):
    # rsm-46yo: the labels of a row with many sections were on top of each other.
    source = "# Wide\n\n" + "".join(f"## Part {k}\n\nx\n\n" for k in range(1, 27))
    _load(page, folder_build(source=source, sidebar=True))
    _open(page, "tree")
    boxes = sorted(_boxes(page, NODE).values(), key=lambda b: b["x"])
    assert len(boxes) == 26
    for a, b in zip(boxes, boxes[1:], strict=False):
        assert a["right"] < b["left"]
    sizes = page.evaluate(
        """(sel) => { const p = document.querySelector(sel);
        return { panel: p.scrollWidth - p.clientWidth,
                 page: document.documentElement.scrollWidth - innerWidth }; }""",
        PANEL,
    )
    assert sizes["panel"] > 50
    assert sizes["page"] <= 0


def test_the_boxes_and_lines_are_right_without_scripts(
    browser: Browser, interactive_server: str
):
    ctx = browser.new_context(viewport=DESKTOP, java_script_enabled=False)
    page = ctx.new_page()
    page.goto(interactive_server + URL)
    toc = page.locator("nav.toc")
    expect(toc.locator("ul.contents .toc-num")).to_have_count(len(NUMBERS))
    box = toc.locator("ul.contents .toc-num").first.bounding_box()
    assert 18 < box["height"] < 22
    ctx.close()


# ---------------------------------------------------------------------------
# The sections on screen

ON_SCREEN = """() => {
    const all = [...document.querySelectorAll('.manuscript section')]
        .filter((s) => !s.classList.contains('level-1'));
    const top = (s) => s.getBoundingClientRect().top;
    return all.filter((s, k) => top(s) < innerHeight
            && (k + 1 < all.length ? top(all[k + 1]) : Infinity) > 0)
        .map((s) => '#' + s.id);
}"""


def _marked(page: Page, view: str) -> list[str]:
    sel = ".rsm-map-step.in-view .rsm-map-row.mm-section" if view == "map" else (
        VIEWS[view] + ".in-view"
    )
    return page.evaluate(
        "(sel) => [...document.querySelectorAll(sel)].map((a) => a.getAttribute('href'))",
        sel,
    )


def _read(page: Page, section: str) -> None:
    """Scroll the paper so that a section starts at the top of the window."""
    page.evaluate(
        "(id) => document.getElementById(id).scrollIntoView({ block: 'start', behavior: 'instant' })",
        section,
    )
    page.wait_for_timeout(200)


@pytest.mark.parametrize("view", ["list", "tree"])
def test_the_sections_on_screen_have_the_grey_box(
    page: Page, interactive_server: str, view
):
    _load(page, interactive_server + URL, SHORT)
    _open(page, view)
    seen = []
    for section in ("sec-prelim", "sec-statement", "sec-close"):
        _read(page, section)
        want = [h for h in page.evaluate(ON_SCREEN) if view == "list" or h != "#sec-thanks"]
        assert f"#{section}" in want
        assert _marked(page, view) == want
        seen.append(tuple(want))
    assert len(set(seen)) == 3


def test_no_section_is_marked_while_none_is_on_screen(
    page: Page, interactive_server: str
):
    _load(page, interactive_server + URL, SHORT)
    _open(page, "list")
    page.evaluate("() => scrollTo(0, 0)")
    page.wait_for_timeout(200)
    assert page.evaluate(ON_SCREEN) == []
    assert _marked(page, "list") == []


def _panel_scroll(page: Page) -> float:
    return page.evaluate("(sel) => document.querySelector(sel).scrollTop", PANEL)


def _box_is_shown(page: Page) -> bool:
    """Whether the grey box over the list's rows is inside the panel."""
    return page.evaluate(
        """([panel, rows]) => {
        const p = document.querySelector(panel).getBoundingClientRect();
        const marked = [...document.querySelectorAll(rows)].filter((a) => a.matches('.in-view'));
        return marked.length > 0 && marked.every((a) => {
            const r = a.getBoundingClientRect();
            return r.top >= p.top - 1 && r.bottom <= p.bottom + 1;
        });
    }""",
        [PANEL, LIST],
    )


def test_the_list_opens_on_the_sections_on_screen(page: Page, interactive_server: str):
    _load(page, interactive_server + URL, SHORT)
    _read(page, "sec-remarks")
    before = page.evaluate("() => scrollY")
    _open(page, "list")
    assert _panel_scroll(page) > 0
    assert _box_is_shown(page)
    assert page.evaluate("() => scrollY") == before, "the page does not move"


def test_the_list_follows_the_reader(page: Page, interactive_server: str):
    _load(page, interactive_server + URL, SHORT)
    _open(page, "list")
    for section in ("sec-close", "sec-intro", "sec-remarks", "sec-prelim"):
        page.mouse.move(1200, 200)
        page.mouse.wheel(0, 1)
        _read(page, section)
        at = page.evaluate("() => scrollY")
        page.wait_for_timeout(300)
        assert _box_is_shown(page), section
        assert page.evaluate("() => scrollY") == at, "only the panel scrolls"


def test_the_list_stays_where_the_reader_scrolls_it(
    page: Page, interactive_server: str
):
    _load(page, interactive_server + URL, SHORT)
    _read(page, "sec-intro")
    _open(page, "list")
    box = page.locator(PANEL).bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.wheel(0, 2000)
    page.wait_for_timeout(300)
    at = _panel_scroll(page)
    assert at > 0
    # At the end of the list the wheel does not go on to scroll the page.
    y = page.evaluate("() => scrollY")
    page.mouse.wheel(0, 500)
    page.wait_for_timeout(300)
    assert page.evaluate("() => scrollY") == y
    # The paper still moves, as at the end of a long jump.
    _read(page, "sec-degrees")
    assert _panel_scroll(page) == at
    # Once the reader scrolls the paper again, the list follows again.
    page.mouse.move(1200, 200)
    page.mouse.wheel(0, 200)
    page.wait_for_timeout(500)
    assert _box_is_shown(page)


# ---------------------------------------------------------------------------
# The pointer on a box of the Graph


def _faded_lines(page: Page, graph: str) -> dict[str, bool]:
    return page.evaluate(
        """(sel) => Object.fromEntries([...document.querySelectorAll(sel + ' .toc-edge')]
            .map((p) => [p.dataset.from + '>' + p.dataset.to,
                         parseFloat(getComputedStyle(p).opacity) < 0.3]))""",
        graph,
    )


def test_the_pointer_on_a_box_lights_its_path(page: Page, interactive_server: str):
    _load(page, interactive_server + URL)
    _open(page, "tree")
    page.locator(f'{NODE}[href="#sec-common"]').hover()
    page.wait_for_timeout(400)
    boxes = _boxes(page, NODE)
    # 2.2 uses 2.1, and both are in 2.
    _check_filled(boxes["2"])
    _check_outlined(boxes["2.1"])
    assert "--surface-hint" in boxes["2.2"]["bg"]
    assert "--border-action" in boxes["2.2"]["border"]
    for number in set(NUMBERS) - {"2", "2.1", "2.2"}:
        _check_muted(boxes[number])
    faded = _faded_lines(page, GRAPH)
    lit = {line for line, off in faded.items() if not off}
    idx = NUMBERS.index
    assert lit == {f"{idx('2.1')}>{idx('2')}", f"{idx('2.2')}>{idx('2.1')}"}
    page.mouse.move(DESKTOP["width"] - 5, 5)
    page.wait_for_timeout(400)
    assert not any(_faded_lines(page, GRAPH).values())
    _check_filled(_boxes(page, NODE)["1"])


# ---------------------------------------------------------------------------
# Tooltips


def _tip(page: Page):
    page.wait_for_function(
        """() => { const t = document.querySelectorAll('.tooltipster-base');
        return t.length === 1 && getComputedStyle(t[0]).opacity === '1'; }""",
        timeout=5000,
    )
    return page.locator(TIP)


@pytest.mark.parametrize("size", [DESKTOP, {"width": 800, "height": 700}], ids=["wide", "small"])
def test_a_tooltip_opens_beside_the_panel(page: Page, interactive_server: str, size):
    _load(page, interactive_server + URL, size)
    for view in ("list", "tree", "map"):
        _open(page, view)
        link = page.locator(f'{VIEWS[view]}[href="#sec-common"]').first
        link.hover()
        tip = _tip(page)
        expect(tip).to_contain_text("a vertex with many neighbours")
        expect(tip.locator(".ref-pin")).to_be_visible()
        box, panel = tip.bounding_box(), page.locator(".proof-rail").bounding_box()
        gap = _chunk(page) / 6
        assert abs(box["x"] - (panel["x"] + panel["width"]) - gap) < 1, view
        assert box["x"] + box["width"] <= size["width"], view
        assert box["y"] >= 0 and box["y"] + box["height"] <= size["height"], view
        row = link.bounding_box()
        assert box["y"] <= row["y"] + row["height"] and box["y"] + box["height"] >= row["y"]
        page.mouse.move(size["width"] - 5, 5)
        expect(page.locator(TIP)).to_have_count(0)


def test_the_tooltip_of_a_reference_in_the_text_keeps_its_place(
    page: Page, interactive_server: str
):
    _load(page, interactive_server + URL)
    _open(page, "list")
    ref = page.locator('.manuscript p a.reference[href="#sec-bound"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    box, at = _tip(page).bounding_box(), ref.bounding_box()
    middle = at["x"] + at["width"] / 2
    assert box["x"] < middle < box["x"] + box["width"]


HOST = """<!DOCTYPE html>
<html>
<head>
{head}
<style>
  html, body { margin: 0; height: 100%; overflow: hidden; }
  #top { height: 40px; }
  #layout { display: flex; height: calc(100vh - 40px); }
  #panel { width: 300px; flex: none; }
  #frame { flex: 1; min-width: 0; display: flex; contain: layout; }
  #scroller { flex: 1; overflow-y: auto; }
  #mount { container: rsm-page / inline-size; }
</style>
</head>
<body>
<div id="top"></div>
<div id="layout">
  <div id="panel"></div>
  <div id="frame"><div id="scroller"><div id="mount"></div></div></div>
</div>
<script type="module">
  const { onload } = await import("./static/onload.js");
  const mount = document.getElementById("mount");
  mount.innerHTML = await (await fetch("paper.html")).text();
  await onload(mount, { scroller: document.getElementById("scroller") });
  window.__mounted = true;
</script>
</body>
</html>
"""


@pytest.fixture
def host(folder_build, tmp_path: Path) -> str:
    """The paper in an element of another page, as in Studio."""
    url = folder_build(
        name="paper",
        source=FIXTURE.read_text(),
        files=(FIXTURE.parent / "figure-light.png",),
        sidebar=True,
    )
    parts = _parse_html_to_structured((tmp_path / "paper.html").read_text())
    head = re.sub(r'<script type="module">.*?</script>', "", parts["head"], flags=re.S)
    (tmp_path / "paper.html").write_text(parts["body"])
    (tmp_path / "host.html").write_text(HOST.replace("{head}", head))
    return url.replace("paper.html", "host.html")


@pytest.mark.parametrize("width", [1600, 1100])
def test_a_tooltip_opens_beside_the_panel_in_a_host_page(page: Page, host: str, width):
    # The tooltip is in the host's body, outside the paper's container, so the
    # sidebar's variables have another value there.
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(host)
    page.wait_for_function("() => window.__mounted === true", timeout=15_000)
    for view in ("list", "tree", "map"):
        _open(page, view)
        page.locator(f'{VIEWS[view]}[href="#sec-common"]').first.hover()
        box, panel = _tip(page).bounding_box(), page.locator(".proof-rail").bounding_box()
        gap = _chunk(page) / 6
        assert abs(box["x"] - (panel["x"] + panel["width"]) - gap) < 1, view
        assert box["x"] + box["width"] <= width, view
        page.mouse.move(width - 5, 45)
        expect(page.locator(TIP)).to_have_count(0)


def test_the_list_follows_the_reader_in_a_host_page(page: Page, host: str):
    page.set_viewport_size({"width": 1440, "height": 460})
    page.goto(host)
    page.wait_for_function("() => window.__mounted === true", timeout=15_000)
    _read(page, "sec-remarks")
    at = page.evaluate("() => document.getElementById('scroller').scrollTop")
    _open(page, "list")
    assert "#sec-remarks" in _marked(page, "list")
    assert _box_is_shown(page)
    assert page.evaluate("() => document.getElementById('scroller').scrollTop") == at


@pytest.mark.parametrize("height", [800, 460])
@pytest.mark.parametrize("view", ["list", "map"])
def test_the_panel_ends_inside_the_paper_of_a_host_page(page: Page, host: str, view, height):
    # The paper starts below the top of the window, and the panel is placed
    # against the paper's frame, so its height has to count from there too.
    page.set_viewport_size({"width": 1440, "height": height})
    page.goto(host)
    page.wait_for_function("() => window.__mounted === true", timeout=15_000)
    _open(page, view)
    frame, panel = page.locator("#frame").bounding_box(), page.locator(".proof-rail").bounding_box()
    end = frame["y"] + frame["height"] - _chunk(page) / 3
    assert panel["y"] + panel["height"] <= end + 1
    if view == "map" or height == 460:
        assert panel["y"] + panel["height"] == pytest.approx(end, abs=1), "it uses the room"


# ---------------------------------------------------------------------------
# Touch


@pytest.fixture
def phone(browser: Browser, interactive_server: str):
    ctx = browser.new_context(viewport=PHONE, has_touch=True, is_mobile=True)
    page = ctx.new_page()
    page.goto(interactive_server + URL)
    page.wait_for_function(RSM_READY, timeout=10_000)
    yield page
    ctx.close()


@pytest.mark.parametrize("view", ["list", "tree", "map"])
def test_the_first_tap_opens_the_tooltip_and_the_second_goes(phone: Page, view):
    page = phone
    page.tap('.rail-strip-btn[data-view="document"]')
    page.wait_for_selector(".proof-rail.open")
    page.tap(f'.rail-toc-switch .toc-switch-btn[data-toc-view="{view}"]')
    page.wait_for_timeout(400)
    link = page.locator(f'{VIEWS[view]}[href="#sec-degrees"]').first
    link.tap()
    expect(_tip(page)).to_contain_text("Each edge has two ends")
    assert page.evaluate("() => location.hash") == ""
    assert page.locator(".proof-rail.open").count() == 1, "the sheet stays open"
    # On a phone the tooltip has the place of any other, above or below.
    row, box = link.bounding_box(), page.locator(TIP).bounding_box()
    assert box["y"] + box["height"] <= row["y"] or box["y"] >= row["y"] + row["height"]
    link.tap()
    page.wait_for_function("() => location.hash === '#sec-degrees'", timeout=3000)


# ---------------------------------------------------------------------------
# Keyboard


@pytest.mark.parametrize("view", ["list", "tree"])
def test_a_view_is_one_tab_stop_and_the_arrows_walk_it(
    page: Page, interactive_server: str, view
):
    _load(page, interactive_server + URL)
    _open(page, view)
    links = page.locator(VIEWS[view])
    stops = page.evaluate(
        "(sel) => [...document.querySelectorAll(sel)].filter((a) => a.tabIndex >= 0).length",
        VIEWS[view],
    )
    assert stops == 1
    page.locator('.rail-toc-switch .toc-switch-btn[data-toc-view="map"]').focus()
    page.keyboard.press("Tab")
    expect(links.nth(0)).to_be_focused()
    hrefs = links.evaluate_all("(els) => els.map((a) => a.getAttribute('href'))")
    now = "() => document.activeElement.getAttribute('href')"
    # Reading order, whatever the place of a box in the Graph.
    for href in hrefs[1:]:
        page.keyboard.press("ArrowDown")
        assert page.evaluate(now) == href
    page.keyboard.press("ArrowDown")
    assert page.evaluate(now) == hrefs[-1]
    page.keyboard.press("ArrowUp")
    assert page.evaluate(now) == hrefs[-2]
    page.wait_for_timeout(100)
    ring = links.nth(len(hrefs) - 2).evaluate(
        "(a) => { const s = getComputedStyle(a); return [s.outlineStyle, s.outlineWidth]; }"
    )
    assert ring == ["solid", "2px"]
    page.keyboard.press("Enter")
    page.wait_for_function(f"() => location.hash === {hrefs[-2]!r}", timeout=3000)


def test_the_focused_row_of_the_list_is_in_view(page: Page, interactive_server: str):
    _load(page, interactive_server + URL, SHORT)
    _open(page, "list")
    y = page.evaluate("() => scrollY")
    page.locator(LIST).first.focus()
    for _ in NUMBERS:
        page.keyboard.press("ArrowDown")
    row, panel = page.locator(LIST).last.bounding_box(), page.locator(PANEL).bounding_box()
    assert row["y"] + row["height"] <= panel["y"] + panel["height"] + 1
    assert page.evaluate("() => scrollY") == y


# ---------------------------------------------------------------------------
# The :toc: block


@pytest.mark.parametrize("size, columns", [(DESKTOP, 2), (PHONE, 1)], ids=["desktop", "phone"])
def test_the_list_in_the_paper_has_two_columns_where_they_fit(
    page: Page, interactive_server: str, size, columns
):
    _load(page, interactive_server + URL, size)
    rows = page.evaluate(
        """() => [...document.querySelectorAll('nav.toc ul.contents a')].map((a) => ({
            left: a.getBoundingClientRect().left,
            size: getComputedStyle(a.querySelector('.toc-title')).fontSize,
            text: getComputedStyle(document.querySelector('.manuscript section .paragraph')).fontSize,
            inside: a.getBoundingClientRect().right
                <= document.querySelector('nav.toc').getBoundingClientRect().right + 1,
        }))"""
    )
    assert len({round(r["left"]) for r in rows}) == columns
    assert {r["size"] for r in rows} == {rows[0]["text"]}
    assert all(r["inside"] for r in rows)


def test_the_graph_in_the_paper_is_as_wide_as_in_the_sidebar_and_in_the_middle(
    page: Page, interactive_server: str
):
    _load(page, interactive_server + URL)
    _open(page, "tree")
    page.locator('nav.toc .toc-switch-btn[data-toc-view="tree"]').click()
    page.wait_for_timeout(100)
    (left, right), (start, end), (first, last) = page.evaluate(
        """(rail) => ['nav.toc .toc-tree', 'nav.toc .toc-head', rail].map((sel) => {
            const r = document.querySelector(sel).getBoundingClientRect();
            return [r.left, r.right];
        })""",
        GRAPH,
    )
    assert abs((right - left) - (last - first)) <= 6
    assert abs((left + right) / 2 - (start + end) / 2) <= 2
    # No mark for the sections on screen, and a tooltip as for a reference.
    assert page.locator("nav.toc .in-view").count() == 0
    node = page.locator('nav.toc .toc-node[href="#sec-common"]')
    node.hover()
    box, at = _tip(page).bounding_box(), node.bounding_box()
    middle = at["x"] + at["width"] / 2
    assert box["x"] < middle < box["x"] + box["width"]
    expect(page.locator(TIP + " .ref-pin")).to_be_visible()


# ---------------------------------------------------------------------------
# The steps of a proof

STEPS = ".proof-rail-item.shown .rail-map .toc-tree"
STEP = f"{STEPS} a.toc-node"


def _read_step(page: Page, step: str) -> None:
    page.evaluate(
        "(id) => { const s = document.getElementById(id); s.scrollIntoView({ block: 'center' }); s.click(); }",
        step,
    )
    page.wait_for_timeout(200)


def _open_steps(page: Page) -> None:
    page.click('.rail-strip-btn[data-view="steps"]')
    page.wait_for_selector(STEP, state="visible")
    page.mouse.move(DESKTOP["width"] - 5, 5)
    page.wait_for_timeout(400)


def test_the_boxes_of_a_proof(page: Page, interactive_server: str):
    _load(page, interactive_server + URL)
    _read_step(page, "st-qed")
    _open_steps(page)
    boxes = _boxes(page, STEP)
    assert set(boxes) == {f"⟨{n}⟩" for n in "1 2 2.1 2.2 3 3.1 3.2 4 5 6".split()} | {
        "Lemma 2.1", "Goal",
    }
    # Step 6 uses 1, 3, 4 and 5, and what those use.
    for text in ("⟨1⟩", "⟨3⟩", "⟨4⟩", "⟨5⟩", "⟨6⟩"):
        _check_filled(boxes[text])
    lemma = boxes["Lemma 2.1"]
    assert lemma["style"] == "dashed" and "--link-default" in lemma["fg"]
    for text in ("⟨2⟩", "⟨2.1⟩", "⟨2.2⟩", "⟨3.1⟩", "⟨3.2⟩", "Goal"):
        _check_muted(boxes[text])
    # A name near the side of the drawing stays inside its box.
    spill = page.evaluate(
        """(sel) => [...document.querySelectorAll(sel + ' .toc-num')]
            .map((n) => n.scrollWidth - n.clientWidth)""",
        STEPS,
    )
    assert max(spill) == 0
    last = max(b["y"] for b in boxes.values())
    assert [t for t, b in boxes.items() if b["y"] == last] == ["Goal"]
    # The step that the reader is on has the grey box.
    assert page.locator(STEP + ".current-step").text_content() == "⟨6⟩"
    grey = page.evaluate(
        "(sel) => getComputedStyle(document.querySelector(sel), '::before').backgroundColor",
        STEP + ".current-step",
    )
    assert grey not in ("rgba(0, 0, 0, 0)", "transparent")


def _lens(page: Page, step: str, *directions: str) -> None:
    for direction in directions:
        page.evaluate(
            """([id, direction]) => document.getElementById(id).dispatchEvent(
                new CustomEvent('deplens:show', { bubbles: true, detail: { direction } }))""",
            [step, direction],
        )
    page.wait_for_timeout(400)


def test_what_a_step_rests_on_and_what_rests_on_it(page: Page, interactive_server: str):
    _load(page, interactive_server + URL)
    _read_step(page, "st-hand")
    _open_steps(page)
    _lens(page, "st-hand", "up", "down")
    boxes = _boxes(page, STEP)
    _check_filled(boxes["⟨1⟩"])
    lemma = boxes["Lemma 2.1"]
    assert lemma["style"] == "dashed" and "--link-default" in lemma["fg"]
    assert "--surface-hint" in boxes["⟨4⟩"]["bg"]
    # The steps that use step 4, and the goal.
    for text in ("⟨5⟩", "⟨6⟩", "Goal"):
        assert "--yellow-600" in boxes[text]["border"], text
        assert "--surface-page" in boxes[text]["bg"], text
        assert "--text-body" in boxes[text]["fg"], text
    for text in ("⟨2⟩", "⟨2.1⟩", "⟨2.2⟩", "⟨3⟩", "⟨3.1⟩", "⟨3.2⟩"):
        _check_muted(boxes[text])
    # Neither the lemma nor the goal is a step.
    bar = page.locator(".deplens-bar-label").text_content()
    assert "1 step it rests on, 2 rest on it" in bar
    page.keyboard.press("Escape")
    page.wait_for_timeout(400)
    assert page.locator(f"{STEPS} [class*=deplens]").count() == 0


def test_focus_on_one_step(page: Page, interactive_server: str):
    _load(page, interactive_server + URL)
    _read_step(page, "st-add")
    page.evaluate("() => document.documentElement.setAttribute('data-focus-mode', 'on')")
    _open_steps(page)
    page.locator(STEP, has_text="⟨5⟩").click()
    page.mouse.move(DESKTOP["width"] - 5, 5)
    page.wait_for_timeout(600)
    boxes = _boxes(page, STEP)
    for text in ("⟨1⟩", "⟨4⟩", "⟨5⟩"):
        _check_filled(boxes[text])
    assert "--link-default" in boxes["Lemma 2.1"]["fg"]
    # The step that was read before is not lit any more.
    for text in ("⟨2⟩", "⟨3⟩", "⟨3.2⟩", "⟨6⟩", "Goal"):
        _check_muted(boxes[text])
