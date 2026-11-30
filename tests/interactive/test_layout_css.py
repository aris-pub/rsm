"""Page and handrail layout come from braiid.css, not from scripts (rsm-657, rsm-j51).

The zones of an offset handrail (border, spacer, info) take their height from
CSS, so no script sets an inline height on them, and a pinned copy of a block
gets zones as tall as the copy, not as tall as the block in the text.

On a page built with the sidebar, CSS places the text column and turns the
margin column on and off. The expected numbers below are those of the layout()
function that sidebar.js had before: the column starts after the strip (and
after the panel when it is open), is centred in the space left when the panel
is closed, and the margin column (15rem plus a 2rem gap) is on only when it fits
whole beside the text at the Reading width.
"""

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"
PINS = ".rail-pinned-body > [data-pin-target]"

ZONES = ":scope > :is(.hr-border-zone, .hr-spacer-zone, .hr-info-zone)"

_ZONE_HEIGHTS = """(root) => {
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
}""" % ZONES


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


# Root font size and window width in px, Reading width in rem.
STRIP_REM = 1 + 3 + 0.5
PANEL_REM = 17
RIGHT_REM = 1.5
MARGIN_REM = 15 + 2
MEASURES = {"narrow": 52, "normal": 54, "wide": 68}


def _expected(vw: float, rem: float, col_rem: float, is_open: bool) -> dict:
    left = (STRIP_REM + PANEL_REM if is_open else STRIP_REM + 1) * rem
    avail = vw - left - RIGHT_REM * rem
    width = min(col_rem * rem, avail)
    extra = MARGIN_REM * rem
    margin = width + extra <= avail
    centred = max(0, (avail - width) / 2)
    shift = min(centred, avail - width - extra) if margin else centred
    return {
        "left": left + (0 if is_open else shift),
        "width": width + (extra if margin else 0),
        "margin": margin,
    }


_STATE = """() => {
    const html = document.documentElement;
    const main = document.querySelector('main.manuscriptwrapper');
    const b = main.getBoundingClientRect();
    return {
        vw: html.clientWidth,
        rem: parseFloat(getComputedStyle(html).fontSize),
        left: b.left, width: b.width,
        margin: getComputedStyle(main).getPropertyValue('--rsm-margin-on').trim() === '1',
        inline: html.style.getPropertyValue('--rail-ml') + html.style.getPropertyValue('--rail-mw'),
    };
}"""

# Each margin column threshold (at a 16px root) and the px just below it.
WIDTHS = [
    768, 900, 1023, 1024, 1104, 1136, 1200, 1215, 1216, 1247, 1248, 1280, 1360,
    1440, 1471, 1472, 1503, 1504, 1600, 1727, 1728, 1920,
]


def _set_measure(page: Page, measure: str) -> None:
    if measure == "normal":
        page.evaluate("() => document.documentElement.removeAttribute('data-reading-measure')")
    else:
        page.evaluate(
            "(m) => document.documentElement.setAttribute('data-reading-measure', m)",
            measure,
        )


def _set_open(page: Page, is_open: bool) -> None:
    now = page.evaluate("() => document.documentElement.classList.contains('rail-open')")
    if now != is_open:
        page.click('.rail-strip-btn[data-view="contents"]')
        page.wait_for_function(
            "(o) => document.documentElement.classList.contains('rail-open') === o",
            arg=is_open,
        )


@pytest.mark.parametrize("width", WIDTHS)
def test_sidebar_page_layout(page: Page, interactive_server: str, width):
    _load(page, interactive_server, "sidebar", width=width)
    page.add_style_tag(content="main.manuscriptwrapper { transition: none !important; }")
    for is_open in (False, True):
        _set_open(page, is_open)
        for measure, col in MEASURES.items():
            _set_measure(page, measure)
            page.wait_for_timeout(50)
            got = page.evaluate(_STATE)
            want = _expected(got["vw"], got["rem"], col, is_open)
            where = (width, measure, "open" if is_open else "closed", got, want)
            assert got["inline"] == "", where
            assert got["margin"] == want["margin"], where
            assert abs(got["left"] - want["left"]) < 0.05, where
            assert abs(got["width"] - want["width"]) < 0.05, where
