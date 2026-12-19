"""Reader highlights are on unless a build turns them off.

The reader script reads data-highlights="false" on main.manuscriptwrapper as
the off switch. The attribute is on main, not on body, because a page such as
Studio puts only the body's content into its own element.
"""

import sys

import pytest

import rsm
from rsm import cli

SRC = "# Title\n\n## One\n\nSome text.\n"
OFF = 'data-highlights="false"'


def test_build_has_highlights_by_default():
    assert OFF not in rsm.build(SRC)


def test_build_turns_highlights_off_when_asked():
    html = rsm.build(SRC, highlights=False)
    assert OFF in html
    main = html[html.index("<main") : html.index(">", html.index("<main"))]
    assert OFF in main


def test_render_has_highlights():
    assert OFF not in rsm.render(SRC)


def _main(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["rsm", *argv])
    return cli.main()


def _build_kwargs(monkeypatch, *flags):
    seen = []
    monkeypatch.setattr(cli, "_build", lambda kwargs: seen.append(kwargs) or 0)
    _main(monkeypatch, "build", "x.rsm", *flags)
    return seen[0]


def test_cli_build_has_highlights_by_default(monkeypatch):
    assert _build_kwargs(monkeypatch)["highlights"] is True


def test_cli_build_no_highlights_turns_them_off(monkeypatch):
    assert _build_kwargs(monkeypatch, "--no-highlights")["highlights"] is False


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


def test_serve_has_highlights_by_default(monkeypatch):
    kwargs, command = _serve(monkeypatch)
    assert kwargs["highlights"] is True
    assert "--no-highlights" not in command


def test_serve_no_highlights_passes_it_to_rebuilds(monkeypatch):
    kwargs, command = _serve(monkeypatch, "--no-highlights")
    assert kwargs["highlights"] is False
    assert "--no-highlights" in command
