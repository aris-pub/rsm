"""The Proof state view's two columns: step numbers, then the rows' content.

One CSS grid sets the number column to the widest number in all bands, and
every band, list and row shares it through subgrid. The fixture's proof has
two-digit and dotted step numbers (⟨10⟩, ⟨10.1⟩).
"""

import io

import pytest
from PIL import Image
from playwright.sync_api import Page

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"

_COLUMNS = """() => {
    const st = document.querySelector('.proof-rail-item.shown .rail-state');
    const left = st.getBoundingClientRect().left;
    const nums = [...st.querySelectorAll('.rail-state-num')]
        .filter((n) => n.getClientRects().length)
        .map((n) => { const b = n.getBoundingClientRect();
                      return {text: n.textContent, left: b.left, width: b.width}; });
    const cells = [...st.querySelectorAll('.rail-jump-row')]
        .map((r) => r.querySelector(':scope > :not(.rail-state-num)')
                     .getBoundingClientRect().left);
    return {left, nums, cells, variable: st.style.getPropertyValue('--rail-num-width')};
}"""


def _load(page: Page, server: str) -> None:
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(f"{server}/sidebar_state_nested.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.reload()
    page.wait_for_function(RSM_READY, timeout=10_000)


def _pick_step(page: Page, label: str) -> None:
    page.evaluate(
        """(l) => { const s = document.getElementById(l);
            s.scrollIntoView({block: 'center'}); s.click(); }""",
        label,
    )


def _open_state_on(page: Page, label: str) -> None:
    """Make the step current, then open Proof state from the closed panel."""
    _pick_step(page, label)
    page.click('.rail-strip-btn[data-view="state"]')
    page.wait_for_selector(".proof-rail.open .rail-state .rail-hyps", timeout=5_000)
    page.mouse.move(0, 0)
    page.wait_for_timeout(300)


def test_numbers_are_whole_when_state_opens_from_a_closed_panel(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_state_on(page, "lp-10-2")
    c = page.evaluate(_COLUMNS)
    texts = [n["text"] for n in c["nums"]]
    assert "⟨10⟩" in texts and "⟨10.1⟩" in texts, c
    for n in c["nums"]:
        assert n["left"] >= c["left"] - 0.5, c


def test_number_column_is_the_widest_number_in_all_bands(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_state_on(page, "lp-10-2")
    c = page.evaluate(_COLUMNS)
    widest = max(n["width"] for n in c["nums"])
    # Every row in every band starts its content at the same place: the end
    # of the widest number.
    assert c["cells"], c
    for x in c["cells"]:
        assert abs(x - (c["left"] + widest)) < 0.5, c


def test_number_column_is_not_measured_by_script(page: Page, interactive_server: str):
    _load(page, interactive_server)
    _open_state_on(page, "lp-10-1")
    _pick_step(page, "lp-10-2")
    page.wait_for_timeout(300)
    c = page.evaluate(_COLUMNS)
    assert c["variable"] == "", c


def test_accent_bar_is_one_line_per_band_at_the_column_edge(
    page: Page, interactive_server: str
):
    _load(page, interactive_server)
    _open_state_on(page, "lp-10-2")
    bands = page.evaluate(
        """() => [...document.querySelectorAll(
                '.proof-rail-item.shown .rail-state-body')].map((b) => {
            const r = b.getBoundingClientRect();
            const cell = b.querySelector('.rail-jump-row > :not(.rail-state-num)');
            return {top: r.top, bottom: r.bottom,
                    x: cell.getBoundingClientRect().left};
        })"""
    )
    assert len(bands) == 3, bands
    shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    for b in bands:
        x = int(b["x"]) + 1
        background = shot.getpixel((x + 40, int(b["top"]) + 1))
        colors = {
            shot.getpixel((x, y)) for y in range(int(b["top"]) + 1, int(b["bottom"]) - 1)
        }
        # One color from the top of the band to the bottom, and not the panel.
        assert len(colors) == 1, (b, colors)
        assert colors != {background}, (b, colors)


def test_bare_goal_text_is_in_the_content_column(page: Page, interactive_server: str):
    """A setup step in a proof that follows no theorem has no goal to clone,
    so Prove shows a short text. The text starts where the rows' content
    starts, past the number column."""
    _load(page, interactive_server)
    _open_state_on(page, "fp-1")
    g = page.evaluate(
        """() => {
            const st = document.querySelector('.proof-rail-item.shown .rail-state');
            const body = st.querySelector('.rail-goal .rail-state-body');
            const range = document.createRange();
            range.selectNodeContents(body);
            const text = range.getBoundingClientRect();
            const hyp = st.querySelector('.rail-hyps .rail-jump-row > :not(.rail-state-num)');
            return {body: body.textContent, textLeft: text.left,
                    contentLeft: hyp.getBoundingClientRect().left};
        }"""
    )
    assert g["body"] == "the main result", g
    assert g["textLeft"] >= g["contentLeft"] - 0.5, g
