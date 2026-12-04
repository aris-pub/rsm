# conftest.py
#
# Global pytest configuration and fixtures.
#
# NOTE: the definitions here are only visible to tests within this directory and its
# children dirs.  In particular, for pytest to run doctests (or other tests) in the
# source directory (../rsm/), there needs to be a different conftest.py file in that
# directory.

import os
import subprocess
import sys
from textwrap import dedent

import pytest

import rsm

# ic.disable()


# The rsm renderer walks document trees recursively, so tests cap the recursion
# limit to surface runaway recursion early. Apply it only once collection is done:
# setting it at import time also constrains pytest's assertion-rewrite import hook,
# which under xdist imports test modules on a much deeper (execnet) call stack and
# overflows a limit of 100 during collection (RecursionError on Python 3.13, where
# the pathlib import path is deeper than on the 3.12 CI runners). See potf-icn.
def pytest_collection_finish(session):
    sys.setrecursionlimit(100)


# CI splits the slow browser jobs into shards that run side by side, so a run
# takes as long as one shard. Every item is kept by exactly one shard, and the
# choice depends only on the item's position, so all xdist workers in a shard
# keep the same items.
def pytest_collection_modifyitems(config, items):
    shards = int(os.environ.get("RSM_TEST_SHARDS", "1"))
    if shards <= 1:
        return
    shard = int(os.environ["RSM_TEST_SHARD"])
    keep, drop = [], []
    for i, item in enumerate(items):
        (keep if i % shards == shard - 1 else drop).append(item)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep


# Several tests use an empty manuscript.
EMPTY_WANT = """\
<body data-lang="en" data-typography="sans-serif">

<main class="manuscriptwrapper">

<div class="manuscript" data-nodeid="0">

<section class="level-1">

</section>

</div>

</main>

</body>
"""


def _strip_generated_blocks(html: str) -> str:
    """Remove generated singleton blocks, data-menu attrs, and menu zone content for test comparison."""
    import re

    html = re.sub(
        r'<svg id="hr-icon-defs"[^>]*>.*?</svg>\n?', "", html, flags=re.DOTALL
    )
    html = re.sub(
        r'<div id="hr-menu-singleton"[^>]*>.*?</div>\n</div>\n</div>\n?',
        "",
        html,
        flags=re.DOTALL,
    )
    html = re.sub(r'\s*data-menu-[\w-]+="[^"]*"', "", html)
    # Synthetic block ids (id="n42") are generated per build so every block is
    # hash-addressable; ignore them in structural comparisons. Semantic ids
    # (id="thm-x", id="sec-intro") do not match and are still asserted. Emission
    # of the synthetic ids is covered by tests/test_block_ids.py.
    html = re.sub(r'\s*id="n\d+"', "", html)
    # Source hashes of unlabelled blocks change with any edit to the source.
    # Their emission is covered by tests/test_block_hashes.py.
    html = re.sub(r'\s*data-hash="[0-9a-f]+"', "", html)
    # Normalize menu zones: strip any content inside hr-menu-zone divs
    html = re.sub(
        r'<div class="hr-menu-zone">\s*(?:<div class="hr-menu">.*?</div>\s*)*</div>',
        '<div class="hr-menu-zone">\n</div>',
        html,
        flags=re.DOTALL,
    )
    return html


def compare_have_want(have, want, handrails=False):
    """Compare obtained output (have) against the desired output (want)."""
    want = dedent(want).lstrip()
    have = dedent(have).lstrip()
    have = rsm.render(have, handrails=handrails, source_offsets=False).lstrip()
    have = _strip_generated_blocks(have)
    want = _strip_generated_blocks(want)

    try:
        assert have == want
    except AssertionError:
        assert "".join(have.split()) == "".join(want.split()), "Difference in content"


def compare_have_want_handrails(have, want):
    """Same as compare_have_want but generates a manuscript with handrails."""
    return compare_have_want(have, want, True)


DOCS_SOURCE = os.path.join(os.path.dirname(__file__), "..", "docs", "source")


@pytest.fixture(scope="session")
def docs_build(tmp_path_factory):
    """Build a two-page site with the docs' own conf.py and _static, and return
    the folder of the built HTML. The second page has an RSM example, which
    the docs show in a frame. The full docs take minutes to build.
    Sphinx runs in another process because these tests cap the recursion
    limit."""
    src = tmp_path_factory.mktemp("docs-src")
    out = tmp_path_factory.mktemp("docs-out")
    (src / "index.rst").write_text(
        "Fonts\n=====\n\nA paragraph on the first page.\n\n"
        ".. toctree::\n\n   guides/page\n"
    )
    (src / "guides").mkdir()
    (src / "guides" / "page.rst").write_text(
        "A guide\n=======\n\nA paragraph on a page one folder down.\n\n"
        ".. rsm::\n\n   # An example\n\n   A paragraph in the example.\n"
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "sphinx",
            "-q",
            "-b",
            "html",
            "-c",
            DOCS_SOURCE,
            str(src),
            str(out),
        ],
        check=True,
    )
    return out
