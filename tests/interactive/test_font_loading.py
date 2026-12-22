"""A folder build loads its Google Fonts without making the page wait for them
(rsm-duk2).

The page is drawn at once in the fallback fonts, and the text switches to the
real fonts when they arrive. These tests answer the Google Fonts requests
themselves: they hold them, refuse them, or answer them with fonts from
braiid/fonts, so they do not use the network.

Playwright's page.screenshot waits for fonts, so these tests check the page
state instead of taking screenshots."""

from pathlib import Path

import pytest
from playwright.sync_api import Page, Route, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

FONTS = Path(__file__).parent.parent.parent / "braiid" / "fonts"
GOOGLE_CSS = "**/fonts.googleapis.com/**"
GOOGLE_FILES = "**/fonts.gstatic.com/**"

SECTIONS = "\n\n".join(
    f"## Section {i}\n{{:label: sec-{i}}}\n\n"
    + "\n\n".join(f"Paragraph {i}.{j} with $x_{{{i}}} + y^{{{j}}}$ in it." for j in range(4))
    for i in range(1, 4)
)

DOC = f"""# A font test

:author: {{:name: Ada}}
::

:abstract:
  An abstract with $a^2 + b^2$.
::

{SECTIONS}

:table: {{
  :label: tab-1
}}

:tbody:

:tr: :td:mmmm:: :td:mmmm:: ::

::

::
"""

# The tests that check that the page is shown while the fonts are late wait for
# this alone. The other tests use the page, so they wait for RSM_READY.
SHOWN = (
    "() => window.__rsmShown === true"
    " && !document.documentElement.classList.contains('rsm-loading')"
)


# The families that each design system loads from Google for its text: the
# body font, then the heading font. Book uses one serif for both.
FAMILIES = {"braiid": ("Source Sans 3", "Montserrat"), "book": ("Newsreader",)}


def _themed(source: str, theme: str) -> str:
    """The document with :theme: set after its title."""
    if theme == "braiid":
        return source
    title, rest = source.split("\n", 1)
    return f"{title}\n\n:config: {{\n  :theme: {theme}\n}}\n::\n{rest}"


class _Google:
    """Holds every Google Fonts request until answer() or refuse() is called,
    or answers each one at once if at_once is set. The answer gives the body
    font of the design system (BRAIID's 'Source Sans 3' or Book's
    'Newsreader') the font file named by body_font, and BRAIID's heading
    font, 'Montserrat', a Montserrat file from braiid/fonts. Book's answer
    serves a Source Sans 3 file under Book's family name, which is enough to
    give the text another x-height than the fallback serif."""

    def __init__(
        self,
        page: Page,
        body_font: str = "SourceSans3-Regular.otf",
        at_once: bool = False,
        theme: str = "braiid",
    ):
        self.held: list[Route] = []
        self.body_font = body_font
        self.css = "".join(
            f"@font-face {{ font-family: '{family}';"
            f" src: url('https://fonts.gstatic.com/test/{kind}.otf') format('opentype'); }}"
            for family, kind in zip(FAMILIES[theme], ("body", "heading"), strict=False)
        )
        if at_once:
            page.route(GOOGLE_CSS, self._fulfill)
        else:
            page.route(GOOGLE_CSS, lambda route: self.held.append(route))
        page.route(GOOGLE_FILES, self._serve_font)

    def _serve_font(self, route: Route) -> None:
        name = "Montserrat-SemiBold.otf" if "heading" in route.request.url else self.body_font
        route.fulfill(
            status=200,
            content_type="font/otf",
            headers={"Access-Control-Allow-Origin": "*"},
            body=(FONTS / name).read_bytes(),
        )

    def _fulfill(self, route: Route) -> None:
        route.fulfill(status=200, content_type="text/css", body=self.css)

    def answer(self) -> None:
        for route in self.held:
            self._fulfill(route)
        self.held.clear()

    def refuse(self) -> None:
        for route in self.held:
            route.abort()
        self.held.clear()


