"""--strict stops on an invalid meta value, whatever the key (rsm-2g8x).

Without --strict the value is logged and the default is used, as
test_meta_values.py checks.
"""

import logging
import subprocess
import sys

import pytest
from bs4 import BeautifulSoup

import rsm
from rsm import cli
from rsm.transformer import RSMTransformerError
from rsm.tsparser import (
    _WHOLE_NUMBER_KEYS,
    _WHOLE_NUMBER_RANGES,
    _WORD_VALUES,
    TSParser,
)


def _config(line):
    return f"# T\n\n:config: {{\n  :no-minimap:\n  {line}\n}}\n::\n\nText.\n"


def _toc(line):
    return f"# T\n\n:toc: {{\n  :collapsed:\n  {line}\n}}\n::\n\n## One\n\nText.\n"


def _figure(line):
    return f"# T\n\n:figure: {{\n  :label: f\n  {line}\n}}\n::\n\nText.\n"


def _authors(line):
    # The translator reads the author keys only when there are more authors
    # than they keep.
    names = "".join(f":author: {{\n  :name: {n}\n}}\n::\n\n" for n in "ABCDE")
    return _config(line).replace("Text.", names + "Text.")


def _codeblock(line):
    return f"# T\n\n:codeblock: {{\n  :label: c\n  {line}\n}}\nx = 1\n::\n\nText.\n"


def _case(wrap, key, bad, allowed):
    return pytest.param(wrap(f":{key}: {bad}"), key, bad, allowed, id=f"{key}-{bad}")


# One or more invalid values for each key that limits its values. Every source
# has the key on line 5.
BAD_VALUES = [
    _case(_config, "accent", "teal", "blue, red, green"),
    _case(_config, "accent", "dark blue", "blue, red, green"),
    _case(_config, "theme", "paper", "braiid, book"),
    _case(_config, "numbering", "chapter", "document, section, none"),
    _case(_config, "typography", "mono", "sans-serif, serif"),
    _case(_config, "citation-style", "sideways", "numeric, parens-author-year"),
    _case(_config, "lang", "invalid123", "a language code"),
    _case(_config, "toc-depth", "two", "a whole number from 1 to 3"),
    _case(_config, "toc-depth", "4", "a whole number from 1 to 3"),
    # A superscript two counts as a digit for str.isdigit, but int() rejects it.
    _case(_config, "toc-depth", "\u00b2", "a whole number from 1 to 3"),
    _case(_authors, "author-display-first", "\u00b2", "a whole number"),
    _case(_authors, "author-display-last", "\u00b2", "a whole number"),
    _case(_config, "author-display-first", "two", "a whole number"),
    _case(_config, "author-display-last", "1.5", "a whole number"),
    _case(_config, "override-date", "2024-13-40", "YYYY-MM-DD"),
    _case(_config, "override-date", "2024-1-05", "YYYY-MM-DD"),
    _case(_toc, "view", "graph", "list, tree"),
    _case(_toc, "orientation", "sideways", "horizontal, vertical"),
    _case(_figure, "scale", "abc", "a number"),
    _case(_codeblock, "lang", "nosuchlang", "a language name known to Pygments"),
]

# The commands that take --strict and only read the source.
COMMANDS = ["build", "render", "parse", "export"]


def test_every_key_with_limited_values_has_a_case():
    tested = {case.values[1].replace("-", "_") for case in BAD_VALUES}
    assert tested >= set(_WORD_VALUES) | _WHOLE_NUMBER_KEYS | set(_WHOLE_NUMBER_RANGES)


