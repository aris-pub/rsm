"""rsm-e8a8: icons take their colour from the theme.

This covers the icons in the handrail menu, the icons that authors put next to
a block with :icon:, and the icon in the "Link copied" toast. In dark mode every
icon must keep at least 3:1 contrast against the background behind it (WCAG
1.4.11), in BRAIID and in Book. In light mode BRAIID's icons must draw exactly
the colours that they drew before the fix, and Book's icons draw Book's
--extra-dark.

The colour of an icon is read from a screenshot: the icons are <use> elements,
and the browser does not expose the computed style of the copied paths. The
background is the colour of the top left pixel of the icon's box, and the colour
of the icon is the most frequent pixel colour that clearly differs from it.
"""

import io

import pytest
from PIL import Image
from playwright.sync_api import Page

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"
MIN_CONTRAST = 3.0

# The symbols that an author can put next to a block with :icon:, other than
# the ones that the menu uses.
BLOCK_ICONS = ["bookmark", "star", "success", "alert", "question", "heart"]

SRC = (
    """\
# Icons

:theorem: {:label: thm-a}

  A statement.

::

:proof:

  :step: {:label: st-one} A first step. ::

  :step: {:label: st-two} A second step uses :ref:st-one::. ::

::

"""
    + "".join(
        f":remark: {{:label: rem-{name}\n  :icon: {name}}}\n\n  A remark.\n\n::\n\n"
        for name in BLOCK_ICONS
    )
)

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

BLACK = (0, 0, 0)
# --extra-dark in light mode: #3C4952 in BRAIID and #413C36 in Book.
EXTRA_DARK = {"braiid": (60, 73, 82), "book": (65, 60, 54)}
# --dark (--gray-700) in light mode: #5F7186 in BRAIID and #6D6861 in Book.
DARK = {"braiid": (95, 113, 134), "book": (109, 104, 97)}


def _light_menu(design: str) -> dict:
    themed = EXTRA_DARK[design]
    return {
        "collapse": BLACK,
        "expand": BLACK,
        "collapse-all": BLACK,
        "expand-all": BLACK,
        "pin": themed,
        "unpin": DARK[design],
        "link": themed,
        "code": themed,
        "image": themed,
        "play": themed,
        "tree": themed,
        "reorder": themed,
        "focus-2": themed,
        "deplens-up": themed,
        "deplens-down": themed,
    }


def _lum(rgb):
    def ch(v):
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _ink(locator) -> tuple:
    """The background and the colour of the icon drawn in the locator's box."""
    img = Image.open(io.BytesIO(locator.screenshot())).convert("RGB")
    bg = img.getpixel((0, 0))
    counts: dict = {}
    for px in img.get_flattened_data():
        if max(abs(a - b) for a, b in zip(px, bg, strict=True)) > 6:
            counts[px] = counts.get(px, 0) + 1
    assert counts, "nothing drawn"
    return bg, max(counts, key=counts.get)


def _open(browser, folder_build, design: str, scheme: str):
    ctx = browser.new_context(
        device_scale_factor=2,
        viewport={"width": 1200, "height": 900},
        color_scheme=scheme,
        permissions=["clipboard-read", "clipboard-write"],
    )
    page = ctx.new_page()
    page.goto(folder_build(name=design, source=SRC, theme=design))
    page.wait_for_function(RSM_READY, timeout=10_000)
    return ctx, page


def _open_menu(page: Page) -> None:
    page.locator("#st-two > .hr-border-zone .hr-border-dots").click()
    # Show every row, enabled, so that every icon can be measured.
    page.evaluate(
        """() => document.querySelectorAll('#hr-menu-singleton .hr-menu-item')
             .forEach(e => { e.hidden = false; e.classList.remove('disabled'); })"""
    )
    page.mouse.move(1, 1)


def _menu_colours(page: Page) -> dict:
    """The background and colour drawn by every symbol in its menu row."""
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
            out[symbol] = _ink(icon)
    return out


def _block_colours(page: Page) -> dict:
    page.mouse.move(1, 1)
    out = {}
    for name in BLOCK_ICONS:
        icon = page.locator(f"#rem-{name} > .hr-info-zone .icon svg").first
        icon.scroll_into_view_if_needed()
        out[name] = _ink(icon)
    return out


def _toast_colour(page: Page) -> tuple:
    page.locator("#thm-a > .hr-border-zone .hr-border-dots").click()
    page.locator('#hr-menu-singleton [data-role="link"]').click()
    icon = page.locator(".toast svg.icon").first
    icon.wait_for()
    # Hold the toast one second in, after it has faded in and before it fades
    # out.
    page.evaluate(
        """() => document.getAnimations().forEach(a => {
             a.pause(); a.currentTime = 1000; })"""
    )
    page.mouse.move(1, 1)
    return _ink(icon)


def _low(colours: dict) -> dict:
    return {
        name: (rgb, bg, round(_contrast(rgb, bg), 2))
        for name, (bg, rgb) in colours.items()
        if _contrast(rgb, bg) < MIN_CONTRAST
    }


@pytest.mark.parametrize("design", ["braiid", "book"])
def test_dark_menu_icons_contrast(browser, folder_build, design: str):
    ctx, page = _open(browser, folder_build, design, "dark")
    _open_menu(page)
    low = _low(_menu_colours(page))
    ctx.close()
    assert not low, f"{design}: menu icons below {MIN_CONTRAST}:1: {low}"


@pytest.mark.parametrize("design", ["braiid", "book"])
def test_light_menu_icon_colours(browser, folder_build, design: str):
    ctx, page = _open(browser, folder_build, design, "light")
    _open_menu(page)
    colours = {name: rgb for name, (_, rgb) in _menu_colours(page).items()}
    ctx.close()
    assert colours == _light_menu(design)


@pytest.mark.parametrize("design", ["braiid", "book"])
def test_dark_block_icons_contrast(browser, folder_build, design: str):
    ctx, page = _open(browser, folder_build, design, "dark")
    low = _low(_block_colours(page))
    ctx.close()
    assert not low, f"{design}: :icon: icons below {MIN_CONTRAST}:1: {low}"


@pytest.mark.parametrize("design", ["braiid", "book"])
def test_light_block_icon_colours(browser, folder_build, design: str):
    ctx, page = _open(browser, folder_build, design, "light")
    colours = {name: rgb for name, (_, rgb) in _block_colours(page).items()}
    ctx.close()
    assert colours == {name: EXTRA_DARK[design] for name in BLOCK_ICONS}


@pytest.mark.parametrize("design", ["braiid", "book"])
def test_dark_toast_icon_contrast(browser, folder_build, design: str):
    ctx, page = _open(browser, folder_build, design, "dark")
    low = _low({"success": _toast_colour(page)})
    ctx.close()
    assert not low, f"{design}: toast icon below {MIN_CONTRAST}:1: {low}"


@pytest.mark.parametrize("design", ["braiid", "book"])
def test_light_toast_icon_colour(browser, folder_build, design: str):
    ctx, page = _open(browser, folder_build, design, "light")
    _, rgb = _toast_colour(page)
    ctx.close()
    assert rgb == EXTRA_DARK[design]