def _body_text_fonts(page: Page) -> list[dict]:
    """The fonts that the browser uses to draw the first paragraph of
    Section 1, as Chrome reports them."""
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    root = cdp.send("DOM.getDocument")["root"]["nodeId"]
    node = cdp.send("DOM.querySelector", {"nodeId": root, "selector": "#sec-1 .paragraph p"})
    fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node["nodeId"]})["fonts"]
    cdp.detach()
    return fonts


def _uses_web_font(page: Page) -> bool:
    return any(f["isCustomFont"] for f in _body_text_fonts(page))


def _first_paint(page: Page):
    return page.evaluate(
        "() => (performance.getEntriesByType('paint')"
        ".find(e => e.name === 'first-contentful-paint') || {}).startTime ?? null"
    )


def _visibility(page: Page, selector: str) -> str:
    return page.eval_on_selector(selector, "el => getComputedStyle(el).visibility")


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_the_page_shows_while_google_fonts_does_not_answer(page: Page, folder_build, theme):
    google = _Google(page, theme=theme)
    page.goto(folder_build(source=_themed(DOC, theme), sidebar=True), wait_until="commit")
    page.wait_for_function(SHOWN, timeout=6_000)
    first_paint = _first_paint(page)
    assert first_paint is not None and first_paint < 1500, first_paint
    assert _visibility(page, ".manuscript h1") == "visible"
    assert _visibility(page, "#sec-1") == "visible"
    # The page's scripts run without the fonts: the math is typeset.
    page.evaluate("async () => { await window.rsm.mathIdle(); }")
    assert page.locator("#sec-1 mjx-container").count() > 0
    assert not _uses_web_font(page)
    google.refuse()


def test_the_real_fonts_are_used_once_they_arrive(page: Page, folder_build):
    google = _Google(page)
    page.goto(folder_build(source=DOC, sidebar=True), wait_until="commit")
    page.wait_for_function(SHOWN, timeout=6_000)
    assert not _uses_web_font(page)
    google.answer()
    page.wait_for_function(
        "() => [...document.fonts].some(f => f.family.replace(/\"/g, '') === 'Source Sans 3'"
        " && f.status === 'loaded')",
        timeout=5_000,
    )
    page.wait_for_timeout(100)
    fonts = _body_text_fonts(page)
    assert any(f["isCustomFont"] and f["familyName"] == "Source Sans 3" for f in fonts), fonts


def test_the_page_shows_when_google_fonts_refuses(page: Page, folder_build):
    page.route(GOOGLE_CSS, lambda route: route.abort())
    page.goto(folder_build(source=DOC, sidebar=True), wait_until="commit")
    page.wait_for_function(SHOWN, timeout=6_000)
    assert _visibility(page, "#sec-1") == "visible"
    page.evaluate("async () => { await window.rsm.mathIdle(); }")
    assert page.locator("#sec-1 mjx-container").count() > 0
    assert not _uses_web_font(page)


def test_a_late_font_measures_the_tables_again(page: Page, folder_build):
    """A font that arrives late can make a table wider without changing the
    size of its scroll box, so no resize is seen. The box must still be
    measured again, and get its Tab stop once it overflows."""
    google = _Google(page, body_font="Montserrat-Bold.otf")
    page.set_viewport_size({"width": 1200, "height": 900})
    page.goto(folder_build(source=DOC, sidebar=True), wait_until="commit")
    page.wait_for_function(RSM_READY, timeout=6_000)
    zone = ".table-scroll:has(#tab-1)"
    assert page.get_attribute(zone, "tabindex") is None
    # Make the first cell as long as fits in the fallback font. The new text
    # does not change the size of the box, so nothing measures the table yet.
    fits = page.eval_on_selector(
        zone,
        """zone => {
          const cell = zone.querySelector('td');
          let n = 4;
          cell.textContent = 'm'.repeat(n);
          while (zone.scrollWidth <= zone.clientWidth && n < 2000) {
            n += 1;
            cell.textContent = 'm'.repeat(n);
          }
          cell.textContent = 'm'.repeat(n - 1);
          return zone.scrollWidth <= zone.clientWidth;
        }""",
    )
    assert fits
    assert page.get_attribute(zone, "tabindex") is None
    google.answer()
    page.wait_for_function(
        "zone => document.querySelector(zone).scrollWidth"
        " > document.querySelector(zone).clientWidth",
        arg=zone,
        timeout=5_000,
    )
    page.wait_for_function(
        "zone => document.querySelector(zone).getAttribute('tabindex') === '0'",
        arg=zone,
        timeout=2_000,
    )


