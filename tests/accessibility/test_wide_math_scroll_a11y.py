"""axe on wide display math and tables: scrollable-region-focusable (rsm-dvb) and
landmark-unique (rsm-zyse)."""

from pathlib import Path

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Page, expect

FIXTURE = (
    Path(__file__).parent.parent / "interactive" / "fixtures" / "wide-narrow-math.rsm"
)


@pytest.mark.accessibility
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_wide_math_scrollable_region_focusable(
    serve_rsm_a11y: callable, page: Page, width: int, dark: bool
) -> None:
    page.set_viewport_size({"width": width, "height": 800})
    page = serve_rsm_a11y(FIXTURE.read_text(), dark_theme=dark)
    page.evaluate(
        "async () => { await window.rsm.mathIdle();"
        " await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }"
    )
    if width == 320:
        overflowing = page.evaluate(
            "() => [...document.querySelectorAll('.mathblock > .hr-content-zone')]"
            ".filter(z => z.scrollWidth > z.clientWidth).length"
        )
        assert overflowing > 0, "fixture: some equation must overflow at 320px"

    results = Axe().run(
        page,
        options={
            "runOnly": {"type": "rule", "values": ["scrollable-region-focusable"]}
        },
    )
    violations = results.response["violations"]
    assert not violations, [n["target"] for v in violations for n in v["nodes"]]


def _math_idle(page: Page) -> None:
    page.evaluate(
        "async () => { await window.rsm.mathIdle();"
        " await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }"
    )


def _boxes(page: Page, root: str) -> list:
    """The role and tabindex of each wide box in root, and whether it scrolls."""
    return page.evaluate(
        """(root) => [...document.querySelectorAll(`${root} :is(.table-scroll, .hr-content-zone)`)]
          .filter((b) => (b.getAttribute('aria-label') || '').endsWith('scrolls horizontally'))
          .map((b) => [b.getAttribute('role'), b.getAttribute('tabindex'),
            b.scrollWidth > b.clientWidth])""",
        root,
    )


def _check_axe(page: Page) -> None:
    results = Axe().run(
        page,
        options={
            "runOnly": {
                "type": "rule",
                "values": [
                    "landmark-unique",
                    "scrollable-region-focusable",
                    "aria-allowed-role",
                ],
            }
        },
    )
    violations = results.response["violations"]
    assert not violations, [
        (v["id"], n["target"]) for v in violations for n in v["nodes"]
    ]


LONG = " + ".join(f"a_{{{i}}}" for i in range(1, 31))
CELL = ":td:" + "a" * 40 + ":: "


def _equation(meta: str) -> str:
    return f"Text.\n\n$$ {{{meta}}}\n  x = {LONG}.\n$$\n\n"


def _calc(meta: str) -> str:
    return (
        f":calc: {{{meta}}}\n\n  :step: ${LONG} = b$ ::\n\n"
        f"  :step: $= {LONG}$ ::\n\n  :step: $= c$ ::\n\n::\n\n"
    )


def _table(meta: str, caption: str = "") -> str:
    caption = f":caption: {caption}\n\n" if caption else ""
    return (
        f":table: {{{meta}}}\n\n:tbody:\n\n:tr: {CELL * 3}::\n\n::\n\n{caption}::\n\n"
    )