@pytest.fixture
def paper(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def write(src):
        (tmp_path / "paper.rsm").write_text(src)
        return tmp_path

    return write


def _main(monkeypatch, *argv):
    monkeypatch.setattr("sys.argv", ["rsm", *argv])
    return cli.main()


def _args(command):
    return [
        command,
        *(["--no-sidebar"] if command == "build" else []),
        "paper.rsm",
        *(["--to", "json"] if command == "export" else []),
    ]


def _strict_error(src):
    with pytest.raises(RSMTransformerError, match="invalid values") as info:
        rsm.build(source=src, strict=True, lint=False, sidebar=False)
    return [ln for ln in str(info.value).split("\n") if ln.startswith("  - ")]


@pytest.mark.parametrize("src,key,bad,allowed", BAD_VALUES)
def test_strict_stops_and_names_the_line(src, key, bad, allowed):
    errors = _strict_error(src)
    assert len(errors) == 1, errors
    assert errors[0].startswith("  - (5, 3) - (5, "), errors
    assert f"Invalid value for :{key}: on line 5: {bad!r}" in errors[0], errors
    assert allowed in errors[0].split("Allowed values: ")[1], errors
    assert "default" not in errors[0], errors


@pytest.mark.parametrize("src,key,bad,allowed", BAD_VALUES)
def test_without_strict_the_value_is_logged_and_the_page_is_built(
    caplog, src, key, bad, allowed
):
    html = rsm.build(source=src, strict=False, lint=False, sidebar=False)
    assert "Text." in html
    messages = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    expected = f"Invalid value for :{key}: on line 5: {bad!r}"
    assert any(m.startswith(expected) for m in messages), messages


@pytest.mark.parametrize("src,key,bad,allowed", BAD_VALUES)
def test_command_line_build_strict_exits_1_and_writes_no_page(
    paper, src, key, bad, allowed
):
    folder = paper(src)
    run = "import sys; from rsm.cli import main; sys.exit(main())"
    result = subprocess.run(
        [sys.executable, "-c", run, "build", "--no-sidebar", "paper.rsm", "--strict"],
        cwd=folder,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1, result.stderr
    assert "paper.rsm:5:3: ERROR: Invalid value" in result.stderr
    assert "  - (5, 3) - (5, " in result.stderr
    assert "Traceback" not in result.stderr
    assert not (folder / "paper.html").exists()


@pytest.mark.parametrize("src,key,bad,allowed", BAD_VALUES)
def test_command_line_build_without_strict_exits_0_and_writes_the_page(
    monkeypatch, paper, src, key, bad, allowed
):
    folder = paper(src)
    assert _main(monkeypatch, "build", "--no-sidebar", "paper.rsm") == 0
    assert (folder / "paper.html").exists()


@pytest.mark.parametrize("command", COMMANDS)
def test_every_command_with_strict_stops(monkeypatch, capsys, paper, command):
    paper(_config(":accent: teal"))
    assert _main(monkeypatch, *_args(command), "--strict") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "Strict mode enabled: invalid values in manuscript:\n" in err
    assert "  - (5, 3) - (5, 16): Invalid value for :accent: on line 5: 'teal'" in err
    assert "Traceback" not in err


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(c, marks=pytest.mark.pandoc) if c == "export" else c
        for c in COMMANDS
    ],
)
def test_every_command_without_strict_goes_on(monkeypatch, paper, command):
    paper(_config(":accent: teal"))
    assert _main(monkeypatch, *_args(command)) == 0


@pytest.mark.parametrize("strict", [True, False])
def test_serve_stops_before_it_serves_only_with_strict(
    monkeypatch, capsys, paper, strict
):
    served = []

    class FakeServer:
        def watch(self, *args):
            pass

        def serve(self, **kwargs):
            served.append(True)

    monkeypatch.setattr(cli.livereload, "Server", FakeServer)
    paper(_config(":accent: teal"))
    if strict:
        code = _main(monkeypatch, "serve", "--no-sidebar", "paper.rsm", "--no-browser", "--strict")
        assert code == 1
        err = capsys.readouterr().err
        assert "Strict mode enabled: invalid values in manuscript:\n" in err
        assert "Invalid value for :accent: on line 5: 'teal'" in err
        assert "Traceback" not in err
        assert not served
    else:
        assert _main(monkeypatch, "serve", "--no-sidebar", "paper.rsm", "--no-browser") == 0
        assert served


