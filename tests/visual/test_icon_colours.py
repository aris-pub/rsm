"""Visual guard for the colour of icons outside the menu (rsm-e8a8).

The icons that authors put next to a block with :icon: and the icon in the
"Link copied" toast take their colour from the theme, in BRAIID and in Book,
in light and dark. The menu icons are covered by test_nested_menus.py and
test_book.py. Baselines are generated on Linux CI.
"""

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"

ICONS = ["bookmark", "star", "success", "alert", "question", "heart"]

TITLE = "# Icons\n\n"
BOOK = ":config: {\n  :theme: book\n}\n::\n\n"
BODY = "".join(
    f":remark: {{:label: rem-{name}\n  :icon: {name}}}\n\n  A remark.\n\n::\n\n"
    for name in ICONS
)


def _load(serve_rsm_html, page: Page, design: str, theme: str) -> None:
    page.set_viewport_size({"width": 1280, "height": 900})
    src = TITLE + (BOOK if design == "book" else "") + BODY
    serve_rsm_html(src, dark_theme=theme == "dark")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(
        content="main.manuscriptwrapper { transition: none !important; }"
    )
    page.mouse.move(0, 0)
    page.wait_for_timeout(200)


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("design", ["braiid", "book"])
class TestIconColours:
    def test_block_icons(
        self, serve_rsm_html, page: Page, assert_snapshot, design, theme
    ):
        _load(serve_rsm_html, page, design, theme)
        first = page.locator(f"#rem-{ICONS[0]}").bounding_box()
        last = page.locator(f"#rem-{ICONS[-1]}").bounding_box()
        assert first and last
        clip = {
            "x": 0,
            "y": first["y"] - 8,
            "width": 1280,
            "height": last["y"] + last["height"] - first["y"] + 16,
        }
        assert_snapshot(page.screenshot(clip=clip, animations="disabled"))

    def test_toast(self, serve_rsm_html, page: Page, assert_snapshot, design, theme):
        _load(serve_rsm_html, page, design, theme)
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        block = page.locator(f"#rem-{ICONS[0]}")
        block.hover()
        page.locator(f"#rem-{ICONS[0]} > .hr-border-zone .hr-border-dots").click()
        page.locator('#hr-menu-singleton [data-role="link"]').click()
        toast = page.locator(".toast").first
        toast.wait_for()
        # Hold the toast one second in, after it has faded in and before it
        # fades out.
        page.evaluate(
            """() => document.getAnimations().forEach(a => {
                 a.pause(); a.currentTime = 1000; })"""
        )
        page.mouse.move(0, 0)
        assert_snapshot(toast.screenshot())
