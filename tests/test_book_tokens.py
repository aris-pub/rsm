"""Tokens of Book, the second design system (rsm-orhf).

Every value in Book's own rules is a token. Each :accent: has a Book ramp,
and Book's red is its oxblood, which is also its default accent. The accent
colours keep text readable in both themes.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
CSS = (ROOT / "rsm_book" / "book.css").read_text()
SECTION = CSS[CSS.index("   Book components") :]
ACCENTS = ("blue", "purple", "red", "green", "yellow", "orange", "pink", "gray")
STEPS = ("50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950")


def _no_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _block(selector: str) -> dict[str, str]:
    match = re.search(rf"^{re.escape(selector)} \{{(.*?)^\}}", CSS, re.S | re.M)
    assert match, selector
    return dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", match.group(1)))


def _primitives() -> dict[str, str]:
    out: dict[str, str] = {}
    for block in re.finditer(r"^:root\s*\{(.*?)^\}", CSS, re.S | re.M):
        out.update(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", block.group(1)))
    return out


def _hex(token: str, theme: str) -> str:
    value = _primitives()[token]
    light, dark = re.fullmatch(r"light-dark\((#\w+),\s*(#\w+)\)", value).groups()
    return light if theme == "light" else dark


def _luminance(hexc: str) -> float:
    def lin(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hexc[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _mix(a: str, b: str, share: float) -> str:
    pa = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(
        f"{round(x * share + y * (1 - share)):02X}" for x, y in zip(pa, pb, strict=True)
    )


def _ramp_of(accent: str) -> str:
    return "oxblood" if accent == "red" else f"book-{accent}"


def test_default_accent_is_oxblood():
    root = _primitives()
    for step in STEPS:
        assert root[f"--primary-{step}"] == f"var(--oxblood-{step})"


@pytest.mark.parametrize("accent", ACCENTS)
def test_each_accent_has_a_book_ramp(accent):
    block = _block(f'[data-accent="{accent}"]')
    ramp = _ramp_of(accent)
    for step in STEPS:
        assert block[f"--primary-{step}"] == f"var(--{ramp}-{step})", step
        assert f"--{ramp}-{step}" in _primitives()


@pytest.mark.parametrize("accent", ACCENTS)
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_accent_text_is_readable(accent, theme):
    """Links (700), labels (800), the citation plate's numeral (800 on a 12%
    tint) and the footnote numeral (page on 700) clear 4.5:1."""
    ramp = _ramp_of(accent)
    page = _hex("--gray-0", theme)
    c700 = _hex(f"--{ramp}-700", theme)
    c800 = _hex(f"--{ramp}-800", theme)
    assert _contrast(c700, page) >= 4.5
    assert _contrast(c800, page) >= 4.5
    assert _contrast(c800, _mix(c700, page, 0.12)) >= 4.5
    assert _contrast(page, c700) >= 4.5


def test_accent_derived_tokens_are_on_the_carrier():
    """A token that reads an accent colour must be declared where data-accent
    is, or it keeps the default accent on a page with another one."""
    for block in re.finditer(r"^:root\s*\{(.*?)^\}", CSS, re.S | re.M):
        for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", block.group(1)):
            if name.startswith("--primary-"):
                continue
            assert "--primary-" not in value, name


def _rule_declarations(css: str) -> list[str]:
    body = _no_comments(css)
    decls = re.findall(r"(?<![\w-])([a-z][a-z-]*)\s*:\s*([^;{}]+);", body)
    return [f"{prop}: {value.strip()}" for prop, value in decls]


def test_book_rules_use_tokens_for_every_value():
    """Lengths, colours, times and angles in Book's own rules are tokens.
    Custom property declarations hold the values."""
    literal = re.compile(
        r"(?<![\w.-])-?\d*\.?\d+(px|rem|em|ch|vh|vw|s|ms|deg)\b|#[0-9a-fA-F]{3,8}\b|rgba?\("
    )
    bad = [d for d in _rule_declarations(SECTION) if literal.search(d)]
    assert bad == []


def test_book_font_sizes_and_spacing_are_tokens():
    decls = _rule_declarations(SECTION)
    sizes = [d for d in decls if d.startswith("font-size:") and "var(" not in d]
    spacing = [d for d in decls if d.startswith("letter-spacing:") and "var(--letter-spacing-" not in d]
    leading = [
        d for d in decls if d.startswith("line-height:") and "var(" not in d and d != "line-height: 1"
    ]
    assert sizes == []
    assert spacing == []
    assert leading == []


def test_book_unit_is_one_line_of_text():
    tokens = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", SECTION))
    assert tokens["--line"] == "calc(var(--text-size) * var(--body-line-height))"
    readme = (ROOT / "rsm_book" / "TOKENS.md").read_text()
    assert "--line" in readme and "one line" in readme


def test_reading_tokens_stay_in_the_base_layer():
    """The Reading panel sets the text size, leading, width and typeface on
    :root in the base layer. Book's section is unlayered, so it must not set
    these tokens on :root, or the panel would stop working."""
    tokens = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", SECTION))
    for name in ("--font-size", "--body-line-height", "--content-max-width", "--font-body", "--font-heading"):
        assert name not in tokens, name
