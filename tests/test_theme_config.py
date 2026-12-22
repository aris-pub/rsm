"""The :theme: config key and the --theme build option pick the design system
of the HTML page: BRAIID (the default) or Book (rsm-orhf).

The translator writes the choice on the body as data-theme, the build copies it
to the html element as it does data-accent, and the build loads the stylesheet
of that design system only.
"""

import logging
import re
from pathlib import Path

import pytest

import rsm
from rsm import cli
from rsm.transformer import RSMTransformerError
from rsm.tsparser import TSParser

ROOT = Path(__file__).parent.parent


def _config(body: str) -> str:
    return f"# T\n\n:config: {{\n{body}}}\n::\n\n## One\n\nText.\n"


def _body_tag(html: str) -> str:
    match = re.search(r"<body[^>]*>", html)
    assert match, html[:400]
    return match.group(0)


def _main_tag(html: str) -> str:
    match = re.search(r'<main class="manuscriptwrapper"[^>]*>', html)
    assert match, html[:400]
    return match.group(0)


def _html_tag(html: str) -> str:
    match = re.search(r"<html[^>]*>", html)
    assert match, html[:400]
    return match.group(0)


def test_theme_key_parses():
    tree = TSParser().parse(_config("  :theme: book\n"))
    assert tree.theme == "book"


def test_theme_key_default_is_unset():
    tree = TSParser().parse("# T\n\nText.\n")
    assert tree.theme is None


def test_theme_key_writes_data_theme_on_the_body():
    html = rsm.render(_config("  :theme: book\n"), handrails=True)
    assert 'data-theme="book"' in _body_tag(html)


def test_no_theme_key_writes_no_data_theme():
    html = rsm.render("# T\n\nText.\n", handrails=True)
    assert "data-theme" not in _body_tag(html)


def test_no_accent_key_writes_no_data_accent():
    """Each design system keeps its own default accent in its stylesheet, so
    the page carries data-accent only when the document sets one."""
    html = rsm.render("# T\n\nText.\n", handrails=True)
    assert "data-accent" not in _main_tag(html)


def test_accent_key_still_writes_data_accent():
    html = rsm.render(_config("  :accent: blue\n"), handrails=True)
    assert 'data-accent="blue"' in _main_tag(html)


def test_bad_theme_is_logged_and_default_used(caplog):
    tree = TSParser().parse(_config("  :theme: paper\n"))
    assert tree.theme is None
    errors = [
        r.getMessage()
        for r in caplog.records
        if r.levelno == logging.ERROR and "Invalid value for :theme:" in r.getMessage()
    ]
    assert len(errors) == 1, caplog.text
    assert "paper" in errors[0] and "braiid, book" in errors[0]


def test_bad_theme_fails_under_strict():
    with pytest.raises(RSMTransformerError, match="theme"):
        rsm.build(source=_config("  :theme: paper\n"), strict=True, lint=False, sidebar=False)


def test_build_with_book_html_tag_and_stylesheet(tmp_path):
    html = rsm.build(
        source=_config("  :theme: book\n"),
        write_output=True,
        output_dir=str(tmp_path),
        lint=False, sidebar=False,
    )
    assert 'data-theme="book"' in _html_tag(html)
    assert 'href="static/book.css"' in html
    assert "braiid.css" not in html
    assert (tmp_path / "static" / "book.css").exists()
    assert not (tmp_path / "static" / "braiid.css").exists()


def test_build_without_theme_loads_braiid(tmp_path):
    html = rsm.build(
        source="# T\n\nText.\n",
        write_output=True,
        output_dir=str(tmp_path),
        lint=False, sidebar=False,
    )
    assert "data-theme" not in _html_tag(html)
    assert 'href="static/braiid.css"' in html
    assert "book.css" not in html
    assert (tmp_path / "static" / "braiid.css").exists()
    assert not (tmp_path / "static" / "book.css").exists()


def _font_links(html: str) -> list[str]:
    return re.findall(r'<link rel="preload" as="style" href="([^"]*)" data-rsm-fonts', html)


@pytest.mark.parametrize(
    "theme,family,other", [("book", "Newsreader", "Montserrat"), ("braiid", "Montserrat", "Newsreader")]
)
def test_folder_build_loads_the_fonts_of_its_design_system_from_the_head(
    tmp_path, theme, family, other
):
    """The page head loads the Google Fonts of the page's design system
    without blocking the first paint, and the copy of its stylesheet in
    static/ has no @import that would block it (rsm-duk2)."""
    html = rsm.build(
        source=_config(f"  :theme: {theme}\n"),
        write_output=True,
        output_dir=str(tmp_path),
        lint=False, sidebar=False,
    )
    source = (ROOT / ("rsm_book/book.css" if theme == "book" else "braiid/braiid.css")).read_text()
    imports = re.findall(r"@import url\('(https://fonts\.googleapis\.com/[^']*)'\);", source)
    links = _font_links(html)
    assert len(imports) == 2
    assert links == [u.replace("&", "&amp;") for u in imports]
    assert any(family in u for u in links) and not any(other in u for u in links)
    copied = (tmp_path / "static" / f"{theme}.css").read_text()
    assert "fonts.googleapis.com" not in copied
    assert "@import url('pygments.css') layer(base);" in copied