@pytest.mark.parametrize(
    "src,line,key",
    [
        ("# T\n{:accent: teal}\n\nText.\n", 2, "accent"),
        ("# T\n\n## One\n{:label: s, :numbering: x}\n\nText.\n", 4, "numbering"),
        (":theorem: {:label: t, :scale: abc}\n\nText.\n\n::\n", 1, "scale"),
        ("Some :span: {:label: s, :view: graph} text :: here.\n", 1, "view"),
        (":paragraph: {:toc-depth: 9}\nText.\n", 1, "toc-depth"),
        (":figure: {:scale: abc}\n::\n\nText.\n", 1, "scale"),
        (":video: {\n  :path: v.mp4\n  :scale: big\n}\n::\n\nText.\n", 3, "scale"),
        (":config: {:accent: teal}\n::\n\nText.\n", 1, "accent"),
        ("# T\n\n:config: {\n  :accent: ,\n}\n::\n\nText.\n", 4, "accent"),
    ],
    ids=[
        "document",
        "section",
        "theorem",
        "inline",
        "paragraph",
        "only-key",
        "video",
        "one-line-config",
        "empty-value",
    ],
)
def test_strict_stops_wherever_the_meta_is(src, line, key):
    errors = _strict_error(src)
    assert len(errors) == 1, errors
    assert f"Invalid value for :{key}: on line {line}: " in errors[0], errors
    rsm.build(source=src, strict=False, lint=False, sidebar=False)


def test_strict_lists_every_invalid_value():
    src = _config(":accent: teal\n  :lang: invalid123\n  :toc-depth: 9")
    errors = _strict_error(src)
    for key, line in [("accent", 5), ("lang", 6), ("toc-depth", 7)]:
        expected = f"Invalid value for :{key}: on line {line}: "
        assert any(expected in e for e in errors), errors
    assert len(errors) == 3, errors


def test_strict_builds_a_source_with_valid_values():
    src = (
        "# T\n\n:config: {\n  :accent: red\n  :numbering: none\n"
        "  :typography: serif\n  :citation-style: numeric\n  :lang: en-US\n"
        "  :toc-depth: 2\n  :author-display-first: 2\n"
        "  :author-display-last: 1\n  :override-date: 2024-01-15\n}\n::\n\n"
        ":toc: {:view: tree, :orientation: horizontal}\n::\n\n## One\n\nText.\n"
    )
    assert "Text." in rsm.build(source=src, strict=True, lint=False, sidebar=False)


def test_a_parser_forgets_the_invalid_values_of_an_earlier_source():
    parser = TSParser()
    parser.parse(_config(":accent: teal"))
    assert len(parser.invalid_values) == 1
    parser.parse(_config(":accent: red"))
    assert parser.invalid_values == []


@pytest.mark.parametrize(
    "src",
    [
        ":codeblock: {:lang: nosuchlang}\nx < 1\n::\n",
        "Some :code: {:lang: nosuchlang} x < 1 :: here.\n",
    ],
    ids=["codeblock", "inline"],
)
def test_code_in_an_unknown_language_is_shown_without_highlighting(caplog, src):
    html = rsm.build(source=src, strict=False, lint=False, sidebar=False)
    assert "x &lt; 1" in html
    # The page also holds the source, so only the code element is checked.
    code = BeautifulSoup(html, "html.parser").select_one(".manuscript code")
    assert code.get("class") is None, code
    messages = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert any(
        m.startswith("Invalid value for :lang: on line 1: 'nosuchlang'")
        for m in messages
    ), messages
    with pytest.raises(RSMTransformerError, match="Invalid value for :lang:"):
        rsm.build(source=src, strict=True, lint=False, sidebar=False)


def test_code_in_a_known_language_is_highlighted():
    src = ":codeblock: {:lang: python}\nx = 1\n::\n"
    html = rsm.build(source=src, strict=True, lint=False, sidebar=False)
    assert 'class="highlight python"' in html
