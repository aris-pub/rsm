"""A standalone page is the offline mode: one HTML file that fetches nothing
(rsm-nyg). Each page here is opened from file:// with every http(s) request
blocked, and the test fails on any request at all."""

import json
import shutil
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

import rsm

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

FIGURE_PNG = Path(__file__).parent.parent / "visual" / "fixtures" / "figure-light.png"

BASE = (
    "# Hello\n\n"
    "A paragraph with a :ref:thm:: link.\n\n"
    ":theorem: {:label: thm}\n  A statement about $x + y$. ::\n\n"
)

PAGES = {
    "plain": (BASE, {}),
    "notation": (
        "# Notation\n\n:notation:\n  \\eig $\\lambda$ eigenvalue\n::\n\n"
        "We write $\\eig$ for the spectral radius, as in :ref:thm::.\n\n"
        ":theorem: {:label: thm}\n  A claim about $\\eig$. ::\n\n",
        {"sidebar": True},
    ),
    "serif": (
        "# Serif\n\n:config: {\n  :typography: serif\n}\n::\n\n" + BASE[8:],
        {"sidebar": True},
    ),
    "code": (
        BASE + ":codeblock: {:lang: python}\ndef f(x):\n    return x + 1\n::\n\n",
        {"sidebar": True},
    ),
    "sidebar": (BASE + "## Two\n\nMore text.\n", {"sidebar": True}),
    "asides": (
        BASE + "Text with :aside:a1,a phrase:: in it.\n\n"
        ":aside: {:label: a1} An aside with $x^2$. ::\n\n",
        {"sidebar": True},
    ),
    "figure": (
        BASE + ":figure: {:label: fig :path: fig.png :alt: A figure.}\n\n"
        "  :caption: A local image.\n\n::\n\n",
        {"sidebar": True},
    ),
    "dark": (BASE, {"sidebar": True}),
}


def _open_offline(page: Page, tmp_path: Path, name: str) -> list[str]:
    """Build the page, open it from file:// and return the list that collects
    every http(s) request it attempts (each one is blocked)."""
    src, kwargs = PAGES[name]
    kwargs = {"sidebar": False, **kwargs}
    shutil.copy(FIGURE_PNG, tmp_path / "fig.png")
    rsm_file = tmp_path / f"{name}.rsm"
    rsm_file.write_text(src)
    html = rsm.build(
        path=str(rsm_file),
        handrails=True,
        lint=False,
        standalone=True,
        root_dir=tmp_path,
        **kwargs,
    )
    out = tmp_path / f"{name}.html"
    out.write_text(html)

    attempted: list[str] = []

    def handle(route):
        url = route.request.url
        if url.startswith(("http://", "https://")):
            attempted.append(url)
            route.abort()
        else:
            route.continue_()

    page.set_viewport_size({"width": 1400, "height": 900})
    if name == "dark":
        page.emulate_media(color_scheme="dark")
    page.route("**/*", handle)
    page.goto(out.as_uri(), wait_until="load")
    page.wait_for_function(RSM_READY, timeout=15_000)
    page.wait_for_function(
        "() => document.querySelector('span.math mjx-container')", timeout=15_000
    )
    return attempted


def _settle(page: Page) -> None:
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(300)


