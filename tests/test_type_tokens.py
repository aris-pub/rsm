"""Font sizes in braiid.css use the BRAIID type tokens (rsm-yyak).

Leo's decision of 2026-12-02: every literal font size that equals a type token
uses the token. A size with no matching token stays until Leo decides it.
Book's stylesheet started as a copy of braiid.css and keeps the same rule.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SHEETS = {
    "braiid": (ROOT / "braiid" / "braiid.css").read_text(),
    "book": (ROOT / "rsm_book" / "book.css").read_text(),
}
CSS = SHEETS["braiid"]


def _root_tokens() -> dict[str, str]:
    out: dict[str, str] = {}
    for block in re.finditer(r"^:root\s*\{(.*?)^\}", CSS, re.S | re.M):
        for m in re.finditer(r"(--[\w-]+)\s*:\s*([^;]+);", block.group(1)):
            out[m.group(1)] = m.group(2).strip()
    return out


def _literal_font_sizes(css: str = CSS) -> list[str]:
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return re.findall(r"(?<![\w-])font-size\s*:\s*([^;}]+)", body)


def test_text_small_is_a_token():
    assert _root_tokens()["--text-small"] == "0.875rem"


@pytest.mark.parametrize("sheet", SHEETS)
def test_no_literal_text_small(sheet):
    assert [v for v in _literal_font_sizes(SHEETS[sheet]) if v.strip() == "0.875rem"] == []


def test_letter_spacing_is_a_token():
    tokens = _root_tokens()
    assert tokens["--letter-spacing-wide"] == "0.04em"
    assert tokens["--letter-spacing-wider"] == "0.08em"


@pytest.mark.parametrize("sheet", SHEETS)
def test_no_literal_letter_spacing(sheet):
    body = re.sub(r"/\*.*?\*/", "", SHEETS[sheet], flags=re.S)
    values = re.findall(r"(?<![\w-])letter-spacing\s*:\s*([^;}]+)", body)
    assert values
    assert [v for v in values if not v.strip().startswith("var(--letter-spacing-")] == []


# Leo's decision of 2026-12-02 (A): a UI scale in rem, sizes relative to the
# text in em, and a scale for the author size classes.
SIZE_TOKENS = {
    "--text-xs": "0.75rem",
    "--text-sm": "0.8125rem",
    "--text-small": "0.875rem",
    "--text-md": "0.9375rem",
    "--text-base": "1rem",
    "--text-rel-xs": "0.7em",
    "--text-rel-num": "0.78em",
    "--text-rel-sm": "0.85em",
    "--text-rel-md": "0.92em",
    "--text-rel-lg": "1.1em",
    "--reading-preview-1": "0.75rem",
    "--reading-preview-2": "0.9375rem",
    "--reading-preview-3": "1.125rem",
    "--reading-preview-4": "1.375rem",
    "--size-tiny": "0.5rem",
    "--size-smallest": "0.7rem",
    "--size-smaller": "0.8rem",
    "--size-small": "0.9rem",
    "--size-normal": "1rem",
    "--size-large": "1.2rem",
    "--size-larger": "1.44rem",
    "--size-largest": "1.7281rem",
    "--size-huge": "2.0741rem",
    "--size-huger": "2.488rem",
}



def test_size_tokens():
    tokens = _root_tokens()
    assert {k: tokens.get(k) for k in SIZE_TOKENS} == SIZE_TOKENS


@pytest.mark.parametrize("sheet", SHEETS)
def test_no_literal_font_sizes(sheet):
    body = re.sub(r"/\*.*?\*/", "", SHEETS[sheet], flags=re.S)
    literals = [v.strip() for v in _literal_font_sizes(SHEETS[sheet]) if "var(" not in v]
    # Sizes inside the font shorthand.
    literals += re.findall(
        r"(?<![\w-])font\s*:\s*[^;]*?\s(\d*\.?\d+(?:rem|em|px))\s*/", body
    )
    assert literals == []
