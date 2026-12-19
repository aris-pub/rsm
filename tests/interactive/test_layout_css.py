"""Page and handrail layout come from braiid.css, not from scripts (rsm-657, rsm-j51).

The zones of an offset handrail (border, spacer, info) take their height from
CSS, so no script sets an inline height on them, and a pinned copy of a block
gets zones as tall as the copy, not as tall as the block in the text.

CSS places the text column, the strip, the panel and the margin column, on
pages with and without the sidebar (Leo's decisions of 2026-11-29 and 30 in
rsm-j51):

1. The text column is dead centre at the Reading width. The left side (strip
   and panel) and the right side (margin column) are equally wide.
2. Every horizontal gap is 1/3 chunk: window to strip, strip or panel to text,
   text to margin column, margin column to window. Asides have 1/3 chunk
   padding.
3. With the panel open the strip is hidden. A button at the start of the
   panel's heading row unfolds the strip from that button.
4. The panel is at least 6 chunks wide. Below that the margin column shrinks,
   below 4 chunks it turns off and the text is centred in the space right of
   the panel.
6 to 11. Pins are scaled by 0.8 as a whole, have no collapse zone and no menu
   dots. Each pin is a card, 1/3 chunk from the panel edge and from the
   heading box, and the cards are 1/6 chunk apart (rsm-0m3u).
12. With scripting off the text is dead centre, with no strip and no margin
   column.

The margin column is at most 20rem wide and stays next to the text (Leo's
decision of 2026-12-11 in rsm-0oyf), so on a wide window it ends before the
last gap. On a window wider than about 1920px the text column and the side
limit grow with the window (rsm-bye2, see layout_rules.py).
"""

import re

import pytest
from playwright.sync_api import Browser, Page, expect

import rsm

from .conftest import RSM_READY
from .layout_rules import side_max, text_max

pytestmark = pytest.mark.interactive

PINS = ".rail-pinned-body > [data-pin-target]"

ZONES = ":scope > :is(.hr-border-zone, .hr-spacer-zone, .hr-info-zone)"

_ZONE_HEIGHTS = (
    """(root) => {
    const out = [];
    for (const hr of root.querySelectorAll('.hr.hr-offset')) {
        const box = hr.getBoundingClientRect();
        for (const z of hr.querySelectorAll('%s')) {
            if (getComputedStyle(z).display === 'none') continue;
            out.push({hr: hr.className, zone: z.className, inline: z.style.height,
                      zoneH: z.getBoundingClientRect().height, hrH: box.height});
        }
    }
    return out;
}"""
    % ZONES
)


def _load(page: Page, server: str, name: str, width: int = 1400) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{server}/{name}.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.goto(f"{server}/{name}.html", wait_until="load")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(300)


def _zones(page: Page, root: str = "document") -> list[dict]:
    if root == "document":
        return page.evaluate(f"() => ({_ZONE_HEIGHTS})(document)")
    return page.locator(root).evaluate(_ZONE_HEIGHTS)


class TestOffsetHandrailZones:
    def test_no_inline_height_after_load(self, page: Page, interactive_server: str):
        _load(page, interactive_server, "nested_steps")
        zones = _zones(page)
        assert zones
        assert [z for z in zones if z["inline"]] == []

    @pytest.mark.parametrize("width", [1400, 800])
    def test_zones_are_as_tall_as_their_block(
        self, page: Page, interactive_server: str, width
    ):
        _load(page, interactive_server, "nested_steps", width=1400)
        # A narrower window rewraps the text, so the blocks change height after
        # the page has loaded.
        page.set_viewport_size({"width": width, "height": 900})
        page.wait_for_timeout(300)
        zones = _zones(page)
        assert zones
        bad = [z for z in zones if abs(z["zoneH"] - z["hrH"]) > 0.02]
        assert bad == []

    def test_pinned_copy_zones_fit_the_copy(self, page: Page, interactive_server: str):
        _load(page, interactive_server, "sidebar")
        ref = page.locator('.manuscript a.reference[href="#st-1"]').first
        ref.scroll_into_view_if_needed()
        ref.hover()
        pin = page.locator('.tooltipster-base .ref-pin[data-pin-target="#st-1"]').last
        expect(pin).to_be_visible(timeout=3000)
        pin.click()
        expect(page.locator(f'{PINS}[data-pin-target="#st-1"]')).to_have_count(1)
        page.wait_for_timeout(400)
        zones = _zones(page, ".rail-pinned-body")
        assert zones
        assert [z for z in zones if z["inline"]] == []
        bad = [z for z in zones if abs(z["zoneH"] - z["hrH"]) > 0.02]
        assert bad == []


