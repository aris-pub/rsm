"""LaTeX accents and text commands in :references: entries (bead rsm-rble)."""

import logging

import pytest

import rsm
from rsm.tsparser import decode_bib_latex

ACCENTS = [
    ("\\'a", "á"),
    ('\\"o', "ö"),
    ("\\H o", "ő"),
    ("\\`e", "è"),
    ("\\^u", "û"),
    ("\\~n", "ñ"),
    ("\\c c", "ç"),
    ("\\v s", "š"),
]


@pytest.mark.parametrize("tex, want", ACCENTS)
def test_accent_without_braces(tex, want):
    assert decode_bib_latex(f"x{tex}y") == f"x{want}y"


@pytest.mark.parametrize("tex, want", ACCENTS)
def test_accent_in_braces(tex, want):
    assert decode_bib_latex(f"x{{{tex}}}y") == f"x{want}y"


@pytest.mark.parametrize(
    "tex, want",
    [
        ("\\'{a}", "á"),
        ('\\"{o}', "ö"),
        ("\\H{o}", "ő"),
        ("\\`{e}", "è"),
        ("\\^{u}", "û"),
        ("\\~{n}", "ñ"),
        ("\\c{c}", "ç"),
        ("\\v{s}", "š"),
    ],
)
def test_accent_with_argument_in_braces(tex, want):
    assert decode_bib_latex(f"x{tex}y") == f"x{want}y"


def test_sharp_s():
    assert decode_bib_latex("Stra\\ss e") == "Straße"
    assert decode_bib_latex("Stra{\\ss}e") == "Straße"


def test_accent_on_dotless_i():
    assert decode_bib_latex("Mart\\'{\\i}nez") == "Martínez"
    assert decode_bib_latex("Mart{\\'\\i}nez") == "Martínez"


def test_letters_and_escaped_characters():
    assert decode_bib_latex("{\\O}stergaard and {\\L}ukasiewicz") == (
        "Østergaard and Łukasiewicz"
    )
    assert decode_bib_latex("Smith \\& Jones, 50\\% off, a\\_b") == (
        "Smith & Jones, 50% off, a_b"
    )


def test_braces_that_protect_case_are_removed():
    assert decode_bib_latex("The {DNA} of {B}ayesian methods") == (
        "The DNA of Bayesian methods"
    )


def test_font_commands_keep_their_text():
    assert decode_bib_latex("On \\emph{graphs} and {\\em trees}") == (
        "On graphs and trees"
    )


def test_unknown_commands_and_math_are_kept():
    assert decode_bib_latex("\\foo bar") == "\\foo bar"
    assert decode_bib_latex("Bounds on $\\lambda_1$ and $\\'a$") == (
        "Bounds on $\\lambda_1$ and $\\'a$"
    )


def test_references_entry_renders_decoded(caplog):
    src = (
        "# T\n\nSee :cite:t::.\n\n:references:\n"
        "@article{t,\n"
        "  author={Tur\\'an, P. and G{\\\"o}del, K. and Erd\\H{o}s, P.},\n"
        "  title={On the {DNA} of Erd{\\H o}s graphs},\n"
        "  journal={Matematikai {\\'e}s Fizikai Lapok},\n"
        "  year={1941},\n"
        "  doi={10.1000/a_b}\n"
        "}\n::\n"
    )
    caplog.set_level(logging.WARNING, logger="RSM")
    html = rsm.render(src, handrails=False, source_offsets=False)
    assert (
        '<div class="bib-who">Turán, P. and Gödel, K. and Erdős, P. (1941)</div>'
        in html
    )
    assert '<div class="bib-title">On the DNA of Erdős graphs</div>' in html
    assert "Matematikai és Fizikai Lapok" in html
    assert 'href="https://doi.org/10.1000/a_b"' in html
    assert "\\" not in html.split('class="bibliography"')[1].split("</ol>")[0]


def test_tilde_and_dashes():
    assert decode_bib_latex("D.~E. Knuth") == "D. E. Knuth"
    assert decode_bib_latex("pages 1--10") == "pages 1–10"
    assert decode_bib_latex("A---B") == "A—B"
    assert decode_bib_latex("Ma\\~nana") == "Mañana"


def test_tilde_and_dashes_in_math_are_kept():
    assert decode_bib_latex("$a~b--c$") == "$a~b--c$"


def test_doi_and_url_keep_tilde_and_dashes():
    src = (
        "# T\n\nSee :cite:t::.\n\n:references:\n"
        "@misc{t,\n"
        "  title={T},\n"
        "  year={2000},\n"
        "  url={https://example.org/~me/a--b}\n"
        "}\n::\n"
    )
    html = rsm.render(src, handrails=False, source_offsets=False)
    assert 'href="https://example.org/~me/a--b"' in html


def test_field_text_is_escaped_in_the_card():
    src = (
        "# T\n\nSee :cite:t::.\n\n:references:\n"
        "@article{t,\n"
        "  author={Smith \\& Jones},\n"
        "  title={Why <b> \\& <i> are tags},\n"
        "  journal={A & B},\n"
        "  year={2000},\n"
        "  doi={10.1000/x}\n"
        "}\n::\n"
    )
    html = rsm.render(src, handrails=False, source_offsets=False)
    assert '<div class="bib-who">Smith &amp; Jones (2000)</div>' in html
    assert '<div class="bib-title">Why &lt;b&gt; &amp; &lt;i&gt; are tags</div>' in html
    assert "A &amp; B" in html
    assert "<b>" not in html