# Math drawn before the fonts arrive (rsm-duk2). MathJax makes each formula as
# tall as the x-height of the text font that the page has when it draws the
# formula, so math drawn with a fallback font must be drawn again once the real
# fonts arrive.

WIDE = " + ".join(f"a_{{{i}}}" for i in range(1, 61))
FILLER = "\n\n".join(
    f"## Section {i}\n{{:label: sec-{i}}}\n\n"
    + "\n\n".join(f"Filler {i}.{j} with $u_{{{i}}} + v^{{{j}}}$ in it." for j in range(6))
    for i in range(2, 4)
)

LATE_DOC = f"""# Late fonts

:author: {{:name: Ada}}
::

## One
{{:label: sec-1}}

Text with $x^2 + y^2 = z^2$ and a reference to :ref:eq-main::.

$$
  {{:label: eq-main}}
  \\sum_{{i=1}}^{{n}} a_i b_i = c.
$$

:proof: {{:collapsed:}}

  A hidden formula $\\alpha + \\beta = \\gamma$.

::

{FILLER}

## Four
{{:label: sec-4}}

A paragraph above a wide equation.

$$
  {{:label: eq-wide}}
  x = {WIDE}.
$$

{FILLER.replace("Section 2", "Section 5").replace("sec-2", "sec-5").replace("Section 3", "Section 6").replace("sec-3", "sec-6")}
"""

ARRIVED = "() => window.__rsmFontsArrived === true"
MATH_IDLE = "async () => { await window.rsm.mathIdle(); }"

# MathJax's scale for each formula in the text, and the state that mathscroll.js
# sets on each display equation.
MATH_STATE = """() => ({
  scales: [...document.querySelectorAll('.manuscript mjx-container')].map(c => c.style.fontSize),
  blocks: [...document.querySelectorAll('.manuscript .mathblock')].map(b => [
    b.style.getPropertyValue('--math-fit'),
    b.classList.contains('math-number-under'),
    b.querySelector(':scope > .hr-content-zone').getAttribute('tabindex'),
  ]),
})"""


def _settle_after_fonts(page: Page) -> None:
    page.wait_for_function(ARRIVED, timeout=10_000)
    page.evaluate(MATH_IDLE)
    page.wait_for_timeout(100)


def _todays_math(page: Page, url: str, keep_routes: bool = False, theme: str = "braiid") -> dict:
    """The math as it is drawn when the fonts are there before MathJax runs,
    as on every page before rsm-duk2. MathJax is held until the fonts have
    loaded."""
    _Google(page, at_once=True, theme=theme)
    held: list[Route] = []
    page.route("**/tex-chtml-full.js", lambda route: held.append(route))
    page.goto(url, wait_until="commit")
    page.wait_for_function(
        """(names) => names.every(name => [...document.fonts]
          .some(f => f.family.replace(/"/g, '') === name && f.status === 'loaded'))""",
        arg=list(FAMILIES[theme]),
        timeout=10_000,
    )
    while not held:
        page.wait_for_timeout(50)
    for route in held:
        route.continue_()
    page.wait_for_function(RSM_READY, timeout=10_000)
    _settle_after_fonts(page)
    state = page.evaluate(MATH_STATE)
    if not keep_routes:
        page.unroute_all(behavior="ignoreErrors")
    return state


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_math_drawn_before_the_fonts_arrive_is_drawn_again_at_todays_size(
    page: Page, folder_build, theme
):
    page.set_viewport_size({"width": 1200, "height": 900})
    url = folder_build(source=_themed(LATE_DOC, theme), sidebar=True)
    today = _todays_math(page, url, theme=theme)

    google = _Google(page, theme=theme)
    page.goto(url, wait_until="commit")
    page.wait_for_function(RSM_READY, timeout=6_000)
    page.evaluate(MATH_IDLE)
    early = page.evaluate(MATH_STATE)
    # The fallback font has another x-height, so the math is another size.
    assert early["scales"] != today["scales"], early
    google.answer()
    _settle_after_fonts(page)
    assert page.evaluate(MATH_STATE) == today