# Reading widths in rem (--content-max-width). The text column is the Reading
# width less the wrapper's 2rem padding on each side: 36, 42, 48rem.
MEASURES = {"narrow": 40, "normal": 46, "wide": 52}
PAD_REM = 2
GAP_REM = 1  # 1/3 chunk
# A 1-chunk button and the strip's 1/12 chunk padding on each side.
STRIP_REM = 3 + 2 * 0.25
PANEL_MIN_REM = 18  # 6 chunks
MARGIN_MIN_REM = 12  # 4 chunks


def _expected(vw: float, rem: float, measure: str, rail: str) -> dict:
    """The layout of decisions 1, 2 and 4. rail is none, closed or open."""
    g = GAP_REM * rem
    # The margin column turns on at a window width set by the Reading width.
    base = (MEASURES[measure] - 2 * PAD_REM) * rem
    text = text_max(vw, rem, measure)
    side = (vw - text) / 2
    # The panel is as wide as the left side less two gaps, at least 6 chunks
    # and at most the side limit (rsm-0oyf, rsm-bye2). It ends one gap left of
    # the text, and the closed strip is at its left edge.
    panel_w = max(PANEL_MIN_REM * rem, min(side_max(vw, rem), side - 2 * g))
    rail_left = max(g, side - g - panel_w)
    panel = None
    if rail == "open":
        panel = panel_w
        reserve = 2 * g + panel
        need = base + (PANEL_MIN_REM + MARGIN_MIN_REM + 4 * GAP_REM) * rem
    else:
        reserve = 2 * g + STRIP_REM * rem if rail == "closed" else g
        need = base + 2 * (MARGIN_MIN_REM + 2 * GAP_REM) * rem
    margin = vw >= need - 0.01
    if margin:
        left = max(side, reserve)
    else:
        width = min(text, vw - reserve - g)
        if rail == "open":
            left = reserve + (vw - g - reserve - width) / 2
        else:
            left = max(side, reserve)
        text = width
    out = {
        "left": left,
        "right": left + text,
        "margin": margin,
        "panel": panel,
        "rail_left": rail_left,
    }
    if margin:
        start = left + text + g
        out["col"] = (start, min(vw - g, start + side_max(vw, rem)))
    return out


_STATE = """() => {
    const html = document.documentElement;
    const main = document.querySelector('main.manuscriptwrapper');
    const m = document.querySelector('.manuscript').getBoundingClientRect();
    const box = (sel) => { const e = document.querySelector(sel);
        if (!e || !e.getClientRects().length) return null;
        const b = e.getBoundingClientRect(); return {l: b.left, r: b.right, t: b.top, w: b.width}; };
    return {
        vw: html.clientWidth,
        rem: parseFloat(getComputedStyle(html).fontSize),
        left: m.left, right: m.right,
        margin: getComputedStyle(main).getPropertyValue('--rsm-margin-on').trim() === '1',
        inline: html.style.getPropertyValue('--rail-ml') + html.style.getPropertyValue('--rail-mw'),
        strip: box('.rail-strip'),
        panel: box('.proof-rail.open'),
        item: box('.aside.rsm-margin-item'),
    };
}"""

# 16px root from 1024px, 14px below. With a 16px root the margin column turns
# on with the panel closed at the text column plus 28rem (narrow 1024px, normal
# 1120px, wide 1216px), with it open at plus 34rem (narrow 1120, normal 1216,
# wide 1312), and the panel grows past 6 chunks at plus 40rem (1216, 1312,
# 1408). With the 14px root the column turns on with the panel closed at 896px
# (narrow) and 980px (normal), and with it open at 980px (narrow).
WIDTHS = [
    768,
    800,
    895,
    896,
    900,
    979,
    980,
    1023,
    1024,
    1119,
    1120,
    1215,
    1216,
    1311,
    1312,
    1407,
    1408,
    1440,
    1600,
    1920,
]


def _set_measure(page: Page, measure: str) -> None:
    if measure == "normal":
        page.evaluate(
            "() => document.documentElement.removeAttribute('data-reading-measure')"
        )
    else:
        page.evaluate(
            "(m) => document.documentElement.setAttribute('data-reading-measure', m)",
            measure,
        )


def _set_open(page: Page, is_open: bool) -> None:
    now = page.evaluate(
        "() => document.documentElement.classList.contains('rail-open')"
    )
    if now == is_open:
        return
    if is_open:
        page.click('.rail-strip-btn[data-view="contents"]')
    else:
        page.keyboard.press("Escape")
    page.wait_for_function(
        "(o) => document.documentElement.classList.contains('rail-open') === o",
        arg=is_open,
    )


def _no_transitions(page: Page) -> None:
    page.add_style_tag(
        content="main.manuscriptwrapper { transition: none !important; }"
    )


