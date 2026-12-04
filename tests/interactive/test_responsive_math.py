"""Responsive display math (rsm-cwm, rsm-cwm.1, rsm-cwm.4, rsm-12c).

A display equation that does not fit its room goes through three steps, each
only if the one before did not make it fit:

1. Its number moves under it. The info zone keeps its place, the content zone
   reaches into the number column, and the number drops to the bottom of the
   info zone, one line below the equation.
2. The math shrinks to fit, never below 80% of MathJax's own size.
3. It scrolls, with a soft shadow on each side where it continues.

A calc shrinks as a whole, to what its widest row needs, and each row scrolls on
its own. Print measures again for the paper and shrinks with no floor.
"""

import io

import pytest
from PIL import Image
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.interactive

RSM_READY = "() => window.__rsmShown === true"
SETTLED = (
    "async () => { await window.rsm.mathIdle(); await document.fonts.ready;"
    " await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }"
)
FLOOR = 0.8

# The scale is read from the page as MathJax's own size against the size used,
# so the test does not depend on how the scale is stored.
BLOCK = """(sel) => {
  const b = document.querySelector(sel);
  const zone = b.querySelector(':scope > .hr-content-zone');
  const c = zone.querySelector('mjx-container');
  const m = c.querySelector(':scope > mjx-math');
  const num = b.querySelector(':scope > .hr-info-zone .eqn-number p');
  const r = (e) => { const x = e.getBoundingClientRect();
    return {left: x.left, right: x.right, top: x.top, bottom: x.bottom, width: x.width}; };
  return {
    scale: parseFloat(getComputedStyle(m).fontSize) / parseFloat(getComputedStyle(c).fontSize),
    containerFont: getComputedStyle(c).fontSize,
    overflow: zone.scrollWidth - zone.clientWidth,
    tabindex: zone.getAttribute('tabindex'),
    math: r(m), zone: r(zone), number: num ? r(num) : null, block: r(b),
  };
}"""

ROWS = """(sel) => [...document.querySelectorAll(sel + ' > .hr-content-zone > .step')].map((row) => {
  const zone = row.querySelector(':scope > .hr-content-zone > .statement > .paragraph > .hr-content-zone');
  const c = zone.querySelector('mjx-container');
  const m = c.querySelector(':scope > mjx-math');
  return {
    scale: parseFloat(getComputedStyle(m).fontSize) / parseFloat(getComputedStyle(c).fontSize),
    overflow: zone.scrollWidth - zone.clientWidth,
    scrolls: (() => { zone.scrollLeft = 9999; const s = zone.scrollLeft; zone.scrollLeft = 0; return s; })(),
    tabindex: zone.getAttribute('tabindex'),
  };
})"""

# Measures several times in a row, then reads each equation and calc. At full
# size means with --math-fit at 1 and the numbers where they are.
REFRESH_AND_CHECK = """async () => {
  const ms = await import('/static/mathscroll.js');
  const blocks = [...document.querySelectorAll('.manuscript .mathblock, .manuscript .calc')];
  const scales = blocks.map(() => []);
  const fit = (b) => parseFloat(b.style.getPropertyValue('--math-fit')) || 1;
  // The first measurements are for the new screen width.
  for (let k = 0; k < 8; k++) {
    ms.refresh(document);
    if (k > 3) blocks.forEach((b, i) => scales[i].push(fit(b)));
  }
  const zones = (b) => [...b.querySelectorAll('.hr-content-zone')]
    .filter((z) => z.querySelector('mjx-container') && !z.querySelector('.hr-content-zone'));
  const over = (b) => Math.max(...zones(b).map((z) => z.scrollWidth - z.clientWidth));
  return blocks.map((b, i) => {
    const old = b.style.getPropertyValue('--math-fit');
    const overflow = over(b);
    b.style.setProperty('--math-fit', '1');
    const overflowAtFullSize = over(b);
    if (old) b.style.setProperty('--math-fit', old);
    else b.style.removeProperty('--math-fit');
    return { id: b.id || 'block ' + i, kind: b.matches('.calc') ? 'calc' : 'mathblock',
      scales: scales[i], overflow, overflowAtFullSize };
  });
}"""

# Narrows the page in steps of 1/16 px, from 1 px of spare room to 1 px too
# little, and measures each time. "over" is the overflow that the browser reports
# at scale 1, and "excess" is how much wider than its room the formula is there.
NARROW_BY_FRACTIONS = """async (sel) => {
  const ms = await import('/static/mathscroll.js');
  const b = document.querySelector(sel);
  const zone = [...b.querySelectorAll('.hr-content-zone')]
    .find((z) => z.querySelector('mjx-container') && !z.querySelector('.hr-content-zone'));
  const math = zone.querySelector('mjx-container > mjx-math');
  const main = document.querySelector('.manuscript');
  const width = (el) => el.getBoundingClientRect().width;
  const fit = () => b.style.getPropertyValue('--math-fit');
  const frames = async (n) => {
    for (let i = 0; i < n; i++) await new Promise(r => requestAnimationFrame(() => setTimeout(r, 0)));
  };
  const resize = async (px) => {
    main.style.setProperty('width', px + 'px', 'important');
    await frames(6);
  };
  // The number moves under the formula on the way, if it has one, and then the
  // room is as wide as it can be.
  for (let i = 0; i < 2; i++) {
    const w = width(main) - (width(zone) - width(math));
    await resize(w - 8);
    await resize(w);
  }
  let base = width(main) - (width(zone) - width(math) / (parseFloat(fit()) || 1));
  const out = [];
  for (let k = 16; k >= -16; k--) {
    await resize(base + k / 16);
    const scales = [];
    for (let i = 0; i < 4; i++) {
      ms.refresh(document);
      scales.push(parseFloat(fit()) || 1);
      await frames(1);
    }
    const overflow = zone.scrollWidth - zone.clientWidth;
    const old = fit();
    b.style.setProperty('--math-fit', '1');
    const over = zone.scrollWidth - zone.clientWidth;
    const excess = width(math) - width(zone);
    if (old) b.style.setProperty('--math-fit', old);
    else b.style.removeProperty('--math-fit');
    out.push({ k, scales, overflow, over, excess });
  }
  return out;
}"""

