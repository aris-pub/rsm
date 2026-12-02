"""Look and feel changes from Leo's review of 2026-12-02 (rsm-yyak).

Each test measures one approved change on the page that braiid.css lays out.
The visual tests in tests/visual/test_look_and_feel.py guard the same page.
"""

import pytest
from playwright.sync_api import Page

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"

# --content-max-width in chunks for each Reading width, and the characters on a
# full line of body text (Source Sans 3 at the 16px root) that these give.
WIDTH_CHUNKS = {"narrow": 13, "normal": 15, "wide": 17}
CHARS_PER_LINE = {"narrow": 67, "normal": 81, "wide": 95}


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
