"""Visual regression tests for reader highlights (rsm/static/highlights.js).

Appearance guards for the five highlight colors on text, an inline formula
and a displayed equation, the row of colors above a selection, and the row of
a highlight with its color ringed and the cross. Behaviour is covered by
tests/interactive/test_highlights.py.

Baselines are generated on the Linux CI runner (see tests/visual/README.md).
"""

import pytest
from playwright.sync_api import Page

SRC = """\
# Highlights

## Results

:paragraph: {:label: par-a} Such an $n$ exists by definition of nilpotent.

:paragraph: {:label: par-b} We have

$$ {:label: eq-main}
(1 + x)(1 - x + x^2) = 1 + x^3
$$

:paragraph: {:label: par-c} Multiplying the left-hand side directly yields the middle expression. The term $x^3$ equals $0$ here.

:paragraph: {:label: par-d} To prove the second claim, it suffices to assume that $u$ is a unit.
"""

DESKTOP = {"width": 1280, "height": 800}

# (color, start block, start text, end block, end text)
HIGHLIGHTS = [
    ("yellow", "#par-a", "Such an", "#par-a", "nilpotent."),
    ("green", "#par-b", "We have", "#par-c", "Multiplying"),
    ("blue", "#par-c", "Multiplying", "#par-c", "expression."),
    ("pink", "#par-c", "equals", "#par-c", "here"),
    ("purple", "#par-d", "To prove", "#par-d", "claim"),
]

SELECT = """([startSel, startText, endSel, endText]) => {
  const point = (sel, text, atEnd) => {
    const el = document.querySelector(sel);
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      if (n.parentElement.closest('.hr-info-zone, .stepnum-runin')) continue;
      const i = n.textContent.indexOf(text);
      if (i >= 0) return [n, atEnd ? i + text.length : i];
    }
    throw new Error('no ' + text + ' in ' + sel);
  };
  const r = document.createRange();
  r.setStart(...point(startSel, startText, false));
  r.setEnd(...point(endSel, endText, true));
  getSelection().removeAllRanges();
  getSelection().addRange(r);
}"""


def _serve(serve_rsm_html, page: Page, dark: bool) -> None:
    page.set_viewport_size(DESKTOP)
    page.emulate_media(reduced_motion="reduce")
    serve_rsm_html(SRC, dark_theme=dark, sidebar=True)
    page.wait_for_function(
        "() => document.querySelectorAll('mjx-container').length >= 4", timeout=20_000
    )
    page.wait_for_function("() => document.fonts.status === 'loaded'")


def _make_all(page: Page) -> None:
    for color, *sel in HIGHLIGHTS:
        page.evaluate(SELECT, sel)
        page.locator(".rsm-hl-row").wait_for(state="visible")
        page.locator(f'.rsm-hl-row button[aria-label="Highlight {color}"]').click()
        page.locator(".rsm-hl-row").wait_for(state="hidden")


def _clip(page: Page) -> dict:
    return page.evaluate(
        """() => {
        const a = document.getElementById('par-a').getBoundingClientRect();
        const d = document.getElementById('par-d').getBoundingClientRect();
        return {x: a.left - 40, y: a.top - 60, width: a.width + 80, height: d.bottom - a.top + 80};
    }"""
    )


@pytest.mark.visual
class TestHighlights:
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_five_colors(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve(serve_rsm_html, page, dark)
        _make_all(page)
        page.mouse.move(5, 5)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(clip=_clip(page)))

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_row_above_a_selection(
        self, serve_rsm_html, page: Page, assert_snapshot, dark
    ):
        _serve(serve_rsm_html, page, dark)
        page.evaluate(SELECT, ["#par-c", "Multiplying", "#par-c", "expression."])
        page.locator(".rsm-hl-row").wait_for(state="visible")
        page.mouse.move(5, 5)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(clip=_clip(page)))

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_row_of_a_highlight(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve(serve_rsm_html, page, dark)
        _make_all(page)
        page.locator('mark.rsm-hl[data-color="blue"]').first.click()
        page.locator(".rsm-hl-row").wait_for(state="visible")
        page.mouse.move(5, 5)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(clip=_clip(page)))

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_highlight_that_follows_the_selection(
        self, serve_rsm_html, page: Page, assert_snapshot, dark
    ):
        # Clicking the blue highlight selects its words. Moving the end of
        # the selection to "The term" makes the highlight cover those words too.
        _serve(serve_rsm_html, page, dark)
        _make_all(page)
        page.locator('mark.rsm-hl[data-color="blue"]').first.click()
        page.locator(".rsm-hl-row").wait_for(state="visible")
        page.evaluate(
            """() => {
            const p = document.querySelector('#par-c');
            const w = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
            let n; while ((n = w.nextNode())) if (n.textContent.includes('The term')) break;
            getSelection().extend(n, n.textContent.indexOf('The term') + 8);
        }"""
        )
        page.mouse.move(5, 5)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(clip=_clip(page)))


