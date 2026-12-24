"""Interactive test for :toc: {:orientation: horizontal} (rsm-bjv).

The page carries both layouts of the text TOC graph. From 768px the left to
right one shows, below that the vertical one, so a phone never scrolls sideways.
The shown graph must behave like the vertical one: hover lights up the
prerequisite cone and keyboard focus outlines the box.
"""

import pytest
from playwright.sync_api import Browser, Page

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive


SHOWN = r"""() => {
  const de = document.documentElement;
  const shown = [...document.querySelectorAll('.toc.tree .toc-tree')]
    .filter((s) => getComputedStyle(s).display !== 'none');
  const graph = shown[0];
  const box = (el) => el.getBoundingClientRect();
  const node = (i) => box(graph.querySelector(`.toc-node[data-idx="${i}"] .toc-num`));
  const all = [...graph.querySelectorAll('.toc-num')].map(box);
  const sb = box(graph);
  return {
    count: shown.length,
    cls: graph.getAttribute('class'),
    // Rows: Introduction=0, Preliminaries=1, Random subsets=2, The embedding=3.
    prelim: [node(1).x, node(1).y],
    random: [node(2).x, node(2).y],
    graphW: sb.width, graphH: sb.height,
    inside: all.every((r) => r.left >= sb.left && r.right <= sb.right
      && r.top >= sb.top && r.bottom <= sb.bottom),
    inViewport: all.every((r) => r.left >= 0 && r.right <= de.clientWidth),
    hscroll: de.scrollWidth > de.clientWidth,
  };
}"""


def _open(browser: Browser, server: str, width: int, theme: str):
    ctx = browser.new_context(
        viewport={"width": width, "height": 900}, color_scheme=theme
    )
    page = ctx.new_page()
    page.goto(f"{server}/toc_horizontal.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    return ctx, page


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("width", [375, 767, 768, 1280])
def test_direction_by_width(
    browser: Browser, interactive_server: str, width: int, theme: str
):
    ctx, page = _open(browser, interactive_server, width, theme)
    try:
        geo = page.evaluate(SHOWN)
        assert geo["count"] == 1, geo
        if width >= 768:
            assert "toc-tree-h" in geo["cls"], geo
            # A subsection sits to the right of its section.
            assert geo["random"][0] > geo["prelim"][0] + 10, geo
            assert geo["graphW"] > geo["graphH"], geo
        else:
            assert "toc-tree-v" in geo["cls"], geo
            # A subsection sits below its section.
            assert geo["random"][1] > geo["prelim"][1] + 10, geo
        assert geo["inside"], geo
        assert geo["inViewport"], geo
        assert not geo["hscroll"], geo
    finally:
        ctx.close()


def _paper(sections: int, subsections: int = 0) -> str:
    parts = ["# Across\n\n:toc: {\n  :view: tree\n  :orientation: horizontal\n}\n::\n"]
    for k in range(1, sections + 1):
        parts.append(f"## Part {k}\n\nx\n")
        parts += [f"### Piece {j}\n\ny\n" for j in range(1, subsections + 1)]
    return "\n".join(parts)


@pytest.mark.parametrize("theme", ["braiid", "book"])
@pytest.mark.parametrize(
    "sections, subsections", [(1, 0), (2, 0), (3, 1), (8, 0), (12, 2)]
)
def test_the_boxes_of_the_horizontal_graph_never_touch(
    page: Page, folder_build, theme, sections, subsections
):
    """Two boxes of a layer are at least as far apart as in the approved picture
    of a long paper, 25 px from middle to middle, for any number of boxes."""
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(folder_build(source=_paper(sections, subsections), theme=theme))
    page.wait_for_function(RSM_READY, timeout=10_000)
    boxes = page.evaluate(
        """() => {
        const g = document.querySelector('nav.toc .toc-tree-h');
        const b = g.getBoundingClientRect();
        return { graph: [b.top, b.bottom], boxes: [...g.querySelectorAll('.toc-num')].map((n) => {
            const r = n.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }) };
    }"""
    )
    top, bottom = boxes["graph"]
    rects = boxes["boxes"]
    assert len(rects) == sections * (1 + subsections)
    for i, a in enumerate(rects):
        assert a[1] >= top and a[3] <= bottom
        for b in rects[i + 1 :]:
            same_layer = a[0] < b[2] and b[0] < a[2]
            if same_layer:
                assert abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2) >= 25