def _check(got: dict, want: dict, where) -> None:
    assert got["inline"] == "", where
    assert got["margin"] == want["margin"], where
    assert abs(got["left"] - want["left"]) < 0.6, where
    assert abs(got["right"] - want["right"]) < 0.6, where
    if want["margin"] and got["item"]:
        assert abs(got["item"]["l"] - want["col"][0]) < 0.6, where
        assert abs(got["item"]["r"] - want["col"][1]) < 0.6, where


@pytest.mark.parametrize("width", WIDTHS)
def test_sidebar_page_layout(page: Page, interactive_server: str, width):
    _load(page, interactive_server, "asides", width=width)
    _no_transitions(page)
    for is_open in (False, True):
        _set_open(page, is_open)
        for measure in MEASURES:
            _set_measure(page, measure)
            page.wait_for_timeout(80)
            got = page.evaluate(_STATE)
            rail = "open" if is_open else "closed"
            want = _expected(got["vw"], got["rem"], measure, rail)
            where = (width, measure, rail, got, want)
            _check(got, want, where)
            if is_open:
                assert got["strip"] is None, where
                assert abs(got["panel"]["l"] - want["rail_left"]) < 0.6, where
                assert abs(got["panel"]["w"] - want["panel"]) < 0.6, where
            else:
                assert abs(got["strip"]["l"] - want["rail_left"]) < 0.6, where


@pytest.mark.parametrize("width", [1024, 1343, 1344, 1600, 1920])
def test_page_without_sidebar_layout(page: Page, interactive_server: str, width):
    _load(page, interactive_server, "margin_plain", width=width)
    for measure in MEASURES:
        _set_measure(page, measure)
        page.wait_for_timeout(80)
        got = page.evaluate(_STATE)
        want = _expected(got["vw"], got["rem"], measure, "none")
        _check(got, want, (width, measure, got, want))


def test_dead_centre_at_1600(page: Page, interactive_server: str):
    """Decisions 1 and 2 at 1600px with the panel open: equal sides, 16px gaps.
    The margin column and the panel are at their widest for this window, 20rem, so the panel
    is next to the text and not at the window's edge."""
    _load(page, interactive_server, "asides", width=1600)
    _no_transitions(page)
    _set_open(page, True)
    got = page.evaluate(_STATE)
    assert abs(got["left"] - (got["vw"] - got["right"])) < 0.6, got
    assert abs(got["panel"]["w"] - got["item"]["w"]) < 0.6, got
    assert abs(got["left"] - (got["panel"]["l"] + got["panel"]["w"]) - 16) < 0.6, got
    assert abs(got["item"]["l"] - got["right"] - 16) < 0.6, got
    assert abs(got["item"]["w"] - side_max(got["vw"], got["rem"])) < 0.6, got


def test_aside_below_its_paragraph_has_a_quarter_chunk_padding(
    page: Page, interactive_server: str
):
    _load(page, interactive_server, "asides", width=1024)
    page.click("#call-a-one")
    pad = page.evaluate(
        """() => { const cs = getComputedStyle(document.getElementById('a-one'));
            return [cs.paddingTop, cs.paddingRight, cs.paddingBottom, cs.paddingLeft]; }"""
    )
    assert pad == ["12px"] * 4


def test_aside_padding_is_a_third_chunk(page: Page, interactive_server: str):
    _load(page, interactive_server, "asides", width=1600)
    pad = page.evaluate(
        """() => { const cs = getComputedStyle(document.querySelector('.aside.rsm-margin-item'));
            return [cs.paddingTop, cs.paddingRight, cs.paddingBottom, cs.paddingLeft]; }"""
    )
    assert pad == ["16px"] * 4


def test_without_js_text_is_dead_centre(browser: Browser, interactive_server: str):
    ctx = browser.new_context(
        java_script_enabled=False, viewport={"width": 1600, "height": 900}
    )
    try:
        page = ctx.new_page()
        page.goto(f"{interactive_server}/asides.html", wait_until="load")
        got = page.evaluate(
            """() => { const m = document.querySelector('.manuscript').getBoundingClientRect();
                const a = document.querySelector('.aside');
                return {vw: document.documentElement.clientWidth, l: m.left, r: m.right,
                    strip: getComputedStyle(document.querySelector('.rail-strip')).display,
                    aside: getComputedStyle(a).position, shown: a.getClientRects().length > 0,
                    inText: a.getBoundingClientRect().right <= m.right + 0.5}; }"""
        )
        assert abs(got["l"] - (got["vw"] - got["r"])) < 0.6, got
        assert abs((got["r"] - got["l"]) - 42 * 16) < 0.6, got
        assert got["strip"] == "none", got
        assert got["aside"] == "static" and got["shown"] and got["inText"], got
    finally:
        ctx.close()


