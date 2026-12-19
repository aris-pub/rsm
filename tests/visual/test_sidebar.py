"""Visual regression tests for the reader sidebar (`rsm build --sidebar`).

Appearance guards for the strip, each panel view, the phone bar and sheet, the
Reading tiles and the pin control. Behaviour is covered by
tests/interactive/test_sidebar*.py and tests/interactive/test_pin.py;
accessibility by tests/accessibility/test_sidebar_a11y.py.
"""

import math
from pathlib import Path

import pytest
from playwright.sync_api import Page

FIXTURE = Path(__file__).parent / "fixtures" / "sidebar.rsm"
DESKTOP = {"width": 1280, "height": 800}
PHONE = {"width": 390, "height": 844}


def _serve(serve_rsm_html, page: Page, viewport: dict, dark: bool = False) -> None:
    page.set_viewport_size(viewport)
    serve_rsm_html(FIXTURE.read_text(), dark_theme=dark, sidebar=True)


def _open(page: Page, view: str) -> None:
    page.click(f'.rail-strip-btn[data-view="{view}"]')
    page.wait_for_selector(".proof-rail.open")
    page.mouse.move(DESKTOP["width"] - 5, DESKTOP["height"] - 5)  # no hover, no tooltip
    page.wait_for_timeout(500)  # the column's transition


def _select_proof(page: Page) -> None:
    page.evaluate(
        """() => {
            const step = [...document.querySelectorAll('.proof[data-nodeid] .step')]
                .filter((s) => !s.closest('.calc'))[1];
            step.scrollIntoView({ block: 'center' });
            step.click();
        }"""
    )
    page.wait_for_timeout(300)


@pytest.mark.visual
class TestSidebarDesktop:
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_strip_closed(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve(serve_rsm_html, page, DESKTOP, dark)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    @pytest.mark.parametrize("view", ["contents", "notation", "reading", "pinned"])
    def test_view_open(self, serve_rsm_html, page: Page, assert_snapshot, view, dark):
        _serve(serve_rsm_html, page, DESKTOP, dark)
        _open(page, view)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("view", ["steps", "state"])
    def test_proof_view_open(self, serve_rsm_html, page: Page, assert_snapshot, view):
        _serve(serve_rsm_html, page, DESKTOP)
        _select_proof(page)
        _open(page, view)
        assert_snapshot(page.screenshot())

    def test_pinned_excerpt(self, serve_rsm_html, page: Page, assert_snapshot):
        _serve(serve_rsm_html, page, DESKTOP)
        ref = page.locator('.manuscript a.reference[href="#thm-x"]').last
        ref.scroll_into_view_if_needed()
        ref.hover()
        pin = page.locator('.tooltipster-base .ref-pin[data-pin-target="#thm-x"]').last
        pin.wait_for(state="visible")
        pin.click()
        # Close the hover preview on purpose with a click on empty page (its
        # close trigger). Moving the mouse away did not always close it, so the
        # snapshot sometimes caught it on screen. Escape would close the panel.
        page.mouse.click(DESKTOP["width"] - 5, DESKTOP["height"] - 5)
        page.wait_for_function(
            "() => [...document.querySelectorAll('.tooltipster-base')]"
            ".every(t => !t.getClientRects().length || getComputedStyle(t).opacity === '0')",
            timeout=5000,
        )
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())


@pytest.mark.visual
class TestPinControl:
    @pytest.mark.parametrize("state", ["rest", "pinned"])
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_pin_control(
        self, serve_rsm_html, page: Page, assert_snapshot, state, dark
    ):
        _serve(serve_rsm_html, page, DESKTOP, dark)
        ref = page.locator('.manuscript a.reference[href="#thm-x"]').last
        ref.scroll_into_view_if_needed()
        if state == "pinned":
            ref.hover()
            page.locator(
                '.tooltipster-base .ref-pin[data-pin-target="#thm-x"]'
            ).last.click()
            page.keyboard.press("Escape")
            # The click focused the pin button, and after a key press Chrome draws
            # its focus ring, which shows if the reopened tooltip is the same
            # element. Drop focus so the screenshot is the same every run.
            page.evaluate("() => document.activeElement && document.activeElement.blur()")
            page.mouse.move(5, 5)
            page.wait_for_timeout(600)
        ref.hover()
        tip = page.locator(".tooltipster-base").last
        tip.wait_for(state="visible")
        # The clip is the tooltip's box, and the page shows through outside the
        # tooltip's rounded corners. A handrail lies next to one corner, and in
        # some CI runs it was inside the clip (rsm-6llm). This test is about
        # the tooltip, so the page behind it is made invisible. With opacity
        # the reference stays under the pointer and the tooltip stays open.
        # The content of a tooltip is in a .manuscriptwrapper of its own, so
        # the rule names the one that is a child of body.
        page.add_style_tag(content="body > .manuscriptwrapper { opacity: 0 !important; }")
        page.wait_for_timeout(400)
        # The tooltip is a fraction of a pixel wider than a whole number, and an
        # element screenshot rounds up, so its last column showed the page behind
        # it, which differs between runs. Clip to whole pixels inside the box.
        box = tip.bounding_box()
        clip = {
            "x": math.ceil(box["x"]),
            "y": math.ceil(box["y"]),
            "width": math.floor(box["x"] + box["width"]) - math.ceil(box["x"]),
            "height": math.floor(box["y"] + box["height"]) - math.ceil(box["y"]),
        }
        assert_snapshot(page.screenshot(clip=clip))


