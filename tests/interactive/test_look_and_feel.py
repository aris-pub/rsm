"""Look and feel changes from Leo's review of 2026-12-02 (rsm-yyak).

Each test measures one approved change on the page that braiid.css lays out.
The visual tests in tests/visual/test_look_and_feel.py guard the same page.
"""

import pytest
from playwright.sync_api import Page

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive


# --content-max-width in chunks for each Reading width, and the characters on a
# full line of body text (Source Sans 3 at the 16px root) that these give.
WIDTH_CHUNKS = {"narrow": 12, "normal": 14, "wide": 16}
CHARS_PER_LINE = {"narrow": 60, "normal": 74, "wide": 89}


def _load(page: Page, server: str, width: int = 1600) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{server}/look_and_feel.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(
        content="main.manuscriptwrapper { transition: none !important; }"
    )
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(300)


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
    page.wait_for_timeout(100)


_COLUMN = """() => {
    const html = document.documentElement;
    const rem = parseFloat(getComputedStyle(html).fontSize);
    const col = document.querySelector('.manuscript').getBoundingClientRect().width;
    const p = [...document.querySelectorAll('.paragraph p')]
        .find(e => e.textContent.includes('How many edges'));
    // Count the characters on each line but the last, which is not full.
    const text = p.firstChild;
    const range = document.createRange();
    const tops = [];
    for (let i = 0; i < text.length; i++) {
        range.setStart(text, i);
        range.setEnd(text, i + 1);
        const r = range.getBoundingClientRect();
        if (r.width) tops.push(Math.round(r.top));
    }
    const counts = new Map();
    for (const t of tops) counts.set(t, (counts.get(t) || 0) + 1);
    const full = [...counts.values()].slice(0, -1);
    return {rem, col, lines: counts.size, cpl: full.reduce((a, b) => a + b, 0) / full.length};
}"""


@pytest.mark.parametrize("measure", list(WIDTH_CHUNKS))
def test_reading_width_is_a_whole_number_of_chunks(
    page: Page, interactive_server: str, measure
):
    _load(page, interactive_server)
    _set_measure(page, measure)
    got = page.evaluate(_COLUMN)
    assert got["rem"] == 16, got
    # The text column is the Reading width less the wrapper's 2rem padding on
    # each side. A chunk is 3rem.
    want = (WIDTH_CHUNKS[measure] * 3 - 4) * got["rem"]
    assert abs(got["col"] - want) < 0.6, (measure, got, want)


@pytest.mark.parametrize("measure", list(WIDTH_CHUNKS))
def test_characters_per_line(page: Page, interactive_server: str, measure):
    _load(page, interactive_server)
    _set_measure(page, measure)
    got = page.evaluate(_COLUMN)
    assert got["lines"] > 5, got
    assert abs(got["cpl"] - CHARS_PER_LINE[measure]) <= 4, (measure, got)


_KEYWORDS = """() => {
    const cs = (e) => getComputedStyle(e);
    const probe = document.createElement('span');
    probe.style.color = 'var(--text-body)';
    document.querySelector('.manuscript').appendChild(probe);
    const body = cs(probe).color;
    probe.remove();
    const link = document.querySelector('.manuscript a.reference');
    return {
        body,
        link: cs(link).color,
        linkWeight: cs(link).fontWeight,
        keywords: [...document.querySelectorAll('.manuscript .keyword')].map(k => ({
            text: k.textContent.trim(), color: cs(k).color,
            weight: cs(k).fontWeight, spacing: cs(k).letterSpacing,
            size: parseFloat(cs(k).fontSize)})),
    };
}"""


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_proof_keywords_are_bold_text_colour(
    page: Page, interactive_server: str, theme
):
    page.emulate_media(color_scheme=theme)
    _load(page, interactive_server)
    got = page.evaluate(_KEYWORDS)
    texts = {k["text"] for k in got["keywords"]}
    assert {"LET", "ASSUME", "WRITE", "⊢"} <= texts, texts
    for k in got["keywords"]:
        assert k["color"] == got["body"], (k, got["body"])
        assert k["color"] != got["link"], (k, got["link"])
        assert k["weight"] == "700", k
        assert k["spacing"] == f"{0.04 * k['size']:g}px", k
    # Links stay as they are.
    assert got["link"] != got["body"], got
    assert got["linkWeight"] == "600", got


