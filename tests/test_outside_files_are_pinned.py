"""Every file that a built paper loads from another site names a fixed version.

A paper must look the same years after it is built. Papers built with RSM 1.x
linked braiid.css on RSM's main branch, and Temml, MathJax and pseudocode with no
fixed version, so every later change to those files restyled the papers. By
December 2026, six papers on Press had lost their styling.

These tests build a sample paper in both modes and check every address on a
library host. test_folder_layout.py already checks the jsDelivr npm addresses in
rsm/static/*.js. These tests also cover the finished page and the other hosts.
"""

import re
from urllib.parse import urlsplit

import pytest

import rsm

SRC = """# Pinned files

Inline math $x + y$.

$$
\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}
$$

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

LIBRARY_HOSTS = {
    "cdn.jsdelivr.net",
    "unpkg.com",
    "cdnjs.cloudflare.com",
    "cdn.plot.ly",
    "code.jquery.com",
    "cdn.bokeh.org",
    "raw.githubusercontent.com",
    "esm.sh",
}

# The MathJax 3.2.2 code inside the standalone build makes these two addresses
# at run time by adding its own fixed version after the @.
MATHJAX_ADDS_THE_VERSION = {
    "https://cdn.jsdelivr.net/npm/speech-rule-engine@",
    "https://cdn.jsdelivr.net/npm/sre-mathmaps-ie@",
}

_V = r"\d+\.\d+\.\d+"
_PINNED = [
    re.compile(rf"https://cdn\.jsdelivr\.net/npm/(@[^/@]+/)?[^/@]+@{_V}(/|$)"),
    re.compile(
        rf"https://cdn\.jsdelivr\.net/gh/[^/]+/[^/@]+@([0-9a-f]{{40}}|v?{_V})(/|$)"
    ),
    re.compile(rf"https://unpkg\.com/(@[^/@]+/)?[^/@]+@{_V}(/|$)"),
    re.compile(rf"https://cdnjs\.cloudflare\.com/ajax/libs/[^/]+/{_V}/"),
    re.compile(rf"https://cdn\.plot\.ly/plotly-{_V}(\.min)?\.js$"),
    re.compile(rf"https://code\.jquery\.com/jquery-{_V}(\.min)?\.js$"),
    re.compile(
        rf"https://cdn\.bokeh\.org/bokeh/release/bokeh-([a-z]+-)*{_V}(\.min)?\.js$"
    ),
]

_ADDRESS = re.compile(r"https?://[^\s\"'`<>()\\]+")


def library_addresses(text: str) -> list[str]:
    found = (m.group(0).rstrip(".,;") for m in _ADDRESS.finditer(text))
    return [a for a in found if urlsplit(a).hostname in LIBRARY_HOSTS]


def unpinned(addresses: list[str]) -> list[str]:
    return [
        a
        for a in addresses
        if a not in MATHJAX_ADDS_THE_VERSION and not any(p.match(a) for p in _PINNED)
    ]


@pytest.mark.parametrize(
    "address",
    [
        "https://cdn.jsdelivr.net/gh/aris-pub/rsm@main/braiid/braiid.css",
        "https://cdn.jsdelivr.net/npm/temml/dist/temml.min.js",
        "https://cdn.jsdelivr.net/npm/pseudocode@latest/build/pseudocode.min.js",
        "https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js",
        "https://cdn.jsdelivr.net/npm/@tabler/icons-webfont@latest",
        "https://unpkg.com/d3",
        "https://cdnjs.cloudflare.com/ajax/libs/jquery/latest/jquery.min.js",
        "https://cdn.plot.ly/plotly-latest.min.js",
        "http://cdn.jsdelivr.net/npm/temml/dist/Temml.css",
    ],
)
def test_an_address_without_a_fixed_version_is_caught(address):
    assert unpinned(library_addresses(f'<script src="{address}"></script>')) == [
        address
    ]


@pytest.mark.parametrize(
    "address",
    [
        "https://cdn.jsdelivr.net/gh/aris-pub/rsm@e86e5cda56b8531ae05cac6da4bfa90289878d7b/braiid/braiid.css",
        "https://cdn.jsdelivr.net/gh/aris-pub/rsm@v2.0.0/braiid/braiid.css",
        "https://cdn.jsdelivr.net/npm/temml@0.13.1/dist/temml.min.js",
        "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml-full.js",
        "https://cdn.jsdelivr.net/npm/@tabler/icons-webfont@3.36.1",
        "https://unpkg.com/d3@7.9.0/dist/d3.min.js",
        "https://cdnjs.cloudflare.com/ajax/libs/jquery/3.6.0/jquery.min.js",
        "https://cdn.plot.ly/plotly-3.4.0.min.js",
        "https://cdn.bokeh.org/bokeh/release/bokeh-widgets-3.4.1.min.js",
    ],
)
def test_an_address_with_a_fixed_version_passes(address):
    assert unpinned(library_addresses(f'<script src="{address}"></script>')) == []


def test_other_sites_are_not_checked():
    html = '<a href="https://doi.org/10.1093/comnet/cnaa007">paper</a>'
    assert library_addresses(html) == []


@pytest.mark.parametrize("standalone", [False, True])
def test_built_page_loads_only_pinned_files(standalone):
    html = rsm.build(SRC, handrails=True, lint=False, standalone=standalone, sidebar=False)
    assert unpinned(library_addresses(html)) == []


def test_standalone_page_is_checked_against_real_addresses():
    """Without this, a change in how addresses are found could leave the check
    above with nothing to check."""
    html = rsm.build(SRC, handrails=True, lint=False, standalone=True, sidebar=False)
    assert len(library_addresses(html)) >= 2


def test_folder_build_loads_only_pinned_files(tmp_path, monkeypatch):
    (tmp_path / "paper.rsm").write_text(SRC)
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "out"
    rsm.build(
        path="paper.rsm",
        output_dir=str(out),
        output_filename="index.html",
        write_output=True,
        handrails=True,
        standalone=False, sidebar=False,
    )
    files = [p for p in out.rglob("*") if p.suffix in {".html", ".js", ".css"}]
    assert out / "index.html" in files
    bad = {
        str(p.relative_to(out)): unpinned(
            library_addresses(p.read_text(errors="replace"))
        )
        for p in files
    }
    assert {name: found for name, found in bad.items() if found} == {}
