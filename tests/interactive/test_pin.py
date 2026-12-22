"""Interactive tests for pinning blocks into the sidebar's Pinned view.

Hovering a reference shows an inert preview (tooltips.js). A pin control in the
preview's corner keeps a copy of the block open in the Pinned view, and a
block's handrail menu offers the same as "Pin". Pinning opens the Pinned view.
A reader can pin any number of blocks. The newest pin is on top. Each pin is a
copy of the block with its own handrail line, but on desktop a pin cannot be
folded and has no handrail menu (rsm-j51, decisions 6 and 8). A crossed-out pin
icon in the copy's info zone unpins it, and the handrail menu of the block in
the text shows "Unpin" for a pinned block.
"""

import re

import pytest
from playwright.sync_api import Page, expect

from .conftest import RSM_READY

pytestmark = pytest.mark.interactive

PINS = ".rail-pinned-body > [data-pin-target]"


def _load(page: Page, server: str) -> None:
    if page.viewport_size["width"] < 768:
        page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(f"{server}/sidebar.html")
    page.wait_for_function(RSM_READY, timeout=10_000)
    page.evaluate("() => localStorage.clear()")
    page.reload()
    page.wait_for_function(RSM_READY, timeout=10_000)


def _hover_ref(page: Page, href: str):
    ref = page.locator(f'.manuscript a.reference[href="{href}"]').first
    ref.scroll_into_view_if_needed()
    ref.hover()
    return ref


def _pin_button(page: Page, href: str):
    # Target the pin control for THIS reference: tooltipster leaves closed
    # tooltips in the DOM, so a bare .first can match a stale one. A tooltip
    # that is still fading out from an earlier hover is visible but about to be
    # removed, and a click on it lands on the page behind.
    _hover_ref(page, href)
    pin = page.locator(
        f'.tooltipster-base:not(.tooltipster-dying) .ref-pin[data-pin-target="{href}"]'
    ).last
    expect(pin).to_be_visible(timeout=3000)
    return pin


def _pin(page: Page, href: str) -> None:
    _pin_button(page, href).click()
    expect(page.locator(f'{PINS}[data-pin-target="{href}"]')).to_have_count(1)


def _shown_copy(page: Page, href: str):
    """The pinned copy of a block, once the Pinned panel shows it. Pinning
    opens the panel a frame later, and a hidden copy measures as zero."""
    copy = page.locator(f'{PINS}[data-pin-target="{href}"]')
    expect(copy).to_be_visible()
    return copy


def _open_menu(page: Page, block) -> None:
    block.scroll_into_view_if_needed()
    block.hover()
    block.locator(":scope > .hr-border-zone .hr-border-dots").click()
    expect(page.locator('#hr-menu-singleton [data-role="pin"]')).to_be_visible()


def _menu_pin_text(page: Page) -> str:
    return page.locator(
        '#hr-menu-singleton [data-role="pin"] .hr-menu-item-text'
    ).inner_text()


def _targets(page: Page) -> list[str]:
    return page.locator(PINS).evaluate_all("els => els.map(e => e.dataset.pinTarget)")


def _first_paragraph(page: Page):
    return (
        page.locator(".manuscript .paragraph.hr")
        .filter(has_text="This paragraph is filler")
        .first
    )


