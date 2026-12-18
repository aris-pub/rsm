"""The pre-paint script: static/prepaint.js sets the html classes that the
first layout depends on (touch, has-margin, has-rail, has-asides,
has-toc-switch, rsm-loading, the saved reading choices). A folder build loads
it from a file, so that a page that injects RSM's head (Studio) runs it too.
A standalone build inlines the same file. Data attributes on the script tag
say which parts apply to the page."""

import re

import rsm
from rsm.builder import STATIC

SIDEBAR_SRC = ":title: T\n\n:abstract: An abstract.\n\n# Section\n\nHello.\n"


def _head(html):
    return html.split("</head>")[0]


def _prepaint_tag(head):
    tags = re.findall(r"<script\b[^>]*\bdata-rsm-prepaint\b[^>]*>", head)
    assert len(tags) == 1, tags
    return tags[0]


def test_folder_build_has_no_inline_classic_scripts_in_its_head():
    head = _head(rsm.build(SIDEBAR_SRC, handrails=True, lint=False, sidebar=False))
    for attrs, body in re.findall(r"<script\b([^>]*)>(.*?)</script>", head, re.S):
        if 'type="module"' in attrs:
            continue
        assert "src=" in attrs and not body.strip(), attrs + body[:80]


def test_folder_build_loads_prepaint_from_a_file():
    head = _head(rsm.build(SIDEBAR_SRC, handrails=True, lint=False, sidebar=False))
    tag = _prepaint_tag(head)
    assert 'src="static/prepaint.js"' in tag


def test_prepaint_runs_before_the_reader_scripts_and_is_not_deferred():
    head = _head(rsm.build(SIDEBAR_SRC, handrails=True, lint=False, sidebar=False))
    tag = _prepaint_tag(head)
    assert "defer" not in tag and "async" not in tag and "module" not in tag


def test_data_attributes_follow_the_page():
    with_sidebar = _prepaint_tag(_head(rsm.build(SIDEBAR_SRC, handrails=True, lint=False, sidebar=False)))
    assert "data-reading" in with_sidebar
    assert "data-loading" in with_sidebar

    no_toggle = _prepaint_tag(
        _head(rsm.build(SIDEBAR_SRC, handrails=True, lint=False, theme_toggle=False, sidebar=False))
    )
    assert "data-reading" not in no_toggle


def test_structured_head_carries_the_prepaint_file():
    result = rsm.build(SIDEBAR_SRC, handrails=True, lint=False, structured=True, theme_toggle=False, sidebar=False)
    assert 'src="static/prepaint.js"' in _prepaint_tag(result["head"])


def test_folder_build_writes_prepaint_into_static(tmp_path):
    from rsm.builder import FolderBuilder

    body = '<body><div class="manuscript">Test</div></body>'
    web = FolderBuilder().build(body, src=tmp_path / "test.rsm")
    assert web.readtext("static/prepaint.js") == (STATIC / "prepaint.js").read_text()


def test_standalone_inlines_the_same_file():
    head = _head(rsm.build(SIDEBAR_SRC, handrails=True, lint=False, standalone=True, sidebar=False))
    tag = _prepaint_tag(head)
    assert "src=" not in tag
    assert (STATIC / "prepaint.js").read_text().strip() in head