@pytest.mark.parametrize("name", list(PAGES))
def test_standalone_page_fetches_nothing(page: Page, tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    attempted = _open_offline(page, tmp_path, name)
    sidebar = PAGES[name][1].get("sidebar", False)

    if sidebar:
        page.click('.rail-strip-btn[data-view="reading"]')
        page.wait_for_selector(".proof-rail.open", timeout=5_000)
        tiles = page.locator('.reading-row[data-control="typeface"] .reading-opt')
        for i in range(tiles.count()):
            tiles.nth(i).click()
            _settle(page)
        page.click('.reading-row[data-control="typeface"] [data-value="sans"]')

    ref = page.locator('.manuscript a.reference[href="#thm"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    expect(page.locator(".tooltipster-base").last).to_be_visible(timeout=5_000)
    _settle(page)

    if sidebar:
        pin = page.locator('.tooltipster-base .ref-pin[data-pin-target="#thm"]').last
        expect(pin).to_be_visible(timeout=3_000)
        pin.click()
        expect(
            page.locator('.rail-pinned-body > [data-pin-target="#thm"]')
        ).to_have_count(1)
        _settle(page)

    if name == "figure":
        # The local image is inlined as a data URI and shows.
        img = page.locator(".manuscript figure img").first
        assert img.get_attribute("src").startswith("data:image/png")
        assert img.evaluate("i => i.complete && i.naturalWidth > 0")

    assert attempted == []


def test_stored_legible_choice_uses_the_system_sans(page: Page, tmp_path, monkeypatch):
    # A reader may have chosen Legible on a page that had the tile. The
    # standalone page has no Legible tile but still applies the stored choice.
    monkeypatch.chdir(tmp_path)
    page.add_init_script(
        "localStorage.setItem('rsm-reading', JSON.stringify({typeface: 'legible'}))"
    )
    attempted = _open_offline(page, tmp_path, "sidebar")
    assert (
        page.evaluate(
            "() => document.documentElement.getAttribute('data-reading-typeface')"
        )
        == "legible"
    )
    body = page.eval_on_selector(
        ".manuscript .paragraph p, .manuscript p", "p => getComputedStyle(p).fontFamily"
    )
    assert body.startswith("-apple-system"), body
    assert attempted == []


def test_standalone_uses_system_fonts(page: Page, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _open_offline(page, tmp_path, "code")
    body = page.eval_on_selector(
        ".manuscript .paragraph p, .manuscript p", "p => getComputedStyle(p).fontFamily"
    )
    assert body.startswith("-apple-system"), body
    heading = page.eval_on_selector("h1", "h => getComputedStyle(h).fontFamily")
    assert heading == body
    code = page.eval_on_selector(
        ".manuscript pre", "p => getComputedStyle(p).fontFamily"
    )
    assert code.startswith("ui-monospace"), code
    page.click('.rail-strip-btn[data-view="reading"]')
    page.click('.reading-row[data-control="typeface"] [data-value="serif"]')
    serif = page.eval_on_selector(
        ".manuscript .paragraph p, .manuscript p", "p => getComputedStyle(p).fontFamily"
    )
    assert serif.startswith("Charter"), serif


def test_standalone_notation_macro_expands_offline(page: Page, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    attempted = _open_offline(page, tmp_path, "notation")
    text = page.evaluate(
        "() => [...document.querySelectorAll('.manuscript span.math mjx-assistive-mml')]"
        ".map(m => m.textContent).join(' ')"
    )
    assert "λ" in text, text
    assert page.locator(".manuscript mjx-merror").count() == 0
    assert attempted == []


def test_standalone_renders_offline_with_inlined_assets(
    page: Page, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    attempted = _open_offline(page, tmp_path, "plain")
    # braiid.css applied from the inline <style>: a reference link takes
    # braiid's --link-default (blue-700), not the UA default blue.
    link_color = page.eval_on_selector("a.reference", "a => getComputedStyle(a).color")
    assert link_color == "rgb(3, 97, 161)", link_color
    assert (
        page.evaluate(
            "() => getComputedStyle(document.documentElement)"
            ".getPropertyValue('--chunk').trim()"
        )
        == "3rem"
    )
    assert page.evaluate("() => typeof window.jQuery") == "function"
    assert attempted == []


MATH_SRC = """# Math

Inline $x + y$.

:algorithm:
\\begin{algorithm}
\\caption{Euclid}
\\begin{algorithmic}
\\PROCEDURE{Euclid}{$a, b$}
    \\RETURN $a$
\\ENDPROCEDURE
\\end{algorithmic}
\\end{algorithm}
::
"""


def test_standalone_math_and_pseudocode_use_inlined_libraries(page: Page, tmp_path):
    """MathJax, its fonts and pseudocode.js are inlined, so math and algorithms
    render with no request at all (rsm-nyg.2)."""
    html = rsm.build(MATH_SRC, handrails=True, lint=False, standalone=True, sidebar=False)
    out = tmp_path / "math.html"
    out.write_text(html)

    attempted: list[str] = []

    def handle(route):
        url = route.request.url
        if url.startswith(("http://", "https://")):
            attempted.append(url)
            route.abort()
        else:
            route.continue_()

    page.route("**/*", handle)
    page.goto(out.as_uri(), wait_until="load")
    page.wait_for_function(
        "() => document.querySelector('.ps-root') && document.querySelector('span.math mjx-container')",
        timeout=10_000,
    )
    # MathJax's fonts load from their data URIs.
    page.evaluate("() => document.fonts.ready")
    assert page.evaluate(
        "() => [...document.fonts].some(f => f.family.replace(/\"/g, '') === 'MJXTEX-I' && f.status === 'loaded')"
    )
    assert attempted == []


# The MathJax menu items that load a part of MathJax that tex-chtml-full.js does
# not hold (or, for the speech language, fetch rule files from a CDN), with the
# menu variable that each one sets.
LOADING_MENU_ITEMS = [
    (["Accessibility", "Activate"], "explorer", True),
    (["Accessibility", "Collapsible"], "collapsible", True),
    (["Accessibility", "Speech", "A11yLanguage"], "locale", "de"),
    (["Settings", "Renderer", "SVG"], "renderer", "SVG"),
]


def _open_math_offline(page: Page, tmp_path) -> tuple[list[str], list[str]]:
    """Open a standalone math page from file:// with http(s) blocked. Returns
    the lists that collect every request and every failed load."""
    out = tmp_path / "menu.html"
    out.write_text(rsm.build(MATH_SRC, handrails=True, lint=False, standalone=True, sidebar=False))
    requests: list[str] = []
    failures: list[str] = []
    page.on("request", lambda r: requests.append(r.url))
    page.on("requestfailed", lambda r: failures.append(r.url))
    page.on(
        "console",
        lambda m: failures.append(m.text) if "load" in m.text.lower() else None,
    )
    page.route(
        "**/*",
        lambda route: route.abort()
        if route.request.url.startswith(("http://", "https://"))
        else route.continue_(),
    )
    page.goto(out.as_uri(), wait_until="load")
    page.wait_for_function(
        "() => document.querySelector('span.math mjx-container')", timeout=10_000
    )
    return requests, failures


def test_standalone_mathjax_menu_loads_nothing(page: Page, tmp_path):
    requests, failures = _open_math_offline(page, tmp_path)
    before = len(requests)

    page.locator("span.math mjx-container").first.click(button="right")
    page.locator(".CtxtMenu_MenuItem", has_text="Accessibility").first.hover()
    page.wait_for_timeout(400)
    # Only the two items that need no other part of MathJax are left, with no
    # separator lines.
    accessibility = page.locator(".CtxtMenu_Menu").last
    shown = accessibility.locator(":scope > .CtxtMenu_MenuItem").all_inner_texts()
    assert [s.split("\n")[0].strip() for s in shown] == [
        "Include in Tab Order",
        "Include Hidden MathML",
    ], shown
    assert accessibility.locator(":scope > .CtxtMenu_MenuRule").count() == 0
    page.keyboard.press("Escape")

    for path, name, value in LOADING_MENU_ITEMS:
        assert page.evaluate(
            "(p) => MathJax.startup.document.menu.menu.findID(...p).isHidden()", path
        ), path
        # Setting the menu's own variable is what a click on the item does.
        page.evaluate(
            "([n, v]) => MathJax.startup.document.menu.menu.pool.lookup(n).setValue(v)",
            [name, value],
        )
        page.wait_for_timeout(1_000)

    later = [u for u in requests[before:] if not u.startswith("data:")]
    assert later == []
    assert failures == []


def test_saved_mathjax_settings_load_nothing_at_startup(page: Page, tmp_path):
    # MathJax saves menu settings in localStorage and applies them when it
    # starts. A page built before these items were removed could have saved
    # them, and file:// pages share one localStorage.
    removed = {"explorer": True, "collapsible": True, "locale": "de", "renderer": "SVG"}
    saved = {**removed, "zoom": "Click"}
    page.add_init_script(
        f"localStorage.setItem('MathJax-Menu-Settings', '{json.dumps(saved)}')"
    )
    requests, failures = _open_math_offline(page, tmp_path)
    page.wait_for_timeout(2_000)
    assert [u for u in requests if not u.startswith(("data:", "file:///"))] == []
    assert len([u for u in requests if u.startswith("file://")]) == 1, requests
    assert failures == []
    # The settings that need the network are gone, and the others are kept.
    left = page.evaluate("() => localStorage.getItem('MathJax-Menu-Settings')")
    assert json.loads(left) == {"zoom": "Click"}, left


KEYS_SRC = "# T\n\n## A\n\nFirst paragraph.\n\nSecond paragraph.\n"


def test_standalone_page_has_the_keyboard_shortcuts(page: Page, tmp_path):
    # A standalone page, such as a paper on Press, is read like any other page,
    # so j moves to the next block as it does in a folder build.
    out = tmp_path / "keys.html"
    out.write_text(rsm.build(KEYS_SRC, handrails=True, lint=False, standalone=True, sidebar=False))
    page.goto(out.as_uri(), wait_until="load")
    page.wait_for_function(RSM_READY, timeout=10_000)
    assert page.evaluate("() => document.activeElement === document.body")
    page.keyboard.press("j")
    assert page.evaluate("() => document.activeElement !== document.body")


SECTIONS_SRC = "# T\n\n## Alpha\n\nA.\n\n## Beta\n\nB.\n\n## Gamma\n\nC.\n"


def _focused_section(page: Page) -> str:
    return page.evaluate(
        "() => { const s = document.activeElement.closest('.section');"
        " return s ? s.querySelector('h2').textContent : ''; }"
    )


def test_l_goes_forward_and_h_goes_back_as_in_vim(page: Page, tmp_path):
    out = tmp_path / "sections.html"
    out.write_text(rsm.build(SECTIONS_SRC, handrails=True, lint=False, standalone=True, sidebar=False))
    page.goto(out.as_uri(), wait_until="load")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.locator("h2", has_text="Beta").click()
    assert "Beta" in _focused_section(page)
    page.keyboard.press("l")
    assert "Gamma" in _focused_section(page)
    page.keyboard.press("h")
    page.keyboard.press("h")
    assert "Alpha" in _focused_section(page)
