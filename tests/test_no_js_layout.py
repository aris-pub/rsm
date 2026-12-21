"""Page layout belongs in CSS (rsm-j13).

The reader scripts may set state that CSS reads (classes, attributes, unitless
custom properties such as --math-fit), but they must not place or size things
themselves. This test fails when a script in rsm/static sets a position, a
size, a margin, a transform or a custom property, unless that write is on the
allowlist below with the reason it cannot be done in CSS. The allowlist also
fails when an entry is no longer used, so it only ever shrinks.
"""

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "rsm" / "static"

# Bundles and vendored libraries are not reader code.
SKIP = {"rsm-standalone.js", "jquery-3.6.0.js", "tooltipster.bundle.js", "pseudocode-2.4.1.min.js"}

LAYOUT_PROPS = (
    "width|height|minWidth|maxWidth|minHeight|maxHeight|top|left|right|bottom"
    "|inset|insetBlock|insetInline|margin[A-Za-z]*|padding[A-Za-z]*|transform"
    "|translate|scale|position|gridTemplate[A-Za-z]*|gridArea|flexBasis"
)
STYLE_ASSIGN = re.compile(r"\.style\.(" + LAYOUT_PROPS + r")\s*=(?!=)")
SET_PROPERTY = re.compile(r"\.style\.setProperty\(\s*([^,]+?)\s*,")
WHOLE_STYLE = re.compile(r"\.style\.cssText\s*=|setAttribute\(\s*['\"]style['\"]")

ANCHOR = "until CSS anchor positioning is supported everywhere (rsm-7ave)"

ALLOWED = {
    ("captions.js", "--cap-rail-x"): f"caption connecting line, {ANCHOR}",
    ("captions.js", "--cap-rail-y"): f"caption connecting line, {ANCHOR}",
    ("captions.js", "--cap-rail-h"): f"caption connecting line, {ANCHOR}",
    ("handrails.js", "position"): f"handrail menu popup, {ANCHOR}",
    ("handrails.js", "left"): f"handrail menu popup, {ANCHOR}",
    ("handrails.js", "top"): f"handrail menu popup, {ANCHOR}",
    ("highlights.js", "left"): f"highlight color row, {ANCHOR}",
    ("highlights.js", "top"): f"highlight color row, {ANCHOR}",
    ("uitip.js", "left"): f"small UI tooltips, {ANCHOR}",
    ("uitip.js", "top"): f"small UI tooltips, {ANCHOR}",
    ("margin.js", "left"): "asides in the margin column follow the line of the phrase that calls them (kept in JS by Leo, rsm-4ba)",
    ("margin.js", "top"): "asides in the margin column follow the line of the phrase that calls them (kept in JS by Leo, rsm-4ba)",
    ("minimap.js", "top"): "minimap marks sit at their block's position in the document, which CSS cannot know",
    ("minimap.js", "height"): "the minimap's view box is the window's share of the document height",
    ("minimap.js", "--map-share"): "one plain number per map row, its share of the paper's length, which CSS turns into the gap before the row (Leo, 2026-12-21). tests/interactive/test_map_view.py checks that it never carries a unit",
    ("reorder.js", "transform"): "a short slide while blocks are reordered: animation, not layout",
    ("tocarcs.js", "--toc-label-px"): "label size in the table of contents SVG, converted to the SVG's own units",
    ("sidebar.js", "--rail-sheet-h"): "height of the phone sheet, so that the end of the page can scroll above it: CSS cannot read the height of a fixed box (Leo kept it, 2026-12-15)",
    ("mathscroll.js", "name"): "setStyle helper, used only for the unitless --math-fit (a test in test_responsive_math checks no px value)",
}


def layout_writes(source):
    """Return the layout properties that a script sets, one per write."""
    found = [m.group(1) for m in STYLE_ASSIGN.finditer(source)]
    found += [m.group(1).strip("'\"` ") for m in SET_PROPERTY.finditer(source)]
    found += ["style" for _ in WHOLE_STYLE.finditer(source)]
    return found


def reader_scripts():
    return sorted(p for p in STATIC.glob("*.js") if p.name not in SKIP)


def test_detector_finds_layout_writes():
    source = """
      el.style.width = "10px";
      el.style.marginTop = x + "px";
      el.style.setProperty("--row-end", y + "px");
      el.style.cssText = "top: 0";
      if (el.style.left === "") {}
      el.classList.add("moved");
    """
    assert layout_writes(source) == ["width", "marginTop", "--row-end", "style"]


def test_reader_scripts_set_no_layout_outside_the_allowlist():
    unexpected = []
    for path in reader_scripts():
        for prop in layout_writes(path.read_text()):
            if (path.name, prop) not in ALLOWED:
                unexpected.append(f"{path.name}: {prop}")
    assert not unexpected, (
        "Layout belongs in CSS. These scripts set a position or size: "
        f"{unexpected}. Do it in CSS, or ask Leo to add an exception."
    )


def test_every_allowlist_entry_is_still_used():
    used = {(p.name, prop) for p in reader_scripts() for prop in layout_writes(p.read_text())}
    stale = sorted(set(ALLOWED) - used)
    assert not stale, f"Remove these allowlist entries, nothing uses them: {stale}"