@pytest.mark.accessibility
@pytest.mark.parametrize(
    "source, roles",
    [
        (_equation(":nonum:") * 2, ["group", "group"]),
        (_equation(":label: a") + _equation(":label: b"), ["region", "region"]),
        (_table(":label: a") + _table(":label: b"), ["group", "group"]),
        (
            _table(":label: a", "One.") + _table(":label: b", "Two."),
            ["region", "region"],
        ),
        (_calc(":nonum:"), ["group", "group"]),
        # The first row of a calc has the calc's number.
        (_calc(":label: a"), ["region", "group"]),
        (
            _equation(":nonum:") + _table(":label: a") + _table(":label: b", "Two."),
            ["group", "group", "region"],
        ),
        (
            _table(":label: a, :nonum:", "One.") + _table(":label: b, :nonum:", "Two."),
            ["group", "group"],
        ),
        (
            _table(":label: a, :nonum:, :blockname: Dataset", "One.")
            + _table(":label: b, :nonum:, :blockname: Dataset", "Two."),
            ["group", "group"],
        ),
        (
            _table(":label: a, :blockname: Dataset", "One.")
            + _table(":label: b, :blockname: Dataset", "Two."),
            ["region", "region"],
        ),
        # The name of the first table is "Table 1" too.
        (
            _table(":label: a, :nonum:, :blockname: Table 1", "One.")
            + _table(":label: b", "Two."),
            ["group", "group"],
        ),
        (_table(":label: a, :nonum:", "One."), ["group"]),
    ],
    ids=[
        "unnumbered-equations",
        "numbered-equations",
        "tables-without-caption",
        "tables-with-caption",
        "unnumbered-calc",
        "numbered-calc",
        "mixed",
        "unnumbered-tables-with-caption",
        "unnumbered-tables-with-blockname",
        "numbered-tables-with-blockname",
        "blockname-equal-to-a-numbered-name",
        "one-unnumbered-table-with-caption",
    ],
)
def test_only_a_box_with_its_own_name_is_a_landmark(
    serve_rsm_a11y: callable, page: Page, source: str, roles: list[str]
) -> None:
    page.set_viewport_size({"width": 375, "height": 800})
    page = serve_rsm_a11y("# Wide boxes\n\n" + source, sidebar=True)
    _math_idle(page)
    assert _boxes(page, ".manuscript") == [[role, "0", True] for role in roles]
    _check_axe(page)


# A pinned block is a copy, so it has the same name as the block in the text.
@pytest.mark.accessibility
@pytest.mark.parametrize(
    "block, how",
    [
        (_equation(":label: a"), "tooltip"),
        (_equation(":label: a"), "menu"),
        (_table(":label: a", "One."), "tooltip"),
        (_table(":label: a", "One."), "menu"),
        (_calc(":label: a"), "tooltip"),
    ],
    ids=[
        "equation-tooltip",
        "equation-menu",
        "table-tooltip",
        "table-menu",
        "calc-tooltip",
    ],
)
def test_a_pinned_copy_is_not_a_landmark(
    serve_rsm_a11y: callable, page: Page, block: str, how: str
) -> None:
    page.set_viewport_size({"width": 1440, "height": 900})
    page = serve_rsm_a11y(
        "# Wide boxes\n\n" + block + "See :ref:a::.\n\n", sidebar=True
    )
    _math_idle(page)
    in_text = _boxes(page, ".manuscript")
    assert in_text[0] == ["region", "0", True]
    if how == "tooltip":
        ref = page.locator(".manuscript a.reference[href='#a']").last
        ref.scroll_into_view_if_needed()
        ref.hover()
        pin = page.locator(".tooltipster-base .ref-pin[data-pin-target='#a']").last
        expect(pin).to_be_visible(timeout=5_000)
        _math_idle(page)
        tooltip = _boxes(page, ".tooltipster-base")
        # A table has no box of its own in a tooltip.
        assert tooltip or "table" in block
        assert all(b == ["group", "0", True] for b in tooltip), tooltip
        _check_axe(page)
        pin.click()
    else:
        hr = page.locator("#a.hr, .table-wrapper:has(#a) > figcaption.hr").first
        hr.scroll_into_view_if_needed()
        hr.hover()
        hr.locator(":scope > .hr-border-zone .hr-border-dots").click()
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
    expect(page.locator(".proof-rail [data-pin-target='#a']")).to_have_count(1)
    _math_idle(page)
    page.wait_for_function(
        """() => [...document.querySelectorAll('.proof-rail [data-pin-target] [aria-label]')]
          .some((b) => b.getAttribute('aria-label').endsWith('scrolls horizontally'))""",
        timeout=5_000,
    )
    pins = _boxes(page, ".proof-rail [data-pin-target]")
    assert pins and all(b == ["group", "0", True] for b in pins), pins
    assert _boxes(page, ".manuscript") == in_text
    _check_axe(page)