def test_build_option_wins_over_the_key():
    html = rsm.build(source=_config("  :theme: book\n"), theme="braiid", lint=False, sidebar=False)
    assert 'data-theme="braiid"' in _html_tag(html)
    assert 'href="static/braiid.css"' in html

    html = rsm.build(source="# T\n\nText.\n", theme="book", lint=False, sidebar=False)
    assert 'data-theme="book"' in _html_tag(html)
    assert 'href="static/book.css"' in html


def test_bad_build_option_is_logged_and_key_used(caplog):
    html = rsm.build(source=_config("  :theme: book\n"), theme="paper", lint=False, sidebar=False)
    assert 'data-theme="book"' in _html_tag(html)
    assert any(
        "paper" in r.getMessage() and r.levelno == logging.ERROR
        for r in caplog.records
    ), caplog.text


def test_bad_build_option_fails_under_strict():
    with pytest.raises(RSMTransformerError) as info:
        rsm.build(source="# T\n\nText.\n", theme="paper", strict=True, lint=False, sidebar=False)
    assert (
        "  - Invalid value for the build option --theme: 'paper'. "
        "Allowed values: braiid, book." in str(info.value)
    )


def test_strict_lists_bad_key_and_bad_build_option_together():
    with pytest.raises(RSMTransformerError) as info:
        rsm.build(
            source=_config("  :accent: teal\n"),
            theme="paper",
            strict=True,
            lint=False, sidebar=False,
        )
    assert "Invalid value for :accent:" in str(info.value)
    assert "Invalid value for the build option --theme" in str(info.value)


def test_standalone_book_inlines_book_and_its_system_fonts():
    html = rsm.build(source=_config("  :theme: book\n"), standalone=True, lint=False, sidebar=False)
    book = (ROOT / "rsm_book" / "book.css").read_text()
    fonts = (ROOT / "rsm_book" / "system-fonts.css").read_text()
    braiid = (ROOT / "braiid" / "braiid.css").read_text()
    assert fonts in html
    # A rule that only Book has, and a rule that only BRAIID has.
    assert "--line:" in book and "--line:" in html
    assert "fonts.googleapis.com" not in html
    braiid_only = "mirrors [data-accent=\"blue\"]"
    assert braiid_only in braiid and braiid_only not in html


def test_book_system_fonts_name_a_serif_stack():
    fonts = (ROOT / "rsm_book" / "system-fonts.css").read_text()
    assert "serif" in fonts
    assert "@import" not in fonts and "url(" not in fonts


# Command line


def _parse_cli(monkeypatch, *argv):
    calls = []
    monkeypatch.setattr(cli, "_cmd_build", lambda args: calls.append(args) or 0)
    monkeypatch.setattr(cli, "_cmd_serve", lambda args: calls.append(args) or 0)
    monkeypatch.setattr("sys.argv", ["rsm", *argv])
    assert cli.main() == 0
    return calls[0]


@pytest.mark.parametrize("command", ["build", "serve"])
def test_cli_theme_option(monkeypatch, command):
    args = _parse_cli(monkeypatch, command, "--no-sidebar", "paper.rsm", "--theme", "book")
    assert args.theme == "book"


@pytest.mark.parametrize("command", ["build", "serve"])
def test_cli_theme_option_default_is_unset(monkeypatch, command):
    args = _parse_cli(monkeypatch, command, "--no-sidebar", "paper.rsm")
    assert args.theme is None


def test_cli_build_passes_theme(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(cli, "_build", lambda kwargs: seen.update(kwargs) or 0)
    monkeypatch.setattr(
        "sys.argv", ["rsm", "build", "--no-sidebar", "-c", "# T\n", "--theme", "book"]
    )
    monkeypatch.chdir(tmp_path)
    assert cli.main() == 0
    assert seen["theme"] == "book"


def test_cli_serve_forwards_theme_to_rebuilds(monkeypatch, tmp_path):
    shells = []
    monkeypatch.setattr(cli, "_build", lambda kwargs: 0)

    class FakeServer:
        def watch(self, *a, **k):
            pass

        def serve(self, **k):
            pass

    monkeypatch.setattr(cli.livereload, "Server", FakeServer)
    monkeypatch.setattr(cli.livereload, "shell", lambda parts: shells.append(parts))
    src = tmp_path / "paper.rsm"
    src.write_text("# T\n")
    monkeypatch.setattr(
        "sys.argv",
        ["rsm", "serve", "--no-sidebar", str(src), "--theme", "book", "--no-browser"],
    )
    assert cli.main() == 0
    assert shells, "serve set up no rebuild command"
    parts = shells[0]
    assert parts[parts.index("--theme") + 1] == "book"


def test_cli_rejects_unknown_theme(monkeypatch):
    monkeypatch.setattr("sys.argv", ["rsm", "build", "--no-sidebar", "paper.rsm", "--theme", "x"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2
