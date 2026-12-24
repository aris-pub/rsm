"""Visual guard for the numbered boxes of the Contents card, the :toc: block and
the Proof card (rsm-5j6f).

Each test loads the paper once and joins the pictures of several states into
one snapshot. The paper is that of the interactive tests
(tests/interactive/fixtures/contents_views.rsm), which cover the behaviour.

Baselines are generated on the Linux CI runner (see tests/visual/README.md).
"""

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Page

FIXTURES = Path(__file__).parents[1] / "interactive" / "fixtures"
SOURCE = (FIXTURES / "contents_views.rsm").read_text()
BOOK = SOURCE.replace(":author:", ":config: {\n  :theme: book\n}\n::\n\n:author:", 1)
RSM_READY = "() => window.__rsmShown === true && window.__rsmInitialized === true"
SIZES = {
    "phone": {"width": 390, "height": 844},
    "desktop": {"width": 1440, "height": 900},
}
GAP = 16


def _load(serve_rsm_html, page: Page, size: str, theme: str, source: str = SOURCE) -> None:
    page.set_viewport_size(SIZES[size])
    page.emulate_media(reduced_motion="reduce")
    serve_rsm_html(
        source, dark_theme=theme == "dark", image_dir=FIXTURES, sidebar=True
    )
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.add_style_tag(content="* { transition: none !important; }")


def _rest(page: Page) -> None:
    """The pointer away from every row and box, and fonts loaded."""
    page.mouse.move(page.viewport_size["width"] - 5, 5)
    page.evaluate(
        """async () => {
        await document.fonts.ready;
        await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    }"""
    )
    page.wait_for_timeout(400)


def _open(page: Page, view: str) -> None:
    if not page.locator(".proof-rail.open").count():
        phone = page.viewport_size["width"] < 768
        page.click(f'.rail-strip-btn[data-view="{"document" if phone else "contents"}"]')
        page.wait_for_selector(".proof-rail.open")
    page.click(f'.rail-toc-switch .toc-switch-btn[data-toc-view="{view}"]')


def _panel(page: Page) -> Image.Image:
    box = page.locator(".proof-rail").bounding_box()
    return _shot(page, box)


def _shot(page: Page, clip: dict | None = None) -> Image.Image:
    return Image.open(BytesIO(page.screenshot(clip=clip, animations="disabled")))


def _join(images: list[Image.Image]) -> bytes:
    width = sum(i.width for i in images) + GAP * (len(images) - 1)
    out = Image.new("RGB", (width, max(i.height for i in images)), "white")
    x = 0
    for image in images:
        out.paste(image, (x, 0))
        x += image.width + GAP
    buffer = BytesIO()
    out.save(buffer, "PNG")
    return buffer.getvalue()


def _three_views(page: Page) -> list[Image.Image]:
    page.evaluate(
        "() => document.getElementById('sec-statement').scrollIntoView({ behavior: 'instant' })"
    )
    images = []
    for view in ("list", "tree", "map"):
        _open(page, view)
        _rest(page)
        images.append(_panel(page))
    return images


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", ["phone", "desktop"])
def test_list_graph_and_map(serve_rsm_html, page: Page, assert_snapshot, size, theme):
    _load(serve_rsm_html, page, size, theme)
    assert_snapshot(_join(_three_views(page)))


@pytest.mark.visual
def test_the_pointer_on_a_row_and_on_a_box(serve_rsm_html, page: Page, assert_snapshot):
    _load(serve_rsm_html, page, "desktop", "light")
    images = []
    for view, link in (("list", "ul.contents a"), ("tree", "a.toc-node"), ("map", ".rsm-map-row")):
        _open(page, view)
        _rest(page)
        page.locator(f'.rail-doc-map {link}[href="#sec-close"]').hover()
        page.locator(".tooltipster-base").wait_for(state="visible")
        page.wait_for_timeout(500)
        images.append(_shot(page, {"x": 0, "y": 0, "width": 1200, "height": 900}))
    assert_snapshot(_join(images))


@pytest.mark.visual
@pytest.mark.parametrize("size", ["phone", "desktop"])
def test_the_toc_block(serve_rsm_html, page: Page, assert_snapshot, size):
    _load(serve_rsm_html, page, size, "light")
    images = []
    for view in ("list", "tree"):
        page.click(f'nav.toc .toc-switch-btn[data-toc-view="{view}"]')
        _rest(page)
        toc = page.locator("nav.toc")
        images.append(Image.open(BytesIO(toc.screenshot(animations="disabled"))))
    assert_snapshot(_join(images))


def _steps_view(page: Page, step: str) -> None:
    page.evaluate(
        """(id) => {
        const s = document.getElementById(id);
        s.scrollIntoView({ block: 'center', behavior: 'instant' });
        s.click();
    }""",
        step,
    )
    page.click('.rail-strip-btn[data-view="steps"]')
    page.wait_for_selector(".proof-rail-item.shown .toc-node", state="visible")
    _rest(page)


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_steps_of_a_proof(serve_rsm_html, page: Page, assert_snapshot, theme):
    """The step being read with the steps that it uses, and the two questions
    of a step's menu."""
    _load(serve_rsm_html, page, "desktop", theme)
    _steps_view(page, "st-count")
    images = [_panel(page)]
    page.locator("#st-hand").click(position={"x": 200, "y": 8})
    for direction in ("up", "down"):
        page.evaluate(
            """(direction) => document.getElementById('st-hand').dispatchEvent(
                new CustomEvent('deplens:show', { bubbles: true, detail: { direction } }))""",
            direction,
        )
    _rest(page)
    images.append(_panel(page))
    assert_snapshot(_join(images))


@pytest.mark.visual
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_book(serve_rsm_html, page: Page, assert_snapshot, theme):
    _load(serve_rsm_html, page, "desktop", theme, BOOK)
    images = _three_views(page)
    page.keyboard.press("Escape")
    _steps_view(page, "st-count")
    images.append(_panel(page))
    assert_snapshot(_join(images))