PHONE = {"width": 390, "height": 844}


def _serve_phone(serve_rsm_html, page: Page, dark: bool) -> None:
    page.set_viewport_size(PHONE)
    page.emulate_media(reduced_motion="reduce")
    serve_rsm_html(SRC, dark_theme=dark, sidebar=True)
    page.wait_for_function(
        "() => document.querySelectorAll('mjx-container').length >= 4", timeout=20_000
    )
    page.wait_for_function("() => document.fonts.status === 'loaded'")


@pytest.mark.visual
class TestHighlightsPhone:
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_colors_in_the_bar(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve_phone(serve_rsm_html, page, dark)
        page.evaluate(SELECT, ["#par-c", "Multiplying", "#par-c", "expression."])
        page.locator(".rail-strip > .rsm-hl-row").wait_for(state="visible")
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_row_of_a_highlight_in_the_bar(
        self, serve_rsm_html, page: Page, assert_snapshot, dark
    ):
        _serve_phone(serve_rsm_html, page, dark)
        _make_all(page)
        page.locator('mark.rsm-hl[data-color="blue"]').first.click()
        page.locator(".rail-strip > .rsm-hl-row").wait_for(state="visible")
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())


COPIES_SRC = """\
# Highlights

## Results

:paragraph: {:label: par-ref} The bound follows from :ref:par-goal::, which we prove next.

:paragraph: {:label: par-goal} Multiplying the left-hand side directly yields the middle expression, and the term $x^3$ equals $0$ here.
"""


def _serve_copies(serve_rsm_html, page: Page, dark: bool) -> None:
    page.set_viewport_size({"width": 1400, "height": 800})
    page.emulate_media(reduced_motion="reduce")
    serve_rsm_html(COPIES_SRC, dark_theme=dark, sidebar=True)
    page.wait_for_function(
        "() => document.querySelectorAll('mjx-container').length >= 2", timeout=20_000
    )
    page.wait_for_function("() => document.fonts.status === 'loaded'")
    page.evaluate(SELECT, ["#par-goal", "Multiplying", "#par-goal", "expression"])
    page.locator(".rsm-hl-row").wait_for(state="visible")
    page.locator('.rsm-hl-row button[aria-label="Highlight green"]').click()
    page.locator(".rsm-hl-row").wait_for(state="hidden")


def _open_tooltip(page: Page) -> None:
    page.locator('#par-ref a.reference').first.hover()
    page.locator(".tooltipster-base").last.wait_for(state="visible")
    page.wait_for_function(
        "() => [...document.querySelectorAll('.tooltipster-base mark.rsm-hl')].length > 0"
    )


def _clip_top(page: Page) -> dict:
    return page.evaluate(
        """() => {
        const a = document.getElementById('par-ref').getBoundingClientRect();
        return {x: 0, y: Math.max(0, a.top - 120), width: 1400, height: 420};
    }"""
    )


@pytest.mark.visual
class TestHighlightsInCopies:
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_row_over_a_tooltip(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve_copies(serve_rsm_html, page, dark)
        _open_tooltip(page)
        page.evaluate(
            """() => {
            const tip = [...document.querySelectorAll('.tooltipster-base')].pop();
            const w = document.createTreeWalker(tip, NodeFilter.SHOW_TEXT);
            let n; while ((n = w.nextNode())) if (n.textContent.includes('the term')) break;
            const i = n.textContent.indexOf('the term');
            const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 8);
            getSelection().removeAllRanges(); getSelection().addRange(r);
        }"""
        )
        page.locator(".rsm-hl-row").wait_for(state="visible")
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot(clip=_clip_top(page)))

    def test_highlight_in_a_pin(self, serve_rsm_html, page: Page, assert_snapshot):
        _serve_copies(serve_rsm_html, page, False)
        _open_tooltip(page)
        page.locator('.tooltipster-base .ref-pin').last.click()
        page.locator(".rail-pinned-body > [data-pin-target] mark.rsm-hl").first.wait_for(
            state="visible"
        )
        page.mouse.move(700, 790)
        page.wait_for_timeout(400)
        assert_snapshot(page.screenshot())
