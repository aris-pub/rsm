"""The docs pages are drawn while Google Fonts does not answer (rsm-zqfm).

The pages are served under /en/233/, as Read the Docs serves them. These
tests answer the Google Fonts requests themselves: they hold them, or answer
them with fonts from braiid/fonts, so they do not use the network."""

import functools
import threading
from pathlib import Path

import pytest
from playwright.sync_api import Page, Route

from .conftest import _QuietHandler, _Server

pytestmark = pytest.mark.interactive

FONTS = Path(__file__).parent.parent.parent / "braiid" / "fonts"
GOOGLE_CSS = "**/fonts.googleapis.com/**"
GOOGLE_FILES = "**/fonts.gstatic.com/**"
PREFIX = "/en/233/"


class _PrefixHandler(_QuietHandler):
    def translate_path(self, path):
        return super().translate_path("/" + path.removeprefix(PREFIX))


@pytest.fixture(scope="module")
def docs_url(docs_build):
    handler = functools.partial(_PrefixHandler, directory=str(docs_build))
    httpd = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}{PREFIX}"
    httpd.shutdown()


def _first_paint(page: Page):
    return page.evaluate(
        "() => (performance.getEntriesByType('paint')"
        ".find(e => e.name === 'first-contentful-paint') || {}).startTime ?? null"
    )


def _paragraph_fonts(page: Page) -> list[dict]:
    """The fonts that Chrome uses to draw the page's first paragraph."""
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    root = cdp.send("DOM.getDocument")["root"]["nodeId"]
    node = cdp.send("DOM.querySelector", {"nodeId": root, "selector": "article p"})
    fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node["nodeId"]})["fonts"]
    cdp.detach()
    return fonts


@pytest.mark.parametrize("path", ["index.html", "guides/page.html"])
def test_a_docs_page_shows_while_google_fonts_does_not_answer(
    page: Page, docs_url, path
):
    held: list[Route] = []
    page.route(GOOGLE_CSS, lambda route: held.append(route))
    with page.expect_request(GOOGLE_CSS, timeout=6_000):
        page.goto(docs_url + path, wait_until="commit")
        page.wait_for_function(
            "() => performance.getEntriesByType('paint')"
            ".some(e => e.name === 'first-contentful-paint')",
            timeout=6_000,
        )
    assert _first_paint(page) < 1500
    assert page.locator("article p").first.is_visible()
    for route in held:
        route.abort()


def _serve_google(route: Route) -> None:
    route.fulfill(
        status=200,
        content_type="text/css",
        body="@font-face { font-family: 'Source Sans 3';"
        " src: url('https://fonts.gstatic.com/test/body.otf') format('opentype'); }",
    )


def _serve_font(route: Route) -> None:
    route.fulfill(
        status=200,
        content_type="font/otf",
        headers={"Access-Control-Allow-Origin": "*"},
        body=(FONTS / "SourceSans3-Regular.otf").read_bytes(),
    )


@pytest.mark.parametrize("path", ["index.html", "guides/page.html"])
def test_a_docs_page_uses_the_real_fonts_once_they_arrive(page: Page, docs_url, path):
    page.route(GOOGLE_CSS, _serve_google)
    page.route(GOOGLE_FILES, _serve_font)
    page.goto(docs_url + path)
    page.wait_for_function(
        "() => [...document.fonts].some(f => f.family.replace(/\"/g, '') === 'Source Sans 3'"
        " && f.status === 'loaded')",
        timeout=5_000,
    )
    page.wait_for_timeout(100)
    fonts = _paragraph_fonts(page)
    assert any(
        f["isCustomFont"] and f["familyName"] == "Source Sans 3" for f in fonts
    ), fonts


def _hold_google(page: Page) -> list[Route]:
    held: list[Route] = []
    page.route(GOOGLE_CSS, lambda route: held.append(route))
    return held


def test_an_example_frame_shows_while_google_fonts_does_not_answer(
    page: Page, docs_url
):
    held = _hold_google(page)
    with page.expect_request(GOOGLE_CSS, timeout=6_000):
        page.goto(docs_url + "guides/page.html", wait_until="commit")
        frame = page.wait_for_selector(
            "iframe.rsm-example-iframe", state="attached", timeout=6_000
        ).content_frame()
        page.wait_for_function(
            """() => {
              const doc = document.querySelector('iframe.rsm-example-iframe').contentDocument;
              return doc && doc.defaultView.__rsmShown === true;
            }""",
            timeout=6_000,
        )
    paint = frame.evaluate(
        "() => (performance.getEntriesByType('paint')"
        ".find(e => e.name === 'first-contentful-paint') || {}).startTime ?? null"
    )
    assert paint is not None and paint < 1500, paint
    assert frame.locator(".manuscript h1").is_visible()
    for route in held:
        route.abort()


def test_the_page_that_opens_an_example_shows_while_google_fonts_does_not_answer(
    page: Page, docs_url
):
    page.goto(docs_url + "guides/page.html")
    href = page.get_attribute("iframe.rsm-example-iframe", "src")
    held = _hold_google(page)
    # The route handler fills held only when Playwright passes the request on
    # to Python, which can come after the first paint is seen. So the test
    # waits for the request itself.
    with page.expect_request(GOOGLE_CSS, timeout=6_000):
        page.goto(
            docs_url + "_static/example.html?page=../" + href.removeprefix("../"),
            wait_until="commit",
        )
        page.wait_for_function(
            "() => performance.getEntriesByType('paint')"
            ".some(e => e.name === 'first-contentful-paint')",
            timeout=6_000,
        )
    assert _first_paint(page) < 1500
    assert page.locator(".frame").is_visible()
    for route in held:
        route.abort()
