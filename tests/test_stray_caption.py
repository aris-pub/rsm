"""A :caption: outside a figure, a table, a video or a code block is a document
error, and the rest of the document still renders (rsm-v7hu)."""

import logging

import pytest

import rsm
from rsm import cli
from rsm.transformer import RSMStrictError

MESSAGE = (
    "The :caption: on line {row} is not inside a :figure:, a :table:, a :video: "
    "or a :codeblock:. Move it into one of these blocks, or delete it."
)

# Each source has the stray caption on line 5, unless ROWS gives another line,
# and ends with the paragraph "After."
SOURCES = {
    "under-a-section": "# T\n\n## Sec\n\n:caption: A stray caption.\n\nAfter.\n",
    "at-the-top-level": "# T\n\nBefore.\n\n:caption: A stray caption.\n\nAfter.\n",
    "right-after-a-paragraph": "# T\n\nSome text\n:caption: A stray caption.\n\nAfter.\n",
    "in-a-theorem": "# T\n\n:theorem:\n\n:caption: A stray caption.\n\n::\n\nAfter.\n",
    "after-a-list": "# T\n\n:itemize:\n\n:caption: A stray caption.\n\n::\n\nAfter.\n",
}
ROWS = {"right-after-a-paragraph": 4}


@pytest.fixture(params=list(SOURCES), ids=list(SOURCES))
def stray(request):
    return SOURCES[request.param], ROWS.get(request.param, 5)


@pytest.mark.parametrize("handrails", [False, True], ids=["plain", "handrails"])
def test_render_shows_the_error_and_the_rest(stray, handrails):
    source, row = stray
    html = rsm.render(source, handrails=handrails)
    assert "After." in html
    assert '<span class="error"' in html
    assert MESSAGE.format(row=row) in html
    assert "A stray caption." not in html
    assert "<figcaption" not in html


def test_the_error_is_logged_with_the_position_of_the_caption(stray, caplog):
    source, row = stray
    with caplog.at_level(logging.WARNING):
        rsm.render(source)
    records = [r for r in caplog.records if ":caption:" in r.getMessage()]
    assert len(records) == 1
    record = records[0]
    assert record.levelno == logging.ERROR
    assert record.getMessage() == MESSAGE.format(row=row)
    assert (record.start_row, record.start_col) == (row, 1)


def test_rsm_check_exits_with_1_and_gives_the_message(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "doc.rsm").write_text(SOURCES["under-a-section"])
    monkeypatch.setattr("sys.argv", ["rsm", "check", "doc.rsm"])
    code = cli.main()
    err = capsys.readouterr().err
    assert code == 1
    assert f"doc.rsm:5:1: ERROR: {MESSAGE.format(row=5)}" in err
    assert "Traceback" not in err


# The other two sources have a syntax error too, and a strict build stops at that
# one first.
@pytest.mark.parametrize(
    "name", ["under-a-section", "at-the-top-level", "in-a-theorem"]
)
def test_a_strict_build_stops_with_the_message(name):
    with pytest.raises(RSMStrictError) as excinfo:
        rsm.build(source=SOURCES[name], strict=True)
    assert "  - (5, 1) - (" in str(excinfo.value)
    assert MESSAGE.format(row=5) in str(excinfo.value)


@pytest.mark.parametrize(
    "source",
    [
        ":figure: {:path: a.png}\n\n:caption: Fine.\n\n::\n",
        ":table:\n\n:tbody:\n\n:tr: :td: a :: ::\n\n::\n\n:caption: Fine.\n\n::\n",
        ":codeblock:\n\nx = 1\n\n:caption: Fine.\n\n::\n",
    ],
    ids=["figure", "table", "codeblock"],
)
def test_a_caption_in_a_block_that_takes_one_logs_no_error(source, caplog):
    with caplog.at_level(logging.WARNING):
        html = rsm.render(source)
    assert "Fine." in html
    assert not [r for r in caplog.records if ":caption:" in r.getMessage()]
