"""onload called again on the same root after its HTML was replaced.

Studio puts a paper's HTML into an element of a page that stays open, and
replaces that HTML on every compile. Each new version must be set up like a
freshly loaded paper (author block, fold buttons, folds, sidebar), while the
listeners on the window, the document and the root are added only once.

The host page here does what Studio does: it loads RSM's head files, puts the
body of a built page into an element, and calls onload on that element.
"""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from rsm.app import _parse_html_to_structured

pytestmark = pytest.mark.interactive

SRC = """\
# Remount Demo

:author: {
  :name: Ada Lovelace
  :affiliation: University of London
  :email: ada@example.org
} ::

:author: {
  :name: Bo Chen
  :affiliation: ETH Zurich
} ::

:toc: ::

## Introduction
  {:label: sec-intro}

:notation:
  \\eig $\\lambda$ eigenvalue
::

We :write: $\\eig$ for the spectral radius :: in this document.

:theorem: {:label: thm-x} A claim about $\\eig$.::

:proof: {:label: prf-main}
  :step: {:label: st-1} First, $\\eig$ is real.::
  :step: {:label: st-2} Then it is bounded, by :ref:st-1::.::
  :step: :qed: Done by :ref:st-2::.::
::

:proof: {:collapsed:}
  :step: {:label: st-c1} A step hidden on load.::
  :step: :qed: Done.::
::

:remark: {:label: rem-1} A remark that the reader can fold.::

Closing paragraph that refers to :ref:thm-x::.
"""

# Counts the listeners on the window, the document and the mount element, the
# way the browser stores them: one entry per listener function and capture
# flag. It runs before any RSM module, so it sees the listeners that modules
# add when they are imported.
COUNTER = """
(() => {
  const live = new Map();
  const keyOf = (target, type, opts) => {
    const name = target === window ? "window" : target === document ? "document"
      : target && target.id === "mount" ? "root" : null;
    if (!name) return null;
    const capture = typeof opts === "boolean" ? opts : !!(opts && opts.capture);
    return name + ":" + type + (capture ? ":capture" : "");
  };
  const add = EventTarget.prototype.addEventListener;
  const remove = EventTarget.prototype.removeEventListener;
  EventTarget.prototype.addEventListener = function (type, fn, opts) {
    const key = keyOf(this, type, opts);
    if (key && fn) {
      if (!live.has(key)) live.set(key, new Set());
      live.get(key).add(fn);
    }
    return add.call(this, type, fn, opts);
  };
  EventTarget.prototype.removeEventListener = function (type, fn, opts) {
    const key = keyOf(this, type, opts);
    if (key && live.has(key)) live.get(key).delete(fn);
    return remove.call(this, type, fn, opts);
  };
  window.__listenerCounts = () => {
    const out = {};
    for (const [key, fns] of live) if (fns.size) out[key] = fns.size;
    return out;
  };
})();
"""

HOST = """<!DOCTYPE html>
<html>
<head>
<script>{counter}</script>
{head}
</head>
<body>
<!-- As in Studio, the element that holds the paper is its page box. -->
<div id="mount" style="container: rsm-page / inline-size"></div>
<script type="module">
  const { onload } = await import("./static/onload.js");
  window.__mounts = 0;
  window.__body = await (await fetch("body.html")).text();
  window.__mount = async (html = window.__body) => {
    const mount = document.getElementById("mount");
    mount.innerHTML = html;
    await onload(mount, { keys: true });
    window.__mounts += 1;
  };
  await window.__mount();
</script>
</body>
</html>
"""


def _host(folder_build, tmp_path: Path) -> str:
    """Build SRC with the sidebar and write a host page that mounts its body."""
    url = folder_build(name="paper", source=SRC, sidebar=True)
    parts = _parse_html_to_structured((tmp_path / "paper.html").read_text())
    # The built page's own onload call and its pre-paint script stay out:
    # the host calls onload itself, on the mount element.
    head = re.sub(r'<script type="module">.*?</script>', "", parts["head"], flags=re.S)
    head = re.sub(r'<script src="static/prepaint\.js"[^>]*></script>', "", head)
    (tmp_path / "body.html").write_text(parts["body"])
    (tmp_path / "host.html").write_text(
        HOST.replace("{counter}", COUNTER).replace("{head}", head)
    )
    return url.replace("paper.html", "host.html")


def _mounted(page: Page, n: int) -> None:
    page.wait_for_function(f"() => window.__mounts === {n}", timeout=20000)


def _remount(page: Page, n: int) -> None:
    """Replace the paper's HTML with a fresh copy and call onload again."""
    page.evaluate("() => { window.__mount(); }")
    _mounted(page, n)


@pytest.fixture
def host(page: Page, folder_build, tmp_path: Path) -> Page:
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(_host(folder_build, tmp_path))
    _mounted(page, 1)
    return page