# Counts the formulas that are put in the text, so that a formula drawn
# twice counts twice.
COUNT_DRAWINGS = """(() => {
  window.__drawings = 0;
  new MutationObserver((list) => {
    for (const m of list) for (const node of m.addedNodes) {
      if (!(node instanceof Element) || !node.closest('.manuscript')) continue;
      window.__drawings += node.matches('mjx-container') ? 1 : 0;
      window.__drawings += node.querySelectorAll('mjx-container').length;
    }
  }).observe(document, { subtree: true, childList: true });
})();"""


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_fonts_that_answer_in_time_give_math_drawn_once_at_todays_size(
    page: Page, folder_build, theme
):
    """On a normal connection MathJax waits for the fonts, so the math is drawn
    once, at today's size, and nothing is drawn again."""
    page.set_viewport_size({"width": 1200, "height": 900})
    url = folder_build(source=_themed(LATE_DOC, theme), sidebar=True)
    today = _todays_math(page, url, theme=theme)

    page.add_init_script(COUNT_DRAWINGS)
    google = _Google(page, theme=theme)
    page.goto(url, wait_until="commit")
    page.wait_for_timeout(500)
    google.answer()
    page.wait_for_function(RSM_READY, timeout=6_000)
    _settle_after_fonts(page)
    assert page.evaluate(MATH_STATE) == today
    drawn = page.evaluate("() => document.querySelectorAll('.manuscript mjx-container').length")
    assert page.evaluate("() => window.__drawings") == drawn


def _pin_and_open_tooltip(page: Page) -> None:
    """Pin the equation eq-main from its reference's tooltip, then open that
    tooltip again. The text moves when its fonts arrive, and a tooltip opened
    by the pointer closes when the reference moves away from under it. So the
    tooltip is opened without the pointer, and it stays open."""
    ref = page.locator('.manuscript a.reference[href="#eq-main"]').first
    ref.hover()
    pin_button = page.locator('.tooltipster-base .ref-pin[data-pin-target="#eq-main"]').last
    expect(pin_button).to_be_visible(timeout=3_000)
    pin_button.click()
    expect(page.locator(PIN)).to_have_count(1)
    page.mouse.move(0, 0)
    page.wait_for_timeout(500)
    page.evaluate(
        """() => $(document.querySelector('.manuscript a.reference[href="#eq-main"]'))
          .tooltipster('open')"""
    )
    expect(page.locator(TIP_MATH).last).to_be_visible(timeout=3_000)


PIN = '.rail-pinned-body > [data-pin-target="#eq-main"]'
TIP_MATH = ".tooltipster-base:visible mjx-container"

# MathJax's scale for the equation in the text, its pinned copy and the open
# tooltip. A pin holds a copy of the drawn equation, and a tooltip typesets
# its own copy, at the size that the tooltip's font gives.
COPY_SCALES = """() => ({
  text: document.querySelector('#eq-main mjx-container').style.fontSize,
  pin: document.querySelector('.rail-pinned-body > [data-pin-target="#eq-main"] mjx-container')
    .style.fontSize,
  tip: [...document.querySelectorAll('.tooltipster-base mjx-container')]
    .filter(c => c.checkVisibility()).map(c => c.style.fontSize),
})"""


