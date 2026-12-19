"""The sidebar borrows the design language of Studio's drawers (rsm-0m3u).

Leo approved each part from screenshots on 2026-12-19. These tests read
computed styles and compare them with the BRAIID tokens of each decision,
resolved in the same place, so they hold in light and dark mode and at every
root size. Screenshots of the same states are in tests/visual/test_sidebar.py.
"""

import re

import pytest
from playwright.sync_api import Page, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

DESKTOP = 1600
PHONE = 390

# The value that a declaration resolves to inside the panel: a probe element
# in the panel takes the declaration, and its computed value is read back.
_RESOLVE = """([prop, value, where]) => {
    const host = document.querySelector(where || '.proof-rail');
    const el = document.createElement('div');
    el.style.cssText = 'position:absolute;visibility:hidden;box-sizing:content-box;'
        + (prop.startsWith('border') ? 'border-style:solid;' : '');
    el.style.setProperty(prop, value);
    host.appendChild(el);
    const v = getComputedStyle(el).getPropertyValue(prop);
    el.remove();
    return v;
}"""


def _load(page: Page, server: str, width: int, name: str = "sidebar", dark=False):
    page.set_viewport_size({"width": width, "height": 900})
    if dark:
        page.emulate_media(color_scheme="dark")
    page.goto(f"{server}/{name}.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.goto(f"{server}/{name}.html", wait_until="load")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(200)


def _tok(page: Page, prop: str, value: str, where: str | None = None) -> str:
    return page.evaluate(_RESOLVE, [prop, value, where])


def _px(page: Page, value: str) -> float:
    return float(_tok(page, "width", value).removesuffix("px"))


def _style(page: Page, sel: str, *props: str, pseudo: str | None = None) -> dict:
    return page.locator(sel).first.evaluate(
        """(e, [props, pseudo]) => { const cs = getComputedStyle(e, pseudo);
            return Object.fromEntries(props.map(p => [p, cs.getPropertyValue(p)])); }""",
        [list(props), pseudo],
    )


def _box(page: Page, sel: str) -> dict:
    return page.locator(sel).first.evaluate(
        "e => { const b = e.getBoundingClientRect();"
        " return {l: b.left, t: b.top, r: b.right, b: b.bottom, w: b.width, h: b.height}; }"
    )


def _open(page: Page, view: str) -> None:
    btn = page.locator(f'.rail-strip-btn[data-view="{view}"]')
    if page.evaluate("() => document.documentElement.classList.contains('rail-open')"):
        if btn.get_attribute("aria-pressed") == "true":
            return
        if not page.locator(".rail-strip").is_visible():
            page.click(".proof-rail .rail-head-views")
    btn.click()
    expect(page.locator(".proof-rail.open")).to_be_visible()
    page.mouse.move(5, 895)
    page.wait_for_timeout(300)


def _phone_tab(page: Page, view: str) -> None:
    page.click(f'.proof-rail .rail-tab[data-view="{view}"]')
    page.wait_for_timeout(200)


def _select_proof(page: Page) -> None:
    step = page.locator(".manuscript #st-1")
    step.scroll_into_view_if_needed()
    step.click()
    page.mouse.move(5, 895)
    page.wait_for_timeout(300)


def _pin(page: Page, href: str) -> None:
    ref = page.locator(f'.manuscript a.reference[href="{href}"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    pin = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{href}"]').last
    expect(pin).to_be_visible(timeout=3000)
    pin.click()
    expect(page.locator(f'.rail-pinned-body > [data-pin-target="{href}"]')).to_have_count(1)
    page.mouse.move(5, 895)
    page.wait_for_timeout(300)


def _section(view: str) -> str:
    return {
        "contents": ".rail-document",
        "notation": ".rail-document",
        "document": ".rail-document",
        "steps": ".rail-proof",
        "state": ".rail-proof",
        "proof": ".rail-proof",
        "pinned": ".rail-pinned",
        "reading": ".rail-reading",
    }[view]


# ---- 1. The panel and the phone sheet ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_panel_is_a_studio_pane(page: Page, interactive_server: str, width, dark):
    _load(page, interactive_server, width, dark=dark)
    _open(page, "reading")
    s = _style(
        page, ".proof-rail", "background-color", "border-top-width", "border-left-width",
        "padding-top", "padding-right", "padding-bottom", "padding-left", "row-gap",
    )
    third = _tok(page, "padding-top", "var(--chunk-third)")
    assert s["background-color"] == _tok(page, "color", "var(--surface-primary)"), s
    assert s["border-top-width"] == "0px" and s["border-left-width"] == "0px", s
    for side in ("top", "right", "bottom", "left"):
        assert s[f"padding-{side}"] == third, s
    assert s["row-gap"] == third, s


# ---- 2. The heading box ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_heading_box(page: Page, interactive_server: str, dark):
    _load(page, interactive_server, DESKTOP, dark=dark)
    for view in ("contents", "notation", "steps", "state", "pinned", "reading"):
        _open(page, view)
        h = _style(
            page, ".proof-rail .rail-head", "background-color", "border-top-width",
            "border-top-style", "border-top-color", "border-top-left-radius",
            "padding-left", "padding-right",
        )
        assert h["background-color"] == _tok(page, "color", "var(--surface-hover)"), view
        assert h["border-top-width"] == _tok(page, "border-top-width", "var(--border-extrathin)"), view
        assert h["border-top-style"] == "solid", view
        assert h["border-top-color"] == _tok(page, "color", "var(--border-primary)"), view
        assert h["border-top-left-radius"] == _tok(page, "border-top-left-radius", "var(--radius-lg)"), view
        assert h["padding-left"] == h["padding-right"] == _tok(page, "padding-left", "var(--chunk-sixth)"), view
        box = _box(page, ".proof-rail .rail-head")
        assert abs(box["h"] - _px(page, "var(--chunk)")) < 0.1, (view, box)
        t = _style(page, ".proof-rail .rail-title", "font-family", "font-weight", "font-size")
        assert t["font-family"] == _tok(page, "font-family", "var(--font-heading)"), view
        assert t["font-weight"] == "600", view
        assert t["font-size"] == _tok(page, "font-size", "var(--h4-size)"), view
        side = _px(page, "calc(2 * var(--chunk-third))")
        for btn in (".rail-head-views", ".rail-head-close"):
            b = _box(page, f".proof-rail .rail-head {btn}")
            assert abs(b["w"] - side) < 0.1 and abs(b["h"] - side) < 0.1, (view, btn, b)
            # Inside the box, centred on its height.
            assert b["l"] >= box["l"] and b["r"] <= box["r"], (view, btn)
            assert abs((b["t"] + b["b"]) / 2 - (box["t"] + box["b"]) / 2) < 0.6, (view, btn)


# ---- 3. The card around a view's content ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_view_content_sits_in_a_card(page: Page, interactive_server: str, width, dark):
    _load(page, interactive_server, width, dark=dark)
    views = (
        ("contents", "notation", "steps", "state", "pinned", "reading")
        if width == DESKTOP
        else ("document", "proof", "pinned", "reading")
    )
    for view in views:
        _open(page, view)
        sel = f".proof-rail {_section(view)}"
        c = _style(
            page, sel, "background-color", "border-top-width", "border-top-style",
            "border-top-color", "border-top-left-radius", "padding-top", "padding-left",
        )
        assert c["background-color"] == _tok(page, "color", "var(--surface-page)"), view
        assert c["border-top-width"] == _tok(page, "border-top-width", "var(--border-thin)"), view
        assert c["border-top-style"] == "solid", view
        assert c["border-top-color"] == _tok(page, "color", "var(--border-primary)"), view
        assert c["border-top-left-radius"] == _tok(
            page, "border-top-left-radius", "calc(var(--radius-lg) + var(--border-thin))"
        ), view
        sixth = _tok(page, "padding-top", "var(--chunk-sixth)")
        assert c["padding-top"] == sixth and c["padding-left"] == sixth, view
        # The panel's gap separates the heading box from the card.
        head, card = _box(page, ".proof-rail .rail-head"), _box(page, sel)
        assert abs(card["t"] - head["b"] - _px(page, "var(--chunk-third)")) < 0.6, view


# ---- 4. Empty states ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_empty_states_are_centred_upright_and_subtle(
    page: Page, interactive_server: str, dark
):
    _load(page, interactive_server, DESKTOP, dark=dark)
    _open(page, "notation")
    # Notation shows its empty state only for a document with no symbols; the
    # rule is checked on an element of that class in the Notation view.
    page.evaluate(
        "() => { const e = document.createElement('div'); e.className = 'rail-notation-empty';"
        " e.textContent = 'x'; document.querySelector('.rail-notation').appendChild(e); }"
    )
    checks = [(".rail-notation-empty", "notation"), (".rail-pinned-empty", "pinned"),
              (".rail-proof-empty-hint", "steps")]
    for sel, view in checks:
        _open(page, view)
        if view == "steps":
            # The Proof views follow the proof that the reader is in; outside
            # any proof they show this empty state.
            page.evaluate("() => document.querySelector('.proof-rail').classList.add('no-proof')")
        expect(page.locator(f".proof-rail {sel}")).to_be_visible()
        s = _style(page, f".proof-rail {sel}", "text-align", "font-style", "color",
                   "padding-top", "padding-left", "margin-top")
        assert s["text-align"] == "center", (sel, s)
        assert s["font-style"] == "normal", (sel, s)
        assert s["color"] == _tok(page, "color", "var(--text-subtle)"), (sel, s)
        assert s["padding-top"] == _tok(page, "padding-top", "calc(2 * var(--chunk-third))"), sel
        assert s["padding-left"] == _tok(page, "padding-left", "var(--chunk-third)"), sel
        assert s["margin-top"] == "0px", sel