def test_first_load_sets_up_the_paper(host: Page):
    """The host itself works: one call sets up the paper as a built page does."""
    expect(host.locator("#mount [data-authors]")).to_have_attribute("data-authors", "closed")
    expect(host.locator("#mount .proof.hr-collapsed")).to_have_count(1)
    # With no pre-paint script, as in Studio, only sidebar.js shows the strip.
    expect(host.locator('#mount .rail-strip-btn[data-view="contents"]')).to_be_visible()
    expect(host.locator("html")).to_have_class(re.compile(r"\brail-ready\b"))
    expect(host.locator("html")).to_have_class(re.compile(r"\bhas-margin\b"))
    expect(host.locator("html")).to_have_class(re.compile(r"\bhas-asides\b"))
    # A page with no pre-paint script was never hidden, so it counts as shown.
    host.wait_for_function("() => window.__rsmShown === true", timeout=5_000)
    expect(host.locator("#mount .toc .toc-switch-btn").first).to_be_visible()


@pytest.mark.parametrize("calls", [2, 3])
def test_listeners_are_added_once(host: Page, calls: int):
    """Window, document and root listeners after later calls are the same as
    after the first call."""
    first = host.evaluate("() => window.__listenerCounts()")
    for n in range(2, calls + 1):
        _remount(host, n)
    assert host.evaluate("() => window.__listenerCounts()") == first


@pytest.mark.parametrize("calls", [2, 3])
def test_author_block_is_closed_again(host: Page, calls: int):
    for n in range(2, calls + 1):
        _remount(host, n)
    block = host.locator("#mount [data-authors]")
    expect(block).to_have_attribute("data-authors", "closed")
    # One click opens it: the toggle runs once per click.
    host.locator("#mount .author-more-button, #mount .author-summary").first.click()
    expect(block).to_have_attribute("data-authors", "open")


def test_fold_buttons_are_named_again(host: Page):
    _remount(host, 2)
    buttons = host.locator("#mount .hr > .hr-collapse-zone > button.hr-collapse")
    assert buttons.count() > 0
    for i in range(buttons.count()):
        expect(buttons.nth(i)).to_have_attribute("aria-expanded", re.compile("true|false"))
        # The build writes a generic name. The script names the block and
        # points the button at the content it folds.
        expect(buttons.nth(i)).not_to_have_attribute("aria-label", "Show or hide this block")
        expect(buttons.nth(i)).to_have_attribute("aria-controls", re.compile(r"^hr-content-"))


def test_collapsed_blocks_are_folded_again(host: Page):
    _remount(host, 2)
    expect(host.locator("#mount .proof.hr-collapsed")).to_have_count(1)


def test_saved_folds_are_restored_again(host: Page):
    remark = host.locator("#mount #rem-1")
    remark.hover()
    remark.locator(":scope > .hr-collapse-zone > button.hr-collapse").click()
    expect(remark).to_have_class(re.compile(r"\bhr-collapsed\b"))
    _remount(host, 2)
    expect(host.locator("#mount #rem-1")).to_have_class(re.compile(r"\bhr-collapsed\b"))


@pytest.mark.parametrize("calls", [2, 3])
def test_fold_button_folds_once(host: Page, calls: int):
    for n in range(2, calls + 1):
        _remount(host, n)
    remark = host.locator("#mount #rem-1")
    remark.hover()
    remark.locator(":scope > .hr-collapse-zone > button.hr-collapse").click()
    expect(remark).to_have_class(re.compile(r"\bhr-collapsed\b"))


@pytest.mark.parametrize("calls", [2, 3])
def test_sidebar_buttons_open_their_panels(host: Page, calls: int):
    for n in range(2, calls + 1):
        _remount(host, n)
    host.locator('#mount .rail-strip-btn[data-view="contents"]').click()
    expect(host.locator("html")).to_have_class(re.compile(r"\brail-open\b"))
    expect(host.locator("#mount .proof-rail")).to_have_class(re.compile(r"\bopen\b"))
    host.keyboard.press("Escape")
    expect(host.locator("html")).not_to_have_class(re.compile(r"\brail-open\b"))


def test_panel_follows_the_proof_in_the_new_html(host: Page):
    _remount(host, 2)
    host.locator('#mount .rail-strip-btn[data-view="steps"]').click()
    host.locator("#mount #st-1").click()
    nodeid = host.locator("#mount #prf-main").get_attribute("data-nodeid")
    expect(host.locator(f'#mount .proof-rail-item[data-proof="{nodeid}"]')).to_have_class(
        re.compile(r"\bshown\b")
    )


def test_pin_goes_to_the_new_pinned_view(host: Page):
    _remount(host, 2)
    remark = host.locator("#mount #rem-1")
    remark.hover()
    remark.locator(":scope > .hr-border-zone .hr-border-dots").click()
    host.locator('#hr-menu-singleton [data-role="pin"]').click()
    expect(host.locator("#mount .rail-pinned-body > [data-pin-target]")).to_have_count(1)
    expect(host.locator("#mount .proof-rail")).to_have_class(re.compile(r"\bhas-pin\b"))


