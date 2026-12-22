"""A paper's accent, typeface, language and :no-minimap: on a page that shows
the paper inside an element of its own (rsm-0725).

Studio builds a paper with rsm.build(..., structured=True), which keeps only
what is inside <body>, and puts that HTML into an element of its own page.
Studio's own interface also uses braiid.css. So RSM writes the paper's
attributes on main.manuscriptwrapper, and copies data-accent and
data-typography onto each element that it appends to <body> (tooltips, the
handrail menu), so that these show the paper's accent and typeface while the
host page keeps its own.

The host page here does what Studio does: a frame with layout containment, an
element in the frame that scrolls, and the paper's body in an element inside
that.
"""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from rsm.app import _parse_html_to_structured

pytestmark = pytest.mark.interactive

PARA = "Words that fill the page so that it scrolls. " * 30

CONFIG = """\
:config: {{
  :typography: serif
  :accent: red
  :lang: de{extra}
}}
::
"""

BODY = f"""\
## Results
  {{:label: sec-results}}

:paragraph: {{:label: par-ref}} A paragraph with a :ref:thm:: link.

:theorem: {{:label: thm}}
  A statement about $x + y$. ::

{PARA}

## More
  {{:label: sec-more}}

{PARA}

{PARA}
"""


def _src(no_minimap: bool = False) -> str:
    extra = "\n  :no-minimap:" if no_minimap else ""
    return "# Look Demo\n\n" + CONFIG.format(extra=extra) + "\n" + BODY


HOST = """<!DOCTYPE html>
<html>
<head>
{head}
<style>
  html, body { margin: 0; height: 100%; overflow: hidden; }
  #layout { display: flex; height: 100vh; }
  #panel { width: 300px; flex: none; }
  #frame { flex: 1; min-width: 0; display: flex; contain: layout; }
  #scroller { flex: 1; overflow-y: auto; }
  #mount { container: rsm-page / inline-size; }
</style>
</head>
<body>
<div id="layout">
  <div id="panel"><p id="host-text">Host interface</p></div>
  <div id="frame"><div id="scroller"><div id="mount"></div></div></div>
</div>
<script type="module">
  const { onload } = await import("./static/onload.js");
  window.__mounts = 0;
  const mount = document.getElementById("mount");
  mount.innerHTML = await (await fetch("paper.html")).text();
  await onload(mount, { scroller: document.getElementById("scroller") });
  window.__mounts += 1;
</script>
</body>
</html>
"""

# The colour of --link-default inside an element, and inside probes that carry
# the red accent and no accent, appended to the host's body.
COLOURS = """(sel) => {
  const read = (parent) => {
    const probe = document.createElement('span');
    probe.style.color = 'var(--link-default)';
    parent.appendChild(probe);
    const c = getComputedStyle(probe).color;
    probe.remove();
    return c;
  };
  const red = document.createElement('div');
  red.setAttribute('data-accent', 'red');
  const plain = document.createElement('div');
  document.body.append(red, plain);
  const out = { el: read(document.querySelector(sel)), red: read(red), plain: read(plain) };
  red.remove();
  plain.remove();
  return out;
}"""

FONT = "(sel) => getComputedStyle(document.querySelector(sel)).fontFamily"


def _host(folder_build, tmp_path: Path, source: str) -> str:
    url = folder_build(name="paper", source=source, sidebar=True)
    parts = _parse_html_to_structured((tmp_path / "paper.html").read_text())
    head = re.sub(r'<script type="module">.*?</script>', "", parts["head"], flags=re.S)
    head = re.sub(r'<script src="static/prepaint\.js"[^>]*></script>', "", head)
    (tmp_path / "paper.html").write_text(parts["body"])
    (tmp_path / "host.html").write_text(HOST.replace("{head}", head))
    return url.replace("paper.html", "host.html")


def _open(page: Page, url: str) -> Page:
    page.set_viewport_size({"width": 1400, "height": 800})
    page.goto(url)
    page.wait_for_function("() => window.__mounts === 1", timeout=20_000)
    return page


@pytest.fixture
def host(page: Page, folder_build, tmp_path: Path) -> Page:
    return _open(page, _host(folder_build, tmp_path, _src()))


def test_main_carries_the_papers_language(host: Page):
    assert host.get_attribute("#mount main.manuscriptwrapper", "lang") == "de"
    assert host.evaluate("document.documentElement.getAttribute('lang')") is None


def test_paper_text_is_in_the_serif_face(host: Page):
    font = host.evaluate(FONT, "#mount .manuscript .paragraph p")
    assert "Source Serif 4" in font, font


def test_paper_links_use_the_red_accent(host: Page):
    c = host.evaluate(COLOURS, "#mount main.manuscriptwrapper")
    assert c["red"] != c["plain"]
    assert c["el"] == c["red"], c


def test_host_interface_keeps_its_own_face_and_accent(host: Page):
    font = host.evaluate(FONT, "#host-text")
    assert "Source Serif 4" not in font, font
    c = host.evaluate(COLOURS, "#host-text")
    assert c["el"] == c["plain"], c


def test_reading_panel_shows_the_papers_face_without_setting_it_on_the_host(
    host: Page,
):
    tile = host.locator(
        '.reading-row[data-control="typeface"] .reading-opt[data-value="serif"]'
    )
    expect(tile).to_have_attribute("aria-pressed", "true")
    assert (
        host.evaluate("document.documentElement.getAttribute('data-reading-typeface')")
        is None
    )


def test_tooltip_has_the_papers_face_and_accent(host: Page):
    ref = host.locator('#mount .manuscript a.reference[href="#thm"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    expect(host.locator(".tooltipster-base").last).to_be_visible(timeout=5_000)
    sel = ".tooltipster-base .tooltipster-content .manuscriptwrapper"
    font = host.evaluate(FONT, sel)
    assert "Source Serif 4" in font, font
    c = host.evaluate(COLOURS, sel)
    assert c["el"] == c["red"], c


def test_handrail_menu_has_the_papers_face_and_accent(host: Page):
    dots = host.locator("#mount .hr:not(.hr-hidden) .hr-border-dots").first
    dots.scroll_into_view_if_needed()
    dots.hover()
    dots.click()
    expect(host.locator("#hr-menu-singleton .hr-menu")).to_be_visible()
    assert host.evaluate(
        "() => document.getElementById('hr-menu-singleton').parentElement === document.body"
    )
    sel = "#hr-menu-singleton .hr-menu"
    font = host.evaluate(FONT, sel)
    assert "Source Serif 4" in font, font
    c = host.evaluate(COLOURS, sel)
    assert c["el"] == c["red"], c


def test_minimap_shows_without_no_minimap(host: Page):
    host.wait_for_selector("#mount .rsm-minimap", state="attached", timeout=5_000)


def test_no_minimap_turns_the_minimap_off(page: Page, folder_build, tmp_path: Path):
    host = _open(page, _host(folder_build, tmp_path, _src(no_minimap=True)))
    host.wait_for_timeout(500)
    assert host.locator("#mount .rsm-minimap").count() == 0
