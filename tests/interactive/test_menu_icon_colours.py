"""rsm-e8a8: the icons in the handrail menu take their colour from the theme.

In dark mode every icon in the menu must keep at least 3:1 contrast against
the menu background (WCAG 1.4.11), in BRAIID and in Book. In light mode every
icon must draw exactly the colour that it drew before the fix.

The colour of an icon is read from a screenshot: the icons are <use> elements,
and the browser does not expose the computed style of the copied paths. The
colour of an icon is the most frequent pixel colour in its box that differs
from the menu background.
"""

import io

import pytest
from PIL import Image
from playwright.sync_api import Page

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"
MIN_CONTRAST = 3.0

SRC = """\
# Menu icons

:theorem: {:label: thm-a}

  A statement.

::

:proof:

  :step: {:label: st-one} A first step. ::

  :step: {:label: st-two} A second step uses :ref:st-one::. ::

::
"""

# Each menu row and the symbols that it can show. Rows such as Pin and Static
# switch their icon from a script, so every symbol is checked in its row.
ROWS = {
    "collapse": ["collapse", "expand"],
    "collapse-all": ["collapse-all", "expand-all"],
    "pin": ["pin", "unpin"],
    "link": ["link"],
    "code": ["code"],
    "static-toggle": ["image", "play"],
    "toc-view": ["tree"],
    "reorder": ["reorder"],
    "focus": ["focus-2"],
    "deplens-up": ["deplens-up"],
    "deplens-down": ["deplens-down"],
}

# The colours that each symbol drew in light mode before rsm-e8a8. Book showed
# the same colours as BRAIID, because the colours were written into the SVGs.
GRAY_900 = (60, 73, 82)  # #3C4952
LIGHT = {
    "collapse": (0, 0, 0),
    "expand": (0, 0, 0),
    "collapse-all": (0, 0, 0),
    "expand-all": (0, 0, 0),
    "pin": GRAY_900,
    "unpin": (95, 113, 134),  # #5F7186, --gray-700
    "link": GRAY_900,
    "code": GRAY_900,
    "image": GRAY_900,
    "play": GRAY_900,
    "tree": GRAY_900,
    "reorder": GRAY_900,
    "focus-2": GRAY_900,
    "deplens-up": GRAY_900,
    "deplens-down": GRAY_900,
}
LIGHT_UNPIN_BOOK = (109, 104, 97)  # #6D6861, Book's --gray-700


def _lum(rgb):
    def ch(v):
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _open_menu(browser, folder_build, design: str, scheme: str):
    ctx = browser.new_context(
        device_scale_factor=2,
        viewport={"width": 1200, "height": 900},
        color_scheme=scheme,
    )
    page = ctx.new_page()
    page.goto(folder_build(name=design, source=SRC, theme=design))
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.locator("#st-two > .hr-border-zone .hr-border-dots").click()
    # Show every row, enabled, so that every icon can be measured.
    page.evaluate(
        """() => document.querySelectorAll('#hr-menu-singleton .hr-menu-item')
             .forEach(e => { e.hidden = false; e.classList.remove('disabled'); })"""
    )
    page.mouse.move(1, 1)
    return ctx, page


def _background(page: Page):
    return tuple(
        page.evaluate(
            """() => {
              const c = document.createElement('canvas').getContext('2d');
              c.fillStyle = getComputedStyle(
                document.querySelector('#hr-menu-singleton .hr-menu')).backgroundColor;
              c.fillRect(0, 0, 1, 1);
              return Array.from(c.getImageData(0, 0, 1, 1).data.slice(0, 3));
            }"""
        )
    )


def _icon_colours(page: Page) -> dict:
    """The colour drawn by every symbol in its row, keyed by symbol name."""
    bg = _background(page)
    out = {}
    for role, symbols in ROWS.items():
        icon = page.locator(f'#hr-menu-singleton [data-role="{role}"] .icon svg').first
        for symbol in symbols:
            page.evaluate(
                """([role, symbol]) => {
                  document.querySelector(
                    `#hr-menu-singleton [data-role="${role}"] .icon svg use`
                  ).setAttribute('href', `#hr-icon-${symbol}`);
                  document.getAnimations().forEach(a => a.finish());
                }""",
                [role, symbol],
            )
            img = Image.open(io.BytesIO(icon.screenshot())).convert("RGB")
            counts: dict = {}
            for px in img.get_flattened_data():
                if px != bg:
                    counts[px] = counts.get(px, 0) + 1
            assert counts, f"{symbol}: nothing drawn"
            out[symbol] = max(counts, key=counts.get)
    return out, bg


@pytest.mark.parametrize("design", ["braiid", "book"])
def test_dark_menu_icons_contrast(browser, folder_build, design: str):
    ctx, page = _open_menu(browser, folder_build, design, "dark")
    colours, bg = _icon_colours(page)
    ctx.close()
    low = {
        symbol: (rgb, round(_contrast(rgb, bg), 2))
        for symbol, rgb in colours.items()
        if _contrast(rgb, bg) < MIN_CONTRAST
    }
    assert not low, (
        f"{design}: icons below {MIN_CONTRAST}:1 on the menu background {bg}: {low}"
    )


@pytest.mark.parametrize("design", ["braiid", "book"])
def test_light_menu_icons_keep_their_colours(browser, folder_build, design: str):
    ctx, page = _open_menu(browser, folder_build, design, "light")
    colours, _ = _icon_colours(page)
    ctx.close()
    want = dict(LIGHT)
    if design == "book":
        want["unpin"] = LIGHT_UNPIN_BOOK
    assert colours == want
