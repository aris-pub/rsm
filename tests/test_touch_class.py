"""Touch styles and behavior key on a `touch` class on <html>, set before first
paint on a touch device, so that a page can also be shown as on a touch device
(the docs' Mouse / Touch switch sets the class). Leo approved this 2026-11-24.

After first paint touch.js keeps the class in step with the reader's last
press: a finger or a pen sets it and a mouse removes it. The class is the one
test for touch in the scripts. Leo decided this on 2026-12-16."""

import re
from pathlib import Path

import pytest

import rsm

ROOT = Path(__file__).resolve().parents[1]
BRAIID = (ROOT / "braiid" / "braiid.css").read_text()
STATIC = ROOT / "rsm" / "static"
TOUCH_JS = (STATIC / "touch.js").read_text()

TOUCH_QUERY = "(hover: none) and (pointer: coarse)"


def test_built_page_marks_touch_devices_before_first_paint():
    html = rsm.build(source="# T\n\nText.\n", standalone=False)
    head = html.split("</head>")[0]
    script = re.search(r"<script>[^<]*classList\.add\('touch'\)[^<]*</script>", head)
    assert script, "no pre-paint script that adds the touch class"
    assert TOUCH_QUERY in script.group(0)


def test_braiid_touch_rules_key_on_the_touch_class():
    assert TOUCH_QUERY not in BRAIID
    assert "html.touch" in BRAIID


def test_touch_js_reads_touch_from_the_class():
    assert 'classList.contains("touch")' in TOUCH_JS


@pytest.mark.parametrize(
    "name", ["handrails.js", "tooltips.js", "asides.js", "minimap.js"]
)
def test_scripts_read_touch_from_the_class_not_the_device(name):
    src = (STATIC / name).read_text()
    assert 'from "./touch.js"' in src or "from './touch.js'" in src
    assert TOUCH_QUERY not in src
    assert "(hover: hover)" not in src


def test_only_touch_js_asks_a_press_which_pointer_made_it():
    """Every other script reads the class. uitip.js asks one press for another
    reason, which its comment gives: the browser's own menu for links."""
    vendored = {"jquery-3.6.0.js", "tooltipster.bundle.js", "rsm-standalone.js"}
    asking = {
        path.name
        for path in STATIC.glob("*.js")
        if path.name not in vendored and "pointerType" in path.read_text()
    }
    assert asking == {"touch.js", "uitip.js"}


def test_touch_js_leaves_the_class_of_a_fixed_page():
    assert 'hasAttribute("data-touch-fixed")' in TOUCH_JS


def test_braiid_has_no_hover_media_query():
    assert not re.search(r"@media[^{]*hover", BRAIID)
