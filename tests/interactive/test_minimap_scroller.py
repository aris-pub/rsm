"""The minimap for a paper that scrolls inside an element, and marks for
elements that carry data-minimap-mark.

Studio puts a paper's HTML into an element of its own page and scrolls that
element, not the window. Studio passes the element to onload as `scroller`, and
RSM's minimap then follows that element: it replaces the element's scroll bar,
sits at the right edge of the nearest box with layout containment (Studio's
preview frame, which does not scroll), and scrolls the element when clicked.

The host page here does what Studio does: a frame with layout containment next
to a side panel, an element in the frame that scrolls, and the paper's body in
an element inside that.
"""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from rsm.app import _parse_html_to_structured

pytestmark = pytest.mark.interactive

PARA = "Words that fill the page so that it scrolls. " * 40

SRC = f"""\
# Scroller Demo

## Introduction
  {{:label: sec-intro}}

{PARA}

{PARA}

## Results
  {{:label: sec-results}}

{PARA}

:paragraph: {{:label: par-target}} A paragraph that a test marks. {PARA}

{PARA}

## Discussion
  {{:label: sec-discussion}}

{PARA}

{PARA}

{PARA}
"""

SHORT = """\
# Scroller Demo

## Only section
  {:label: sec-only}

A short paper.
"""

HOST = """<!DOCTYPE html>
<html>
<head>
{head}
<style>
  html, body { margin: 0; height: 100%; overflow: hidden; }
  #layout { display: flex; height: 100vh; }
  #panel { width: 300px; flex: none; }
  /* As in Studio: the frame does not scroll and has layout containment, so
     RSM's fixed bars and strip are placed against it. */
  #frame { flex: 1; min-width: 0; display: flex; contain: layout; }
  #scroller { flex: 1; overflow-y: auto; }
  #mount { container: rsm-page / inline-size; }
</style>
</head>
<body>
<div id="layout">
  <div id="panel"></div>
  <div id="frame"><div id="scroller"><div id="mount"></div></div></div>
</div>
<script type="module">
  const { onload } = await import("./static/onload.js");
  window.__mounts = 0;
  window.__bodies = {
    long: await (await fetch("long.html")).text(),
    short: await (await fetch("short.html")).text(),
  };
  window.__mount = async (which = "long", withScroller = true) => {
    const mount = document.getElementById("mount");
    mount.innerHTML = window.__bodies[which];
    const options = withScroller ? { scroller: document.getElementById("scroller") } : {};
    await onload(mount, options);
    window.__mounts += 1;
  };
  const params = new URLSearchParams(location.search);
  await window.__mount("long", params.get("scroller") !== "no");
</script>
</body>
</html>
"""


def _body(folder_build, tmp_path: Path, name: str, source: str) -> tuple[str, str]:
    url = folder_build(name=name, source=source, sidebar=True)
    parts = _parse_html_to_structured((tmp_path / f"{name}.html").read_text())
    return url, parts


def _host(folder_build, tmp_path: Path) -> str:
    url, parts = _body(folder_build, tmp_path, "long", SRC)
    _, short = _body(folder_build, tmp_path, "short", SHORT)
    head = re.sub(r'<script type="module">.*?</script>', "", parts["head"], flags=re.S)
    head = re.sub(r'<script src="static/prepaint\.js"[^>]*></script>', "", head)
    (tmp_path / "long.html").write_text(parts["body"])
    (tmp_path / "short.html").write_text(short["body"])
    (tmp_path / "host.html").write_text(HOST.replace("{head}", head))
    return url.replace("long.html", "host.html")


def _mounted(page: Page, n: int) -> None:
    page.wait_for_function(f"() => window.__mounts === {n}", timeout=20_000)


def _settle(page: Page, el: str = "#scroller") -> float:
    """Wait for a (possibly smooth) scroll of el to stop and return its scrollTop."""
    return page.evaluate(
        """(sel) => new Promise((resolve) => {
        const el = document.querySelector(sel);
        let last = -1, same = 0;
        const tick = () => {
            const y = el.scrollTop;
            same = Math.abs(y - last) < 0.5 ? same + 1 : 0;
            last = y;
            if (same >= 8) resolve(y); else requestAnimationFrame(tick);
        };
        tick();
    })""",
        el,
    )


@pytest.fixture
def host_url(folder_build, tmp_path: Path) -> str:
    return _host(folder_build, tmp_path)


@pytest.fixture
def host(page: Page, host_url: str) -> Page:
    page.set_viewport_size({"width": 1400, "height": 800})
    page.goto(host_url)
    _mounted(page, 1)
    page.wait_for_selector("#mount .rsm-minimap .rsm-minimap-mark", state="attached")
    # Let the debounced recompute after fonts settle.
    page.wait_for_timeout(400)
    return page