@pytest.mark.parametrize("calls", [2, 3])
def test_j_moves_one_block(host: Page, calls: int):
    first_block = host.locator("#mount #sec-intro")
    first_block.focus()
    host.keyboard.press("j")
    once = host.evaluate("() => document.activeElement.id || document.activeElement.dataset.nodeid")
    for n in range(2, calls + 1):
        _remount(host, n)
    host.locator("#mount #sec-intro").focus()
    host.keyboard.press("j")
    again = host.evaluate("() => document.activeElement.id || document.activeElement.dataset.nodeid")
    assert again == once


def test_math_and_tooltips_in_the_new_html(host: Page):
    _remount(host, 2)
    expect(host.locator("#mount mjx-container").first).to_be_attached()
    expect(host.locator("#mount a.reference.tooltipstered").first).to_be_attached()


def test_notation_panel_is_rebuilt(host: Page):
    _remount(host, 2)
    expect(host.locator("#mount .rail-notation .rail-notation-row")).to_have_count(1)


def test_calls_that_overlap_set_up_the_last_html(host: Page):
    """A compile can finish while the previous call is still running."""
    host.evaluate("() => { window.__mount(); window.__mount(); }")
    _mounted(host, 3)
    expect(host.locator("#mount [data-authors]")).to_have_attribute("data-authors", "closed")
    expect(host.locator("#mount .proof.hr-collapsed")).to_have_count(1)
    expect(host.locator("#mount mjx-container").first).to_be_attached()


def _open_menu(page: Page, block_id: str) -> None:
    block = page.locator(f"#mount #{block_id}")
    block.scroll_into_view_if_needed()
    block.hover()
    block.locator(":scope > .hr-border-zone .hr-border-dots").click()


def test_a_focus_view_on_the_old_html_ends(host: Page):
    """New HTML starts out of focus mode, and the old focus view stops
    listening for Escape."""
    first = host.evaluate("() => window.__listenerCounts()")
    host.evaluate("() => document.documentElement.setAttribute('data-focus-mode', 'on')")
    _open_menu(host, "st-2")
    host.locator('#hr-menu-singleton [data-role="focus"]').click()
    expect(host.locator("#mount .proof-rail")).to_have_class(re.compile(r"\bfocusing\b"))
    _remount(host, 2)
    expect(host.locator("#mount .proof-rail")).not_to_have_class(re.compile(r"\bfocusing\b"))
    assert host.evaluate("() => window.__listenerCounts()") == first


def test_a_lens_on_the_old_html_ends(host: Page):
    """New HTML starts with no dependency lens: the old lens takes its bar and
    its listeners away."""
    first = host.evaluate("() => window.__listenerCounts()")
    _open_menu(host, "st-2")
    host.locator('#hr-menu-singleton [data-role="deplens-up"]').click()
    expect(host.locator(".deplens-bar")).to_be_visible()
    _remount(host, 2)
    expect(host.locator(".deplens-bar")).to_have_count(0)
    assert host.evaluate("() => window.__listenerCounts()") == first


def test_new_html_starts_with_the_panel_closed(host: Page):
    """As on a fresh page, the panel of the new HTML starts closed, and the
    page loses the classes that the open panel set."""
    host.locator('#mount .rail-strip-btn[data-view="contents"]').click()
    expect(host.locator("html")).to_have_class(re.compile(r"\brail-open\b"))
    _remount(host, 2)
    expect(host.locator("html")).not_to_have_class(re.compile(r"\brail-open\b"))
    expect(host.locator("#mount .proof-rail")).not_to_have_class(re.compile(r"\bopen\b"))


def test_phone_layout_follows_the_new_html(host: Page):
    """Only the new strip and panel are watched: the phone layout and the sheet
    height follow them after the HTML is replaced."""
    _remount(host, 2)
    host.set_viewport_size({"width": 400, "height": 800})
    expect(host.locator("html")).to_have_class(re.compile(r"\brail-phone\b"))
    host.locator('#mount .rail-strip-btn[data-view="document"]').click()
    host.wait_for_function(
        """() => {
          const rail = document.querySelector('#mount .proof-rail');
          const h = getComputedStyle(document.documentElement).getPropertyValue('--rail-sheet-h');
          return rail.offsetHeight > 0 && h.trim() === rail.offsetHeight + 'px';
        }""",
        timeout=5_000,
    )
    host.set_viewport_size({"width": 1400, "height": 900})
    expect(host.locator("html")).not_to_have_class(re.compile(r"\brail-phone\b"))


def test_interface_tips_in_the_new_html(host: Page):
    _remount(host, 2)
    host.locator('#mount .rail-strip-btn[data-view="contents"]').hover()
    expect(host.locator("#rsm-ui-tip")).to_be_visible(timeout=2000)
    expect(host.locator("#rsm-ui-tip")).to_have_text("Contents")
