"""Interactive tests for the Map view of the sidebar's Contents card.

The Contents card switches between List, Graph and Map. Map shows the same
sections, subsections and figures as the minimap, each with its name, at their
places in the paper, in columns that fill top to bottom. Two columns show at a
time (one on a computer whose window has no room for a wider panel), and the
dots under the map show which ones. minimap.js builds the map. The fixture
(fixtures/map_long.rsm) is a long paper with 12 sections, 53 subsections and
49 figures.
"""

import math
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

WIDE = {"width": 1920, "height": 1000}
NARROW = {"width": 1100, "height": 800}
PHONE = {"width": 412, "height": 915}
URL = "/map_long.html"
SWITCH = ".rail-toc-switch .toc-switch-btn"


def _load(page: Page, server: str, size=WIDE, clear: bool = True) -> None:
    page.set_viewport_size(size)
    page.goto(server + URL)
    page.wait_for_function(RSM_READY, timeout=10_000)
    if clear:
        page.evaluate("() => localStorage.clear()")
        page.reload()
        page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_timeout(300)


def _load_theme(page: Page, server: str, folder_build, size, theme: str) -> None:
    """Load the fixture in BRAIID from the shared server, or build it in Book."""
    if theme != "book":
        _load(page, server, size)
        return
    fixtures = Path(__file__).parent / "fixtures"
    url = folder_build(
        name="map-book",
        source=(fixtures / "map_long.rsm").read_text(),
        files=(fixtures / "figure-light.png",),
        theme="book",
        sidebar=True,
    )
    page.set_viewport_size(size)
    page.goto(url)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_timeout(300)


def _phone(page: Page) -> bool:
    return page.evaluate(
        "() => document.documentElement.classList.contains('rail-phone')"
    )


def _open_contents(page: Page) -> None:
    view = "document" if _phone(page) else "contents"
    page.click(f'.rail-strip-btn[data-view="{view}"]')
    page.wait_for_selector(".proof-rail.open")


def _choose(page: Page, view: str) -> None:
    page.click(f'{SWITCH}[data-toc-view="{view}"]')
    if view == "map":
        page.wait_for_selector(".rsm-map-col .rsm-map-row")
        page.wait_for_timeout(300)


def _open_map(page: Page) -> None:
    _open_contents(page)
    _choose(page, "map")


def _columns(page: Page) -> list[dict]:
    return page.evaluate(
        """() => {
        const box = document.querySelector('.rsm-map-cols').getBoundingClientRect();
        return [...document.querySelectorAll('.rsm-map-col')].map((col) => {
            const r = col.getBoundingClientRect();
            return {
                left: r.left, right: r.right, top: r.top, bottom: r.bottom,
                visible: r.left >= box.left - 1 && r.right <= box.right + 1,
                rows: [...col.querySelectorAll('.rsm-map-row')].map((a) => {
                    const b = a.getBoundingClientRect();
                    const gap = parseFloat(getComputedStyle(a).marginTop);
                    return {
                        label: a.textContent.trim(), top: b.top, bottom: b.bottom,
                        height: b.height + gap, gap,
                        isTop: a.classList.contains('mm-top'),
                        figure: a.classList.contains('mm-figure'),
                        href: a.getAttribute('href'),
                    };
                }),
            };
        });
    }"""
    )


def _visible(page: Page) -> list[int]:
    return [i for i, c in enumerate(_columns(page)) if c["visible"]]


def _settle_map(page: Page) -> None:
    page.evaluate(
        """() => new Promise((resolve) => {
        const el = document.querySelector('.rsm-map-cols');
        let last = -1, same = 0;
        const tick = () => {
            const x = el.scrollLeft;
            same = Math.abs(x - last) < 0.5 ? same + 1 : 0;
            last = x;
            if (same >= 8) resolve(x); else requestAnimationFrame(tick);
        };
        tick();
    })"""
    )


def _strip_labels(page: Page) -> list[str]:
    return page.locator(".rsm-minimap-links a").all_text_contents()


def _pressed_page(page: Page) -> int:
    pressed = page.evaluate(
        """() => [...document.querySelectorAll('.rsm-map-pager button')]
            .map((b) => b.getAttribute('aria-pressed'))"""
    )
    assert pressed.count("true") == 1, pressed
    return pressed.index("true")


# ---------------------------------------------------------------------------
# What the map shows


