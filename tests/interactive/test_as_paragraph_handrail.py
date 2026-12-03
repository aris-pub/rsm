"""An :as-paragraph: figure behaves as a paragraph: it has the handrail that a
paragraph has, with the same zones, the same menu items (Pin included), the same
keyboard stop, and its pinned card reads "Go to Paragraph". The one item that a
paragraph does not have is Static, on a figure that has a still image to show."""

import pytest
from playwright.sync_api import Page, expect

import rsm

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"
PINS = ".rail-pinned-body > [data-pin-target]"

# One transparent pixel, as the image and the still image.
PIXEL = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)

SRC = """# Doc

## Sec

A plain paragraph.

:paragraph: {:label: par-a} A labeled paragraph.

:figure: {
  :label: fig-html
  :as-paragraph:
  :static: still.png
  :alt: A widget at rest.
}

:htmlblock:
<div class="live-widget" style="height: 80px; background: teal"></div>
::

::

:figure: {
  :label: fig-img
  :as-paragraph:
  :path: still.png
  :alt: An image.
}

::

:figure: {
  :as-paragraph:
  :path: still.png
  :alt: An unlabeled image.
}

::

See :ref:fig-html:: and :ref:fig-img::.
"""

# The handrail of a block: its classes other than the kind, its menu
# attributes, its tab stop and its zones.
HANDRAIL = """el => {
  const kinds = ['paragraph', 'figure', 'as-paragraph', 'html'];
  const attrs = {};
  for (const a of el.attributes) {
    if (a.name.startsWith('data-menu-')) attrs[a.name] = a.value;
  }
  return {
    classes: [...el.classList].filter(c => !kinds.includes(c)),
    attrs,
    tabindex: el.getAttribute('tabindex'),
    zones: [...el.children].map(c => c.className),
    dots: el.querySelectorAll(':scope > .hr-border-zone .hr-border-dots').length,
  };
}"""


def _load(page: Page, tmp_path, monkeypatch) -> None:
    (tmp_path / "still.png").write_bytes(PIXEL)
    monkeypatch.chdir(tmp_path)
    html = rsm.build(SRC, handrails=True, lint=False, standalone=True, sidebar=True)
    out = tmp_path / "as-paragraph-handrail.html"
    out.write_text(html)
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(out.as_uri(), wait_until="load")
    page.wait_for_function(RSM_READY, timeout=10_000)


def _plain_paragraph(page: Page):
    return page.locator(".manuscript .paragraph.hr").filter(has_text="A plain paragraph")


def _unlabeled_figure(page: Page):
    return page.locator(".manuscript figure.as-paragraph").filter(
        has=page.locator('img[alt="An unlabeled image."]')
    )


def _open_menu(page: Page, block) -> None:
    block.scroll_into_view_if_needed()
    block.hover()
    block.locator(":scope > .hr-border-zone .hr-border-dots").click()
    expect(page.locator("#hr-menu-singleton .hr-menu")).to_be_visible()


def _menu(page: Page) -> list:
    return page.evaluate(
        """() => [...document.querySelectorAll(
              '#hr-menu-singleton .hr-menu-label, #hr-menu-singleton [data-role]')]
            .filter(e => !e.closest('[hidden]') && !e.hidden && e.getClientRects().length
                    && !e.matches('.hr-menu-separator'))
            .map(e => e.textContent.replace(/\\s+/g, ' ').trim()
                      + (e.classList.contains('disabled') ? ' (disabled)' : ''))"""
    )


def _close_menu(page: Page, block) -> None:
    # A second click on the dots closes the menu.
    block.locator(":scope > .hr-border-zone .hr-border-dots").click()
    expect(page.locator("#hr-menu-singleton .hr-menu")).to_be_hidden()


@pytest.mark.parametrize(
    "figure, paragraph",
    [("#fig-html", "#par-a"), ("#fig-img", "#par-a"), ("unlabeled", "plain")],
)
def test_handrail_matches_a_paragraph(
    page: Page, tmp_path, monkeypatch, figure, paragraph
):
    _load(page, tmp_path, monkeypatch)
    fig = (
        _unlabeled_figure(page)
        if figure == "unlabeled"
        else page.locator(f".manuscript figure{figure}")
    )
    par = (
        _plain_paragraph(page)
        if paragraph == "plain"
        else page.locator(f".manuscript {paragraph}")
    )
    got, want = fig.evaluate(HANDRAIL), par.evaluate(HANDRAIL)
    # Static switches the figure to its still image. A paragraph has none.
    if figure == "#fig-html":
        assert got["attrs"].pop("data-menu-static-toggle") == "true"
    assert got == want


@pytest.mark.parametrize("figure", ["#fig-html", "#fig-img", "unlabeled"])
def test_menu_matches_a_paragraph(page: Page, tmp_path, monkeypatch, figure):
    _load(page, tmp_path, monkeypatch)
    labeled = figure != "unlabeled"
    par = page.locator(".manuscript #par-a") if labeled else _plain_paragraph(page)
    fig = page.locator(f".manuscript figure{figure}") if labeled else _unlabeled_figure(page)
    _open_menu(page, par)
    want = _menu(page)
    _close_menu(page, par)
    _open_menu(page, fig)
    got = _menu(page)
    assert "Pin" in want
    if figure == "#fig-html":
        assert got == want + ["Static"]
    else:
        assert got == want


def test_keyboard_stop_matches_a_paragraph(page: Page, tmp_path, monkeypatch):
    _load(page, tmp_path, monkeypatch)
    page.locator(".manuscript #par-a").focus()
    page.keyboard.press("Tab")
    expect(page.locator(".manuscript figure#fig-html")).to_be_focused()


@pytest.mark.parametrize("figure", ["#fig-html", "#fig-img"])
def test_pins_from_its_menu_and_goes_to_paragraph(
    page: Page, tmp_path, monkeypatch, figure
):
    _load(page, tmp_path, monkeypatch)
    _open_menu(page, page.locator(f".manuscript figure{figure}"))
    page.locator('#hr-menu-singleton [data-role="pin"]').click()
    card = page.locator(f'{PINS}[data-pin-target="{figure}"]')
    expect(card).to_have_count(1)
    goto = card.locator(":scope > .hr-info-zone .pin-goto")
    expect(goto).to_have_attribute("aria-label", "Go to Paragraph")
    expect(goto).to_have_attribute("data-tip", "Go to Paragraph")
    # A pinned copy of HTML shows the still image in place of the HTML.
    expect(card.locator(".live-widget")).to_have_count(0)
    expect(card.locator("img").first).to_be_attached()
