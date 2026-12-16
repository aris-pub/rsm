"""Visual guard for the look and feel changes of 2026-12-02 (rsm-yyak).

Baselines are generated on Linux CI. The fixture is shared with
tests/interactive/test_look_and_feel.py, which measures the same changes.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

from .conftest import move_mouse_away

RSM_READY = "() => window.__rsmShown === true"
FIXTURE = Path(__file__).parents[1] / "interactive" / "fixtures" / "look_and_feel.rsm"


def _load(serve_rsm_html, page: Page, width: int, height: int, theme: str) -> None:
    page.set_viewport_size({"width": width, "height": height})
    serve_rsm_html(FIXTURE.read_text(), dark_theme=theme == "dark", sidebar=True)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(
        content="main.manuscriptwrapper { transition: none !important; }"
    )
    move_mouse_away(page)


def _settle(page: Page) -> None:
    page.evaluate(
        """async () => {
            await document.fonts.ready;
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        }"""
    )
    page.wait_for_timeout(300)


def _shot(page: Page, selector: str, also: str = "", below: int = 0) -> bytes:
    """A shot of the element, grown to take in the elements matched by `also`
    and `below` more pixels at the bottom (for a fold label, which is drawn by
    CSS and has no element of its own)."""
    element = page.locator(selector).first
    element.scroll_into_view_if_needed()
    move_mouse_away(page)
    _settle(page)
    box = page.evaluate(
        """([sel, also]) => {
            const els = [document.querySelector(sel)];
            if (also) els.push(...document.querySelectorAll(also));
            const rs = els.map(e => e.getBoundingClientRect());
            const l = Math.min(...rs.map(r => r.left)), t = Math.min(...rs.map(r => r.top));
            const r = Math.max(...rs.map(r => r.right)), b = Math.max(...rs.map(r => r.bottom));
            return {x: l, y: t, width: r - l, height: b - t};
        }""",
        [selector, also],
    )
    box["height"] += below
    return page.screenshot(clip=box, animations="disabled")


@pytest.mark.visual
class TestLookAndFeel:
    @pytest.mark.parametrize("measure", ["narrow", "normal", "wide"])
    def test_reading_width(
        self, serve_rsm_html, page: Page, assert_snapshot, measure
    ) -> None:
        """The text column at each Reading width, 12, 14 and 16 chunks."""
        _load(serve_rsm_html, page, 1440, 900, "light")
        if measure != "normal":
            page.evaluate(
                "(m) => document.documentElement.setAttribute('data-reading-measure', m)",
                measure,
            )
        page.evaluate("() => scrollTo(0, 0)")
        _settle(page)
        assert_snapshot(page.screenshot(animations="disabled"))

    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("viewport_name,width,height", [("phone", 375, 667)])
    def test_phone_text_size(
        self,
        serve_rsm_html,
        page: Page,
        assert_snapshot,
        viewport_name,
        width,
        height,
        theme,
    ) -> None:
        """A phone has the 14px root of a tablet."""
        _load(serve_rsm_html, page, width, height, theme)
        page.evaluate("() => scrollTo(0, 0)")
        _settle(page)
        assert_snapshot(page.screenshot(full_page=True, animations="disabled"))

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_proof_keywords(
        self, serve_rsm_html, page: Page, assert_snapshot, theme
    ) -> None:
        """LET, ASSUME, WRITE and the turnstile are bold and spaced, in the text
        colour, next to links in the link colour."""
        _load(serve_rsm_html, page, 1440, 900, theme)
        assert_snapshot(_shot(page, ".proof.hr"))

    @pytest.mark.parametrize("block", ["theorem", "folded-proof"])
    def test_block_label_has_no_rule(
        self, serve_rsm_html, page: Page, assert_snapshot, block
    ) -> None:
        """A block label has no line under it, also on a folded proof."""
        _load(serve_rsm_html, page, 1440, 900, "light")
        if block == "theorem":
            assert_snapshot(_shot(page, "#thm-lf"))
        else:
            assert_snapshot(_shot(page, "#sec-lf-folded .proof.hr", below=32))

    @pytest.mark.parametrize("equation", ["eq-lf-mid", "eq-lf-step", "eq-lf-last"])
    def test_equation_number_centred(
        self, serve_rsm_html, page: Page, assert_snapshot, equation
    ) -> None:
        """Each equation number is centred on its equation, the last equation
        of a block too."""
        _load(serve_rsm_html, page, 1440, 900, "light")
        assert_snapshot(
            _shot(page, f"#{equation}", also=f"#{equation} > .hr-info-zone")
        )

    @pytest.mark.parametrize("state", ["rest", "active", "folded"])
    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_handrail_bars(
        self, serve_rsm_html, page: Page, assert_snapshot, state, theme
    ) -> None:
        """Bars are 4px for blocks and 6px for headings, with round ends. An
        active bar takes the active colour, and a folded block keeps its
        curved foot."""
        _load(serve_rsm_html, page, 1440, 900, theme)
        if state == "folded":
            assert_snapshot(_shot(page, "#sec-lf-folded", below=32))
            return
        if state == "active":
            page.locator("#thm-lf").click(position={"x": 200, "y": 10})
        section = page.locator("#sec-lf-intro")
        section.scroll_into_view_if_needed()
        move_mouse_away(page)
        _settle(page)
        box = page.locator("#thm-lf").bounding_box()
        head = page.locator("#sec-lf-intro > .heading.hr").bounding_box()
        clip = {
            "x": head["x"] - 48,
            "y": head["y"],
            "width": 400,
            "height": box["y"] + box["height"] - head["y"] + 8,
        }
        assert_snapshot(page.screenshot(clip=clip, animations="disabled"))