@pytest.mark.visual
class TestSidebarPhone:
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_bar_closed(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve(serve_rsm_html, page, PHONE, dark)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    @pytest.mark.parametrize("view", ["document", "reading"])
    def test_sheet_open(self, serve_rsm_html, page: Page, assert_snapshot, view, dark):
        _serve(serve_rsm_html, page, PHONE, dark)
        page.click(f'.rail-strip-btn[data-view="{view}"]')
        page.wait_for_selector(".proof-rail.open")
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())

    def test_sheet_notation_tab(self, serve_rsm_html, page: Page, assert_snapshot):
        _serve(serve_rsm_html, page, PHONE)
        page.click('.rail-strip-btn[data-view="document"]')
        page.click('.rail-subtabs-document .rail-tab[data-view="notation"]')
        page.wait_for_timeout(300)
        page.locator(".rail-notation-input").first.evaluate("el => el.blur()")
        page.mouse.move(PHONE["width"] - 10, 10)  # off the text, so no handrail hover
        page.wait_for_timeout(200)
        assert_snapshot(page.screenshot())


def _pin_two(page: Page) -> None:
    for href in ("#st-1", "#thm-x"):
        ref = page.locator(f'.manuscript a.reference[href="{href}"]').last
        ref.scroll_into_view_if_needed()
        ref.hover()
        pin = page.locator(f'.tooltipster-base .ref-pin[data-pin-target="{href}"]').last
        pin.wait_for(state="visible")
        pin.click()
        # A click on empty page closes the tooltip (Escape would close the panel).
        page.mouse.click(5, 5)
        page.wait_for_function(
            "() => [...document.querySelectorAll('.tooltipster-base')]"
            ".every(t => !t.getClientRects().length || getComputedStyle(t).opacity === '0')",
            timeout=5000,
        )
    page.evaluate("() => document.activeElement && document.activeElement.blur()")
    page.wait_for_timeout(300)


def _select_proof_block(page: Page) -> None:
    page.evaluate(
        """() => {
            const proof = document.querySelector('.manuscript .proof[data-nodeid]');
            proof.scrollIntoView({ block: 'center' });
            proof.click();
        }"""
    )
    page.wait_for_timeout(300)


@pytest.mark.visual
class TestSidebarStudioLook:
    """The states added by the Studio drawer design (rsm-0m3u), in light and
    dark: the unfolded strip, both Proof views, a folded proof, the Contents
    list, pins as cards, and the phone sheets with the scope name and tabs."""

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_strip_unfolded(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve(serve_rsm_html, page, DESKTOP, dark)
        _open(page, "notation")
        page.click(".proof-rail .rail-head-views")
        page.wait_for_selector(".rail-strip-fold", state="visible")
        page.mouse.move(DESKTOP["width"] - 5, DESKTOP["height"] - 5)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("view", ["steps", "state"])
    def test_proof_view_dark(self, serve_rsm_html, page: Page, assert_snapshot, view):
        _serve(serve_rsm_html, page, DESKTOP, dark=True)
        _select_proof(page)
        _open(page, view)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_folded_proof(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve(serve_rsm_html, page, DESKTOP, dark)
        proof = page.locator(".manuscriptwrapper .proof.hr").first
        proof.scroll_into_view_if_needed()
        proof.hover()
        proof.locator(":scope > .hr-collapse-zone button").first.click(force=True)
        page.wait_for_timeout(300)
        _select_proof_block(page)
        _open(page, "steps")
        page.wait_for_selector(".proof-rail.proof-collapsed")
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_contents_list(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve(serve_rsm_html, page, DESKTOP, dark)
        _open(page, "contents")
        page.click('.proof-rail .toc-switch-btn[data-toc-view="list"]')
        page.mouse.move(DESKTOP["width"] - 5, DESKTOP["height"] - 5)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    @pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
    def test_pins_as_cards(
        self, serve_rsm_html, page: Page, assert_snapshot, viewport, dark
    ):
        _serve(serve_rsm_html, page, viewport, dark)
        _pin_two(page)
        page.wait_for_selector(".proof-rail.open.scope-pinned")
        page.mouse.move(viewport["width"] - 5, 5)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_sheet_pinned_empty(self, serve_rsm_html, page: Page, assert_snapshot, dark):
        _serve(serve_rsm_html, page, PHONE, dark)
        page.click('.rail-strip-btn[data-view="pinned"]')
        page.wait_for_selector(".proof-rail.open")
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    @pytest.mark.parametrize("tab", ["proof-map", "state"])
    def test_sheet_proof_tabs(
        self, serve_rsm_html, page: Page, assert_snapshot, tab, dark
    ):
        _serve(serve_rsm_html, page, PHONE, dark)
        _select_proof(page)
        page.click('.rail-strip-btn[data-view="proof"]')
        page.wait_for_selector(".proof-rail.open")
        page.click(f'.rail-subtabs-proof .rail-tab[data-view="{tab}"]')
        page.mouse.move(PHONE["width"] - 10, 10)
        page.wait_for_timeout(300)
        assert_snapshot(page.screenshot())

    def test_sheet_notation_tab_dark(self, serve_rsm_html, page: Page, assert_snapshot):
        _serve(serve_rsm_html, page, PHONE, dark=True)
        page.click('.rail-strip-btn[data-view="document"]')
        page.click('.rail-subtabs-document .rail-tab[data-view="notation"]')
        page.wait_for_timeout(300)
        page.locator(".rail-notation-input").first.evaluate("el => el.blur()")
        page.mouse.move(PHONE["width"] - 10, 10)
        page.wait_for_timeout(200)
        assert_snapshot(page.screenshot())