def _marks(page: Page) -> list[dict]:
    """Each section mark's centre and where its section sits in the scroller."""
    return page.evaluate(
        """() => {
        const sc = document.getElementById('scroller');
        const track = document.querySelector('.rsm-minimap-track').getBoundingClientRect();
        const links = [...document.querySelectorAll('.rsm-minimap-links a')];
        const marks = [...document.querySelectorAll('.rsm-minimap-marks .rsm-minimap-mark')];
        return marks.map((m, i) => {
            const r = m.getBoundingClientRect();
            const el = document.getElementById(links[i].getAttribute('href').slice(1));
            const top = el.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop;
            return {
                label: links[i].textContent,
                y: r.top + r.height / 2 - track.top,
                expected: (top / sc.scrollHeight) * track.height,
            };
        });
    }"""
    )


def test_strip_mounts_with_a_mark_per_section(host: Page):
    labels = [m["label"] for m in _marks(host)]
    assert labels == ["1. Introduction", "2. Results", "3. Discussion"]


def test_strip_sits_at_the_frames_right_edge(host: Page):
    nav = host.locator(".rsm-minimap").bounding_box()
    frame = host.locator("#frame").bounding_box()
    assert abs(nav["x"] + nav["width"] - (frame["x"] + frame["width"])) < 1
    assert abs(nav["y"] - frame["y"]) < 1
    assert abs(nav["height"] - frame["height"]) < 1


def test_strip_stays_in_place_while_the_element_scrolls(host: Page):
    before = host.locator(".rsm-minimap").bounding_box()
    host.evaluate("() => document.getElementById('scroller').scrollTop = 900")
    _settle(host)
    after = host.locator(".rsm-minimap").bounding_box()
    assert abs(before["y"] - after["y"]) < 1


def test_strip_replaces_the_elements_scroll_bar(host: Page):
    sc = host.locator("#scroller")
    expect(sc).to_have_class(re.compile(r"\brsm-minimap-on\b"))
    assert host.evaluate(
        "() => { const s = document.getElementById('scroller'); return s.offsetWidth - s.clientWidth; }"
    ) == 0
    expect(host.locator("html")).not_to_have_class(re.compile(r"\brsm-minimap-on\b"))


def test_marks_sit_at_their_fraction_of_the_element(host: Page):
    for m in _marks(host):
        assert abs(m["y"] - m["expected"]) < 2, m


def test_viewport_box_tracks_the_elements_scroll(host: Page):
    host.evaluate("() => document.getElementById('scroller').scrollTop = 1200")
    _settle(host)
    host.wait_for_timeout(100)
    got = host.evaluate(
        """() => {
        const sc = document.getElementById('scroller');
        const track = document.querySelector('.rsm-minimap-track').getBoundingClientRect();
        const box = document.querySelector('.rsm-minimap-box').getBoundingClientRect();
        return {
            top: box.top - track.top, height: box.height,
            wantTop: sc.scrollTop / sc.scrollHeight * track.height,
            wantHeight: sc.clientHeight / sc.scrollHeight * track.height,
        };
    }"""
    )
    assert abs(got["top"] - got["wantTop"]) < 2, got
    assert abs(got["height"] - got["wantHeight"]) < 2, got


def test_click_on_the_strip_scrolls_the_element(host: Page):
    track = host.locator(".rsm-minimap-track").bounding_box()
    marks = _marks(host)
    # Halfway between the first two marks, away from both.
    y = track["y"] + (marks[0]["y"] + marks[1]["y"]) / 2
    host.mouse.click(track["x"] + track["width"] / 2, y)
    top = _settle(host)
    assert top > 100
    assert host.evaluate("() => window.scrollY") == 0


def test_click_a_mark_scrolls_its_section_to_the_centre(host: Page):
    track = host.locator(".rsm-minimap-track").bounding_box()
    mark = next(m for m in _marks(host) if m["label"] == "3. Discussion")
    host.mouse.move(track["x"] + track["width"] / 2, track["y"] + mark["y"])
    host.mouse.down()
    host.mouse.up()
    _settle(host)
    off = host.evaluate(
        """() => {
        const sc = document.getElementById('scroller').getBoundingClientRect();
        const s = document.getElementById('sec-discussion').getBoundingClientRect();
        return s.top - (sc.top + sc.height / 2);
    }"""
    )
    assert abs(off) < 4 or host.evaluate(
        "() => { const s = document.getElementById('scroller'); return s.scrollTop + s.clientHeight >= s.scrollHeight - 1; }"
    )


def test_no_strip_for_an_element_without_a_scroller(page: Page, host_url: str):
    page.set_viewport_size({"width": 1400, "height": 800})
    page.goto(host_url + "?scroller=no")
    _mounted(page, 1)
    page.wait_for_timeout(300)
    expect(page.locator(".rsm-minimap")).to_have_count(0)