def test_long_numbers_do_not_touch_in_the_next_layer(page: Page, folder_build):
    # Eleven sections, each read after the one before, in eleven layers.
    source = _paper(0) + "\n".join(
        f"## Part {k}\n  {{:label: p{k}}}\n\n"
        + (f"See :ref:s{k - 1}::.\n" if k > 1 else "x\n")
        + f"\n### Piece\n  {{:label: q{k}}}\n\nx\n\n#### Part of it\n  {{:label: s{k}}}\n\ny\n"
        for k in range(1, 12)
    )
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(folder_build(source=source))
    page.wait_for_function(RSM_READY, timeout=10_000)
    rects = page.evaluate(
        """() => [...document.querySelectorAll('nav.toc .toc-tree-h .toc-num')].map((n) => {
            const r = n.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })"""
    )
    assert len(rects) == 33
    for i, a in enumerate(rects):
        for b in rects[i + 1 :]:
            assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1], (a, b)
    # The graph scrolls inside the block, and the page does not.
    wide = page.evaluate(
        "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    assert wide <= 0


def _faded(page: Page, sel: str) -> list[str]:
    return page.evaluate(
        "(s) => [...document.querySelectorAll(s + ' .toc-node.toc-faded')]"
        ".map((n) => n.dataset.idx).sort()",
        sel,
    )


def test_hover_highlights_the_same_cone_in_both_layouts(
    browser: Browser, interactive_server: str
):
    results = {}
    for width, sel in [(1280, ".toc-tree-h"), (375, ".toc-tree-v")]:
        ctx, page = _open(browser, interactive_server, width, "light")
        try:
            assert _faded(page, sel) == []
            # Hover "Lower bound" (row 5): its cone is The embedding and the
            # sections thm-main depends on.
            page.hover(f'.toc.tree {sel} .toc-node[data-idx="5"] .toc-num')
            page.wait_for_function(
                "(s) => document.querySelector(s + ' .toc-node.toc-faded')",
                arg=f".toc.tree {sel}",
                timeout=2_000,
            )
            results[width] = _faded(page, f".toc.tree {sel}")
            page.mouse.move(2, 2)
            page.wait_for_function(
                "(s) => !document.querySelector(s + ' .toc-faded')",
                arg=f".toc.tree {sel}",
                timeout=2_000,
            )
        finally:
            ctx.close()
    assert results[1280], results
    assert "5" not in results[1280], results
    assert results[1280] == results[375], results


def _focus_outline(page: Page, sel: str, idx: str) -> str:
    node = f'.toc.tree {sel} .toc-node[data-idx="{idx}"]'
    page.evaluate("(s) => document.querySelector(s).focus()", node)
    # Step off and back by keyboard so :focus-visible matches.
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Tab")
    assert page.evaluate(
        "(s) => document.activeElement === document.querySelector(s)", node
    )
    return page.evaluate(
        "(s) => getComputedStyle(document.querySelector(s)).outlineStyle", node
    )


def test_focus_outlines_nodes(browser: Browser, interactive_server: str):
    ctx, page = _open(browser, interactive_server, 1280, "light")
    try:
        assert _focus_outline(page, ".toc-tree-h", "3") == "solid"
    finally:
        ctx.close()


def test_hidden_layout_is_not_in_tab_order(browser: Browser, interactive_server: str):
    # Only the shown graph's links take focus, so a keyboard reader does not tab
    # through the same TOC twice.
    ctx, page = _open(browser, interactive_server, 1280, "light")
    try:
        page.evaluate(
            "() => document.querySelector('.toc.tree .toc-tree-h .toc-node').focus()"
        )
        seen = set()
        for _ in range(30):
            page.keyboard.press("Tab")
            seen.add(
                page.evaluate(
                    "() => { const s = document.activeElement.closest('.toc-tree');"
                    " return s ? s.getAttribute('class') : ''; }"
                )
            )
        assert not any("toc-tree-v" in c for c in seen), seen
    finally:
        ctx.close()
