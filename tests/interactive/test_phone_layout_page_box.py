"""RSM picks its phone layout (a bottom bar, views open as sheets) by the width
of the page box, not the width of the window. Studio shows a page in a box
that is narrower than its window, beside the source editor (rsm-hklu)."""

from pathlib import Path

import pytest

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

SRC = """# Title

## One

Some text.

## Two

More text.
"""

THEMES = [None, "book"]
LABEL = '.rail-strip-btn[data-view="document"] .rail-strip-label'


def _page(folder_build, tmp_path: Path, theme, body_width: int | None) -> str:
    url = folder_build(source=SRC, sidebar=True, theme=theme)
    if body_width is None:
        return url
    html = (tmp_path / "page.html").read_text()
    style = f"<style>body {{ width: {body_width}px !important; }}</style>"
    (tmp_path / "boxed.html").write_text(html.replace("</head>", style + "</head>", 1))
    return url.rsplit("/", 1)[0] + "/boxed.html"


def _open(page, url: str, width: int) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(url)
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.wait_for_selector(".rail-strip", state="attached", timeout=10_000)


def _phone(page) -> bool:
    return page.evaluate(
        "() => document.documentElement.classList.contains('rail-phone')"
    )


@pytest.mark.parametrize("theme", THEMES)
def test_a_narrow_page_box_in_a_wide_window_gets_the_phone_layout(
    page, folder_build, tmp_path, theme
):
    _open(page, _page(folder_build, tmp_path, theme, 600), 1400)
    assert _phone(page)
    assert page.locator(LABEL).is_visible()
    box = page.locator(".rail-strip").bounding_box()
    assert box["y"] + box["height"] == pytest.approx(900, abs=1)
    assert box["height"] < 100
    assert (
        page.evaluate(
            "() => getComputedStyle(document.querySelector('.rsm-minimap')).opacity"
        )
        == "0"
    )
    padding = page.evaluate(
        "() => parseFloat(getComputedStyle(document.body).paddingBottom)"
    )
    assert padding > 48


@pytest.mark.parametrize("theme", THEMES)
def test_a_wide_page_box_in_a_narrow_window_gets_the_desktop_layout(
    page, folder_build, tmp_path, theme
):
    _open(page, _page(folder_build, tmp_path, theme, 1200), 600)
    assert not _phone(page)
    assert not page.locator(LABEL).is_visible()
    box = page.locator(".rail-strip").bounding_box()
    assert box["height"] > box["width"]


def test_a_sheet_opens_from_the_bar_in_a_narrow_page_box(page, folder_build, tmp_path):
    _open(page, _page(folder_build, tmp_path, None, 600), 1400)
    page.click('.rail-strip-btn[data-view="document"]')
    page.wait_for_selector(".proof-rail.open", timeout=5_000)
    sheet = page.locator(".proof-rail").bounding_box()
    bar = page.locator(".rail-strip").bounding_box()
    assert sheet["y"] + sheet["height"] <= bar["y"] + 1


def test_the_layout_switches_when_the_page_box_changes_width(
    page, folder_build, tmp_path
):
    _open(page, _page(folder_build, tmp_path, None, None), 1400)
    assert not _phone(page)
    page.evaluate(
        "() => { const s = document.createElement('style'); s.id = 'narrow';"
        " s.textContent = 'body { width: 600px !important; }'; document.head.append(s); }"
    )
    page.wait_for_function(
        "() => document.documentElement.classList.contains('rail-phone')"
    )
    assert page.locator(LABEL).is_visible()
    page.evaluate("() => document.getElementById('narrow').remove()")
    page.wait_for_function(
        "() => !document.documentElement.classList.contains('rail-phone')"
    )
    assert not page.locator(LABEL).is_visible()