def test_new_html_gets_a_new_strip(host: Page):
    host.evaluate("() => window.__mount('short')")
    _mounted(host, 2)
    host.wait_for_timeout(300)
    expect(host.locator(".rsm-minimap")).to_have_count(1)
    expect(host.locator(".rsm-minimap-links a")).to_have_text(["1. Only section"])
    host.evaluate("() => window.__mount('long')")
    _mounted(host, 3)
    host.wait_for_timeout(300)
    expect(host.locator(".rsm-minimap")).to_have_count(1)
    expect(host.locator(".rsm-minimap-links a")).to_have_count(3)


def _dots(page: Page) -> list[dict]:
    return page.evaluate(
        """() => {
        const track = document.querySelector('.rsm-minimap-track').getBoundingClientRect();
        return [...document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark')].map((m) => {
            const r = m.getBoundingClientRect();
            return { mark: m.dataset.mark, y: r.top + r.height / 2 - track.top };
        });
    }"""
    )


def test_an_element_with_the_attribute_gets_a_mark_where_it_sits(host: Page):
    host.evaluate(
        "() => document.getElementById('par-target').setAttribute('data-minimap-mark', 'search')"
    )
    host.wait_for_function(
        "() => document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark').length === 1"
    )
    dot = _dots(host)[0]
    assert dot["mark"] == "search"
    want = host.evaluate(
        """() => {
        const sc = document.getElementById('scroller');
        const track = document.querySelector('.rsm-minimap-track').getBoundingClientRect();
        const el = document.getElementById('par-target');
        const top = el.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop;
        return top / sc.scrollHeight * track.height;
    }"""
    )
    assert abs(dot["y"] - want) < 2


def test_marks_follow_elements_added_and_removed(host: Page):
    host.evaluate(
        """() => {
        const p = document.getElementById('par-target');
        const m = document.createElement('mark');
        m.setAttribute('data-minimap-mark', 'search');
        m.textContent = 'match';
        p.prepend(m);
    }"""
    )
    host.wait_for_function(
        "() => document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark').length === 1"
    )
    host.evaluate("() => document.querySelector('#par-target mark').remove()")
    host.wait_for_function(
        "() => document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark').length === 0"
    )


def test_attribute_marks_are_not_in_the_list_of_links(host: Page):
    host.evaluate(
        "() => document.getElementById('par-target').setAttribute('data-minimap-mark', 'search')"
    )
    host.wait_for_function(
        "() => document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark').length === 1"
    )
    expect(host.locator(".rsm-minimap-links a")).to_have_count(3)


def test_attribute_marks_on_a_built_page(page: Page, folder_build):
    page.set_viewport_size({"width": 1400, "height": 800})
    page.goto(folder_build(name="page", source=SRC))
    page.wait_for_selector(".rsm-minimap .rsm-minimap-mark", state="attached")
    page.evaluate(
        "() => document.getElementById('par-target').setAttribute('data-minimap-mark', 'note')"
    )
    page.wait_for_function(
        "() => document.querySelectorAll('.rsm-minimap-dots .rsm-minimap-mark').length === 1"
    )
    want = page.evaluate(
        """() => {
        const track = document.querySelector('.rsm-minimap-track').getBoundingClientRect();
        const el = document.getElementById('par-target');
        const top = el.getBoundingClientRect().top + scrollY;
        return top / document.documentElement.scrollHeight * track.height;
    }"""
    )
    assert abs(_dots(page)[0]["y"] - want) < 2


def _map_rows_in_view(page: Page) -> list[str]:
    return page.evaluate(
        """() => [...document.querySelectorAll('#mount .rsm-map-step.in-view .rsm-map-row')]
            .map((a) => a.textContent.trim())"""
    )


def test_map_view_follows_the_element_that_scrolls(host: Page):
    host.click('#mount .rail-strip-btn[data-view="contents"]')
    host.wait_for_selector("#mount .proof-rail.open")
    host.click('#mount .rail-toc-switch .toc-switch-btn[data-toc-view="map"]')
    host.wait_for_selector("#mount .rsm-map-row")
    host.wait_for_timeout(300)
    labels = host.locator("#mount .rsm-map-row").all_text_contents()
    assert labels == ["1. Introduction", "2. Results", "3. Discussion"]
    assert "1. Introduction" in _map_rows_in_view(host)
    host.evaluate(
        """() => {
        const sc = document.getElementById('scroller');
        const el = document.getElementById('sec-discussion');
        sc.scrollTop += el.getBoundingClientRect().top - sc.getBoundingClientRect().top;
    }"""
    )
    host.wait_for_timeout(300)
    rows = _map_rows_in_view(host)
    assert "3. Discussion" in rows and "1. Introduction" not in rows