def test_map_is_the_third_choice_and_hides_the_list_and_graph(
    page: Page, interactive_server: str
):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    _load(page, interactive_server)
    _open_map(page)
    btn = page.locator(f'{SWITCH}[data-toc-view="map"]')
    assert btn.get_attribute("aria-pressed") == "true"
    for other in ("list", "tree"):
        assert (
            page.locator(f'{SWITCH}[data-toc-view="{other}"]').get_attribute(
                "aria-pressed"
            )
            == "false"
        )
    assert page.locator(".rsm-map").is_visible()
    assert page.locator(".rail-doc-map ul.contents").is_hidden()
    assert page.locator(".rail-doc-map .toc-tree").is_hidden()
    _choose(page, "list")
    assert page.locator(".rsm-map").is_hidden()
    assert page.locator(".rail-doc-map ul.contents").is_visible()
    assert errors == [], errors


def test_map_shows_what_the_minimap_marks_in_paper_order(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_map(page)
    labels = [r["label"] for c in _columns(page) for r in c["rows"]]
    assert labels == _strip_labels(page)
    assert len(labels) == 12 + 53 + 49
    rows = [r for c in _columns(page) for r in c["rows"]]
    assert sum(r["isTop"] for r in rows) == 12
    assert sum(r["figure"] for r in rows) == 49


def test_long_paper_takes_several_columns(page: Page, interactive_server: str):
    _load(page, interactive_server)
    _open_map(page)
    assert len(_columns(page)) >= 3


def _used(col: dict) -> float:
    return sum(r["height"] for r in col["rows"])


def test_columns_end_before_a_top_level_section_once_three_quarters_full(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_map(page)
    cols = _columns(page)
    for col, nxt in zip(cols[:-2], cols[1:-1], strict=True):
        height = col["bottom"] - col["top"]
        first = nxt["rows"][0]
        if first["isTop"]:
            assert _used(col) >= 0.7 * height, (col["rows"][0]["label"], _used(col))
        else:
            # A column ends before a subsection or figure only when full.
            assert _used(col) + first["height"] > height - 2, first["label"]


def test_rows_never_overlap_and_stay_in_their_column(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_map(page)
    for col in _columns(page):
        assert col["rows"][0]["top"] >= col["top"] - 0.5
        assert col["rows"][-1]["bottom"] <= col["bottom"] + 0.5
        for a, b in zip(col["rows"], col["rows"][1:], strict=False):
            assert b["top"] >= a["bottom"] + b["gap"] - 0.5, (a["label"], b["label"])


@pytest.mark.parametrize("theme", ["braiid", "book"])
@pytest.mark.parametrize("size", [WIDE, PHONE], ids=["wide", "phone"])
def test_columns_are_the_same_when_the_map_is_drawn_again(
    page: Page, interactive_server: str, folder_build, size, theme
):
    # The first drawing measures the columns before the dots under the map
    # exist, so the dots must not change the room in a column. In Book a
    # name of the phone map then took a line more than its column had.
    _load_theme(page, interactive_server, folder_build, size, theme)
    _open_map(page)
    before = [[r["label"] for r in c["rows"]] for c in _columns(page)]
    page.evaluate("() => document.dispatchEvent(new Event('rsm:handrail-toggle'))")
    page.wait_for_timeout(500)
    after = [[r["label"] for r in c["rows"]] for c in _columns(page)]
    assert before == after


def _paper_positions(page: Page) -> dict:
    return page.evaluate(
        """() => {
        const sh = document.documentElement.scrollHeight;
        const out = {};
        for (const a of document.querySelectorAll('.rsm-map-row')) {
            const el = document.getElementById(a.getAttribute('href').slice(1));
            out[a.getAttribute('href')] = (el.getBoundingClientRect().top + window.scrollY) / sh;
        }
        return out;
    }"""
    )


def test_gaps_between_rows_follow_the_papers_length(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_map(page)
    pos = _paper_positions(page)
    for col in _columns(page):
        rows = col["rows"]
        pairs = list(zip(rows, rows[1:], strict=False))
        gaps = [b["top"] - a["bottom"] - b["gap"] for a, b in pairs]
        lengths = [pos[b["href"]] - pos[a["href"]] for a, b in pairs]
        if not pairs or sum(lengths) <= 0:
            continue
        per = sum(gaps) / sum(lengths)
        for g, d, (a, b) in zip(gaps, lengths, pairs, strict=True):
            assert abs(g - per * d) <= 2, (a["label"], b["label"], g, per * d)


def test_last_column_is_not_nearly_empty(page: Page, interactive_server: str):
    _load(page, interactive_server)
    _open_map(page)
    cols = _columns(page)
    assert _used(cols[-1]) >= 0.5 * _used(cols[-2])


def test_shares_are_plain_numbers(page: Page, interactive_server: str):
    _load(page, interactive_server)
    _open_map(page)
    bad = page.evaluate(
        """() => [...document.querySelectorAll('.rsm-map [style]')].flatMap((el) =>
            [...el.style].filter((p) => p !== '--map-share'
                || !/^\\d+(\\.\\d+)?$/.test(el.style.getPropertyValue(p).trim()))
            .map((p) => p + ': ' + el.style.getPropertyValue(p)))"""
    )
    assert bad == []


# ---------------------------------------------------------------------------
# Columns on screen


def test_phone_shows_two_columns_and_the_next_ones_edge(
    page: Page, interactive_server: str
):
    _load(page, interactive_server, size=PHONE)
    _open_map(page)
    cols = _columns(page)
    shown = _visible(page)
    assert len(shown) == 2
    box = page.locator(".rsm-map-cols").bounding_box()
    nxt = cols[shown[-1] + 1]
    assert nxt["left"] < box["x"] + box["width"], "the next column's edge shows"
    mask = page.evaluate(
        "() => getComputedStyle(document.querySelector('.rsm-map-cols')).maskImage"
    )
    assert "gradient" in mask, "the edge is faded"


def _panel_width(page: Page) -> float:
    return page.locator(".proof-rail").bounding_box()["width"]


def _text_width(page: Page) -> float:
    return page.locator(".manuscript").bounding_box()["width"]


def test_wide_window_panel_is_twice_as_wide_and_the_text_keeps_its_width(
    page: Page, interactive_server: str
):
    _load(page, interactive_server, size=WIDE)
    _open_contents(page)
    _choose(page, "list")
    page.wait_for_timeout(400)
    normal, text = _panel_width(page), _text_width(page)
    _choose(page, "map")
    page.wait_for_timeout(400)
    assert abs(_panel_width(page) - 2 * normal) <= 1
    assert abs(_text_width(page) - text) <= 1
    assert len(_visible(page)) == 2
    _choose(page, "tree")
    page.wait_for_timeout(400)
    assert abs(_panel_width(page) - normal) <= 1


def test_narrow_window_keeps_the_panel_and_shows_one_column(
    page: Page, interactive_server: str
):
    _load(page, interactive_server, size=NARROW)
    _open_contents(page)
    _choose(page, "list")
    page.wait_for_timeout(400)
    normal = _panel_width(page)
    _choose(page, "map")
    page.wait_for_timeout(400)
    assert abs(_panel_width(page) - normal) <= 1
    assert len(_visible(page)) == 1


def test_dots_under_the_map_show_the_pair_and_move_to_another(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_map(page)
    cols = _columns(page)
    dots = page.locator(".rsm-map-pager button")
    assert dots.count() == math.ceil(len(cols) / 2)
    dots.nth(1).click()
    _settle_map(page)
    assert _visible(page) == [2, 3]
    assert _pressed_page(page) == 1
    dots.nth(0).click()
    _settle_map(page)
    assert _visible(page) == [0, 1]
    assert _pressed_page(page) == 0


def test_narrow_window_has_a_dot_per_column(page: Page, interactive_server: str):
    _load(page, interactive_server, size=NARROW)
    _open_map(page)
    dots = page.locator(".rsm-map-pager button")
    assert dots.count() == len(_columns(page))
    dots.nth(2).click()
    _settle_map(page)
    assert _visible(page) == [2]


def test_swiping_sideways_moves_to_the_next_pair(page: Page, interactive_server: str):
    _load(page, interactive_server)
    _open_map(page)
    box = page.locator(".rsm-map-cols").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.wheel(box["width"] / 2, 0)
    page.wait_for_timeout(300)
    _settle_map(page)
    assert _visible(page) == [2, 3]
    assert _pressed_page(page) == 1


def test_map_opens_on_the_pair_that_holds_the_readers_place(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    page.evaluate(
        "() => window.scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * 0.8)"
    )
    page.wait_for_timeout(200)
    _open_map(page)
    _settle_map(page)
    held = page.evaluate(
        """() => {
        const cols = [...document.querySelectorAll('.rsm-map-col')];
        return cols.findIndex((c) => c.querySelector('.rsm-map-step.in-view'));
    }"""
    )
    assert held > 1, "the place is past the first pair"
    assert held in _visible(page)


# ---------------------------------------------------------------------------
# The grey box and the highlight dots


def _box(page: Page) -> dict | None:
    return page.evaluate(
        """() => {
        const steps = [...document.querySelectorAll('.rsm-map-step.in-view')];
        if (!steps.length) return null;
        const rs = steps.map((s) => s.getBoundingClientRect());
        return { top: Math.min(...rs.map((r) => r.top)), bottom: Math.max(...rs.map((r) => r.bottom)),
                 bg: getComputedStyle(steps[0], '::before').backgroundColor };
    }"""
    )


def test_grey_box_covers_the_rows_on_screen_and_follows_the_page(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    page.evaluate("() => window.scrollTo(0, 0)")
    _open_map(page)
    first = _box(page)
    assert first is not None
    page.evaluate("() => window.scrollTo(0, document.getElementById('sec-1-2').offsetTop)")
    page.wait_for_timeout(300)
    on_screen = page.evaluate(
        """() => [...document.querySelectorAll('.rsm-map-row')].filter((a) => {
            const r = document.getElementById(a.getAttribute('href').slice(1)).getBoundingClientRect();
            return r.top >= 0 && r.top < innerHeight;
        }).map((a) => a.getBoundingClientRect())"""
    )
    box = _box(page)
    assert on_screen, "some rows are on screen"
    for r in on_screen:
        assert box["top"] - 1 <= r["top"] and r["bottom"] <= box["bottom"] + 1
    assert box["top"] > first["top"], "the box moves with the page"


def test_highlights_show_as_dots_left_of_the_line(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    page.evaluate(
        """() => {
        const ps = [...document.querySelectorAll('.manuscript p')]
            .filter((p) => p.getClientRects().length);
        const colors = ['yellow', 'green', 'pink'];
        [0, Math.floor(ps.length / 2), ps.length - 1].forEach((i, k) =>
            ps[i].setAttribute('data-minimap-mark', colors[k]));
    }"""
    )
    _open_map(page)
    page.wait_for_function("() => document.querySelectorAll('.rsm-map-dot').length === 3")
    marks = page.evaluate(
        """() => [...document.querySelectorAll('.rsm-map-dot')].map((d) => {
            const r = d.getBoundingClientRect();
            const row = d.closest('.rsm-map-col').querySelector('.rsm-map-name').getBoundingClientRect();
            return { mark: d.dataset.mark, right: r.right, nameLeft: row.left,
                     bg: getComputedStyle(d).backgroundColor };
        })"""
    )
    assert sorted(m["mark"] for m in marks) == ["green", "pink", "yellow"]
    for m in marks:
        assert m["right"] < m["nameLeft"], "dots sit left of the names"
    assert len({m["bg"] for m in marks}) == 3, "each in its swatch colour"


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_grey_box_is_a_fill_with_no_line(
    page: Page, interactive_server: str, folder_build, theme
):
    # Book's strip draws its box as an outline. On the map an outline would
    # cross the names, so the map's box is a fill in both themes.
    _load_theme(page, interactive_server, folder_build, WIDE, theme)
    _open_map(page)
    boxes = page.evaluate(
        """() => [...document.querySelectorAll('.rsm-map-step.in-view')].map((s) => {
            const b = getComputedStyle(s, '::before');
            return { bg: b.backgroundColor, opacity: b.opacity,
                     border: ['Top', 'Right', 'Bottom', 'Left']
                         .map((e) => b[`border${e}Width`]).join(' ') };
        })"""
    )
    assert boxes
    for b in boxes:
        assert b["border"] == "0px 0px 0px 0px", b
        assert b["bg"] not in ("rgba(0, 0, 0, 0)", "transparent"), b
    # One solid colour, so that two pieces that meet draw no darker line.
    assert len({(b["bg"], b["opacity"]) for b in boxes}) == 1, boxes
    assert boxes[0]["opacity"] == "1", boxes


SWATCHES = ["yellow", "green", "blue", "pink", "purple"]


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_highlight_dots_have_the_swatch_colours_on_the_strip_and_the_map(
    page: Page, interactive_server: str, folder_build, theme
):
    _load_theme(page, interactive_server, folder_build, WIDE, theme)
    page.evaluate(
        """(colors) => {
        const ps = [...document.querySelectorAll('.manuscript p')]
            .filter((p) => p.getClientRects().length);
        colors.forEach((c, k) => ps[Math.floor(ps.length * (k + 1) / 7)]
            .setAttribute('data-minimap-mark', c));
    }""",
        SWATCHES,
    )
    _open_map(page)
    page.wait_for_function("() => document.querySelectorAll('.rsm-map-dot').length === 5")
    seen = page.evaluate(
        """(colors) => {
        const probe = document.createElement('div');
        document.body.appendChild(probe);
        const want = {};
        for (const c of colors) {
            probe.style.background = `var(--${c}-300)`;
            want[c] = getComputedStyle(probe).backgroundColor;
        }
        probe.remove();
        const out = {};
        for (const c of colors) {
            const map = document.querySelector(`.rsm-map-dot[data-mark="${c}"]`);
            const strip = document.querySelector(`.rsm-minimap-mark.mm-dot[data-mark="${c}"]`);
            const after = getComputedStyle(strip, '::after');
            out[c] = {
                want: want[c],
                map: getComputedStyle(map).backgroundColor,
                strip: after.backgroundColor,
                round: after.borderRadius,
            };
        }
        return out;
    }""",
        SWATCHES,
    )
    for c, v in seen.items():
        assert v["map"] == v["want"], (c, v)
        assert v["strip"] == v["want"], (c, v)
        assert v["round"] == "50%", (c, v)


# ---------------------------------------------------------------------------
# Going to a row


def test_click_on_a_row_goes_there_and_changes_the_hash(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_map(page)
    page.locator('.rsm-map-row[href="#sec-2"]').click()
    page.wait_for_timeout(500)
    assert page.evaluate("() => location.hash") == "#sec-2"
    top = page.evaluate("() => document.getElementById('sec-2').getBoundingClientRect().top")
    assert 0 <= top < 200
    assert page.locator(".proof-rail.open").count() == 1, "the panel stays open"


@pytest.fixture
def touch_page(browser: Browser):
    ctx = browser.new_context(viewport=PHONE, has_touch=True, is_mobile=True)
    page = ctx.new_page()
    yield page
    ctx.close()


def test_second_tap_on_a_row_goes_there_and_closes_the_sheet_on_phones(
    touch_page: Page, interactive_server: str
):
    page = touch_page
    page.goto(interactive_server + URL)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.tap('.rail-strip-btn[data-view="document"]')
    page.wait_for_selector(".proof-rail.open")
    page.tap(f'{SWITCH}[data-toc-view="map"]')
    page.wait_for_selector(".rsm-map-col .rsm-map-row")
    page.wait_for_timeout(300)
    row = page.locator(".rsm-map-row").nth(1)
    href = row.get_attribute("href")
    assert row.is_visible()
    row.tap()
    page.wait_for_selector(".tooltipster-base")
    page.wait_for_timeout(500)
    assert page.evaluate("() => location.hash") == ""
    assert page.locator(".proof-rail.open").count() == 1
    row.tap()
    page.wait_for_timeout(500)
    assert page.evaluate("() => location.hash") == href
    assert page.locator(".proof-rail.open").count() == 0


def test_phone_sheet_reaches_the_top_and_adds_no_room_below_the_page(
    page: Page, interactive_server: str
):
    _load(page, interactive_server, size=PHONE)
    closed = page.evaluate("() => getComputedStyle(document.body).paddingBottom")
    _open_map(page)
    rail = page.locator(".proof-rail").bounding_box()
    sixth = page.evaluate(
        "() => parseFloat(getComputedStyle(document.documentElement).fontSize) * 0.5"
    )
    assert abs(rail["y"] - sixth) <= 1
    assert page.evaluate("() => getComputedStyle(document.body).paddingBottom") == closed
    _choose(page, "list")
    page.wait_for_timeout(300)
    assert page.locator(".proof-rail").bounding_box()["y"] > PHONE["height"] / 4


_PILLS = [".rsm-back-pill", ".rsm-shared-pill", ".deplens-bar"]


def _pills_drawn(page: Page) -> list[bool]:
    return page.evaluate(
        """(sels) => sels.map((s) => document.querySelector(s).getClientRects().length > 0)""",
        _PILLS,
    )


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_phone_map_hides_the_pills_over_the_sheet(
    page: Page, interactive_server: str, folder_build, theme
):
    # The Back pill, the shared view pill and the dependency lens bar float
    # above the sheet. While Map is chosen the sheet covers the whole page,
    # so they are hidden, and they come back when the reader leaves Map.
    _load_theme(page, interactive_server, folder_build, PHONE, theme)
    page.evaluate(
        """() => {
        const back = document.createElement('button');
        back.className = 'rsm-back-pill is-visible';
        back.textContent = 'Back';
        const shared = document.createElement('div');
        shared.className = 'rsm-shared-pill';
        shared.textContent = 'Shared view';
        const lens = document.createElement('div');
        lens.className = 'deplens-bar';
        lens.textContent = 'Lens';
        document.body.append(back, shared, lens);
    }"""
    )
    _open_contents(page)
    _choose(page, "list")
    page.wait_for_timeout(200)
    assert _pills_drawn(page) == [True, True, True]
    _choose(page, "map")
    assert _pills_drawn(page) == [False, False, False]
    _choose(page, "list")
    page.wait_for_timeout(200)
    assert _pills_drawn(page) == [True, True, True]


# ---------------------------------------------------------------------------
# Keyboard


def _focused_row(page: Page) -> dict | None:
    return page.evaluate(
        """() => {
        const a = document.activeElement.closest && document.activeElement.closest('.rsm-map-row');
        if (!a) return null;
        const cols = [...document.querySelectorAll('.rsm-map-col')];
        return { href: a.getAttribute('href'), col: cols.indexOf(a.closest('.rsm-map-col')) };
    }"""
    )


def test_arrow_keys_walk_rows_and_pairs_and_enter_goes(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_map(page)
    rows = page.locator(".rsm-map-row")
    rows.nth(0).focus()
    page.keyboard.press("ArrowDown")
    assert _focused_row(page)["href"] == rows.nth(1).get_attribute("href")
    page.keyboard.press("ArrowUp")
    assert _focused_row(page)["href"] == rows.nth(0).get_attribute("href")
    page.keyboard.press("ArrowRight")
    _settle_map(page)
    assert _visible(page) == [2, 3]
    assert _focused_row(page)["col"] == 2
    page.keyboard.press("ArrowLeft")
    _settle_map(page)
    assert _visible(page) == [0, 1]
    assert _focused_row(page)["col"] == 0
    href = _focused_row(page)["href"]
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    assert page.evaluate("() => location.hash") == href


def test_map_is_one_tab_stop(page: Page, interactive_server: str):
    _load(page, interactive_server)
    _open_map(page)
    stops = page.evaluate(
        "() => [...document.querySelectorAll('.rsm-map a, .rsm-map button')].filter((e) => e.tabIndex >= 0).length"
    )
    assert stops == 1


# ---------------------------------------------------------------------------
# Remembering and switches


def test_map_is_remembered(page: Page, interactive_server: str):
    _load(page, interactive_server)
    _open_map(page)
    page.reload()
    page.wait_for_function(RSM_READY, timeout=10_000)
    _open_contents(page)
    page.wait_for_selector(".rsm-map-col .rsm-map-row")
    assert (
        page.locator(f'{SWITCH}[data-toc-view="map"]').get_attribute("aria-pressed")
        == "true"
    )


def test_map_works_with_the_minimap_turned_off_by_the_reader(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    page.click('.rail-strip-btn[data-view="reading"]')
    page.click('.reading-row[data-control="minimap"] .reading-opt[data-value="off"]')
    assert page.locator(".rsm-minimap").count() == 0
    page.click(".proof-rail .rail-head-views")
    page.click('.rail-strip-btn[data-view="contents"]')
    _choose(page, "map")
    assert page.locator(".rsm-map-row").count() == 114


def test_map_works_with_the_minimap_turned_off_by_the_author(
    page: Page, interactive_server: str
):
    page.set_viewport_size(WIDE)
    page.route(
        "**/map_long.html",
        lambda route: route.fulfill(
            body=route.fetch()
            .text()
            .replace(
                '<main class="manuscriptwrapper" ',
                '<main class="manuscriptwrapper" data-minimap="false" ',
                1,
            ),
            content_type="text/html",
        ),
    )
    page.goto(interactive_server + URL)
    page.wait_for_function(RSM_READY, timeout=10_000)
    assert page.locator(".rsm-minimap").count() == 0
    _open_map(page)
    assert page.locator(".rsm-map-row").count() == 114


def test_folded_section_has_no_rows_inside_it(page: Page, interactive_server: str):
    _load(page, interactive_server)
    page.evaluate(
        "() => document.querySelector('#sec-2 > .heading > .hr-collapse-zone > .hr-collapse').click()"
    )
    page.wait_for_timeout(350)
    _open_map(page)
    labels = [r["label"] for c in _columns(page) for r in c["rows"]]
    assert "2. Preliminaries" in labels
    assert not any(label.startswith("2.1.") for label in labels)
    assert "Figure 2.1" not in labels