def test_no_rule_under_block_labels(page: Page, interactive_server: str):
    _load(page, interactive_server)
    labels = page.evaluate(
        """() => [...document.querySelectorAll('.manuscript .hr-labeled > .hr-content-zone > .hr-label')]
            .map(l => { const cs = getComputedStyle(l);
                return {block: l.closest('.hr').classList[0], border: cs.borderBottomWidth,
                        style: cs.borderBottomStyle, pad: cs.paddingBottom}; })"""
    )
    blocks = {lab["block"] for lab in labels}
    assert {"theorem", "lemma", "proof"} <= blocks, blocks
    for lab in labels:
        assert lab["border"] == "0px" or lab["style"] == "none", lab
        assert lab["pad"] == "0px", lab


_EQUATIONS = """() => [...document.querySelectorAll('.manuscript div.mathblock[id]')]
    .filter(b => !b.classList.contains('math-number-under'))
    .map(b => {
        const n = b.querySelector(':scope > .hr-info-zone .eqn-number p').getBoundingClientRect();
        const m = b.querySelector(':scope > .hr-content-zone mjx-math').getBoundingClientRect();
        return {id: b.id, last: b.matches(':last-child'),
                off: (n.top + n.bottom) / 2 - (m.top + m.bottom) / 2};
    })"""


@pytest.mark.parametrize("size", [None, "1", "4"])
@pytest.mark.parametrize("width", [1440, 800])
def test_equation_number_is_centred_on_its_equation(
    page: Page, interactive_server: str, width, size
):
    _load(page, interactive_server, width=width)
    if size:
        page.evaluate(
            "(s) => document.documentElement.setAttribute('data-reading-size', s)",
            size,
        )
    page.evaluate(
        "async () => { await window.rsm.mathIdle();"
        " await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }"
    )
    page.wait_for_timeout(200)
    eqs = page.evaluate(_EQUATIONS)
    ids = {e["id"] for e in eqs}
    assert {"eq-lf-mid", "eq-lf-step", "eq-lf-last"} <= ids, eqs
    assert any(e["last"] for e in eqs) and any(not e["last"] for e in eqs), eqs
    for e in eqs:
        assert abs(e["off"]) <= 1, e


_BARS = """() => {
    const probe = (v) => { const s = document.createElement('span');
        s.style.color = v; document.querySelector('.manuscript').appendChild(s);
        const c = getComputedStyle(s).color; s.remove(); return c; };
    const rest = probe('var(--handrail-default)');
    const active = probe('var(--handrail-active)');
    const bar = (hr) => {
        const zone = hr.querySelector(':scope > .hr-border-zone');
        const rect = zone.querySelector(':scope > .hr-border-rect');
        const cs = getComputedStyle(rect, '::before');
        const z = zone.getBoundingClientRect(), r = rect.getBoundingClientRect();
        const left = r.left + parseFloat(cs.left);
        return {kind: hr.classList[0], width: cs.borderLeftWidth, radius: cs.borderTopLeftRadius,
                bottomRadius: cs.borderBottomLeftRadius, color: cs.backgroundColor,
                content: cs.content, opacity: getComputedStyle(zone).opacity,
                height: parseFloat(cs.height), blockHeight: hr.getBoundingClientRect().height,
                centre: left + parseFloat(cs.borderLeftWidth) / 2 - (z.left + z.width / 2)};
    };
    return {rest, active, bar,
        blocks: ['.heading.hr', '#thm-lf', '#lem-lf', '.proof.hr', '.step.hr']
            .map(s => bar(document.querySelector('.manuscript ' + s)))};
}"""


def _bars(page: Page) -> dict:
    return page.evaluate(_BARS)


@pytest.mark.parametrize("width", [1440, 800])
def test_handrail_bars_are_wider_with_round_ends(
    page: Page, interactive_server: str, width
):
    _load(page, interactive_server, width=width)
    page.mouse.move(1, 1)
    got = _bars(page)
    rem = 16 if width >= 1024 else 14
    for b in got["blocks"]:
        want = "6px" if b["kind"] == "heading" else "4px"
        assert b["content"] == '""', b
        assert b["width"] == want, b
        assert b["radius"] == f"{rem / 2:g}px" == b["bottomRadius"], b
        assert b["color"] == got["rest"], (b, got["rest"])
        assert abs(b["centre"]) <= 0.5, b
        # Shown at rest, as before.
        assert b["opacity"] == "1", b
        assert abs(b["height"] - b["blockHeight"]) <= 0.5, b


def test_active_bar_takes_the_active_colour(page: Page, interactive_server: str):
    _load(page, interactive_server)
    page.locator("#thm-lf").click(position={"x": 200, "y": 10})
    page.mouse.move(1, 1)
    page.wait_for_timeout(200)
    got = page.evaluate(
        "() => { const r = document.querySelector('#thm-lf > .hr-border-zone > .hr-border-rect');"
        " return getComputedStyle(r, '::before').backgroundColor; }"
    )
    assert got == _bars(page)["active"], got