# The strip button in the panel's heading row (decision 3).

HEAD_BTN = ".proof-rail .rail-head .rail-head-views"
FOLD_BTN = ".rail-strip .rail-strip-fold"


def _box(page: Page, sel: str):
    return page.locator(sel).first.evaluate(
        "e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; }"
    )


def test_head_button_unfolds_the_strip(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=1600)
    page.click('.rail-strip-btn[data-view="contents"]')
    head = page.locator(HEAD_BTN)
    expect(head).to_be_visible()
    expect(page.locator(".rail-strip")).to_be_hidden()
    # Gray at rest, like a strip button that is not pressed.
    plain = page.locator('.rail-strip-btn[data-view="reading"]').evaluate(
        "e => getComputedStyle(e).color"
    )
    page.mouse.move(1595, 895)
    assert head.evaluate("e => getComputedStyle(e).color") == plain
    assert head.get_attribute("aria-expanded") == "false"

    head.click()
    expect(page.locator(".rail-strip")).to_be_visible()
    fold = page.locator(FOLD_BTN)
    expect(fold).to_be_visible()
    assert fold.get_attribute("aria-pressed") == "true"
    # The strip's first item is the pressed button, centred on the smaller
    # button in the heading box, so the strip seems to grow from it.
    first = page.locator(".rail-strip > *").first
    assert first.evaluate("e => e.classList.contains('rail-strip-fold')")
    a, b = _box(page, HEAD_BTN), _box(page, FOLD_BTN)
    assert abs(a[0] + a[2] / 2 - b[0] - b[2] / 2) < 0.6, (a, b)
    assert abs(a[1] + a[3] / 2 - b[1] - b[3] / 2) < 0.6, (a, b)
    expect(page.locator('.rail-strip-btn[data-view="contents"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    # The unfolded strip covers the panel.
    top = page.evaluate(
        "([x, y]) => !!document.elementFromPoint(x, y).closest('.rail-strip')",
        [b[0] + b[2] / 2, b[1] + b[3] / 2],
    )
    assert top

    # Pressing it again folds the strip.
    fold.click()
    expect(page.locator(".rail-strip")).to_be_hidden()
    assert head.get_attribute("aria-expanded") == "false"

    # Choosing a view from the unfolded strip folds it and shows the view.
    head.click()
    page.click('.rail-strip-btn[data-view="notation"]')
    expect(page.locator(".rail-strip")).to_be_hidden()
    expect(page.locator(".proof-rail")).to_have_class(
        re.compile(r"\bdoc-view-notation\b")
    )
    assert page.evaluate(
        "() => document.documentElement.classList.contains('rail-open')"
    )


def test_strip_buttons_are_one_chunk_square(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=1600)
    sizes = page.evaluate(
        """() => [...document.querySelectorAll('.rail-strip .rail-strip-btn')]
            .filter(b => b.getClientRects().length)
            .map(b => { const r = b.getBoundingClientRect(); return [r.width, r.height]; })"""
    )
    assert len(sizes) > 5, sizes
    assert all(abs(w - 48) < 0.1 and abs(h - 48) < 0.1 for w, h in sizes), sizes


_HEAD_GEOM = """() => {
    const r = document.querySelector('.proof-rail').getBoundingClientRect();
    const h = document.querySelector('.proof-rail .rail-head');
    const b = h.querySelector('.rail-head-views').getBoundingClientRect();
    const title = h.querySelector('.rail-title');
    const t = title.getBoundingClientRect();
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
    const hb = h.getBoundingClientRect();
    const cs = getComputedStyle(h);
    const border = parseFloat(cs.borderLeftWidth);
    const close = h.querySelector('.rail-head-close');
    const cb = close.getBoundingClientRect();
    const shown = [...h.children].filter(c => c.getClientRects().length && c !== close);
    const before = Math.max(...shown.map(c => c.getBoundingClientRect().right));
    return {rem, border, dl: hb.left - r.left, dt: hb.top - r.top,
        bl: b.left - hb.left - border, bw: b.width, bh: b.height,
        headTop: hb.top, headBottom: hb.bottom, headRight: hb.right,
        btnMid: (b.top + b.bottom) / 2, headMid: (hb.top + hb.bottom) / 2,
        close: {l: cb.left, r: cb.right, w: cb.width, h: cb.height, mid: (cb.top + cb.bottom) / 2,
            margin: parseFloat(getComputedStyle(close).marginRight),
            label: close.getAttribute('aria-label'), tip: close.dataset.tip},
        beforeClose: before, toName: t.left - b.right,
        children: [...h.children].map(c => c.className)};
}"""


def test_head_button_in_every_view(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=1600)
    page.click('.rail-strip-btn[data-view="contents"]')
    where = _box(page, HEAD_BTN)
    # The heading box starts a third chunk in from the panel's left and top
    # edges and is one chunk tall (rsm-0m3u). Inside its border it has a sixth
    # chunk of padding at each side. Its buttons are two thirds of a chunk
    # square, centred on its height: the views button first, the view's name
    # a twelfth chunk after it, and Close at the end, a twelfth chunk after
    # what comes before it. Close moves by its right margin so that its cross
    # is over the pin icons (test_pin.py checks that), the same in every view.
    for view in ("contents", "notation", "steps", "state", "pinned", "reading"):
        if view != "contents":
            page.locator(HEAD_BTN).click()
            page.click(f'.rail-strip-btn[data-view="{view}"]')
        expect(page.locator(HEAD_BTN)).to_be_visible()
        assert _box(page, HEAD_BTN) == where, view
        g = page.evaluate(_HEAD_GEOM)
        rem = g["rem"]
        third, sixth, twelfth = rem, rem / 2, rem / 4
        where_g = (view, g)
        assert abs(g["dl"] - third) < 0.6 and abs(g["dt"] - third) < 0.6, where_g
        assert abs(g["bl"] - sixth) < 0.1, where_g
        assert abs(g["bw"] - 2 * third) < 0.1 and abs(g["bh"] - 2 * third) < 0.1, where_g
        assert abs(g["headBottom"] - g["headTop"] - 3 * rem) < 0.1, where_g
        assert abs(g["btnMid"] - g["headMid"]) < 0.6, where_g
        assert abs(g["toName"] - twelfth) < 0.6, where_g
        assert not any("rail-head-info" in c or "rail-hint" in c for c in g["children"]), where_g
        c = g["close"]
        assert c["label"] == "Close" and c["tip"] == "Close", where_g
        assert abs(c["w"] - 2 * third) < 0.1 and abs(c["h"] - 2 * third) < 0.1, where_g
        assert abs(c["mid"] - g["headMid"]) < 0.6, where_g
        assert abs(g["headRight"] - g["border"] - sixth - c["margin"] - c["r"]) < 0.6, where_g
        assert c["l"] - g["beforeClose"] > twelfth - 0.6, where_g
    # In Contents the list/graph switch sits right before Close.
    page.locator(HEAD_BTN).click()
    page.click('.rail-strip-btn[data-view="contents"]')
    g = page.evaluate(_HEAD_GEOM)
    assert abs(g["close"]["l"] - g["beforeClose"] - 0.25 * g["rem"]) < 0.6, g


def test_phone_pinned_sheet_keeps_its_heading_box(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=390)
    page.click('.rail-strip-btn[data-view="pinned"]')
    expect(page.locator(".proof-rail .rail-head")).to_be_visible()
    _pin_ref(page, "#thm-x")
    expect(page.locator(".proof-rail .rail-head")).to_be_visible()
    assert page.locator(".proof-rail .rail-title").inner_text() == "Pinned"


def test_close_button_closes_the_panel_and_the_strip(
    page: Page, interactive_server: str
):
    _load(page, interactive_server, "sidebar", width=1600)
    page.click('.rail-strip-btn[data-view="notation"]')
    page.locator(HEAD_BTN).click()
    expect(page.locator(".rail-strip")).to_be_visible()
    page.locator(".proof-rail .rail-head-close").click()
    assert not page.evaluate(
        "() => document.documentElement.classList.contains('rail-open')"
    )
    assert not page.evaluate(
        "() => document.documentElement.classList.contains('rail-strip-unfolded')"
    )
    expect(page.locator(".proof-rail")).to_be_hidden()
    expect(page.locator(".rail-strip")).to_be_visible()
    # Focus goes where Escape sends it: the strip button of the view.
    assert page.evaluate(
        "() => document.activeElement.matches('.rail-strip-btn[data-view=\"notation\"]')"
    )


def test_contents_switch_in_the_panel(page: Page, interactive_server: str):
    for width in (1280, 1920):
        _load(page, interactive_server, "sidebar", width=width)
        page.click('.rail-strip-btn[data-view="contents"]')
        btns = page.locator(".proof-rail .rail-toc-switch .toc-switch-btn")
        info = btns.evaluate_all(
            """els => els.map(b => { const r = b.getBoundingClientRect();
                return {w: r.width, h: r.height, tip: b.dataset.tip || null,
                    title: b.getAttribute('title')}; })"""
        )
        assert len(info) == 2, info
        rem = page.evaluate("() => parseFloat(getComputedStyle(document.documentElement).fontSize)")
        # A tile of the segmented control: the 20px icon, a sixth chunk of
        # padding at each side and a twelfth chunk above and below it.
        for b in info:
            assert abs(b["w"] - (20 + rem)) < 0.1 and abs(b["h"] - (20 + rem / 2)) < 0.1, (
                width, info)
            assert b["tip"] and b["title"] is None, info
    # The contents block in the page keeps the browser's title tooltip.
    page_btns = page.locator(".manuscript .toc .toc-switch-btn")
    assert page_btns.count() == 2
    assert all(t for t in page_btns.evaluate_all("els => els.map(b => b.title)"))
    # A pressed button shows no tooltip.
    pressed = page.locator(
        '.proof-rail .rail-toc-switch .toc-switch-btn[aria-pressed="true"]'
    )
    pressed.hover()
    page.wait_for_timeout(600)
    expect(page.locator("#rsm-ui-tip")).to_be_hidden()


_WHERE = """() => {
    const w = document.querySelector('.proof-rail .rail-proof-where');
    if (!w || !w.getClientRects().length) return null;
    const card = document.querySelector('.proof-rail .rail-proof');
    const cardTop = card.getBoundingClientRect().top + parseFloat(getComputedStyle(card).borderTopWidth)
        + parseFloat(getComputedStyle(card).paddingTop);
    const probe = document.createElement('span');
    probe.style.cssText = 'font-size: var(--text-sm); color: var(--text-subtle)';
    w.appendChild(probe);
    const want = getComputedStyle(probe);
    const wantSize = want.fontSize, wantColor = want.color;
    probe.style.color = 'var(--text-action)';
    const wantLink = getComputedStyle(probe).color;
    probe.remove();
    const cs = getComputedStyle(w);
    const links = [...w.querySelectorAll('a')];
    return {text: w.textContent, top: w.getBoundingClientRect().top, cardTop,
        rem: parseFloat(getComputedStyle(document.documentElement).fontSize),
        size: cs.fontSize, color: cs.color, wantSize, wantColor, wantLink,
        links: links.map(a => ({text: a.textContent, color: getComputedStyle(a).color,
            href: a.getAttribute('href')})),
        // The colour of each piece of text outside the links: wrap it to read it.
        plainColors: [...w.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim())
            .map(n => { const s = document.createElement('span'); n.replaceWith(s);
                s.appendChild(n); const c = getComputedStyle(s).color;
                s.replaceWith(n); return c; }),
        title: document.querySelector('.proof-rail-item.shown .rail-collapsed-title').textContent};
}"""


def test_proof_state_names_the_proof_and_the_step(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=1600)
    page.click('.rail-strip-btn[data-view="state"]')
    step = page.locator(".manuscript #st-1")
    step.scroll_into_view_if_needed()
    step.click()
    page.wait_for_timeout(200)
    g = page.evaluate(_WHERE)
    assert g is not None
    num = step.get_attribute("data-menu-label").split(" ", 1)[1]
    assert g["text"] == f"Proof of {g['title']}, step {num}", g
    # Only the name and the step number are links, in --text-action. The rest
    # ("Proof of", ", step") is plain text in --text-subtle.
    assert [a["text"] for a in g["links"]] == [g["title"], num], g
    assert g["links"][1]["href"] == "#st-1", g
    assert g["plainColors"] and all(c == g["wantColor"] for c in g["plainColors"]), g
    assert g["size"] == g["wantSize"] and g["color"] == g["wantColor"], g
    assert all(a["color"] == g["wantLink"] for a in g["links"]), g
    assert abs(g["top"] - g["cardTop"]) < 0.6, g
    # Clicking the step link jumps to it, as the rows of this view do.
    page.evaluate("() => window.scrollTo(0, 0)")
    page.locator(".proof-rail .rail-proof-where a").nth(1).click()
    page.wait_for_function("() => location.hash === '#st-1'")
    # Only in Proof state.
    page.locator(HEAD_BTN).click()
    page.click('.rail-strip-btn[data-view="steps"]')
    assert page.evaluate(_WHERE) is None
    # Hidden while the proof is folded.
    page.locator(HEAD_BTN).click()
    page.click('.rail-strip-btn[data-view="state"]')
    assert page.evaluate(_WHERE) is not None
    page.evaluate(
        """() => document.querySelector('.proof-rail').classList.add('proof-collapsed')"""
    )
    assert page.evaluate(_WHERE) is None


# A proof with no theorem before it and no section around it.
UNNAMED_PROOF = """\
# Unnamed

Some text before the proof.

:proof:
  :step: {:label: st-a} First, a claim.::
  :step: {:label: st-b} :qed: Done.::
::
"""


def test_proof_state_line_of_a_proof_with_no_name(page: Page, tmp_path):
    html = rsm.build(
        UNNAMED_PROOF, handrails=True, lint=False, standalone=True, sidebar=True
    )
    out = tmp_path / "unnamed.html"
    out.write_text(html)
    page.set_viewport_size({"width": 1600, "height": 900})
    page.goto(out.as_uri(), wait_until="load")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.click('.rail-strip-btn[data-view="state"]')
    page.locator(".manuscript #st-b").click()
    page.wait_for_timeout(200)
    g = page.evaluate(_WHERE)
    assert g is not None
    num = (
        page.locator(".manuscript #st-b")
        .get_attribute("data-menu-label")
        .split(" ", 1)[1]
    )
    # "Proof, step <n>": only the number is a link, the rest is plain text.
    assert g["text"] == f"Proof, step {num}", g
    assert [a["text"] for a in g["links"]] == [num], g
    assert g["links"][0]["href"] == "#st-b", g
    assert g["plainColors"] and all(c == g["wantColor"] for c in g["plainColors"]), g
    assert all(a["color"] == g["wantLink"] for a in g["links"]), g


@pytest.mark.parametrize("name", ["margin_none", "sidebar"])
def test_page_colour_fills_the_window_in_dark_mode(
    page: Page, interactive_server: str, name
):
    """The body is a size container, which stops its background from painting
    the whole window, so the root carries the page colour too."""
    page.emulate_media(color_scheme="dark")
    _load(page, interactive_server, name, width=1280)
    got = page.evaluate(
        """() => [getComputedStyle(document.documentElement).backgroundColor,
            getComputedStyle(document.body).backgroundColor]"""
    )
    assert got[0] == got[1] and got[0] != "rgba(0, 0, 0, 0)", got


def test_phone_tabs_keep_one_size(page: Page, interactive_server: str):
    """Phones keep their sheet as it was: the active tab is as large as the
    other one (the --h5-size view name is for the desktop heading row)."""
    _load(page, interactive_server, "sidebar", width=390)
    page.click('.rail-strip-btn[data-view="document"]')
    expect(page.locator(".proof-rail.open")).to_be_visible()
    sizes = page.locator(".rail-subtabs-document .rail-tab").evaluate_all(
        "els => els.map(t => [t.getAttribute('aria-selected'), getComputedStyle(t).fontSize])"
    )
    assert len(sizes) == 2 and sizes[0][1] == sizes[1][1], sizes


@pytest.mark.parametrize("width", [700, 767])
def test_small_screen_uses_the_reading_width(
    page: Page, interactive_server: str, width
):
    _load(page, interactive_server, "sidebar", width=width)
    w = page.evaluate(
        "() => document.querySelector('main.manuscriptwrapper').getBoundingClientRect().width"
    )
    # The normal Reading width, 14 chunks, at the 14px root.
    assert abs(w - MEASURES["normal"] * 14) < 0.6, w


def test_head_and_fold_buttons_say_switch_view(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=1600)
    for sel in (HEAD_BTN, FOLD_BTN):
        btn = page.locator(sel)
        assert btn.get_attribute("aria-label") == "Switch view", sel
        assert btn.get_attribute("data-tip") == "Switch view", sel


def test_strip_folds_after_copy_link(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=1600)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.click('.rail-strip-btn[data-view="contents"]')
    page.locator(HEAD_BTN).click()
    expect(page.locator(".rail-strip")).to_be_visible()
    page.click(".rail-strip .rail-share-view")
    expect(page.locator(".rail-strip")).to_be_hidden()
    assert page.locator(HEAD_BTN).get_attribute("aria-expanded") == "false"
    assert page.evaluate(
        "() => document.documentElement.classList.contains('rail-open')"
    )


def test_strip_folds_on_a_click_outside_it(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=1600)
    page.click('.rail-strip-btn[data-view="contents"]')
    page.locator(HEAD_BTN).click()
    expect(page.locator(".rail-strip")).to_be_visible()
    # A click inside the strip that is not a button leaves it unfolded.
    page.locator(".rail-strip .rail-strip-sep").last.click(force=True)
    expect(page.locator(".rail-strip")).to_be_visible()
    # A click on the text folds it, and the panel stays open.
    page.mouse.click(800, 600)
    expect(page.locator(".rail-strip")).to_be_hidden()
    assert page.locator(HEAD_BTN).get_attribute("aria-expanded") == "false"
    assert page.evaluate(
        "() => document.documentElement.classList.contains('rail-open')"
    )


# Pins (decisions 6 to 11).


def _pin_ref(page: Page, href: str) -> None:
    ref = page.locator(f'.manuscript a.reference[href="{href}"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    pin = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{href}"]').last
    expect(pin).to_be_visible(timeout=3000)
    pin.click()
    expect(page.locator(f'{PINS}[data-pin-target="{href}"]')).to_have_count(1)
    page.mouse.move(1595, 895)
    page.wait_for_timeout(300)


_PINS_GEOM = """() => {
    const rail = document.querySelector('.proof-rail');
    const head = rail.querySelector('.rail-head');
    const pins = [...rail.querySelectorAll('.rail-pinned-body > [data-pin-target]')];
    const r = rail.getBoundingClientRect();
    const zones = (p) => [...p.children].filter(z => /-zone\\b/.test(z.className)).map(z => ({
        cls: z.className.split(' ')[0], w: z.getBoundingClientRect().width,
        shown: getComputedStyle(z).display !== 'none'}));
    const dots = [...rail.querySelectorAll('.hr-border-dots')];
    return {
        rem: parseFloat(getComputedStyle(document.documentElement).fontSize),
        headShown: getComputedStyle(head).display !== 'none',
        title: rail.querySelector('.rail-title').textContent,
        line: head.getBoundingClientRect().bottom,
        firstTop: pins[0].getBoundingClientRect().top,
        panelLeft: r.left,
        pinLefts: pins.map(p => p.getBoundingClientRect().left),
        between: pins.slice(1).map((p, i) => p.getBoundingClientRect().top - pins[i].getBoundingClientRect().bottom),
        zoom: pins.map(p => getComputedStyle(p).zoom),
        zones: zones(pins[0]),
        nestedCollapse: [...rail.querySelectorAll('.rail-pinned-body .hr-offset > .hr-collapse-zone')]
            .filter(z => getComputedStyle(z).display !== 'none').length,
        dots: dots.map(d => ({vis: getComputedStyle(d).visibility, w: d.getBoundingClientRect().width})),
    };
}"""


def test_pins(page: Page, interactive_server: str):
    _load(page, interactive_server, "sidebar", width=1600)
    _pin_ref(page, "#st-1")
    _pin_ref(page, "#thm-x")
    g = page.evaluate(_PINS_GEOM)
    rem = g["rem"]
    third, sixth = rem, rem / 2
    # Decision 3: the Pinned view keeps a heading row.
    assert g["headShown"] and g["title"] == "Pinned", g
    # Each pin is a card (rsm-0m3u). The first starts the panel's gap, a third
    # chunk, below the heading box, each starts the panel's padding from its
    # outer edge, and the cards are a sixth chunk apart.
    assert abs(g["firstTop"] - g["line"] - third) < 0.6, g
    for left in g["pinLefts"]:
        assert abs(left - g["panelLeft"] - third) < 0.6, g
    for d in g["between"]:
        assert abs(d - sixth) < 0.6, g
    # Decision 6: everything in a pin is scaled by 0.8.
    assert g["zoom"] == ["0.8"] * len(g["zoom"]), g
    # Decision 8: no collapse zone, so the left column is the border and the
    # spacer zone, 2/3 chunk scaled by 0.8.
    shown = {z["cls"]: z["w"] for z in g["zones"] if z["shown"]}
    assert "hr-collapse-zone" not in shown, g
    assert abs(shown["hr-border-zone"] - 0.8 * rem) < 0.1, g
    assert abs(shown["hr-spacer-zone"] - 0.8 * rem) < 0.1, g
    assert g["nestedCollapse"] == 0, g
    # Decision 10: the info zone keeps its width (3rem), scaled by 0.8.
    assert abs(shown["hr-info-zone"] - 0.8 * 3 * rem) < 0.1, g
    # Decision 6: menu dots are hidden but keep their space.
    assert g["dots"] and all(d["vis"] == "hidden" and d["w"] > 0 for d in g["dots"]), g


class TestHeadingsFollowTextSize:
    """The reader's text size setting scales headings with the text."""

    SCALE = {"1": 0.9, "2": 1.0, "3": 1.12, "4": 1.25}

    @pytest.mark.parametrize("size", ["1", "2", "3", "4"])
    def test_section_heading_scales_with_the_text(
        self, page: Page, interactive_server: str, size
    ):
        _load(page, interactive_server, "algorithm-numbering-none")
        base = page.evaluate(
            "() => parseFloat(getComputedStyle(document.querySelector('.manuscript h2')).fontSize)"
        )
        page.evaluate(
            f"() => document.documentElement.setAttribute('data-reading-size', '{size}')"
        )
        got = page.evaluate(
            "() => parseFloat(getComputedStyle(document.querySelector('.manuscript h2')).fontSize)"
        )
        assert got == pytest.approx(base * self.SCALE[size], abs=0.05)
