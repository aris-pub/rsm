"""A standard build served from a subfolder (here /a/b/) loads its scripts,
CSS, figures and math, because every link is relative to the page (rsm-3wf).
MathJax and pseudocode.js come from static/, not from a CDN (rsm-nyg.2)."""

import functools
import http.server
import threading
from pathlib import Path

import pytest
from playwright.sync_api import Page

import rsm

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

SRC = """# Subfolder

Inline math $x + y$ and display math:

$$
\\sum_{i=1}^n i = \\frac{n(n+1)}{2}
$$

:figure: {
  :path: figs/plot.svg
  :label: fig-plot
}
:caption: A plot.
::

:figure: {
  :path: figs/widget.html
  :label: fig-widget
}

  :caption: A widget.
::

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

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20">'
    '<rect width="40" height="20" fill="#36c"/></svg>'
)
WIDGET = '<div id="widget"><img id="inner" src="figs/inner.svg" alt="inner"></div>'
CSS = "body { --subpath-marker: 7; }\n"

PINNED_MATHJAX_CDN = "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/"
VENDORED_MATHJAX = Path(rsm.__file__).parent / "static" / "mathjax-3.2.2"


@pytest.fixture
def subpath_site(tmp_path, monkeypatch):
    """Build into <root>/a/b/ and serve <root>. Yields the page URL."""
    src = tmp_path / "src"
    (src / "figs").mkdir(parents=True)
    (src / "figs" / "plot.svg").write_text(SVG)
    (src / "figs" / "inner.svg").write_text(SVG)
    (src / "figs" / "widget.html").write_text(WIDGET)
    (src / "paper.css").write_text(CSS)
    (src / "paper.rsm").write_text(SRC)

    root = tmp_path / "site"
    monkeypatch.chdir(src)
    rsm.build(
        path="paper.rsm",
        output_dir=str(root / "a" / "b"),
        output_filename="index.html",
        write_output=True,
        handrails=True,
        standalone=False,
        custom_css="paper.css", sidebar=False,
    )

    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(root)
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/a/b/index.html"
    finally:
        server.shutdown()
        server.server_close()


def _watch(page: Page):
    """Abort every request to jsDelivr or cdnjs and record it, and record
    local responses that failed."""
    cdn: list[str] = []
    failed: list[str] = []

    def handle(route):
        cdn.append(route.request.url)
        route.abort()

    page.route("https://cdn.jsdelivr.net/**", handle)
    page.route("https://cdnjs.cloudflare.com/**", handle)
    page.on(
        "response",
        lambda r: r.url.startswith("http://127.0.0.1")
        and r.status >= 400
        and failed.append(f"{r.status} {r.url}"),
    )
    return cdn, failed


def _wait_ready(page: Page):
    page.wait_for_function(RSM_READY, timeout=15_000)
    page.wait_for_function(
        "() => document.querySelector('.ps-root') && document.querySelectorAll('mjx-container').length >= 2",
        timeout=15_000,
    )


def test_page_works_under_a_subfolder(page: Page, subpath_site: str):
    cdn, failed = _watch(page)
    page.goto(subpath_site, wait_until="load")
    _wait_ready(page)

    assert not failed, failed
    # No math library came from a CDN.
    assert cdn == [], cdn

    # braiid.css applied: its chunk token is defined on the root.
    assert (
        page.evaluate(
            "() => getComputedStyle(document.documentElement)"
            ".getPropertyValue('--chunk').trim()"
        )
        == "3rem"
    )
    # The author CSS from assets/ applied.
    assert (
        page.evaluate(
            "() => getComputedStyle(document.body).getPropertyValue('--subpath-marker').trim()"
        )
        == "7"
    )
    # jQuery and tooltipster from static/.
    assert page.evaluate("() => typeof window.jQuery") == "function"
    assert page.evaluate("() => typeof window.jQuery.fn.tooltipster") == "function"

    # Figures from assets/, including one referenced inside an inlined widget.
    images = page.evaluate(
        """() => [...document.querySelectorAll('img')].map(i => ({
             src: i.getAttribute('src'), ok: i.complete && i.naturalWidth > 0 }))"""
    )
    assert {i["src"] for i in images} >= {
        "assets/figs/plot.svg",
        "assets/figs/inner.svg",
    }
    assert all(i["ok"] for i in images), images

    # Math by MathJax from static/, algorithm by pseudocode.js from static/.
    page.evaluate("() => document.fonts.ready")
    loaded = page.evaluate(
        "() => performance.getEntriesByType('resource').map(e => e.name)"
    )
    assert any(
        u.endswith("/a/b/static/mathjax-3.2.2/tex-chtml-full.js") for u in loaded
    ), loaded
    # MathJax's fonts, from the same folder.
    assert any(
        u.endswith(
            "/a/b/static/mathjax-3.2.2/output/chtml/fonts/woff-v2/MathJax_Main-Regular.woff"
        )
        for u in loaded
    ), loaded
    assert any(u.endswith("/a/b/static/pseudocode-2.4.1.min.js") for u in loaded), (
        loaded
    )
    assert any(u.endswith("/a/b/static/pseudocode-2.4.1.min.css") for u in loaded), (
        loaded
    )
    assert page.evaluate("() => window.MathJax.version") == "3.2.2"
    assert page.locator(".ps-root .ps-funcname").first.inner_text().lower() == "euclid"


def test_mathjax_falls_back_to_the_pinned_cdn(page: Page, subpath_site: str):
    """When static/ lacks the vendored MathJax, libraries.js loads the pinned CDN
    copy, which then takes its fonts from the CDN too. The CDN is stubbed with
    the vendored files, so no network is used."""
    cdn: list[str] = []

    def handle_cdn(route):
        url = route.request.url
        cdn.append(url)
        if url.startswith(PINNED_MATHJAX_CDN):
            path = VENDORED_MATHJAX / url[len(PINNED_MATHJAX_CDN) :]
            if path.is_file():
                route.fulfill(body=path.read_bytes())
                return
        route.abort()

    page.route("**/static/mathjax-3.2.2/**", lambda route: route.abort())
    page.route("https://cdn.jsdelivr.net/**", handle_cdn)
    page.route("https://cdnjs.cloudflare.com/**", handle_cdn)
    page.goto(subpath_site, wait_until="load")
    _wait_ready(page)
    page.evaluate("() => document.fonts.ready")

    assert PINNED_MATHJAX_CDN + "tex-chtml-full.js" in cdn, cdn
    assert (
        PINNED_MATHJAX_CDN + "output/chtml/fonts/woff-v2/MathJax_Main-Regular.woff"
        in cdn
    ), cdn
    assert page.evaluate("() => document.querySelectorAll('mjx-container').length") >= 2