def test_folded_block_keeps_its_rounded_foot(page: Page, interactive_server: str):
    _load(page, interactive_server)
    got = page.evaluate(
        """() => { const hr = document.querySelector('#sec-lf-folded .proof.hr');
            const rect = hr.querySelector(':scope > .hr-border-zone > .hr-border-rect');
            const bar = getComputedStyle(rect, '::before');
            const foot = getComputedStyle(rect, '::after');
            const spacer = getComputedStyle(hr.querySelector(':scope > .hr-spacer-zone'));
            return {collapsed: hr.classList.contains('hr-collapsed'),
                    barWidth: bar.borderLeftWidth, footLeft: foot.borderLeftWidth,
                    footBottom: foot.borderBottomWidth, footRadius: foot.borderBottomLeftRadius,
                    footColor: foot.borderLeftColor, barColor: bar.backgroundColor,
                    spacerBottom: spacer.borderBottomWidth}; }"""
    )
    assert got["collapsed"], got
    assert got["footLeft"] == got["barWidth"] == "4px", got
    assert got["footBottom"] == got["spacerBottom"] == "4px", got
    assert got["footRadius"] == "24px", got
    assert got["footColor"] == got["barColor"], got


# Which way a block's fold chevron points, from the drawn shape: a chevron that
# points down is wider than tall, one that points right is taller than wide.
CHEVRON_DIRECTION = """(hr) => {
    const btn = hr.querySelector(':scope > .hr-collapse-zone > .hr-collapse');
    const r = btn.querySelector('svg use').getBoundingClientRect();
    return {direction: r.width > r.height ? 'down' : 'right',
            expanded: btn.getAttribute('aria-expanded'),
            label: btn.getAttribute('aria-label')};
}"""


def test_fold_chevron_shows_the_state(page: Page, interactive_server: str):
    """Leo's decision of 2026-12-02: a fold chevron points down on an open
    block and right on a folded one. The button's name says what a click does."""
    _load(page, interactive_server)
    lemma = page.locator("#lem-lf")
    folded = page.locator("#sec-lf-folded .proof.hr")
    lemma.hover()
    got = lemma.evaluate(CHEVRON_DIRECTION)
    assert got["direction"] == "down", got
    assert got["expanded"] == "true" and got["label"].startswith("Hide "), got
    got = folded.evaluate(CHEVRON_DIRECTION)
    assert got["direction"] == "right", got
    assert got["expanded"] == "false" and got["label"].startswith("Show "), got

    lemma.locator(":scope > .hr-collapse-zone > .hr-collapse").click()
    got = lemma.evaluate(CHEVRON_DIRECTION)
    assert got["direction"] == "right", got
    assert got["expanded"] == "false" and got["label"].startswith("Show "), got
    folded.hover()
    folded.locator(":scope > .hr-collapse-zone > .hr-collapse").click()
    got = folded.evaluate(CHEVRON_DIRECTION)
    assert got["direction"] == "down", got
    assert got["expanded"] == "true" and got["label"].startswith("Hide "), got


def test_fold_chevron_points_down_without_scripts(browser, interactive_server: str):
    ctx = browser.new_context(
        java_script_enabled=False, viewport={"width": 1440, "height": 900}
    )
    try:
        page = ctx.new_page()
        page.goto(f"{interactive_server}/look_and_feel.html", wait_until="load")
        dirs = page.locator(".manuscript .hr").evaluate_all(
            f"""hrs => hrs.filter(h => h.querySelector(':scope > .hr-collapse-zone > button.hr-collapse'))
                .map(h => ({CHEVRON_DIRECTION})(h).direction)"""
        )
        assert dirs and set(dirs) == {"down"}, dirs
    finally:
        ctx.close()


@pytest.mark.parametrize(
    "width,touch", [(375, True), (639, False), (640, False), (1023, False)]
)
def test_root_is_14px_below_1024px(browser, interactive_server: str, width, touch):
    ctx = browser.new_context(
        viewport={"width": width, "height": 800}, is_mobile=touch, has_touch=touch
    )
    try:
        page = ctx.new_page()
        page.goto(f"{interactive_server}/look_and_feel.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        got = page.evaluate(
            """() => [getComputedStyle(document.documentElement).fontSize,
                getComputedStyle(document.querySelector('.paragraph p')).fontSize]"""
        )
        assert got == ["14px", "14px"], (width, got)
    finally:
        ctx.close()