# ---- 5. No hint ----


@pytest.mark.parametrize("width", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_no_hint_anywhere(page: Page, interactive_server: str, width):
    _load(page, interactive_server, width)
    views = (
        ("contents", "notation", "steps", "state", "pinned", "reading")
        if width == DESKTOP
        else ("document", "proof", "pinned", "reading")
    )
    for view in views:
        _open(page, view)
        assert page.locator(".rail-hint, .rail-head-info, [data-hint]").count() == 0, view


# ---- 6. Phone tabs: the scope's name and a segmented control ----


def _segmented(page: Page, tiles: str, on: str) -> None:
    """Studio's SegmentedControl: gray tiles a twelfth chunk apart with small
    inner corners and round outer ends; the open tile is blue and raised."""
    gap = page.locator(tiles).first.evaluate("e => getComputedStyle(e.parentElement).columnGap")
    assert gap == _tok(page, "column-gap", "var(--chunk-twelfth)"), gap
    els = page.locator(tiles)
    n = els.count()
    assert n >= 2
    xl = _tok(page, "border-top-left-radius", "var(--radius-xl)")
    tw = _tok(page, "border-top-left-radius", "var(--chunk-twelfth)")
    gray = _tok(page, "color", "var(--gray-100)")
    # --dark on --gray-100 is below the WCAG AA contrast, so the text of a
    # tile that is not open is one step stronger.
    dark = _tok(page, "color", "var(--extra-dark)")
    blue = _tok(page, "color", "var(--blue-300)")
    black = _tok(page, "color", "var(--almost-black)")
    shadow = _tok(page, "box-shadow", "var(--shadow-soft), var(--shadow-strong)")
    for i in range(n):
        s = els.nth(i).evaluate(
            """(e, on) => { const cs = getComputedStyle(e);
                return {tl: cs.borderTopLeftRadius, tr: cs.borderTopRightRadius,
                    bg: cs.backgroundColor, color: cs.color, shadow: cs.boxShadow,
                    border: cs.borderTopWidth, on: e.matches(on)}; }""",
            on,
        )
        assert s["tl"] == (xl if i == 0 else tw), (i, s)
        assert s["tr"] == (xl if i == n - 1 else tw), (i, s)
        assert s["border"] == "0px", (i, s)
        if s["on"]:
            assert s["bg"] == blue and s["color"] == black and s["shadow"] == shadow, (i, s)
        else:
            assert s["bg"] == gray and s["color"] == dark and s["shadow"] == "none", (i, s)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize(
    "scope, name, tabs", [("document", "Document", ("doc-map", "notation")),
                          ("proof", "Proof", ("proof-map", "state"))]
)
def test_phone_heading_box_has_the_scope_name_and_tabs(
    page: Page, interactive_server: str, scope, name, tabs, dark
):
    _load(page, interactive_server, PHONE, dark=dark)
    _open(page, scope)
    for tab in tabs:
        _phone_tab(page, tab)
        title = page.locator(".proof-rail .rail-title")
        expect(title).to_be_visible()
        assert title.inner_text() == name
        t = _style(page, ".proof-rail .rail-title", "font-family", "font-size", "font-weight")
        assert t["font-family"] == _tok(page, "font-family", "var(--font-heading)")
        assert t["font-size"] == _tok(page, "font-size", "var(--h4-size)")
        assert t["font-weight"] == "600"
        head = _box(page, ".proof-rail .rail-head")
        row = _box(page, f".proof-rail .rail-subtabs-{scope}")
        tb = _box(page, ".proof-rail .rail-title")
        # Name at the left, tabs at the right, all in the box of one chunk.
        assert tb["r"] <= row["l"], (tb, row)
        inset = _px(page, "var(--chunk-sixth)") + _px(page, "var(--border-extrathin)")
        assert abs(head["r"] - row["r"] - inset) < 0.6, (head, row)
        assert abs(tb["l"] - head["l"] - _px(page, "var(--chunk-third)") - _px(page, "var(--border-extrathin)")) < 0.6
        assert abs(head["h"] - _px(page, "var(--chunk)")) < 0.1, head
        _segmented(page, f".proof-rail .rail-subtabs-{scope} .rail-tab", ".active")


# ---- 7. Pinned ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_each_pin_is_a_card(page: Page, interactive_server: str, width, dark):
    _load(page, interactive_server, width, dark=dark)
    _pin(page, "#st-1")
    _pin(page, "#thm-x")
    _open(page, "pinned")
    # The heading box stays, also on a phone.
    expect(page.locator(".proof-rail .rail-head")).to_be_visible()
    assert page.locator(".proof-rail .rail-title").inner_text() == "Pinned"
    sec = _style(page, ".proof-rail .rail-pinned", "background-color", "border-top-width",
                 "padding-top")
    assert sec["background-color"] == "rgba(0, 0, 0, 0)", sec
    assert sec["border-top-width"] == "0px" and sec["padding-top"] == "0px", sec
    pins = page.locator(".proof-rail .rail-pinned-body > [data-pin-target]")
    assert pins.count() == 2
    boxes = [pins.nth(i).evaluate(
        """e => { const b = e.getBoundingClientRect(); const cs = getComputedStyle(e);
            return {l: b.left, t: b.top, r: b.right, b: b.bottom, bg: cs.backgroundColor,
                border: cs.borderTopColor, style: cs.borderTopStyle,
                // Desktop pins are scaled by their zoom, so the used sizes are read
                // through it.
                bw: parseFloat(cs.borderTopWidth) * parseFloat(cs.zoom),
                pad: parseFloat(cs.paddingTop) * parseFloat(cs.zoom),
                radius: parseFloat(cs.borderTopLeftRadius) * parseFloat(cs.zoom)}; }"""
    ) for i in range(2)]
    for b in boxes:
        assert b["bg"] == _tok(page, "color", "var(--surface-page)"), b
        assert b["border"] == _tok(page, "color", "var(--border-primary)"), b
        assert b["style"] == "solid", b
        assert abs(b["bw"] - _px(page, "var(--border-thin)")) < 0.05, b
        assert abs(b["pad"] - _px(page, "var(--chunk-sixth)")) < 0.05, b
        assert abs(b["radius"] - _px(page, "calc(var(--radius-lg) + var(--border-thin))")) < 0.05, b
    assert abs(boxes[1]["t"] - boxes[0]["b"] - _px(page, "var(--chunk-sixth)")) < 0.6, boxes
    head = _box(page, ".proof-rail .rail-head")
    assert abs(boxes[0]["t"] - head["b"] - _px(page, "var(--chunk-third)")) < 0.6, boxes
    assert abs(boxes[0]["l"] - head["l"]) < 0.6 and abs(boxes[0]["r"] - head["r"]) < 0.6


# ---- 8. The Contents list and graph switch ----


CARD_SWITCH = ".proof-rail .rail-document > .rail-toc-switch"
HEAD_SWITCH = ".proof-rail .rail-head .rail-toc-switch"


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_contents_switch_is_a_segmented_control(page: Page, interactive_server: str, dark):
    _load(page, interactive_server, DESKTOP, dark=dark)
    _open(page, "contents")
    btns = f"{CARD_SWITCH} .toc-switch-btn"
    _segmented(page, btns, '[aria-pressed="true"]')
    page.click(f'{btns}[aria-pressed="false"]')
    page.mouse.move(5, 895)
    page.wait_for_timeout(200)
    _segmented(page, btns, '[aria-pressed="true"]')


@pytest.mark.parametrize("width", [1024, 1280, DESKTOP])
@pytest.mark.parametrize("tree", [True, False], ids=["graph", "list"])
def test_desktop_contents_switch_tops_the_card(page: Page, interactive_server: str, width, tree):
    # Beside the text the switch sits in the top right corner of the Contents
    # card, so the heading box holds the name and Close as in every other view
    # and the name is never cut off. The graph or list is under the switch.
    _load(page, interactive_server, width)
    _open(page, "contents")
    view = "tree" if tree else "list"
    page.click(f'{CARD_SWITCH} .toc-switch-btn[data-toc-view="{view}"]')
    page.mouse.move(5, 895)
    page.wait_for_timeout(200)
    expect(page.locator(HEAD_SWITCH)).to_have_count(0)
    expect(page.locator(CARD_SWITCH)).to_be_visible()
    title = page.locator(".proof-rail .rail-title")
    assert title.inner_text() == "Contents"
    cut = title.evaluate("e => e.scrollWidth > e.clientWidth")
    assert not cut, (width, title.evaluate("e => [e.scrollWidth, e.clientWidth]"))
    shown = page.evaluate(
        "() => [...document.querySelector('.proof-rail .rail-head').children]"
        ".filter(c => c.getClientRects().length).map(c => c.className)"
    )
    assert shown == ["rail-strip-btn rail-head-views", "rail-title", "rail-strip-btn rail-head-close"], shown
    card = _box(page, ".proof-rail .rail-document")
    sw = _box(page, CARD_SWITCH)
    inset = _px(page, "var(--border-thin)") + _px(page, "var(--chunk-sixth)")
    assert abs(sw["t"] - card["t"] - inset) < 0.6, (sw, card)
    assert abs(card["r"] - sw["r"] - inset) < 0.6, (sw, card)
    panel = _box(page, ".proof-rail .rail-doc-map")
    assert panel["t"] >= sw["b"] - 0.6, (panel, sw)


@pytest.mark.parametrize("width", [320, 360, 375, PHONE])
@pytest.mark.parametrize("tree", [True, False], ids=["graph", "list"])
def test_phone_contents_switch_tops_the_card(page: Page, interactive_server: str, width, tree):
    # On a phone too the switch is in the top right corner of the Contents
    # card. The heading box keeps the scope name and the tabs, and the name
    # is never cut off.
    _load(page, interactive_server, width)
    _open(page, "document")
    _phone_tab(page, "doc-map")
    view = "tree" if tree else "list"
    page.click(f'{CARD_SWITCH} .toc-switch-btn[data-toc-view="{view}"]')
    page.wait_for_timeout(200)
    expect(page.locator(HEAD_SWITCH)).to_have_count(0)
    title = page.locator(".proof-rail .rail-title")
    assert title.inner_text() == "Document"
    cut = title.evaluate("e => e.scrollWidth > e.clientWidth")
    assert not cut, (width, title.evaluate("e => [e.scrollWidth, e.clientWidth]"))
    expect(page.locator(".proof-rail .rail-subtabs-document")).to_be_visible()
    card = _box(page, ".proof-rail .rail-document")
    sw = _box(page, CARD_SWITCH)
    inset = _px(page, "var(--border-thin)") + _px(page, "var(--chunk-sixth)")
    assert abs(sw["t"] - card["t"] - inset) < 0.6, (sw, card)
    assert abs(card["r"] - sw["r"] - inset) < 0.6, (sw, card)
    panel = _box(page, ".proof-rail .rail-doc-map")
    assert panel["t"] >= sw["b"] - 0.6, (panel, sw)


# ---- 9. Notation's Rename button ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_rename_is_a_small_primary_button(page: Page, interactive_server: str, dark):
    _load(page, interactive_server, DESKTOP, dark=dark)
    _open(page, "notation")
    sel = ".proof-rail .rail-notation-apply"
    s = _style(
        page, sel, "background-color", "border-top-color", "border-top-width",
        "border-top-style", "color", "text-transform", "font-family", "font-weight",
        "font-size", "box-shadow", "border-top-left-radius", "padding-top", "padding-left",
    )
    p300 = _tok(page, "color", "var(--primary-300)")
    assert s["background-color"] == p300 and s["border-top-color"] == p300, s
    assert s["border-top-width"] == _tok(page, "border-top-width", "var(--border-thin)"), s
    assert s["border-top-style"] == "solid", s
    assert s["color"] == _tok(page, "color", "var(--almost-black)"), s
    assert s["text-transform"] == "uppercase", s
    assert s["font-family"] == _tok(page, "font-family", "var(--font-heading)"), s
    assert s["font-weight"] == "500", s
    assert s["font-size"] == _tok(page, "font-size", "var(--text-small)"), s
    assert s["box-shadow"] == _tok(page, "box-shadow", "var(--shadow-soft), var(--shadow-strong)"), s
    assert s["border-top-left-radius"] == _tok(page, "border-top-left-radius", "var(--radius-lg)"), s
    assert s["padding-top"] == _tok(page, "padding-top", "calc(var(--chunk-twelfth) - var(--border-thin))"), s
    assert s["padding-left"] == _tok(page, "padding-left", "calc(var(--chunk-sixth) - var(--border-thin))"), s


# ---- 10. Reading ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_reading_rows_are_segmented_controls(page: Page, interactive_server: str, width, dark):
    _load(page, interactive_server, width, dark=dark)
    _open(page, "reading")
    rows = page.locator(".proof-rail .reading-row:visible")
    assert rows.count() >= 4
    for i in range(rows.count()):
        control = rows.nth(i).get_attribute("data-control")
        _segmented(page, f'.proof-rail .reading-row[data-control="{control}"] .reading-opt',
                   ".active")


# ---- 11. The phone bottom bar ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_phone_bar(page: Page, interactive_server: str, dark):
    _load(page, interactive_server, PHONE, dark=dark)
    _open(page, "reading")
    bar = _style(page, ".rail-strip", "background-color", "border-top-left-radius",
                 "border-top-right-radius", "border-bottom-left-radius", "border-top-width",
                 "border-top-color", "border-left-width")
    assert bar["background-color"] == _tok(page, "color", "var(--surface-hover)"), bar
    xl = _tok(page, "border-top-left-radius", "var(--radius-xl)")
    assert bar["border-top-left-radius"] == xl and bar["border-top-right-radius"] == xl, bar
    assert bar["border-bottom-left-radius"] == "0px", bar
    assert bar["border-top-width"] == _tok(page, "border-top-width", "var(--border-extrathin)"), bar
    assert bar["border-top-color"] == _tok(page, "color", "var(--border-primary)"), bar
    assert bar["border-left-width"] == "0px", bar
    on = '.rail-strip-btn[data-view="reading"]'
    off = '.rail-strip-btn[data-view="pinned"]'
    for sel, pressed in ((on, True), (off, False)):
        b = _style(page, sel, "background-color", "box-shadow")
        assert b["background-color"] == "rgba(0, 0, 0, 0)" and b["box-shadow"] == "none", (sel, b)
        icon = _style(page, f"{sel} svg", "background-color", "color", "box-shadow",
                      "border-top-left-radius", "padding-top")
        label = _style(page, f"{sel} .rail-strip-label", "font-size", "font-weight", "font-family", "color")
        assert label["font-size"] == _tok(page, "font-size", "var(--text-sm)"), label
        # --text-subtle on the bar is below the WCAG AA contrast for small text.
        assert label["color"] == _tok(page, "color", "var(--text-body)"), label
        assert label["font-family"] == _tok(page, "font-family", "var(--font-body)"), label
        assert icon["padding-top"] == _tok(page, "padding-top", "calc(var(--chunk-sixth) - var(--border-thin))"), icon
        assert icon["border-top-left-radius"] == _tok(page, "border-top-left-radius", "var(--radius-lg)"), icon
        if pressed:
            assert icon["background-color"] == _tok(page, "color", "var(--blue-300)"), icon
            assert icon["color"] == _tok(page, "color", "var(--almost-black)"), icon
            assert icon["box-shadow"] == _tok(page, "box-shadow", "var(--shadow-strong)"), icon
            assert label["font-weight"] == "600", label
        else:
            assert icon["background-color"] == "rgba(0, 0, 0, 0)", icon
            assert icon["box-shadow"] == "none", icon
            assert label["font-weight"] == "400", label


# ---- 12. The desktop icon strip ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_desktop_strip(page: Page, interactive_server: str, dark):
    _load(page, interactive_server, DESKTOP, dark=dark)
    s = _style(page, ".rail-strip", "background-color", "border-top-width", "border-left-width")
    assert s["background-color"] == _tok(page, "color", "var(--surface-primary)"), s
    assert s["border-top-width"] == "0px" and s["border-left-width"] == "0px", s
    _open(page, "notation")
    page.click(".proof-rail .rail-head-views")
    expect(page.locator(".rail-strip")).to_be_visible()
    page.mouse.move(DESKTOP - 5, 895)
    page.wait_for_timeout(200)
    blue = _tok(page, "color", "var(--blue-300)")
    black = _tok(page, "color", "var(--almost-black)")
    strong = _tok(page, "box-shadow", "var(--shadow-strong)")
    for sel in ('.rail-strip-btn[data-view="notation"]', ".rail-strip-fold"):
        b = _style(page, f".rail-strip {sel}", "background-color", "color", "box-shadow")
        assert b == {"background-color": blue, "color": black, "box-shadow": strong}, (sel, b)
    plain = _style(page, '.rail-strip .rail-strip-btn[data-view="reading"]',
                   "background-color", "box-shadow")
    assert plain == {"background-color": "rgba(0, 0, 0, 0)", "box-shadow": "none"}, plain
    # The unfolded strip seems to grow from the views button: the fold button
    # is centred on it.
    a, f = _box(page, ".proof-rail .rail-head-views"), _box(page, ".rail-strip-fold")
    assert abs((a["l"] + a["r"]) / 2 - (f["l"] + f["r"]) / 2) < 0.6, (a, f)
    assert abs((a["t"] + a["b"]) / 2 - (f["t"] + f["b"]) / 2) < 0.6, (a, f)


# ---- 13. Proof state names the proof at the top of its card ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_proof_where_line_tops_the_card(page: Page, interactive_server: str, dark):
    _load(page, interactive_server, DESKTOP, dark=dark)
    _open(page, "state")
    _select_proof(page)
    where = page.locator(".proof-rail .rail-proof-where")
    expect(where).to_be_visible()
    assert page.locator(".proof-rail .rail-head .rail-proof-where").count() == 0
    s = _style(page, ".proof-rail .rail-proof-where", "font-size", "color")
    assert s["font-size"] == _tok(page, "font-size", "var(--text-sm)"), s
    assert s["color"] == _tok(page, "color", "var(--text-subtle)"), s
    card = _box(page, ".proof-rail .rail-proof")
    w = _box(page, ".proof-rail .rail-proof-where")
    prove = _box(page, ".proof-rail .proof-rail-item.shown .rail-state-block")
    inset = _px(page, "calc(var(--border-thin) + var(--chunk-sixth))")
    assert abs(w["t"] - card["t"] - inset) < 0.6, (w, card)
    assert w["b"] <= prove["t"], (w, prove)
    head = _box(page, ".proof-rail .rail-head")
    assert abs(head["h"] - _px(page, "var(--chunk)")) < 0.1, head


# ---- 14. A folded proof in Proof steps ----


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_folded_proof_fills_the_card(page: Page, interactive_server: str, dark):
    _load(page, interactive_server, DESKTOP, name="collapsed", dark=dark)
    _open(page, "steps")
    page.locator(".proof.hr[data-start-collapsed]").evaluate(
        "el => { el.scrollIntoView({ block: 'center' }); el.click(); }"
    )
    page.mouse.move(5, 895)
    btn = ".proof-rail .proof-rail-item.shown .rail-collapsed-card"
    expect(page.locator(btn)).to_be_visible()
    s = _style(page, btn, "background-color", "border-top-width")
    assert s == {"background-color": "rgba(0, 0, 0, 0)", "border-top-width": "0px"}, s
    cue = _style(page, f"{btn} .rail-collapsed-cue", "color")
    assert cue["color"] == _tok(page, "color", "var(--primary-700)"), cue
    # The button covers the card inside its border, so a click anywhere in the
    # card unfolds the proof.
    card = page.locator(".proof-rail .rail-proof").first.evaluate(
        """e => { const b = e.getBoundingClientRect(); const w = parseFloat(getComputedStyle(e).borderTopWidth);
            return {l: b.left + w, t: b.top + w, r: b.right - w, b: b.bottom - w}; }"""
    )
    b = _box(page, btn)
    for k in ("l", "t", "r", "b"):
        assert abs(b[k] - card[k]) < 0.6, (k, b, card)
    page.mouse.click(card["r"] - 3, card["b"] - 3)
    expect(page.locator(".proof-rail")).not_to_have_class(re.compile(r"\bproof-collapsed\b"))
    expect(page.locator("#stp-c1")).to_be_visible()