class TestPinToSidebar:
    def test_reference_preview_has_pin_control(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        pin = _pin_button(page, "#thm-x")
        assert pin.get_attribute("aria-label") == "Pin to the sidebar"
        assert pin.get_attribute("aria-pressed") == "false"

    def test_pin_opens_pinned_view(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        rail = page.locator(".proof-rail")
        expect(rail).to_have_class(re.compile(r"\bhas-pin\b"))
        expect(rail).to_have_class(re.compile(r"\bscope-pinned\b"))
        expect(rail).to_have_class(re.compile(r"\bopen\b"))
        expect(page.locator('.rail-strip-btn[data-view="pinned"]')).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(page.locator(".rail-pinned")).to_contain_text("A claim about")

    def test_pinned_preview_shows_pinned_state(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        page.keyboard.press("Escape")
        pin = _pin_button(page, "#thm-x")
        expect(pin).to_have_attribute("aria-pressed", "true")
        assert pin.get_attribute("aria-label") == "Pinned in the sidebar"
        assert pin.get_attribute("data-pinned") is not None
        # Clicking it again shows the pins rather than pinning it anew.
        pin.click()
        expect(page.locator(".proof-rail")).to_have_class(
            re.compile(r"\bscope-pinned\b")
        )
        expect(page.locator(".proof-rail")).to_have_class(re.compile(r"\bopen\b"))
        expect(page.locator(PINS)).to_have_count(1)

    def test_pinned_view_has_empty_state(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        page.click('.rail-strip-btn[data-view="pinned"]')
        rail = page.locator(".proof-rail")
        expect(rail).to_have_class(re.compile(r"\bscope-pinned\b"))
        expect(page.locator(".rail-pinned-empty")).to_be_visible()
        expect(page.locator(".rail-pinned-body")).to_be_hidden()

    def test_handrail_menu_pins_block(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _open_menu(page, page.locator(".manuscript .theorem").first)
        assert _menu_pin_text(page) == "Pin"
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        rail = page.locator(".proof-rail")
        expect(rail).to_have_class(re.compile(r"\bscope-pinned\b"))
        expect(page.locator(".rail-pinned")).to_contain_text("A claim about")


class TestSeveralPins:
    def test_pins_stack_newest_on_top(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        _pin(page, "#st-2")
        assert _targets(page) == ["#st-2", "#st-1", "#thm-x"]
        expect(page.locator(".rail-pinned")).to_contain_text("A claim about")
        expect(page.locator(".rail-pinned")).to_contain_text("First")

    def test_pinning_a_pinned_block_adds_no_copy(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        _pin_button(page, "#thm-x").click()
        assert _targets(page) == ["#st-1", "#thm-x"]

    def test_no_single_pin_header(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        expect(page.locator(".rail-pinned-head")).to_have_count(0)
        expect(page.locator(".rail-pin-close")).to_have_count(0)

    def test_copies_keep_their_handrail_and_label(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        copy = page.locator(f'{PINS}[data-pin-target="#thm-x"]')
        expect(copy).to_have_class(re.compile(r"\bhr\b"))
        expect(copy.locator(":scope > .hr-border-zone .hr-border-dots")).to_have_count(
            1
        )
        expect(copy.locator(":scope > .hr-collapse-zone .hr-collapse")).to_have_count(1)
        expect(copy.locator(":scope > .hr-info-zone")).to_have_count(1)
        # The label is part of the copy, once.
        count = page.locator(".rail-pinned").evaluate(
            "el => (el.innerText.match(/Theorem 2\\.1/g) || []).length"
        )
        assert count == 1

    def test_copies_carry_no_duplicate_ids(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        result = page.locator(".rail-pinned-body").evaluate(
            """b => {
            const outside = new Set([...document.querySelectorAll('[id]')]
              .filter(e => !b.contains(e)).map(e => e.id));
            const inside = [...b.querySelectorAll('[id]')].map(e => e.id);
            return {
              dups: inside.filter(id => outside.has(id) || inside.indexOf(id) !== inside.lastIndexOf(id)),
              nodeids: b.querySelectorAll('[data-nodeid]').length,
            };
        }"""
        )
        assert result == {"dups": [], "nodeids": 0}

    def test_copy_cannot_fold_and_has_no_menu(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _open_menu(page, page.locator(".manuscript .proof.hr").first)
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        expect(page.locator(PINS)).to_have_count(2)
        copy = page.locator(f'{PINS}[data-pin-target="#thm-x"]')
        expect(copy).to_be_visible()
        copy.hover()
        expect(copy.locator(":scope > .hr-collapse-zone")).to_be_hidden()
        # Neither the pins nor any block in them shows menu dots.
        dots = page.locator(f"{PINS} .hr-border-dots")
        assert dots.count() > 1
        assert dots.evaluate_all(
            "els => els.every(e => getComputedStyle(e).visibility === 'hidden')"
        )

    def test_pinned_paragraph_shows_no_handrail_line_at_rest(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        par = _first_paragraph(page)
        _open_menu(page, par)
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        copy = page.locator(PINS).first
        expect(copy).to_contain_text("This paragraph is filler")
        page.mouse.move(5, 5)
        expect(copy.locator(":scope > .hr-border-zone")).to_have_css("opacity", "0")


class TestUnpin:
    def _icon(self, page: Page, href: str):
        return page.locator(
            f'{PINS}[data-pin-target="{href}"] > .hr-info-zone .pin-unpin'
        )

    def test_unpin_icon_sits_in_the_info_zone(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        icon = self._icon(page, "#thm-x")
        expect(icon).to_have_count(1)
        assert icon.get_attribute("aria-label") == "Unpin"
        expect(icon.locator("use")).to_have_attribute("href", "#hr-icon-unpin")

    def test_unpin_icon_shows_only_on_hover(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        page.mouse.move(5, 5)
        icon = self._icon(page, "#thm-x")
        expect(icon).to_have_css("opacity", "0")
        page.locator(f'{PINS}[data-pin-target="#thm-x"]').hover()
        expect(icon).to_have_css("opacity", "1")
        expect(self._icon(page, "#st-1")).to_have_css("opacity", "0")

    def test_unpin_and_go_to_icons_are_squares_of_half_a_chunk(
        self, page: Page, interactive_server: str
    ):
        # The computed size, not the drawn one: a desktop pin is drawn at 0.8
        # scale as a whole, and its icons with it.
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        copy = _shown_copy(page, "#thm-x")
        sizes = copy.evaluate(
            """b => {
            const size = e => { const s = getComputedStyle(e);
                                return [parseFloat(s.width), parseFloat(s.height)]; };
            const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
            return {unpin: size(b.querySelector('.pin-unpin svg')),
                    goto: size(b.querySelector('.pin-goto svg')),
                    half: [1.5 * rem, 1.5 * rem]};
        }"""
        )
        # Zoom rounds a computed length by a few thousandths of a pixel.
        assert sizes["unpin"] == pytest.approx(sizes["half"], abs=0.05), sizes
        assert sizes["goto"] == pytest.approx(sizes["half"], abs=0.05), sizes

    @pytest.mark.parametrize("href", ["#thm-x", "#st-1", "paragraph"])
    def test_unpin_icon_at_the_top_of_the_info_zone_under_the_close_icon(
        self, page: Page, interactive_server: str, href: str
    ):
        _load(page, interactive_server)
        if href == "paragraph":
            _open_menu(page, _first_paragraph(page))
            page.locator('#hr-menu-singleton [data-role="pin"]').click()
            copy = page.locator(PINS).first
        else:
            _pin(page, href)
            copy = page.locator(f'{PINS}[data-pin-target="{href}"]')
        expect(copy).to_be_visible()
        page.wait_for_timeout(300)
        geom = copy.evaluate(
            """b => {
            const svg = b.querySelector(':scope > .hr-info-zone .pin-unpin svg')
              .getBoundingClientRect();
            const info = b.querySelector(':scope > .hr-info-zone').getBoundingClientRect();
            const close = document.querySelector('.rail-head-close svg').getBoundingClientRect();
            return {top: svg.top, infoTop: info.top, left: svg.left, right: svg.right,
                    infoLeft: info.left, infoRight: info.right,
                    centre: (svg.left + svg.right) / 2,
                    closeCentre: (close.left + close.right) / 2};
        }"""
        )
        assert abs(geom["top"] - geom["infoTop"]) <= 0.5, geom
        assert (
            geom["infoLeft"] - 0.5 <= geom["left"]
            and geom["right"] <= geom["infoRight"] + 0.5
        ), geom
        assert abs(geom["centre"] - geom["closeCentre"]) <= 0.5, geom

    def test_icons_are_under_the_close_icon_on_a_tablet(
        self, playwright, browser, interactive_server: str
    ):
        ctx = browser.new_context(**playwright.devices["iPad Pro 11 landscape"])
        page = ctx.new_page()
        try:
            page.goto(f"{interactive_server}/sidebar.html")
            page.wait_for_function(RSM_READY, timeout=10_000)
            theorem = page.locator(".manuscript .theorem").first
            theorem.scroll_into_view_if_needed()
            theorem.locator(":scope > .hr-border-zone .hr-border-dots").click()
            page.locator('#hr-menu-singleton [data-role="pin"]').click()
            expect(page.locator(PINS)).to_be_visible()
            page.wait_for_timeout(300)
            geom = page.evaluate(
                """() => {
                const cx = e => { const r = e.getBoundingClientRect(); return (r.left + r.right) / 2; };
                return {close: cx(document.querySelector('.rail-head-close svg')),
                        unpin: cx(document.querySelector('.rail-pinned-body .pin-unpin svg')),
                        goto: cx(document.querySelector('.rail-pinned-body .pin-goto svg'))};
            }"""
            )
            assert abs(geom["unpin"] - geom["close"]) <= 0.5, geom
            assert abs(geom["goto"] - geom["close"]) <= 0.5, geom
        finally:
            ctx.close()

    def test_unpin_icon_removes_that_pin_only(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        page.locator(f'{PINS}[data-pin-target="#thm-x"]').hover()
        self._icon(page, "#thm-x").click()
        expect(page.locator(PINS)).to_have_count(1)
        assert _targets(page) == ["#st-1"]
        expect(page.locator(".proof-rail")).to_have_class(re.compile(r"\bhas-pin\b"))
        # The preview of the unpinned block offers Pin again.
        expect(_pin_button(page, "#thm-x")).to_have_attribute("aria-pressed", "false")

    # tooltipster takes a closed tooltip out of the document.
    TIP_GONE = (
        "(href) => !document.querySelector("
        '`.tooltipster-base .ref-pin[data-pin-target="${href}"]`)'
    )

    def test_tooltip_closed_at_unpin_offers_pin_again(
        self, page: Page, interactive_server: str
    ):
        """A block that is unpinned while its tooltip is closed has the Pin
        state in its tooltip the next time the tooltip opens (rsm-caqe)."""
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _shown_copy(page, "#thm-x").hover()
        page.wait_for_function(self.TIP_GONE, arg="#thm-x")
        self._icon(page, "#thm-x").click()
        expect(page.locator(PINS)).to_have_count(0)
        expect(_pin_button(page, "#thm-x")).to_have_attribute("aria-pressed", "false")

    def test_tooltip_closed_at_pin_shows_pinned(
        self, page: Page, interactive_server: str
    ):
        """A block that is pinned from its menu while its tooltip is closed
        has the pinned state in its tooltip the next time the tooltip opens
        (rsm-caqe)."""
        _load(page, interactive_server)
        expect(_pin_button(page, "#thm-x")).to_have_attribute("aria-pressed", "false")
        _open_menu(page, page.locator(".manuscript #thm-x"))
        page.wait_for_function(self.TIP_GONE, arg="#thm-x")
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        expect(page.locator(PINS)).to_have_count(1)
        expect(_pin_button(page, "#thm-x")).to_have_attribute("aria-pressed", "true")

    def test_menu_in_text_says_unpin_and_unpins(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        theorem = page.locator(".manuscript #thm-x")
        _open_menu(page, theorem)
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        _pin(page, "#st-1")
        _open_menu(page, theorem)
        assert _menu_pin_text(page) == "Unpin"
        expect(
            page.locator('#hr-menu-singleton [data-role="pin"] use')
        ).to_have_attribute("href", "#hr-icon-unpin")
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        assert _targets(page) == ["#st-1"]
        _open_menu(page, theorem)
        assert _menu_pin_text(page) == "Pin"
        expect(
            page.locator('#hr-menu-singleton [data-role="pin"] use')
        ).to_have_attribute("href", "#hr-icon-pin")


def _rail_open(page: Page) -> bool:
    return page.evaluate(
        "() => document.documentElement.classList.contains('rail-open')"
    )


class TestUnpinClosesThePanel:
    """The panel closes when the last pin is removed, and stays open while
    pins remain."""

    def test_unpin_last_closes_the_panel_on_desktop(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        page.wait_for_function(
            "() => document.documentElement.classList.contains('rail-open')"
        )
        page.locator(f"{PINS}").hover()
        page.locator(f"{PINS} .pin-unpin").click()
        page.wait_for_function(
            "() => !document.documentElement.classList.contains('rail-open')",
            timeout=3000,
        )

    def test_unpin_with_pins_left_keeps_the_panel_open(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        page.wait_for_function(
            "() => document.documentElement.classList.contains('rail-open')"
        )
        copy = page.locator(f'{PINS}[data-pin-target="#thm-x"]')
        copy.hover()
        copy.locator(".pin-unpin").click()
        expect(page.locator(PINS)).to_have_count(1)
        page.wait_for_timeout(500)
        assert _rail_open(page)
        expect(page.locator(".proof-rail")).to_have_class(
            re.compile(r"\bscope-pinned\b")
        )
        # Unpin from the menu in the text keeps it open too while a pin remains.
        _open_menu(page, page.locator(".manuscript #thm-x"))
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        _open_menu(page, page.locator(".manuscript #thm-x"))
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        expect(page.locator(PINS)).to_have_count(1)
        assert _rail_open(page)

    def test_unpin_last_closes_the_sheet_on_a_phone(
        self, playwright, browser, interactive_server: str
    ):
        ctx = browser.new_context(**playwright.devices["iPhone 13"])
        page = ctx.new_page()
        try:
            page.goto(f"{interactive_server}/sidebar.html")
            page.wait_for_function(RSM_READY, timeout=10_000)
            theorem = page.locator(".manuscript .theorem").first
            theorem.scroll_into_view_if_needed()
            theorem.locator(":scope > .hr-border-zone .hr-border-dots").click()
            page.locator('#hr-menu-singleton [data-role="pin"]').click()
            page.wait_for_function(
                "() => document.documentElement.classList.contains('rail-open')"
            )
            page.locator(f"{PINS} .pin-unpin").click()
            page.wait_for_function(
                "() => !document.documentElement.classList.contains('rail-open')",
                timeout=3000,
            )
        finally:
            ctx.close()


# The unpin icon takes the first line of the info zone, and a number in the
# same column (an equation's, a step's, a calc's) moves one line down.
_ICON_AND_NUMBERS = """b => {
    const icon = b.querySelector('.pin-unpin svg').getBoundingClientRect();
    const others = [...b.querySelectorAll('.eqn-number, .step-number, .hr-info-zone .hr-collapse')]
      .filter(e => e.getClientRects().length && !e.closest('.hide'))
      .map(e => { const r = e.getBoundingClientRect();
                  return {cls: e.className, top: r.top, bottom: r.bottom, left: r.left, right: r.right}; });
    return {icon: {top: icon.top, bottom: icon.bottom, left: icon.left, right: icon.right}, others};
}"""


def _assert_numbers_below_icon(copy, number_selector: str) -> None:
    geom = copy.evaluate(_ICON_AND_NUMBERS)
    icon = geom["icon"]
    for o in geom["others"]:
        overlap = not (
            o["bottom"] <= icon["top"] + 0.5
            or o["top"] >= icon["bottom"] - 0.5
            or o["right"] <= icon["left"] + 0.5
            or o["left"] >= icon["right"] - 0.5
        )
        assert not overlap, (o, icon)
    num = copy.locator(number_selector).first.bounding_box()
    assert num["y"] >= icon["bottom"] - 0.5, (num, icon)


class TestUnpinIconAndNumbers:
    def test_step_number_moves_below_the_icon(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#st-1")
        copy = page.locator(f'{PINS}[data-pin-target="#st-1"]')
        copy.hover()
        _assert_numbers_below_icon(copy, ".step-number")

    def test_equation_number_moves_below_the_icon(
        self, page: Page, interactive_server: str
    ):
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{interactive_server}/pin_targets.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        _pin(page, "#eq-a")
        copy = page.locator(f'{PINS}[data-pin-target="#eq-a"]')
        copy.hover()
        _assert_numbers_below_icon(copy, ".eqn-number")

    def test_calc_number_and_reason_dots_move_below_the_icon(
        self, page: Page, interactive_server: str
    ):
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{interactive_server}/calc_preview.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        _pin(page, "#eq-chain")
        copy = page.locator(f'{PINS}[data-pin-target="#eq-chain"]')
        copy.hover()
        _assert_numbers_below_icon(copy, ".eqn-number")


class TestTouch:
    def test_unpin_icon_always_shown_on_touch(
        self, playwright, browser, interactive_server: str
    ):
        ctx = browser.new_context(**playwright.devices["iPhone 13"])
        page = ctx.new_page()
        try:
            page.goto(f"{interactive_server}/sidebar.html")
            page.wait_for_function(RSM_READY, timeout=10_000)
            theorem = page.locator(".manuscript .theorem").first
            theorem.scroll_into_view_if_needed()
            theorem.locator(":scope > .hr-border-zone .hr-border-dots").click()
            page.locator('#hr-menu-singleton [data-role="pin"]').click()
            icon = page.locator(f"{PINS} > .hr-info-zone .pin-unpin")
            expect(icon).to_have_css("opacity", "1")
        finally:
            ctx.close()


class TestPinFigures:
    """Figures can be pinned too: from a reference's preview and from the
    figure's own handrail menu. A figure's handrail sits on its caption."""

    def _load(self, page: Page, server: str) -> None:
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{server}/sidebar_figure.html")
        page.wait_for_function(RSM_READY, timeout=10_000)

    def test_figure_reference_preview_pins_figure(
        self, page: Page, interactive_server: str
    ):
        self._load(page, interactive_server)
        _pin(page, "#fig-a")
        expect(page.locator(".rail-pinned-body img")).to_have_count(1)

    def test_pinned_figure_keeps_its_caption_handrail(
        self, page: Page, interactive_server: str
    ):
        self._load(page, interactive_server)
        _pin(page, "#fig-a")
        copy = page.locator(f'{PINS}[data-pin-target="#fig-a"]')
        cap = copy.locator(":scope > figcaption.hr")
        expect(cap.locator(":scope > .hr-border-zone .hr-border-dots")).to_have_count(1)
        expect(cap.locator(":scope > .hr-info-zone .pin-unpin")).to_have_count(1)

    def test_figure_handrail_menu_has_pin(self, page: Page, interactive_server: str):
        self._load(page, interactive_server)
        fig = page.locator("figure#fig-a")
        fig.scroll_into_view_if_needed()
        fig.hover()
        fig.locator(".hr-border-dots").first.click()
        item = page.locator('#hr-menu-singleton [data-role="pin"]')
        expect(item).to_be_visible()
        item.click()
        expect(page.locator(".proof-rail")).to_have_class(
            re.compile(r"\bscope-pinned\b")
        )
        expect(page.locator(".rail-pinned-body img")).to_have_count(1)
        expect(page.locator(".rail-pinned")).to_contain_text("Figure 1.1")


class TestPinProofs:
    def test_handrail_menu_pins_a_proof(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _open_menu(page, page.locator(".manuscript .proof.hr").first)
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        expect(page.locator(".proof-rail")).to_have_class(
            re.compile(r"\bscope-pinned\b")
        )
        expect(page.locator(".rail-pinned-body")).to_contain_text("First")


class TestPinTargets:
    """Every pinnable target has a handrail: on itself, as a direct child (a
    bibliography entry, a footnote), on its caption (a figure, a table), or on
    its heading (a section). The copy keeps that handrail, and the unpin icon
    sits in its info zone."""

    def _load(self, page: Page, server: str) -> None:
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{server}/pin_targets.html")
        page.wait_for_function(RSM_READY, timeout=10_000)

    @pytest.mark.parametrize(
        "href, handrail, text",
        [
            ("#knuth", ":scope > .hr", "Knuth"),
            ("#fn-a", ":scope > .hr", "The footnote text."),
            ("#fig-a", ":scope > figcaption.hr", "A figure a reader can pin."),
            ("#tab-a", ":scope > figcaption.hr", "A table a reader can pin."),
        ],
    )
    def test_target_pins_with_its_handrail(
        self, page: Page, interactive_server: str, href: str, handrail: str, text: str
    ):
        self._load(page, interactive_server)
        _pin(page, href)
        copy = page.locator(f'{PINS}[data-pin-target="{href}"]')
        expect(copy).to_contain_text(text)
        hr = copy.locator(handrail)
        expect(hr).to_have_count(1)
        icon = hr.locator(":scope > .hr-info-zone .pin-unpin")
        expect(icon).to_have_count(1)
        copy.hover()
        icon.click()
        expect(page.locator(PINS)).to_have_count(0)

    def test_pinned_table_keeps_its_cells(self, page: Page, interactive_server: str):
        self._load(page, interactive_server)
        _pin(page, "#tab-a")
        copy = page.locator(f'{PINS}[data-pin-target="#tab-a"]')
        expect(copy.locator("table td")).to_have_count(2)

    def test_table_caption_menu_says_unpin_when_pinned(
        self, page: Page, interactive_server: str
    ):
        self._load(page, interactive_server)
        _pin(page, "#tab-a")
        cap = page.locator(".manuscript .table-scroll:has(> #tab-a) + figcaption.hr")
        cap.scroll_into_view_if_needed()
        cap.hover()
        cap.locator(":scope > .hr-border-zone .hr-border-dots").click()
        assert _menu_pin_text(page) == "Unpin"
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        expect(page.locator(PINS)).to_have_count(0)

    def test_section_pins_its_heading_and_first_block(
        self, page: Page, interactive_server: str
    ):
        """A pinned section has what its tooltip has: the heading and the
        section's first block. The buttons are in the heading's info zone."""
        self._load(page, interactive_server)
        _pin(page, "#sec-targets")
        copy = page.locator(f'{PINS}[data-pin-target="#sec-targets"]')
        expect(copy.locator(":scope > .heading.hr")).to_contain_text("Targets")
        expect(copy).to_contain_text("A sentence with a footnote.")
        expect(copy).not_to_contain_text("A figure a reader can pin.")
        assert copy.evaluate("el => el.children.length") == 2
        icon = copy.locator(":scope > .heading.hr > .hr-info-zone .pin-unpin")
        expect(icon).to_have_count(1)
        copy.hover()
        icon.click()
        expect(page.locator(PINS)).to_have_count(0)

    def test_only_the_heading_menu_unpins_a_pinned_section(
        self, page: Page, interactive_server: str
    ):
        """The section's blocks are its children, as its heading is. The menu
        of such a block pins that block, and does not unpin the section."""
        self._load(page, interactive_server)
        _pin(page, "#sec-targets")
        section = page.locator(".manuscript #sec-targets")
        para = section.locator(":scope > .paragraph.hr").first
        para.scroll_into_view_if_needed()
        para.hover()
        para.locator(":scope > .hr-border-zone .hr-border-dots").click()
        assert _menu_pin_text(page) == "Pin"
        page.keyboard.press("Escape")
        heading = section.locator(":scope > .heading.hr")
        heading.hover()
        heading.locator(":scope > .hr-border-zone .hr-border-dots").click()
        assert _menu_pin_text(page) == "Unpin"
        page.locator('#hr-menu-singleton [data-role="pin"]').click()
        expect(page.locator(PINS)).to_have_count(0)

    def test_pinned_section_has_no_duplicate_ids(
        self, page: Page, interactive_server: str
    ):
        self._load(page, interactive_server)
        _pin(page, "#sec-targets")
        result = page.locator(".rail-pinned-body").evaluate(
            """b => {
            const outside = new Set([...document.querySelectorAll('[id]')]
              .filter(e => !b.contains(e)).map(e => e.id));
            const inside = [...b.querySelectorAll('[id]')].map(e => e.id);
            return {
              dups: inside.filter(id => outside.has(id) || inside.indexOf(id) !== inside.lastIndexOf(id)),
              nodeids: b.querySelectorAll('[data-nodeid]').length,
            };
        }"""
        )
        assert result == {"dups": [], "nodeids": 0}
        assert page.locator("[id='sec-targets']").count() == 1

    def test_pinned_section_heading_and_block_start_at_one_edge(
        self, page: Page, interactive_server: str
    ):
        self._load(page, interactive_server)
        _pin(page, "#sec-targets")
        copy = _shown_copy(page, "#sec-targets")
        lefts = copy.locator(":scope > .hr > .hr-content-zone").evaluate_all(
            "els => els.map(e => e.getBoundingClientRect().left)"
        )
        assert len(lefts) == 2
        assert abs(lefts[0] - lefts[1]) < 0.5, lefts

    def test_go_to_from_a_pinned_section(self, page: Page, interactive_server: str):
        self._load(page, interactive_server)
        _pin(page, "#sec-targets")
        page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
        copy = page.locator(f'{PINS}[data-pin-target="#sec-targets"]')
        copy.hover()
        copy.locator(".pin-goto").click()
        page.wait_for_function("() => location.hash === '#sec-targets'", timeout=3000)
        expect(page.locator("#sec-targets > .heading")).to_be_in_viewport()


def _zone_left(copy) -> float:
    """Where the text of a pinned copy starts, from the left edge of the
    Pinned panel's body."""
    return copy.evaluate(
        """el => {
            const hr = el.matches('.hr') ? el : el.querySelector(':scope > .hr');
            const zone = hr.querySelector(':scope > .hr-content-zone');
            const body = el.closest('.rail-pinned-body');
            return zone.getBoundingClientRect().left - body.getBoundingClientRect().left;
        }"""
    )


class TestPinnedCopyUsesThePanelWidth:
    """A bibliography entry, a footnote and a section have their handrail as a
    child. Their copies start at the same left edge as a copy that is its own
    handrail, and a bibliography entry's text has the rest of the panel's
    width (rsm-45q5)."""

    def _load(self, page: Page, server: str) -> None:
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{server}/pin_targets.html")
        page.wait_for_function(RSM_READY, timeout=10_000)

    @pytest.mark.parametrize("href", ["#knuth", "#fn-a", "#sec-targets"])
    def test_copy_starts_where_a_pinned_equation_starts(
        self, page: Page, interactive_server: str, href: str
    ):
        self._load(page, interactive_server)
        _pin(page, "#eq-a")
        page.keyboard.press("Escape")
        _pin(page, href)
        own = _zone_left(_shown_copy(page, "#eq-a"))
        child = _zone_left(_shown_copy(page, href))
        assert abs(own - child) < 0.5, (own, child)

    def test_reference_text_takes_most_of_the_panel(
        self, page: Page, interactive_server: str
    ):
        self._load(page, interactive_server)
        _pin(page, "#knuth")
        copy = _shown_copy(page, "#knuth")
        m = copy.evaluate(
            """el => {
                const w = (s) => el.querySelector(s).getBoundingClientRect();
                // Each pin is a card, so the text has the card's inner width.
                const cs = getComputedStyle(el);
                const zoom = parseFloat(cs.zoom) || 1;
                const edge = ['borderLeftWidth', 'borderRightWidth', 'paddingLeft', 'paddingRight']
                    .reduce((a, k) => a + parseFloat(cs[k]), 0);
                const inner = el.getBoundingClientRect().width - edge * zoom;
                return {inner, who: w('.bib-who').width,
                        title: w('.bib-title').width,
                        numLeft: w('.bib-num').left - w('.hr-content-zone').left};
            }"""
        )
        assert m["who"] >= 0.65 * m["inner"], m
        assert abs(m["who"] - m["title"]) < 0.5, m
        assert m["numLeft"] < 0.5, m

    def test_reference_links_sit_under_its_text(
        self, page: Page, interactive_server: str
    ):
        self._load(page, interactive_server)
        _pin(page, "#knuth")
        copy = _shown_copy(page, "#knuth")
        m = copy.evaluate(
            """el => {
                const r = (s) => el.querySelector(s).getBoundingClientRect();
                return {venueBottom: r('.bib-venue').bottom, doiTop: r('.bibitem-doi').top,
                        citedTop: r('.bib-cited').top};
            }"""
        )
        # The rows align on their baselines, and the smaller text of the links
        # starts a pixel inside the row above.
        assert m["doiTop"] >= m["venueBottom"] - 2, m
        assert m["citedTop"] >= m["venueBottom"] - 2, m


PIN_BUTTON_PLACE = """(href) => {
    const btn = [...document.querySelectorAll('.tooltipster-base .ref-pin')]
        .filter(b => b.dataset.pinTarget === href).pop();
    const wrap = btn.closest('.manuscriptwrapper');
    const cs = getComputedStyle(wrap);
    const w = wrap.getBoundingClientRect();
    const i = btn.querySelector('svg').getBoundingClientRect();
    const b = btn.getBoundingClientRect();
    return {
        padLeft: parseFloat(cs.paddingLeft), padTop: parseFloat(cs.paddingTop),
        iconFromRight: w.right - i.right, iconFromTop: i.top - w.top,
        iconWidth: i.width, rem: parseFloat(getComputedStyle(document.documentElement).fontSize),
        contentRight: w.right - parseFloat(cs.paddingRight), buttonLeft: b.left,
    };
}"""


class TestPinButtonPlace:
    """The pin button of a tooltip is inside the tooltip's padding, as the
    content is, and the content ends before the button (rsm-45q5)."""

    @pytest.mark.parametrize(
        "href", ["#knuth", "#sec-targets", "#fig-a", "#eq-a", "#fn-a", "#tab-a"]
    )
    def test_icon_is_inside_the_padding(
        self, page: Page, interactive_server: str, href: str
    ):
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{interactive_server}/pin_targets.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        _pin_button(page, href)
        m = page.evaluate(PIN_BUTTON_PLACE, href)
        assert m["iconFromRight"] >= m["padLeft"] - 0.5, m
        assert m["iconFromTop"] >= m["padTop"] - 0.5, m
        assert m["iconWidth"] >= 1.125 * m["rem"] - 0.5, m
        assert m["contentRight"] <= m["buttonLeft"] + 0.5, m

    def test_reference_first_line_is_level_with_the_button(
        self, page: Page, interactive_server: str
    ):
        """The card of a bibliography entry has no padding of its own in a
        tooltip, so its first line is as high as the button."""
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{interactive_server}/pin_targets.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        _pin_button(page, "#knuth")
        m = page.evaluate(
            """() => {
              const tip = [...document.querySelectorAll('.tooltipster-base')].pop();
              const centre = (e) => { const r = e.getBoundingClientRect();
                return r.top + r.height / 2; };
              const wrap = tip.querySelector('.manuscriptwrapper');
              return {
                line: centre(tip.querySelector('.bib-who')),
                button: centre(tip.querySelector('.ref-pin')),
                cardLeft: tip.querySelector('.bib-card').getBoundingClientRect().left,
                contentLeft: wrap.getBoundingClientRect().left
                  + parseFloat(getComputedStyle(wrap).paddingLeft),
              };
            }"""
        )
        assert m["line"] == pytest.approx(m["button"], abs=3), m
        assert m["cardLeft"] == pytest.approx(m["contentLeft"], abs=0.5), m


class TestCopyLinkInPinnedCopy:
    """A pinned copy has no menu (TestSeveralPins), so it offers no Copy link.
    The block in the text keeps Copy link."""

    LINK = '#hr-menu-singleton [data-role="link"]'

    def test_block_in_the_text_keeps_copy_link(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _open_menu(page, page.locator(".manuscript #thm-x"))
        expect(page.locator(self.LINK)).to_be_visible()


def _unpin_with_enter(page: Page, href: str) -> None:
    btn = page.locator(f'{PINS}[data-pin-target="{href}"] .pin-unpin')
    # Pinning opens the panel a frame later, and a button in the closed panel
    # (display: none) cannot take focus, so wait until it is shown.
    expect(btn).to_be_visible()
    btn.focus()
    expect(btn).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator(f'{PINS}[data-pin-target="{href}"]')).to_have_count(0)


def _focused(page: Page) -> dict:
    return page.evaluate(
        """() => {
          const a = document.activeElement;
          const copy = a && a.closest('[data-pin-target]');
          return {
            unpin: !!(a && a.matches('.pin-unpin')),
            target: copy ? copy.dataset.pinTarget : null,
            strip: a && a.matches('.rail-strip-btn') ? a.dataset.view : null,
            visible: !!(a && a.getClientRects().length),
          };
        }"""
    )


class TestFocusAfterUnpin:
    """After the unpin button removes a pin, focus goes to the next pin's unpin
    button, or to the previous one when the removed pin was last. After the
    last pin of all, focus goes to the Pinned button of the strip."""

    def test_focus_goes_to_the_next_pin(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        assert _targets(page) == ["#st-1", "#thm-x"]
        _unpin_with_enter(page, "#st-1")
        assert _focused(page) == {
            "unpin": True,
            "target": "#thm-x",
            "strip": None,
            "visible": True,
        }

    def test_focus_goes_to_the_previous_pin_after_the_last_in_the_list(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        _unpin_with_enter(page, "#thm-x")
        assert _focused(page) == {
            "unpin": True,
            "target": "#st-1",
            "strip": None,
            "visible": True,
        }

    def test_focus_goes_to_the_strip_after_the_last_pin(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _unpin_with_enter(page, "#thm-x")
        page.wait_for_function(
            "() => !document.documentElement.classList.contains('rail-open')",
            timeout=3000,
        )
        focused = _focused(page)
        assert focused["strip"] == "pinned" and focused["visible"], focused

    def test_focus_goes_to_the_bottom_bar_on_a_phone(
        self, playwright, browser, interactive_server: str
    ):
        ctx = browser.new_context(**playwright.devices["iPhone 13"])
        page = ctx.new_page()
        try:
            page.goto(f"{interactive_server}/sidebar.html")
            page.wait_for_function(RSM_READY, timeout=10_000)
            theorem = page.locator(".manuscript .theorem").first
            theorem.scroll_into_view_if_needed()
            theorem.locator(":scope > .hr-border-zone .hr-border-dots").click()
            page.locator('#hr-menu-singleton [data-role="pin"]').click()
            page.wait_for_function(
                "() => document.documentElement.classList.contains('rail-open')"
            )
            btn = page.locator(f"{PINS} .pin-unpin")
            expect(btn).to_be_visible()
            btn.focus()
            expect(btn).to_be_focused()
            page.keyboard.press("Enter")
            page.wait_for_function(
                "() => !document.documentElement.classList.contains('rail-open')",
                timeout=3000,
            )
            focused = _focused(page)
            assert focused["strip"] == "pinned" and focused["visible"], focused
        finally:
            ctx.close()


# The icon of the Go to button: Tabler arrow-forward-up.
GOTO_ICON = "#hr-icon-goto"


def _goto(page: Page, href: str):
    return page.locator(
        f'{PINS}[data-pin-target="{href}"] .hr-info-zone .pin-goto'
    ).first


def _pin_from_menu(page: Page, block) -> None:
    _open_menu(page, block)
    page.locator('#hr-menu-singleton [data-role="pin"]').click()


def _scroll_to_top(page: Page) -> None:
    page.evaluate("() => window.scrollTo({ top: 0, behavior: 'instant' })")
    page.wait_for_function("() => window.scrollY === 0")


def _arrived(page: Page, block_id: str) -> dict:
    return page.evaluate(
        """id => {
          const el = document.getElementById(id);
          const r = el.getBoundingClientRect();
          return {
            hash: decodeURIComponent(location.hash.slice(1)),
            focused: document.activeElement === el,
            inView: r.bottom > 0 && r.top < window.innerHeight,
          };
        }""",
        block_id,
    )


def _wait_focused(page: Page, block_id: str) -> None:
    page.wait_for_function(
        "id => document.activeElement === document.getElementById(id)", arg=block_id
    )


class TestGoToButton:
    """Every pinned card has a Go to button under its Unpin button. It scrolls
    to the block in the text and focuses it, as following a reference does."""

    def test_go_to_sits_in_the_info_zone_after_unpin(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        zone = page.locator(f'{PINS}[data-pin-target="#thm-x"] > .hr-info-zone')
        buttons = zone.locator(":scope > button")
        expect(buttons).to_have_count(2)
        assert buttons.evaluate_all("bs => bs.map(b => b.className)") == [
            "pin-unpin",
            "pin-goto",
        ]
        goto = _goto(page, "#thm-x")
        assert goto.get_attribute("type") == "button"
        expect(goto).to_have_attribute("aria-label", "Go to Theorem 2.1")
        expect(goto).to_have_attribute("data-tip", "Go to Theorem 2.1")
        expect(goto.locator("svg")).to_have_attribute("aria-hidden", "true")
        expect(goto.locator("use")).to_have_attribute("href", GOTO_ICON)

    @pytest.mark.parametrize(
        "page_name, href, label",
        [
            ("sidebar", "#thm-x", "Theorem 2.1"),
            ("sidebar", "#st-1", "Step ⟨2⟩"),
            ("pin_targets", "#fig-a", "Figure 1.1"),
            ("pin_targets", "#tab-a", "Table 1.1"),
            ("pin_targets", "#eq-a", "Equation (1.1)"),
            ("pin_targets", "#fn-a", "Footnote"),
            ("pin_targets", "#knuth", "Reference"),
            ("pin_targets", "#sec-targets", "Section 1"),
            ("widget_preview", "#wid-bare", "Figure 1.2"),
        ],
    )
    def test_go_to_names_the_block(
        self, page: Page, interactive_server: str, page_name, href, label
    ):
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{interactive_server}/{page_name}.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        _pin(page, href)
        goto = _goto(page, href)
        expect(goto).to_have_attribute("aria-label", f"Go to {label}")
        expect(goto).to_have_attribute("data-tip", f"Go to {label}")

    def test_go_to_names_a_paragraph_and_a_proof_by_kind(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin_from_menu(page, _first_paragraph(page))
        _pin_from_menu(page, page.locator(".manuscript .proof.hr").first)
        expect(page.locator(PINS)).to_have_count(2)
        labels = page.locator(f"{PINS} > .hr-info-zone .pin-goto").evaluate_all(
            "bs => bs.map(b => b.getAttribute('aria-label'))"
        )
        assert labels == ["Go to Proof", "Go to Paragraph"]

    def test_go_to_is_the_same_size_as_unpin_and_sits_under_it(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        copy = page.locator(f'{PINS}[data-pin-target="#thm-x"]')
        copy.hover()
        geom = copy.evaluate(
            """c => {
              const box = (s) => {
                const r = c.querySelector(s).getBoundingClientRect();
                return {top: r.top, bottom: r.bottom, left: r.left, right: r.right,
                        width: r.width, height: r.height};
              };
              return {unpin: box('.pin-unpin svg'), goto: box('.pin-goto svg'),
                      info: box(':scope > .hr-info-zone')};
            }"""
        )
        u, g, info = geom["unpin"], geom["goto"], geom["info"]
        assert abs(u["width"] - g["width"]) < 0.5, geom
        assert abs(u["height"] - g["height"]) < 0.5, geom
        assert abs(u["left"] - g["left"]) < 0.5, geom
        assert g["top"] >= u["bottom"] - 0.5, geom
        assert info["left"] - 0.5 <= g["left"] and g["right"] <= info["right"] + 0.5

    def test_go_to_shows_only_on_hover_like_unpin(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _pin(page, "#st-1")
        page.mouse.move(5, 5)
        expect(_goto(page, "#thm-x")).to_have_css("opacity", "0")
        page.locator(f'{PINS}[data-pin-target="#thm-x"]').hover()
        expect(_goto(page, "#thm-x")).to_have_css("opacity", "1")
        expect(_goto(page, "#st-1")).to_have_css("opacity", "0")

    def test_click_goes_to_the_block_and_focuses_it(
        self, page: Page, interactive_server: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _scroll_to_top(page)
        copy = page.locator(f'{PINS}[data-pin-target="#thm-x"]')
        copy.hover()
        _goto(page, "#thm-x").click()
        _wait_focused(page, "thm-x")
        assert _arrived(page, "thm-x") == {
            "hash": "thm-x",
            "focused": True,
            "inView": True,
        }
        # The pin stays.
        expect(copy).to_have_count(1)

    def test_second_click_goes_there_again(self, page: Page, interactive_server: str):
        # The hash is the block's already, so the browser fires no hashchange.
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        copy = page.locator(f'{PINS}[data-pin-target="#thm-x"]')
        copy.hover()
        _goto(page, "#thm-x").click()
        _wait_focused(page, "thm-x")
        page.evaluate("() => document.activeElement.blur()")
        _scroll_to_top(page)
        copy.hover()
        _goto(page, "#thm-x").click()
        _wait_focused(page, "thm-x")
        page.wait_for_function(
            "() => document.getElementById('thm-x').getBoundingClientRect().top"
            " < innerHeight"
        )

    def test_go_to_a_figure_without_a_caption(
        self, page: Page, interactive_server: str
    ):
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{interactive_server}/widget_preview.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        _pin(page, "#wid-bare")
        _scroll_to_top(page)
        page.locator(f'{PINS}[data-pin-target="#wid-bare"]').hover()
        _goto(page, "#wid-bare").click()
        _wait_focused(page, "wid-bare")
        assert _arrived(page, "wid-bare")["inView"]

    @pytest.mark.parametrize("key", ["Enter", " "], ids=["enter", "space"])
    def test_keyboard_reaches_go_to_after_unpin(
        self, page: Page, interactive_server: str, key: str
    ):
        _load(page, interactive_server)
        _pin(page, "#thm-x")
        _scroll_to_top(page)
        unpin = page.locator(f'{PINS}[data-pin-target="#thm-x"] .pin-unpin')
        expect(unpin).to_be_visible()
        unpin.focus()
        page.keyboard.press("Tab")
        goto = _goto(page, "#thm-x")
        expect(goto).to_be_focused()
        expect(goto).to_have_css("opacity", "1")
        page.keyboard.press(key)
        _wait_focused(page, "thm-x")
        assert _arrived(page, "thm-x") == {
            "hash": "thm-x",
            "focused": True,
            "inView": True,
        }


def _assert_numbers_below_goto(copy, number_selector: str) -> None:
    geom = copy.evaluate(_ICON_AND_NUMBERS.replace(".pin-unpin svg", ".pin-goto svg"))
    icon = geom["icon"]
    for o in geom["others"]:
        overlap = not (
            o["bottom"] <= icon["top"] + 0.5
            or o["top"] >= icon["bottom"] - 0.5
            or o["right"] <= icon["left"] + 0.5
            or o["left"] >= icon["right"] - 0.5
        )
        assert not overlap, (o, icon)
    num = copy.locator(number_selector).first.bounding_box()
    assert num["y"] >= icon["bottom"] - 0.5, (num, icon)


class TestGoToAndNumbers:
    """A number in the info zone starts below both buttons."""

    def test_step_number_moves_below_go_to(self, page: Page, interactive_server: str):
        _load(page, interactive_server)
        _pin(page, "#st-1")
        copy = page.locator(f'{PINS}[data-pin-target="#st-1"]')
        copy.hover()
        _assert_numbers_below_goto(copy, ".step-number")

    def test_equation_number_moves_below_go_to(
        self, page: Page, interactive_server: str
    ):
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{interactive_server}/pin_targets.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        _pin(page, "#eq-a")
        copy = page.locator(f'{PINS}[data-pin-target="#eq-a"]')
        copy.hover()
        _assert_numbers_below_goto(copy, ".eqn-number")

    def test_calc_number_and_reason_dots_move_below_go_to(
        self, page: Page, interactive_server: str
    ):
        page.set_viewport_size({"width": 1400, "height": 900})
        page.goto(f"{interactive_server}/calc_preview.html")
        page.wait_for_function(RSM_READY, timeout=10_000)
        _pin(page, "#eq-chain")
        copy = page.locator(f'{PINS}[data-pin-target="#eq-chain"]')
        copy.hover()
        _assert_numbers_below_goto(copy, ".eqn-number")


class TestGoToOnTouch:
    def test_go_to_always_shown_on_touch(
        self, playwright, browser, interactive_server: str
    ):
        ctx = browser.new_context(**playwright.devices["iPhone 13"])
        page = ctx.new_page()
        try:
            page.goto(f"{interactive_server}/sidebar.html")
            page.wait_for_function(RSM_READY, timeout=10_000)
            theorem = page.locator(".manuscript .theorem").first
            theorem.scroll_into_view_if_needed()
            theorem.locator(":scope > .hr-border-zone .hr-border-dots").click()
            page.locator('#hr-menu-singleton [data-role="pin"]').click()
            expect(page.locator(f"{PINS} > .hr-info-zone .pin-goto")).to_have_css(
                "opacity", "1"
            )
        finally:
            ctx.close()