def test_pins_and_an_open_tooltip_are_drawn_again_and_still_work(
    page: Page, folder_build
):
    page.set_viewport_size({"width": 1400, "height": 900})
    url = folder_build(source=LATE_DOC, sidebar=True)
    _todays_math(page, url, keep_routes=True)
    _pin_and_open_tooltip(page)
    today = page.evaluate(COPY_SCALES)
    page.unroute_all(behavior="ignoreErrors")

    google = _Google(page)
    page.goto(url, wait_until="commit")
    page.wait_for_function(RSM_READY, timeout=6_000)
    page.evaluate(MATH_IDLE)
    _pin_and_open_tooltip(page)
    early = page.evaluate(COPY_SCALES)
    assert early != today, early
    google.answer()
    _settle_after_fonts(page)
    assert page.evaluate(COPY_SCALES) == today
    expect(page.locator(f"{PIN} mjx-container")).to_be_visible()
    expect(page.locator(TIP_MATH).last).to_be_visible()

    # The pin can still be unpinned, and the reference still opens its tooltip.
    pin = page.locator(PIN)
    pin.hover()
    pin.locator(".pin-unpin").first.click()
    expect(pin).to_have_count(0)
    page.mouse.move(0, 0)
    page.wait_for_timeout(500)
    ref = page.locator('.manuscript a.reference[href="#eq-main"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    expect(page.locator(TIP_MATH).last).to_be_visible(timeout=3_000)


def _open_tooltip_scales(page: Page) -> list[str]:
    """Open the tooltip of eq-main's reference without the pointer and return
    MathJax's scale for each formula in it."""
    page.evaluate(
        """() => $(document.querySelector('.manuscript a.reference[href="#eq-main"]'))
          .tooltipster('open')"""
    )
    expect(page.locator(TIP_MATH).last).to_be_visible(timeout=3_000)
    return page.evaluate(
        """() => [...document.querySelectorAll('.tooltipster-base mjx-container')]
          .filter(c => c.checkVisibility()).map(c => c.style.fontSize)"""
    )


def test_a_tooltip_first_opened_after_the_fonts_arrive_is_drawn_at_todays_size(
    page: Page, folder_build
):
    """tooltipster keeps the content of a closed tooltip out of the page. That
    content holds a copy of the math made when the page was set up, so the copy
    must be drawn again with the math in the text (rsm-yzfp)."""
    page.set_viewport_size({"width": 1400, "height": 900})
    url = folder_build(source=LATE_DOC, sidebar=True)
    _todays_math(page, url, keep_routes=True)
    today = _open_tooltip_scales(page)
    page.unroute_all(behavior="ignoreErrors")

    google = _Google(page)
    page.goto(url, wait_until="commit")
    page.wait_for_function(RSM_READY, timeout=6_000)
    page.evaluate(MATH_IDLE)
    early = page.evaluate(MATH_STATE)["scales"]
    google.answer()
    _settle_after_fonts(page)
    assert page.evaluate(MATH_STATE)["scales"] != early
    assert _open_tooltip_scales(page) == today


def test_the_reader_keeps_their_place_and_focus_when_the_math_is_drawn_again(
    page: Page, folder_build
):
    page.set_viewport_size({"width": 1200, "height": 700})
    google = _Google(page)
    page.goto(folder_build(source=LATE_DOC, sidebar=True), wait_until="commit")
    page.wait_for_function(RSM_READY, timeout=6_000)
    page.evaluate(MATH_IDLE)
    zone = "#eq-wide > .hr-content-zone"
    page.evaluate(
        """zone => {
          const z = document.querySelector(zone);
          window.scrollBy(0, z.getBoundingClientRect().top - 300);
          z.focus({ preventScroll: true });
        }""",
        zone,
    )
    assert page.evaluate("zone => document.activeElement === document.querySelector(zone)", zone)
    top = page.eval_on_selector("#sec-4", "el => el.getBoundingClientRect().top")
    google.answer()
    _settle_after_fonts(page)
    later = page.eval_on_selector("#sec-4", "el => el.getBoundingClientRect().top")
    assert abs(later - top) <= 1, (top, later)
    assert page.evaluate("zone => document.activeElement === document.querySelector(zone)", zone)
