"""Interactive: a block inside another block shows its dots as it does on its own.

On a touch page the dots of a theorem, a proof or a sketch show at rest, wherever the
block is. On a computer they show while the pointer is on the block.
"""

import functools
import threading

import pytest
from playwright.sync_api import Browser

import rsm

from .conftest import RSM_READY, _chdir, _QuietHandler, _Server

pytestmark = pytest.mark.interactive

OUTER = ["remark", "definition", "example", "exercise", "problem", "theorem"]
INNER = ["theorem", "proof", "sketch"]

_BLOCK = """:{outer}: {{:label: {outer}-outer}}

  Some words first.

  :theorem: {{:label: {outer}-theorem}}

    A statement.

  ::

  :sketch: {{:label: {outer}-sketch}}

    The idea.

  ::

  :proof: {{:label: {outer}-proof}}

    :step: {{:label: {outer}-step}} A step. ::

  ::

::
"""

SOURCE = "# Nested blocks\n\n" + "\n".join(_BLOCK.format(outer=o) for o in OUTER)

DEVICES = {
    "phone": {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True},
    "computer": {"viewport": {"width": 1280, "height": 900}},
}

# The ids of the blocks whose dots can be seen: neither the dots nor anything around
# them is transparent.
_SHOWN = """() => [...document.querySelectorAll('.manuscript .hr[id]')].filter((h) => {
  const dots = h.querySelector(':scope > .hr-border-zone > .hr-border-dots');
  if (!dots || !dots.getClientRects().length) return false;
  for (let n = dots; n; n = n.parentElement) {
    if (Number(getComputedStyle(n).opacity) < 0.5) return false;
  }
  return true;
}).map((h) => h.id)"""


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    folder = tmp_path_factory.mktemp("nested_block_dots")
    for theme in ("braiid", "book"):
        with _chdir(folder):
            rsm.build(
                source=SOURCE,
                output_dir=str(folder),
                output_filename=f"{theme}.html",
                write_output=True,
                handrails=True,
                lint=False,
                theme=theme,
            )
    handler = functools.partial(_QuietHandler, directory=str(folder))
    httpd = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture
def open_page(browser: Browser, site: str):
    contexts = []

    def _open(theme: str, device: str):
        ctx = browser.new_context(**DEVICES[device])
        contexts.append(ctx)
        page = ctx.new_page()
        page.goto(f"{site}/{theme}.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        page.add_style_tag(content="* { transition: none !important; }")
        return page

    yield _open
    for ctx in contexts:
        ctx.close()


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_nested_blocks_show_their_dots_at_rest_on_a_phone(open_page, theme: str):
    shown = set(open_page(theme, "phone").evaluate(_SHOWN))
    wanted = {f"{o}-{i}" for o in OUTER for i in ["outer", *INNER, "step"]}
    assert wanted - shown == set()


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_a_tap_on_the_dots_of_a_nested_block_opens_its_menu(open_page, theme: str):
    page = open_page(theme, "phone")
    page.locator("#remark-theorem > .hr-border-zone > .hr-border-dots").tap()
    menu = page.locator("#hr-menu-singleton .hr-menu")
    menu.wait_for(state="visible")
    assert "Theorem" in menu.inner_text()


@pytest.mark.parametrize("theme", ["braiid", "book"])
def test_nested_blocks_show_their_dots_on_pointing_on_a_computer(open_page, theme: str):
    page = open_page(theme, "computer")
    page.mouse.move(1, 1)
    assert page.evaluate(_SHOWN) == []
    page.locator("#remark-theorem .paragraph p").first.hover()
    assert set(page.evaluate(_SHOWN)) >= {"remark-outer", "remark-theorem"}
    assert "remark-sketch" not in page.evaluate(_SHOWN)
