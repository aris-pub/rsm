"""The reader sidebar is on unless a build turns it off."""

import subprocess
import sys
from pathlib import Path

import pytest

import rsm
from rsm import cli

SRC = "# Title\n\n## One\n\nSome text.\n"
SIDEBAR = 'id="rsm-sidebar"'


def test_build_has_the_sidebar_by_default():
    assert SIDEBAR in rsm.build(SRC)


def test_build_leaves_the_sidebar_out_when_asked():
    assert SIDEBAR not in rsm.build(SRC, sidebar=False)


def _cli_build(tmp_path, *flags):
    src = tmp_path / "doc.rsm"
    src.write_text(SRC)
    out = tmp_path / "doc.html"
    result = subprocess.run(
        [str(Path(sys.executable).parent / "rsm"), "build", str(src), "-o", str(out), *flags],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    return result, out


@pytest.mark.slow
def test_cli_build_has_the_sidebar_by_default(tmp_path):
    result, out = _cli_build(tmp_path)
    assert result.returncode == 0, result.stderr
    assert SIDEBAR in out.read_text()


@pytest.mark.slow
def test_cli_build_no_sidebar_leaves_it_out(tmp_path):
    result, out = _cli_build(tmp_path, "--no-sidebar")
    assert result.returncode == 0, result.stderr
    assert SIDEBAR not in out.read_text()


def _main(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["rsm", *argv])
    return cli.main()


def test_cli_build_has_no_sidebar_flag(monkeypatch):
    with pytest.raises(SystemExit):
        _main(monkeypatch, "build", "x.rsm", "--sidebar")


class _Stop(Exception):
    pass


def _serve(monkeypatch, *flags):
    builds, commands = [], []
    monkeypatch.setattr(cli, "_build", lambda kwargs: builds.append(kwargs) or 0)

    class Server:
        def watch(self, *args, **kwargs):
            raise _Stop

    monkeypatch.setattr(cli.livereload, "Server", Server)
    monkeypatch.setattr(cli.livereload, "shell", lambda parts: commands.append(parts))
    with pytest.raises(_Stop):
        _main(monkeypatch, "serve", "x.rsm", *flags)
    return builds[0], commands[0]


def test_serve_has_the_sidebar_by_default(monkeypatch):
    kwargs, command = _serve(monkeypatch)
    assert kwargs["sidebar"] is True
    assert "--no-sidebar" not in command


def test_serve_no_sidebar_leaves_it_out_of_every_build(monkeypatch):
    kwargs, command = _serve(monkeypatch, "--no-sidebar")
    assert kwargs["sidebar"] is False
    assert "--no-sidebar" in command
