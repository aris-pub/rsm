"""Commands that need a parsed document print nothing on stdout and exit with
code 1 when the source cannot be parsed. The parser logs the error."""

import pytest

from rsm import app, cli

BROKEN = "# Doc\n\n:theorem: {:label: t\n"


def _main(monkeypatch, *argv: str) -> int:
    monkeypatch.setattr("sys.argv", ["rsm", *argv])
    return cli.main()


@pytest.mark.parametrize("command", ["parse", "export"])
def test_command_exits_with_1_on_a_parse_error(monkeypatch, capsys, command):
    assert _main(monkeypatch, command, "-c", BROKEN) == 1
    assert capsys.readouterr().out == ""


def test_parser_app_returns_none_on_a_parse_error():
    assert app.ParserApp(plain=BROKEN).run() is None


def test_render_returns_an_empty_string_on_a_parse_error():
    assert app.render(BROKEN) == ""


TWO_CONFIGS = "# Doc\n\n:config:\n  :a: 1\n::\n\n:config:\n  :b: 2\n::\n\nHi.\n"
LABEL_IN_MATH = "# Doc\n\nHi.\n\n$$\na = b \\label{x}\n$$\n"


@pytest.fixture(
    params=[
        # The parser gives no position for a second config block.
        (TWO_CONFIGS, "doc.rsm:", "Multiple config blocks found"),
        (LABEL_IN_MATH, "doc.rsm:6:7:", "\\label cannot be used in math"),
    ],
    ids=["two-configs", "label-in-math"],
)
def broken_file(request, tmp_path, monkeypatch):
    source, position, message = request.param
    monkeypatch.chdir(tmp_path)
    (tmp_path / "doc.rsm").write_text(source)
    return f"{position} ERROR: There was an error: {message}"


@pytest.mark.parametrize("command", ["build", "check", "render", "export"])
def test_parser_error_gives_the_check_message_and_exit_1(
    monkeypatch, capsys, broken_file, command
):
    no_sidebar = ["--no-sidebar"] if command == "build" else []
    code = _main(monkeypatch, command, *no_sidebar, "doc.rsm", "--log-format", "lint")
    err = capsys.readouterr().err
    assert code == 1
    assert broken_file in err
    assert "Traceback" not in err


@pytest.mark.parametrize("command", ["build", "render", "export"])
def test_parser_error_has_no_traceback_in_the_default_log_format(
    monkeypatch, capsys, broken_file, command
):
    no_sidebar = ["--no-sidebar"] if command == "build" else []
    assert _main(monkeypatch, command, *no_sidebar, "doc.rsm") == 1
    err = capsys.readouterr().err
    assert broken_file.split("There was an error: ")[1] in err
    assert "Traceback" not in err


def test_build_writes_no_page_on_a_parser_error(monkeypatch, tmp_path, broken_file):
    assert _main(monkeypatch, "build", "--no-sidebar", "doc.rsm") == 1
    assert not (tmp_path / "doc.html").exists()


def test_check_exits_with_1_on_an_error_that_does_not_stop_parsing(monkeypatch, capsys):
    assert (
        _main(monkeypatch, "check", "-c", "# Doc\n\n:theorem: {:nokey:}\n  A.\n::\n")
        == 1
    )
    assert "ERROR: Unknown meta key" in capsys.readouterr().err


def test_check_exits_with_0_on_warnings_and_hints(monkeypatch, capsys):
    assert (
        _main(monkeypatch, "check", "-c", "# Doc\n\n## Sec\n\nSee :ref:nope::.\n") == 0
    )
    err = capsys.readouterr().err
    assert "WRN" in err
    assert "ERROR" not in err


def test_serve_stops_with_exit_1_when_the_first_build_fails(
    monkeypatch, capsys, broken_file
):
    monkeypatch.setattr(cli.livereload, "Server", lambda: pytest.fail("served"))
    assert _main(monkeypatch, "serve", "--no-sidebar", "--no-browser", "doc.rsm") == 1
    err = capsys.readouterr().err
    assert broken_file.split("There was an error: ")[1] in err
    assert "Traceback" not in err


def test_build_prints_parser_errors_in_the_check_format_by_default(
    monkeypatch, capsys, broken_file
):
    assert _main(monkeypatch, "build", "--no-sidebar", "doc.rsm") == 1
    assert broken_file in capsys.readouterr().err


def test_build_prints_warnings_in_the_check_format_by_default(
    monkeypatch, capsys, tmp_path
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "doc.rsm").write_text("# Doc\n\nSee :ref:nope::.\n")
    assert _main(monkeypatch, "check", "doc.rsm") == 0
    warning = 'WRN: Reference to nonexistent label "nope"'
    check_line = next(
        line for line in capsys.readouterr().err.splitlines() if warning in line
    )
    assert check_line.startswith("doc.rsm:")
    assert _main(monkeypatch, "build", "--no-sidebar", "doc.rsm") == 0
    assert check_line in capsys.readouterr().err.splitlines()
