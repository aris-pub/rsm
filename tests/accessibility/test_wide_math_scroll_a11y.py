"""axe on wide display math and tables: scrollable-region-focusable (rsm-dvb) and
landmark-unique (rsm-zyse)."""

from pathlib import Path

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Page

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
    ],
    ids=[
        "unnumbered-equations",
        "numbered-equations",
        "tables-without-caption",
        "tables-with-caption",
        "unnumbered-calc",
        "numbered-calc",
        "mixed",
    ],
)
def test_only_a_box_with_its_own_name_is_a_landmark(
    serve_rsm_a11y: callable, page: Page, source: str, roles: list[str]
) -> None:
    page.set_viewport_size({"width": 375, "height": 800})
    page = serve_rsm_a11y("# Wide boxes\n\n" + source, sidebar=True)
    page.evaluate(
        "async () => { await window.rsm.mathIdle();"
        " await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }"
    )
    boxes = page.evaluate(
        """() => [...document.querySelectorAll('.table-scroll, .hr-content-zone')]
          .filter((b) => (b.getAttribute('aria-label') || '').endsWith('scrolls horizontally'))
          .map((b) => [b.getAttribute('role'), b.getAttribute('tabindex'),
            b.scrollWidth > b.clientWidth])"""
    )
    assert boxes == [[role, "0", True] for role in roles]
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