UNNUMBERED = "div.mathblock:not(:has(.eqn-number)):not(#eq-step)"


def _open(page: Page, server: str, width: int, height: int = 900) -> None:
    page.set_viewport_size({"width": width, "height": height})
    page.goto(f"{server}/responsive-math.html")
    page.wait_for_function(RSM_READY, timeout=15_000)
    # Math drawn before the Google fonts arrive is drawn again once they have
    # arrived (rsm-duk2), so the sizes are final only after that.
    page.wait_for_function("() => window.__rsmFontsArrived === true", timeout=15_000)
    page.evaluate(SETTLED)


def _block(page: Page, sel: str) -> dict:
    return page.evaluate(BLOCK, sel)


def _beside(b: dict) -> bool:
    n, m = b["number"], b["math"]
    return n["left"] >= m["right"] - 1 and n["top"] < m["bottom"] - 1


def _under(b: dict) -> bool:
    return b["number"]["top"] >= b["math"]["bottom"] - 1


class TestNumberUnder:
    def test_number_moves_under_only_when_the_equation_does_not_fit(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        short = _block(page, "#eq-short")
        under = _block(page, "#eq-under")
        assert _beside(short), short
        assert _under(under), under
        # It fits once the number is out of the way, so it keeps its size.
        assert under["scale"] == pytest.approx(1, abs=0.005), under
        assert under["overflow"] <= 0, under
        # The number keeps its place on the right of the info zone.
        assert under["number"]["right"] == pytest.approx(
            short["number"]["right"], abs=1.5
        )
        # The content zone reaches into the number column.
        assert under["zone"]["right"] > short["zone"]["right"] + 10
        # The block grows by a line instead of the number covering the math.
        assert under["block"]["bottom"] - under["block"]["top"] > (
            short["block"]["bottom"] - short["block"]["top"]
        )

    def test_every_number_stays_beside_on_a_wide_screen(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 1280)
        for sel in ("#eq-short", "#eq-under", "#eq-shrink", "#eq-thm"):
            b = _block(page, sel)
            assert _beside(b), (sel, b)
            assert b["scale"] == pytest.approx(1, abs=0.005), (sel, b)

    def test_equation_in_a_theorem_moves_its_number_under(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        b = _block(page, "#eq-thm")
        assert _under(b), b
        assert b["overflow"] <= 0, b

    @pytest.mark.parametrize("sel", ["#eq-under", "#eq-thm"])
    def test_number_under_adds_no_space_of_its_own(
        self, page: Page, interactive_server: str, sel: str
    ):
        """As in the approved mockup (variant A): the number's cell starts where
        the equation's box ends, the block ends where the cell ends, and the
        number sits in the middle of the cell."""
        _open(page, interactive_server, 375)
        m = page.evaluate(
            """(sel) => { const b = document.querySelector(sel);
              const c = b.querySelector('mjx-container');
              const cell = b.querySelector(':scope > .hr-info-zone .hr-info').getBoundingClientRect();
              const n = b.querySelector(':scope > .hr-info-zone .eqn-number p').getBoundingClientRect();
              return {equationEnd: c.getBoundingClientRect().bottom
                        + parseFloat(getComputedStyle(c).marginBottom),
                      cellTop: cell.top, cellBottom: cell.bottom,
                      above: n.top - cell.top, below: cell.bottom - n.bottom,
                      blockBottom: b.getBoundingClientRect().bottom}; }""",
            sel,
        )
        assert abs(m["cellTop"] - m["equationEnd"]) <= 1, m
        assert abs(m["blockBottom"] - m["cellBottom"]) <= 1, m
        assert abs(m["above"] - m["below"]) <= 1, m

    def test_number_under_keeps_its_hover_look(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        number = page.locator("#eq-under > .hr-info-zone .eqn-number p")
        rest = number.evaluate("e => getComputedStyle(e).fontWeight")
        page.locator("#eq-under").hover()
        page.wait_for_timeout(200)
        assert number.evaluate("e => getComputedStyle(e).fontWeight") != rest


class TestShrink:
    def test_shrinks_to_fit_never_below_the_floor(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        shrink = _block(page, "#eq-shrink")
        assert _under(shrink), shrink
        assert FLOOR - 0.005 <= shrink["scale"] < 0.995, shrink
        assert shrink["overflow"] <= 0, shrink
        # It fits now, so it is no Tab stop.
        assert shrink["tabindex"] is None

        wide = _block(page, "#eq-wide")
        assert wide["scale"] == pytest.approx(FLOOR, abs=0.005), wide
        assert wide["overflow"] > 0, wide
        assert wide["tabindex"] == "0"

    def test_only_the_math_shrinks(self, page: Page, interactive_server: str):
        _open(page, interactive_server, 375)
        short, wide = _block(page, "#eq-short"), _block(page, "#eq-wide")
        # MathJax's own size stays, and the scale multiplies it.
        assert wide["containerFont"] == short["containerFont"]
        sizes = page.evaluate(
            "() => [...new Set([...document.querySelectorAll('.manuscript p')]"
            ".filter(p => !p.closest('mjx-container, .hr-info-zone'))"
            ".map(p => getComputedStyle(p).fontSize))]"
        )
        assert len(sizes) == 1, sizes

    def test_unnumbered_equation_shrinks_without_moving_anything(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        b = _block(page, UNNUMBERED)
        assert b["number"] is None
        assert FLOOR - 0.005 <= b["scale"] < 0.995, b
        assert b["overflow"] <= 0, b

    def test_leading_equation_of_a_step_keeps_its_number_in_the_shared_cell(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        b = _block(page, "#eq-step")
        assert b["scale"] == pytest.approx(FLOOR, abs=0.005), b
        assert b["overflow"] > 0, b
        cell = (
            page.locator("#eq-step")
            .locator("xpath=ancestor::div[contains(@class,'step')][1]")
            .locator(":scope > .hr-info-zone .hr-info-stack")
        )
        expect(cell.locator(".step-number")).to_be_visible()
        expect(cell.locator(".eqn-number")).to_be_visible()
        # The block does not grow a line for a number.
        assert b["block"]["bottom"] - b["math"]["bottom"] < 10, b


class TestShadow:
    @staticmethod
    def _edges(page: Page, sel: str) -> tuple[int, int]:
        """How much darker or lighter than the zone's middle its two edges are,
        with the math hidden so only the shadow is left."""
        zone = page.locator(f"{sel} > .hr-content-zone")
        zone.evaluate(
            "z => z.querySelector('mjx-container').style.visibility = 'hidden'"
        )
        img = Image.open(io.BytesIO(zone.screenshot())).convert("RGB")
        zone.evaluate("z => z.querySelector('mjx-container').style.visibility = ''")
        y = 3
        mid = img.getpixel((img.width // 2, y))

        def diff(x):
            return sum(abs(a - b) for a, b in zip(img.getpixel((x, y)), mid))

        return diff(0), diff(img.width - 1)

    @staticmethod
    def _scroll(page: Page, sel: str, where: str) -> None:
        page.locator(f"{sel} > .hr-content-zone").evaluate(
            "(z, w) => { z.scrollLeft = w === 'start' ? 0 : w === 'end' ? z.scrollWidth"
            " : (z.scrollWidth - z.clientWidth) / 2; }",
            where,
        )
        page.wait_for_timeout(100)

    @pytest.mark.parametrize("scheme", ["light", "dark"])
    def test_shadow_shows_on_each_side_where_the_equation_continues(
        self, page: Page, interactive_server: str, scheme: str
    ):
        page.emulate_media(color_scheme=scheme)
        _open(page, interactive_server, 375)
        self._scroll(page, "#eq-wide", "start")
        left, right = self._edges(page, "#eq-wide")
        assert left < 6 and right > 20, (left, right)
        self._scroll(page, "#eq-wide", "middle")
        left, right = self._edges(page, "#eq-wide")
        assert left > 20 and right > 20, (left, right)
        self._scroll(page, "#eq-wide", "end")
        left, right = self._edges(page, "#eq-wide")
        assert left > 20 and right < 6, (left, right)

    def test_no_shadow_on_an_equation_that_fits(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        left, right = self._edges(page, "#eq-shrink")
        assert left < 6 and right < 6, (left, right)

    def test_shadow_shows_on_a_focused_block(self, page: Page, interactive_server: str):
        _open(page, interactive_server, 375)
        page.locator("#eq-wide").focus()
        page.wait_for_timeout(400)
        self._scroll(page, "#eq-wide", "start")
        left, right = self._edges(page, "#eq-wide")
        assert left < 6 and right > 20, (left, right)


# For each row of a calc: the formula, the row's info cell and what it holds.
CELLS = """(sel) => [...document.querySelectorAll(sel + ' > .hr-content-zone > .step')].map((row) => {
  const zone = row.querySelector(':scope > .hr-content-zone > .statement > .paragraph > .hr-content-zone');
  const r = (e) => { const x = e.getBoundingClientRect();
    return {left: x.left, right: x.right, top: x.top, bottom: x.bottom}; };
  const info = row.querySelector(':scope > .hr-info-zone');
  const cell = info.querySelector(':scope > .hr-info');
  const mark = info.querySelector('.hr-collapse');
  const number = info.querySelector('.eqn-number p');
  return {math: r(zone.querySelector('mjx-math')), zone: r(zone), info: r(info), cell: r(cell),
          mark: mark ? r(mark) : null, number: number ? r(number) : null, row: r(row)};
})"""


class TestCalc:
    def test_marks_and_number_move_under_only_the_rows_that_do_not_fit(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        first, second, third = page.evaluate(CELLS, "#calc-two")
        for row in (first, second):
            # The row reaches into the number column.
            assert row["zone"]["right"] > row["info"]["left"] + 10, row
            # Its mark, and the calc's number on the first row, drop below it.
            assert row["mark"]["top"] >= row["math"]["bottom"] - 1, row
            # The cell starts where the row's formula ends and stays inside the
            # row. The first row's cell holds the number and the mark, so it can
            # be taller than the line that the row grows by.
            assert row["cell"]["bottom"] <= row["row"]["bottom"] + 1, row
        assert first["number"]["top"] >= first["math"]["bottom"] - 1, first
        # The last row fits beside its mark, which stays beside it.
        assert third["zone"]["right"] <= third["info"]["left"] + 1, third
        assert third["mark"]["top"] < third["math"]["bottom"], third

    @pytest.mark.parametrize(
        "width,calc,equation",
        [
            (375, "#calc-two", "#eq-under"),
            (1280, "#calc-two-desktop", "#eq-under-desktop"),
        ],
    )
    def test_moved_calc_number_sits_like_a_moved_equation_number(
        self, page: Page, interactive_server: str, width: int, calc: str, equation: str
    ):
        """Row 1's cell holds the calc's number and the row's mark. The number
        sits as far below the row's formula as a moved equation number sits
        below its equation, clear of the formula, and the mark is below it."""
        _open(page, interactive_server, width)
        m = page.evaluate(
            """([calc, eq]) => {
              const row = document.querySelector(calc + ' > .hr-content-zone > .step');
              const zone = row.querySelector(':scope > .hr-content-zone > .statement > .paragraph > .hr-content-zone');
              const z = zone.getBoundingClientRect();
              const number = row.querySelector(':scope > .hr-info-zone .eqn-number p').getBoundingClientRect();
              const mark = row.querySelector(':scope > .hr-info-zone .hr-collapse').getBoundingClientRect();
              const formulaEnd = z.bottom - parseFloat(getComputedStyle(zone).paddingBottom);
              const b = document.querySelector(eq);
              const c = b.querySelector('mjx-container');
              const n = b.querySelector(':scope > .hr-info-zone .eqn-number p').getBoundingClientRect();
              const equationEnd = c.getBoundingClientRect().bottom + parseFloat(getComputedStyle(c).marginBottom);
              return {moved: row.classList.contains('math-number-under'),
                      calcGap: (number.top + number.bottom) / 2 - formulaEnd,
                      equationGap: (n.top + n.bottom) / 2 - equationEnd,
                      numberTop: number.top, numberBottom: number.bottom,
                      formulaEnd, markTop: mark.top,
                      rowBottom: row.getBoundingClientRect().bottom, markBottom: mark.bottom}; }""",
            [calc, equation],
        )
        assert m["moved"], m
        assert abs(m["calcGap"] - m["equationGap"]) <= 1, m
        assert m["numberTop"] >= m["formulaEnd"] - 0.5, m
        assert m["markTop"] >= m["numberBottom"] - 0.5, m
        assert m["markBottom"] <= m["rowBottom"] + 0.5, m

    def test_moved_cell_has_the_spacing_of_a_moved_equation_number(
        self, page: Page, interactive_server: str
    ):
        """The cell starts where the row's formula ends and stays inside the
        row, and a moved mark sits as far below its row as a moved
        equation number sits below its equation (the approved mockup), measured
        to the middle of each, since they differ in height."""
        _open(page, interactive_server, 375)
        rows = page.evaluate(
            """() => [...document.querySelectorAll('#calc-two > .hr-content-zone > .step')]
              .filter((row) => row.classList.contains('math-number-under'))
              .map((row) => {
                const zone = row.querySelector(':scope > .hr-content-zone > .statement > .paragraph > .hr-content-zone');
                const z = zone.getBoundingClientRect();
                const cell = row.querySelector(':scope > .hr-info-zone > .hr-info').getBoundingClientRect();
                const mark = row.querySelector(':scope > .hr-info-zone .hr-collapse').getBoundingClientRect();
                const math = zone.querySelector('mjx-math').getBoundingClientRect();
                const number = row.querySelector(':scope > .hr-info-zone .eqn-number p');
                const end = z.bottom - parseFloat(getComputedStyle(zone).paddingBottom);
                return {formulaEnd: end, markGap: (mark.top + mark.bottom) / 2 - end,
                        numberGap: number ? number.getBoundingClientRect().top - end : null,
                        rowEnd: row.getBoundingClientRect().bottom, cellTop: cell.top, cellBottom: cell.bottom,
                        markBelowMath: mark.top - math.bottom}; })"""
        )
        assert len(rows) == 2, rows
        for row in rows:
            assert abs(row["cellTop"] - row["formulaEnd"]) <= 1, row
            assert row["cellBottom"] <= row["rowEnd"] + 1, row
        equation = page.evaluate(
            """() => { const b = document.querySelector('#eq-under');
              const c = b.querySelector('mjx-container');
              const n = b.querySelector(':scope > .hr-info-zone .eqn-number p').getBoundingClientRect();
              const end = c.getBoundingClientRect().bottom + parseFloat(getComputedStyle(c).marginBottom);
              return (n.top + n.bottom) / 2 - end; }"""
        )
        assert abs(rows[1]["markGap"] - equation) <= 1, (rows, equation)

    def test_open_reason_goes_below_the_moved_mark(
        self, page: Page, interactive_server: str
    ):
        """Opening a moved row's reason keeps its mark right under the formula,
        where the reader clicked it, and the reason opens below the mark."""
        _open(page, interactive_server, 375)
        row = page.locator("#calc-two > .hr-content-zone > .step").nth(1)
        mark = row.locator(":scope > .hr-info-zone .hr-collapse")
        measure = """(row) => {
          const zone = row.querySelector(':scope > .hr-content-zone > .statement > .paragraph > .hr-content-zone');
          const z = zone.getBoundingClientRect();
          const cell = row.querySelector(':scope > .hr-info-zone > .hr-info').getBoundingClientRect();
          const mark = row.querySelector(':scope > .hr-info-zone .hr-collapse').getBoundingClientRect();
          const reason = row.querySelector(':scope > .hr-content-zone > .subproof').getBoundingClientRect();
          return {formulaEnd: z.bottom - parseFloat(getComputedStyle(zone).paddingBottom),
                  cellTop: cell.top, cellBottom: cell.bottom, markTop: mark.top,
                  reasonTop: reason.top, reasonHeight: reason.height,
                  open: !row.classList.contains('hr-collapsed')}; }"""
        mark.scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        before = row.evaluate(measure)
        mark.click()
        page.wait_for_timeout(400)
        after = row.evaluate(measure)
        assert after["open"] and after["reasonHeight"] > 0, after
        assert abs(after["markTop"] - before["markTop"]) <= 1, (before, after)
        assert abs(after["cellTop"] - after["formulaEnd"]) <= 1, after
        assert after["reasonTop"] >= after["cellBottom"] - 1, after

    # The boxes painted with the focus wash, for one row of a calc.
    WASH = """(row) => {
      const wash = getComputedStyle(document.documentElement).getPropertyValue('--primary-50').trim();
      const probe = document.createElement('div');
      probe.style.backgroundColor = wash;
      document.body.append(probe);
      const color = getComputedStyle(probe).backgroundColor;
      probe.remove();
      const zone = row.querySelector(':scope > .hr-content-zone > .statement > .paragraph > .hr-content-zone');
      const parts = [row, ...row.querySelectorAll('*')].filter((e) => !e.closest('.subproof')
        && getComputedStyle(e).backgroundColor === color && e.getClientRects().length);
      const boxes = parts.map((e) => e.getBoundingClientRect());
      const info = row.querySelector(':scope > .hr-info-zone').getBoundingClientRect();
      const z = zone.getBoundingClientRect();
      const r = row.getBoundingClientRect();
      // Today a row is washed over its content and its info cell.
      const content = row.querySelector(':scope > .hr-content-zone').getBoundingClientRect();
      const left = content.width ? content.left : z.left;
      return {
        wash: {left: Math.min(...boxes.map((b) => b.left)), right: Math.max(...boxes.map((b) => b.right)),
               top: Math.min(...boxes.map((b) => b.top)), bottom: Math.max(...boxes.map((b) => b.bottom))},
        row: {left, right: info.right, top: r.top, bottom: r.bottom},
        // A washed box that is not around the formula but lies over its end
        // would hide the end of the formula.
        overFormula: parts.filter((e) => !e.contains(zone)).map((e) => e.getBoundingClientRect())
          .filter((b) => b.left < z.right && b.right > z.left && b.top < z.bottom && b.bottom > z.top).length,
      };
    }"""

    @pytest.mark.parametrize("nth", [1, 2])
    def test_focus_wash_covers_the_row_as_today(
        self, page: Page, interactive_server: str, nth: int
    ):
        """Row 2 of the calc has moved its mark, row 3 has not: both are washed
        over the whole row and its info cell, and nothing washed hides the end
        of the formula."""
        _open(page, interactive_server, 375)
        row = page.locator("#calc-two > .hr-content-zone > .step").nth(nth)
        row.scroll_into_view_if_needed()
        row.focus()
        page.wait_for_timeout(300)
        m = row.evaluate(self.WASH)
        for side in ("left", "right", "top", "bottom"):
            assert abs(m["wash"][side] - m["row"][side]) <= 1, (side, m)
        assert m["overFormula"] == 0, m

    def test_calc_marks_stay_beside_on_a_wide_screen(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 1280)
        for row in page.evaluate(CELLS, "#calc-two"):
            assert row["zone"]["right"] <= row["info"]["left"] + 1, row
            assert row["mark"]["top"] < row["math"]["bottom"], row

    def test_rows_that_do_not_fit_after_the_move_shrink_and_scroll(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        rows = page.evaluate(ROWS, "#calc-two")
        assert all(r["scale"] == pytest.approx(FLOOR, abs=0.005) for r in rows), rows
        assert rows[0]["overflow"] > 0 and rows[1]["overflow"] > 0, rows
        assert rows[2]["overflow"] <= 0, rows

    def test_calc_shrinks_as_a_whole(self, page: Page, interactive_server: str):
        _open(page, interactive_server, 375)
        rows = page.evaluate(ROWS, "#calc-fit")
        assert len(rows) == 2
        assert rows[0]["scale"] == pytest.approx(rows[1]["scale"], abs=0.002), rows
        assert FLOOR - 0.005 <= rows[0]["scale"] < 0.995, rows
        assert all(r["overflow"] <= 0 for r in rows), rows

    def test_wide_calc_row_stops_at_the_floor_and_scrolls(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        wide, short = page.evaluate(ROWS, "#calc-wide")
        assert wide["scale"] == pytest.approx(FLOOR, abs=0.005), wide
        assert short["scale"] == pytest.approx(FLOOR, abs=0.005), short
        assert wide["overflow"] > 0 and wide["scrolls"] > 0, wide
        assert wide["tabindex"] == "0"
        assert short["overflow"] <= 0 and short["tabindex"] is None, short

    def test_calc_keeps_its_size_when_it_fits(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 1280)
        for r in page.evaluate(ROWS, "#calc-fit"):
            assert r["scale"] == pytest.approx(1, abs=0.005), r

    def test_pinned_calc_row_stays_left_of_the_unpin_icon(
        self, page: Page, interactive_server: str
    ):
        """rsm-12c: the first row of a pinned calc ran under the unpin icon."""
        _open(page, interactive_server, 1400)
        page.evaluate("() => localStorage.clear()")
        page.evaluate(
            "async () => { const t = await import('/static/tooltips.js');"
            " t.pinTarget('#calc-wide'); }"
        )
        pin = page.locator('.rail-pinned-body > [data-pin-target="#calc-wide"]')
        expect(pin).to_have_count(1)
        page.evaluate(SETTLED)
        page.wait_for_timeout(300)
        m = pin.evaluate(
            """p => {
              const zone = p.querySelector('.step .statement > .paragraph > .hr-content-zone');
              const icon = p.querySelector('.pin-unpin').getBoundingClientRect();
              const panel = p.closest('.rail-pinned-body').getBoundingClientRect();
              const z = zone.getBoundingClientRect();
              return {zoneRight: z.right, iconLeft: icon.left, panelRight: panel.right,
                      overflow: zone.scrollWidth - zone.clientWidth};
            }"""
        )
        assert m["zoneRight"] <= m["iconLeft"] + 1, m
        assert m["zoneRight"] <= m["panelRight"] + 1, m
        assert m["overflow"] > 0, m


class TestRemeasure:
    def test_no_loop_after_resizing(self, page: Page, interactive_server: str):
        _open(page, interactive_server, 1280)
        page.evaluate(
            """() => {
              window.__mathMutations = 0;
              window.__roErrors = 0;
              addEventListener('error', (e) => { if (/ResizeObserver/.test(e.message)) window.__roErrors++; });
              new MutationObserver((list) => { window.__mathMutations += list.length; })
                .observe(document.querySelector('.manuscript'), {
                  subtree: true, attributes: true, attributeFilter: ['class', 'style', 'tabindex'] });
            }"""
        )
        for width in (375, 700, 375, 1280, 375):
            page.set_viewport_size({"width": width, "height": 900})
            page.wait_for_timeout(150)
        page.wait_for_timeout(600)
        page.evaluate("() => { window.__mathMutations = 0; }")
        page.wait_for_timeout(1000)
        assert page.evaluate("() => window.__mathMutations") == 0
        assert page.evaluate("() => window.__roErrors") == 0
        assert _under(_block(page, "#eq-under"))

    def test_layout_is_final_before_the_page_is_shown(
        self, page: Page, interactive_server: str
    ):
        page.add_init_script(
            """(() => {
              window.__lastMathChange = 0; window.__revealedAt = 0;
              // The page is shown after 3 s even if its layout has not settled, and a
              // slow machine can reach that limit (rsm-ziuc). That timer never starts
              // here, so the page is shown only when onload.js calls __rsmReveal.
              window.__droppedTimers = 0;
              const start = window.setTimeout.bind(window);
              window.setTimeout = (fn, ms, ...args) => {
                if (ms !== 3000) return start(fn, ms, ...args);
                window.__droppedTimers++;
                return 0;
              };
              new MutationObserver((list) => {
                for (const m of list) {
                  const t = m.target;
                  if (t === document.documentElement) {
                    const loading = t.classList.contains('rsm-loading');
                    if (loading) window.__wasLoading = true;
                    else if (window.__wasLoading && !window.__revealedAt)
                      window.__revealedAt = performance.now();
                  } else if (t.matches && t.matches('.mathblock, .calc')) {
                    window.__lastMathChange = performance.now();
                  }
                }
              // The init script runs before <html> exists, so it watches the document.
              }).observe(document, {
                subtree: true, attributes: true, attributeFilter: ['class', 'style'] });
            })();"""
        )
        page.set_viewport_size({"width": 375, "height": 900})
        page.goto(f"{interactive_server}/responsive-math.html")
        # The wait runs in the page because pyproject.toml reruns every test that
        # fails with Playwright's own error for a wait that is too long. A page
        # that never settles must not pass on a rerun.
        shown = page.evaluate(
            """async () => {
              const end = performance.now() + 15000;
              while (!window.__rsmShown && performance.now() < end)
                await new Promise(r => setTimeout(r, 50));
              return window.__rsmShown === true;
            }"""
        )
        dropped = page.evaluate("() => window.__droppedTimers")
        assert dropped == 1, "the 3-second timer was not found"
        assert shown, "the page never settled"
        page.evaluate(SETTLED)
        page.wait_for_timeout(500)
        t = page.evaluate("() => [window.__lastMathChange, window.__revealedAt]")
        assert t[0] > 0, "nothing was measured"
        assert t[1] > 0, "the page was never hidden"
        assert t[0] <= t[1], t

    def test_measuring_again_changes_nothing(self, page: Page, interactive_server: str):
        # A width is not exactly proportional to the scale, so a scale computed
        # from the width at another scale can differ in its last digits. At some
        # screen widths the page then changed size on every frame (rsm-ziuc).
        # Those widths depend on the fonts, so this test tries many.
        _open(page, interactive_server, 340)
        bad = []
        kinds = set()
        for width in range(340, 460):
            page.set_viewport_size({"width": width, "height": 900})
            for b in page.evaluate(REFRESH_AND_CHECK):
                if b["scales"][-1] < 1:
                    kinds.add(b["kind"])
                if len(set(b["scales"])) > 1:
                    bad.append((width, b["id"], "changes", b["scales"]))
                elif b["scales"][-1] > FLOOR and b["overflow"] > 0:
                    bad.append((width, b["id"], "overflows", b))
                elif b["scales"][-1] < 1 and b["overflowAtFullSize"] <= 0:
                    bad.append((width, b["id"], "fits at scale 1", b))
        assert kinds == {"mathblock", "calc"}
        assert not bad, (len(bad), bad[:10])

    def test_a_formula_a_fraction_too_wide_shrinks(
        self, page: Page, interactive_server: str
    ):
        # A room that is a fraction of a pixel too narrow (rsm-t8ak). Whether the
        # browser reports an overflow depends on the fraction and the fonts, so
        # this test tries many fractions and three formulas.
        page.emulate_media(reduced_motion="reduce")
        seen = []
        for sel in ("#eq-under", "#calc-fit", "#n20"):
            _open(page, interactive_server, 460)
            page.wait_for_selector(f"{sel} mjx-container", state="attached")
            page.evaluate(SETTLED)
            seen += [(sel, r) for r in page.evaluate(NARROW_BY_FRACTIONS, sel)]
        assert any(r["over"] > 0 for _, r in seen), "no room was too narrow"
        bad = [
            (sel, r)
            for sel, r in seen
            if len(set(r["scales"])) > 1
            or r["overflow"] > 0
            or (r["over"] <= 0 and r["scales"][-1] != 1)
            or (0 < r["excess"] <= 0.5 and r["scales"][-1] < 0.995)
        ]
        assert not bad, (len(bad), bad[:5])

    @pytest.mark.parametrize("sel", ["#eq-thm", "#calc-fit"])
    def test_a_small_change_of_scale_does_not_start_a_loop(
        self, page: Page, interactive_server: str, sel: str
    ):
        _open(page, interactive_server, 340)
        # The scales after one measurement are computed from scale 1, and the
        # second measurement is the one that could change them. At a width where
        # it would, the old page could keep changing forever.
        changes = []
        for width in range(340, 400):
            page.set_viewport_size({"width": width, "height": 900})
            scale = page.evaluate(
                """async (sel) => { const ms = await import('/static/mathscroll.js');
                  const b = document.querySelector(sel);
                  b.style.removeProperty('--math-fit');
                  ms.refresh(document);
                  return parseFloat(b.style.getPropertyValue('--math-fit')) || 1; }""",
                sel,
            )
            if scale <= FLOOR or scale >= 1:
                continue
            changes.append(
                page.evaluate(
                    """async (sel) => { const b = document.querySelector(sel);
                      const frame = () => new Promise(r => requestAnimationFrame(() => setTimeout(r, 0)));
                      for (let i = 0; i < 6; i++) await frame();
                      let n = 0;
                      const mo = new MutationObserver((list) => { n += list.length; });
                      mo.observe(b, { attributes: true, attributeFilter: ['class', 'style'] });
                      for (let i = 0; i < 12; i++) await frame();
                      mo.disconnect();
                      return n; }""",
                    sel,
                )
            )
        assert changes, "no width made it shrink"
        assert sum(changes) == 0, changes

    def test_the_scale_follows_the_screen_width_both_ways(
        self, page: Page, interactive_server: str
    ):
        # A scale that is nearly right is kept, so the scale at one width can
        # depend on the width before, but only by the tolerance.
        def scales() -> dict:
            # One frame for the resize and one for the measurement after it.
            page.wait_for_timeout(200)
            page.evaluate(SETTLED)
            return {b["id"]: b["scales"][-1] for b in page.evaluate(REFRESH_AND_CHECK)}

        widths = (345, 350, 360, 375, 390, 412)
        fresh = {}
        for width in widths:
            _open(page, interactive_server, width)
            fresh[width] = scales()
        _open(page, interactive_server, widths[0])
        for width in (*widths, *reversed(widths), 1280, 375):
            page.set_viewport_size({"width": width, "height": 900})
            now = scales()
            if width not in fresh:
                continue
            for name, scale in fresh[width].items():
                assert now[name] == pytest.approx(scale, abs=0.004), (width, name)
                assert (now[name] == 1) == (scale == 1), (width, name)

    def test_remeasures_after_the_text_size_changes(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        assert _under(_block(page, "#eq-under"))
        page.evaluate(
            "() => document.documentElement.setAttribute('data-reading-size', '1')"
        )
        page.wait_for_function(
            """() => { const b = document.querySelector('#eq-under');
              const n = b.querySelector('.eqn-number p').getBoundingClientRect();
              const m = b.querySelector('mjx-math').getBoundingClientRect();
              return n.left >= m.right - 1; }""",
            timeout=3_000,
        )
        page.evaluate(
            "() => document.documentElement.setAttribute('data-reading-size', '4')"
        )
        page.evaluate(SETTLED)
        page.wait_for_timeout(300)
        b = _block(page, "#eq-under")
        assert _under(b), b
        assert b["scale"] < 0.995, b

    def test_remeasures_after_a_notation_rebind(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        page.evaluate("() => localStorage.clear()")
        b = _block(page, "#eq-notation")
        assert _beside(b) and b["scale"] == pytest.approx(1, abs=0.005), b
        long = " + ".join(f"a_{{{i}}}" for i in range(1, 25))
        page.evaluate(
            "async (v) => { const n = await import('/static/notation.js');"
            " n.setMacro('\\\\tail', v); await window.rsm.mathIdle(); }",
            long,
        )
        page.evaluate(SETTLED)
        page.wait_for_timeout(300)
        b = _block(page, "#eq-notation")
        assert _under(b), b
        assert b["scale"] == pytest.approx(FLOOR, abs=0.005), b
        page.evaluate(
            "async () => { const n = await import('/static/notation.js');"
            " n.setMacro('\\\\tail', 'a_{0}'); await window.rsm.mathIdle(); }"
        )
        page.evaluate(SETTLED)
        page.wait_for_timeout(300)
        b = _block(page, "#eq-notation")
        assert _beside(b) and b["scale"] == pytest.approx(1, abs=0.005), b
        page.evaluate("() => localStorage.clear()")

    @staticmethod
    def _tooltip(page: Page, href: str) -> dict:
        ref = page.locator(f'.manuscript a.reference[href="{href}"]').first
        ref.scroll_into_view_if_needed()
        ref.hover()
        math = page.locator(".tooltipster-base .mathblock mjx-math").last
        expect(math).to_be_visible(timeout=3_000)
        page.evaluate(SETTLED)
        page.wait_for_timeout(200)
        return math.evaluate(
            """m => { const box = m.closest('.tooltipster-base').querySelector('.tooltipster-box');
              const zone = m.closest('.hr-content-zone');
              const r = box.getBoundingClientRect();
              return {scale: parseFloat(getComputedStyle(m).fontSize)
                        / parseFloat(getComputedStyle(m.parentElement).fontSize),
                      left: r.left, right: r.right, width: r.width,
                      overflow: zone.scrollWidth - zone.clientWidth}; }"""
        )

    def test_equation_in_a_tooltip_shrinks_within_the_screen(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        t = self._tooltip(page, "#eq-wide")
        assert t["left"] >= -1 and t["right"] <= 376, t
        assert t["scale"] == pytest.approx(FLOOR, abs=0.005), t
        assert t["overflow"] > 0, t

    def test_tooltip_keeps_its_max_width_for_a_wide_equation(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 1280)
        t = self._tooltip(page, "#eq-wide")
        assert t["width"] <= 501, t
        assert t["scale"] < 0.995, t


class TestStateOnly:
    # Layout lives in CSS: mathscroll.js may set classes and the unitless
    # --math-fit, never a measured length for CSS to place things with.
    PX_PROPERTIES = """() => [...document.querySelectorAll('.mathblock, .calc, .calc .step, .hr-content-zone')]
      .flatMap((el) => [...el.style].filter((p) => p.startsWith('--')
        && /px/.test(el.style.getPropertyValue(p))).map((p) => p + ' on ' + el.className))"""

    def test_no_measured_length_in_a_custom_property(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        assert _under(_block(page, "#eq-under"))
        assert page.evaluate(self.PX_PROPERTIES) == []

    def test_number_column_reach_comes_from_css(
        self, page: Page, interactive_server: str
    ):
        """The content zone of a moved equation reaches to the end of the
        number column, which CSS gives, without a width from JS."""
        _open(page, interactive_server, 375)
        b = page.evaluate(
            """() => { const b = document.querySelector('#eq-under');
              const z = b.querySelector(':scope > .hr-content-zone').getBoundingClientRect();
              const i = b.querySelector(':scope > .hr-info-zone').getBoundingClientRect();
              return {zoneRight: z.right, infoRight: i.right,
                      props: [...b.style].filter((p) => p.startsWith('--'))}; }"""
        )
        assert abs(b["zoneRight"] - b["infoRight"]) <= 1, b
        assert "--math-number-width" not in b["props"], b


class TestPrint:
    def test_print_shrinks_to_fit_with_no_floor(
        self, page: Page, interactive_server: str
    ):
        _open(page, interactive_server, 375)
        page.emulate_media(media="print")
        page.wait_for_timeout(300)
        wide = _block(page, "#eq-wide")
        assert wide["scale"] < FLOOR - 0.01, wide
        assert wide["overflow"] <= 0, wide
        assert _under(wide), wide
        page.emulate_media(media="screen")
        page.wait_for_timeout(300)
        wide = _block(page, "#eq-wide")
        assert wide["scale"] == pytest.approx(FLOOR, abs=0.005), wide
