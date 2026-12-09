"""Visual guard for the focus ring of a wide code block (rsm-jmwc).

A code block that is wider than the text column is a Tab stop, and when it has
focus it shows the same ring as a wide equation or table. A captioned code
block is a figure, and the figure must not cut off the top and bottom of the
ring. Each shot is the code block with a margin around it, so that the whole
ring is in the shot. Baselines are generated on Linux CI.
"""

import pytest
from playwright.sync_api import Page

RSM_READY = "() => window.__rsmShown === true"
WIDE = " + ".join(str(i) for i in range(1, 40))

SOURCE = f"""# Code

:config: {{
  :theme: THEME
}}
::

## Section

Some text.

:codeblock: {{:lang: python, :label: code-bare}}
x = {WIDE}
::

:codeblock: {{:lang: python, :label: code-cap}}
y = {WIDE}
:caption: A caption.
::

Text after.
"""

# The block and a margin of 12 px around it.
CLIP = """(id) => {
  const r = document.getElementById(id).getBoundingClientRect();
  return {x: r.left - 12, y: r.top - 12, width: r.width + 24, height: r.height + 24};
}"""


@pytest.mark.visual
class TestCodeScroll:
    @pytest.mark.parametrize("design", ["braiid", "book"])
    @pytest.mark.parametrize("theme", ["light", "dark"])
    @pytest.mark.parametrize("block", ["code-bare", "code-cap"])
    def test_focused_wide_code_block(
        self,
        serve_rsm_html,
        page: Page,
        assert_snapshot,
        block: str,
        theme: str,
        design: str,
    ) -> None:
        page.set_viewport_size({"width": 1280, "height": 720})
        serve_rsm_html(SOURCE.replace("THEME", design), dark_theme=theme == "dark")
        page.wait_for_function(RSM_READY, timeout=10_000)
        page.mouse.move(0, 0)
        pre = page.locator(f"#{block} pre")
        pre.scroll_into_view_if_needed()
        page.wait_for_function(
            "el => el.getAttribute('tabindex') === '0'",
            arg=pre.element_handle(),
            timeout=5_000,
        )
        pre.focus()
        page.evaluate(
            """async () => {
                await document.fonts.ready;
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            }"""
        )
        page.wait_for_timeout(300)
        assert_snapshot(
            page.screenshot(clip=page.evaluate(CLIP, block), animations="disabled")
        )
