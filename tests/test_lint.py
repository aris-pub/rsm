import re
import subprocess

import pytest
import ujson as json

EMPTY_MANUSCRIPT = " "
EMPTY_MANUSCRIPT_LOGS = [
    {
        "name": "RSM",
        "level": "LINT",
        "msg": "Manuscript with no title",
        "filename": "linter.py",
        "start_row": 1,
        "start_col": 2,
        "end_row": 1,
        "end_col": 2,
    }
]

WRONG_MANUSCRIPT = "::"
WRONG_MANUSCRIPT_LOGS = [
    {
        "name": "RSM.parse",
        "level": "WRN",
        "msg": "The CST contains errors.",
        "filename": "tsparser.py",
        "start_row": 1,
        "start_col": 1,
        "end_row": 1,
        "end_col": 3,
    },
    {
        "name": "RSM",
        "level": "LINT",
        "msg": "Manuscript with no title",
        "filename": "linter.py",
        "start_row": 1,
        "start_col": 1,
        "end_row": 1,
        "end_col": 3,
    },
]


def cmd(src: str, log_format: str, verbose: int = 0):
    args = [
        "rsm",
        "check",
        f'"{src}"',
        "--string",
        f"--log-format {log_format}",
        "--log-no-timestamps",
        "--log-no-lineno",
    ]
    if verbose:
        args.append("-" + ("v" * verbose))
    return " ".join(args)


def run(src: str, log_format: str, verbose: int = 0, replace=False, split=False):
    proc = subprocess.run(
        cmd(src, log_format, verbose),
        check=True,
        shell=True,
        capture_output=True,
    )
    # JSON output goes to stderr, warnings go to stderr too, so we need to filter
    result = proc.stderr.decode("utf-8")

    # Filter out the pkg_resources warning lines
    lines = result.split("\n")
    filtered_lines = []
    for line in lines:
        if (
            "pkg_resources is deprecated" not in line
            and '__import__("pkg_resources")' not in line
        ):
            filtered_lines.append(line)
    result = "\n".join(filtered_lines).strip()

    if replace:
        result = re.sub(r"}\s*{", "},{", result)
    if split:
        result = [line.strip() for line in result.strip().split("\n")]
    return result


@pytest.mark.slow
def test_json_logs_of_empty_manuscript():
    have = [json.loads(run(EMPTY_MANUSCRIPT, "json"))]
    assert have == EMPTY_MANUSCRIPT_LOGS


@pytest.mark.slow
def test_plain_logs_of_empty_manuscript():
    have = run(EMPTY_MANUSCRIPT, "plain").strip()
    assert have == EMPTY_MANUSCRIPT_LOGS[0]["msg"]


@pytest.mark.slow
def test_json_logs_of_wrong_manuscript():
    output = run(WRONG_MANUSCRIPT, "json", replace=True)
    have = json.loads(f"[{output}]")
    assert have == WRONG_MANUSCRIPT_LOGS


@pytest.mark.slow
def test_plain_logs_of_wrong_manuscript():
    have = run(WRONG_MANUSCRIPT, "plain", split=True)
    assert have == [r["msg"] for r in WRONG_MANUSCRIPT_LOGS]


@pytest.mark.parametrize("option", ["handrails", "strict", "loglevel"])
def test_lint_rejects_options_that_it_does_not_use(option):
    import rsm

    with pytest.raises(TypeError):
        rsm.lint("# Title\n", **{option: True})


def test_linter_app_rejects_loglevel():
    from rsm.app import LinterApp

    with pytest.raises(TypeError):
        LinterApp(plain="# Title\n", loglevel=10)


@pytest.fixture
def figure_lints(capsys):
    """The "Figure with no caption" records that linting src logs, as JSON."""
    import rsm
    from rsm.rsmlogger import logger

    def run(src: str) -> list[dict]:
        try:
            capsys.readouterr()
            rsm.lint(src, log_format="json", log_time=False, log_lineno=False)
            err = capsys.readouterr().err
        finally:
            logger.handlers.clear()
        recs = [json.loads(line) for line in err.strip().split("\n") if line]
        return [r for r in recs if r["msg"] == "Figure with no caption"]

    return run


def _point(rec: dict) -> tuple:
    return tuple(rec[k] for k in ("start_row", "start_col", "end_row", "end_col"))


IMAGE_FIGURE = "# T\n\n:figure: {:label: f, :path: x.png}\n\n::\n"
HTML_FIGURE = "# T\n\n:figure: {:label: f}\n\n:htmlblock:\n<div>x</div>\n::\n\n::\n"


def test_lint_image_figure_with_no_caption(figure_lints):
    (rec,) = figure_lints(IMAGE_FIGURE)
    assert rec["level"] == "LINT"
    assert _point(rec) == (3, 1, 5, 3)


def test_lint_html_figure_with_no_caption(figure_lints):
    (rec,) = figure_lints(HTML_FIGURE)
    assert _point(rec) == (3, 1, 9, 3)


def test_lint_each_figure_with_no_caption(figure_lints):
    src = IMAGE_FIGURE + "\n" + IMAGE_FIGURE.replace("# T\n\n", "").replace("f,", "g,")
    assert len(figure_lints(src)) == 2


def test_no_lint_for_a_figure_with_a_caption(figure_lints):
    src = "# T\n\n:figure: {:label: f, :path: x.png}\n\n:caption: A caption.\n\n::\n"
    assert figure_lints(src) == []


def test_no_lint_for_a_figure_as_a_paragraph(figure_lints):
    # An :as-paragraph: figure drops its caption by design.
    src = "# T\n\n:figure: {:as-paragraph:, :path: x.png, :alt: A picture.}\n\n::\n"
    assert figure_lints(src) == []


def test_no_figure_lint_for_a_video(figure_lints):
    src = "# T\n\n:video: {:label: v, :path: v.mp4}\n\n::\n"
    assert figure_lints(src) == []
