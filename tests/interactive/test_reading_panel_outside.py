"""The Reading panel shown outside an RSM page, as Studio's settings drawer
shows it: braiid.css styles it and static/reading.js wires it, with no
.manuscriptwrapper around it."""

import json

import pytest

import rsm

pytestmark = pytest.mark.interactive

HOST = """<!doctype html>
<html><head>
<link rel="stylesheet" href="static/braiid.css">
</head><body>
<div id="drawer">{panel}</div>
<script type="module">
  import {{ wireReadingPanel }} from "./static/reading.js";
  wireReadingPanel(document.querySelector("#drawer .rail-reading"));
  window.__wired = true;
</script>
</body></html>
"""


@pytest.fixture
def host(folder_build, tmp_path, page):
    url = folder_build(source="# T\n\nText.\n")
    (tmp_path / "host.html").write_text(HOST.format(panel=rsm.reading_panel()))
    page.goto(url.rsplit("/", 1)[0] + "/host.html")
    page.wait_for_function("window.__wired === true")
    return page


def _tile(control, value):
    return f'#drawer .reading-row[data-control="{control}"] .reading-opt[data-value="{value}"]'


def test_tiles_have_the_sidebar_look_outside_a_page(host):
    tile = host.locator(_tile("size", "3"))
    box = tile.bounding_box()
    rem = host.evaluate(
        "parseFloat(getComputedStyle(document.documentElement).fontSize)"
    )
    assert box["width"] == pytest.approx(2.25 * rem, abs=0.5)
    radius = host.evaluate(
        "(s) => getComputedStyle(document.querySelector(s)).borderTopLeftRadius",
        _tile("size", "3"),
    )
    assert radius != "0px"


@pytest.mark.parametrize(
    ("control", "value"),
    [
        ("typeface", "serif"),
        ("size", "4"),
        ("leading", "loose"),
        ("measure", "wide"),
        ("minimap", "off"),
    ],
)
def test_a_tile_sets_the_page_attribute_and_is_saved(host, control, value):
    host.click(_tile(control, value))
    assert (
        host.evaluate(
            f"document.documentElement.getAttribute('data-reading-{control}')"
        )
        == value
    )
    saved = json.loads(host.evaluate("localStorage.getItem('rsm-reading')"))
    assert saved[control] == value
    assert host.get_attribute(_tile(control, value), "aria-pressed") == "true"


def test_theme_tiles_set_the_theme_class(host):
    host.click(_tile("theme", "dark"))
    assert host.evaluate("document.documentElement.classList.contains('dark-theme')")
    host.click(_tile("theme", "system"))
    classes = host.evaluate("document.documentElement.className")
    assert "dark-theme" not in classes and "light-theme" not in classes


def test_saved_choices_show_as_pressed_on_load(host):
    host.evaluate(
        "localStorage.setItem('rsm-reading', JSON.stringify({leading: 'tight'}))"
    )
    host.reload()
    host.wait_for_function("window.__wired === true")
    assert host.get_attribute(_tile("leading", "tight"), "aria-pressed") == "true"
    assert (
        host.evaluate("document.documentElement.getAttribute('data-reading-leading')")
        == "tight"
    )


TWO = """<!doctype html>
<html><head>
<link rel="stylesheet" href="static/braiid.css">
</head><body>
<div id="one">{panel}</div>
<div id="two">{panel}</div>
<script type="module">
  import {{ wireReadingPanel }} from "./static/reading.js";
  wireReadingPanel(document.querySelector("#one .rail-reading"));
  wireReadingPanel(document.querySelector("#two .rail-reading"));
  window.__wired = true;
</script>
</body></html>
"""


def test_a_choice_shows_in_every_reading_panel(folder_build, tmp_path, page):
    # Studio shows two: its settings drawer and the preview's own sidebar.
    url = folder_build(source="# T\n\nText.\n")
    (tmp_path / "two.html").write_text(TWO.format(panel=rsm.reading_panel()))
    page.goto(url.rsplit("/", 1)[0] + "/two.html")
    page.wait_for_function("window.__wired === true")
    sel = '.reading-row[data-control="leading"] .reading-opt[data-value="tight"]'
    page.click(f"#one {sel}")
    assert page.get_attribute(f"#two {sel}", "aria-pressed") == "true"
    assert (
        page.evaluate(
            "() => [...document.querySelectorAll('#two .reading-row[data-control=\"leading\"] .active')].length"
        )
        == 1
    )
