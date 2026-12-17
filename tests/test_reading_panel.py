"""rsm.reading_panel() and static/reading.js: the sidebar's Reading panel as a
unit that another page can show, such as Studio's settings drawer."""

import re

import rsm
from rsm.builder import STATIC

SIDEBAR_SRC = ":title: T\n\n:abstract: An abstract.\n\n# Section\n\nHello.\n"


def _rows(panel):
    return re.findall(r'class="reading-row" data-control="([a-z]+)"', panel)


def test_reading_panel_is_the_sidebar_panel():
    html = rsm.build(SIDEBAR_SRC, handrails=True, lint=False, sidebar=True)
    assert rsm.reading_panel() in html


def test_reading_panel_has_the_sidebar_rows():
    assert _rows(rsm.reading_panel()) == [
        "typeface", "size", "leading", "measure", "theme", "minimap"
    ]


def test_reading_panel_without_the_map():
    assert "minimap" not in _rows(rsm.reading_panel(minimap=False))


def test_reading_panel_typeface_default():
    panel = rsm.reading_panel(typeface_default="serif")
    assert re.search(r'class="reading-opt active" data-value="serif"', panel)


def test_reading_js_exports_the_wiring():
    js = (STATIC / "reading.js").read_text()
    assert "export function wireReadingPanel(" in js
    assert '"rsm-reading"' in js


def test_the_sidebar_uses_reading_js():
    js = (STATIC / "prooftree.js").read_text()
    assert re.search(r"import \{[^}]*wireReadingPanel[^}]*\} from \"\./reading\.js\"", js)
    assert '"rsm-reading"' not in js
