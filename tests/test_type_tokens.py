"""Font sizes in braiid.css use the BRAIID type tokens (rsm-yyak).

Leo's decision of 2026-12-02: every literal font size that equals a type token
uses the token. A size with no matching token stays until Leo decides it.
"""

import re
from pathlib import Path

CSS = (Path(__file__).parent.parent / "braiid" / "braiid.css").read_text()


def _root_tokens() -> dict[str, str]:
    out: dict[str, str] = {}
    for block in re.finditer(r"^:root\s*\{(.*?)^\}", CSS, re.S | re.M):
        for m in re.finditer(r"(--[\w-]+)\s*:\s*([^;]+);", block.group(1)):
            out[m.group(1)] = m.group(2).strip()
    return out


def _literal_font_sizes() -> list[str]:
    body = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    return re.findall(r"(?<![\w-])font-size\s*:\s*([^;}]+)", body)


def test_text_small_is_a_token():
    assert _root_tokens()["--text-small"] == "0.875rem"


def test_no_literal_text_small():
    assert [v for v in _literal_font_sizes() if v.strip() == "0.875rem"] == []


def test_letter_spacing_is_a_token():
    assert _root_tokens()["--letter-spacing-wide"] == "0.04em"


def test_no_literal_letter_spacing_of_the_token_value():
    body = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    values = re.findall(r"(?<![\w-])letter-spacing\s*:\s*([^;}]+)", body)
    assert [v for v in values if v.strip() == "0.04em"] == []
