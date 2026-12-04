import pytest

import rsm
from conftest import compare_have_want


def test_duplicate_label_warning(caplog):
    compare_have_want(
        have="""\
        # Title

        There are :span: {:label: mylbl} two :: spans with the :span: {:label: mylbl}
        same :: label in this paragraph.
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <h1>Title</h1>

        <div class="paragraph" data-nodeid="1">

        <p>There are <span id="mylbl" class="span" data-nodeid="3">two</span> spans with the <span class="span" data-nodeid="6">same</span> label in this paragraph.</p>

        </div>

        </section>

        </div>

        </main>

        </body>
        """,
    )
    assert "Duplicate label mylbl" in caplog.text


def test_duplicate_bibtex_item_warning(caplog):
    compare_have_want(
        have="""\
        :references:
        @article{torres2020,
          title={Nonbacktracking eigenvalues under node removal: X-centrality and targeted immunization},
          author={Torres, Leo and Chan, Kevin S and Tong, Hanghang and Eliassi-Rad, Tina},
          journal={SIAM Journal on Mathematics of Data Science},
          year={2021},
        }

        @book{torres2020,
          title={Foo},
          author={Bar},
          journal={Baz},
          year={Bug},
        }
        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section class="level-2">

        <h2>References</h2>

        <ol class="bibliography" data-nodeid="1">

        <li id="torres2020" class="bibitem" data-nodeid="2">
        <div class="bib-card"><span class="bib-num">1</span><div class="bib-body"><div class="bib-line"><div class="bib-who">Torres, Leo and Chan, Kevin S and Tong, Hanghang and <span class="hyphenated">Eliassi-Rad,</span> Tina (2021)</div></div><div class="bib-title">Nonbacktracking eigenvalues under node removal: <span class="hyphenated">X-centrality</span> and targeted immunization</div><div class="bib-line"><div class="bib-venue">SIAM Journal on Mathematics of Data Science</div></div></div></div>
        </li>

        <li class="bibitem" data-nodeid="3">
        <div class="bib-card"><span class="bib-num">2</span><div class="bib-body"><div class="bib-line"><div class="bib-who">Bar (Bug)</div></div><div class="bib-title">Foo</div><div class="bib-line"><div class="bib-venue"></div></div></div></div>
        </li>

        </ol>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )
    assert "Duplicate label torres2020" in caplog.text


def test_theorem_within_section():
    compare_have_want(
        have="""\
        ## Section

        :theorem:

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Section</span></h2>

        <div class="theorem" data-nodeid="2">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1.1<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_two_theorems_same_section():
    compare_have_want(
        have="""\
        ## Section

        :theorem:

        ::

        :theorem:

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Section</span></h2>

        <div class="theorem" data-nodeid="2">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1.1<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        <div class="theorem" data-nodeid="3">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1.2<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_two_theorems_different_sections():
    compare_have_want(
        have="""\
        ## Section 1

        :theorem:

        ::

        ## Section 2

        :theorem:

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Section 1</span></h2>

        <div class="theorem" data-nodeid="2">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1.1<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        </section>

        <section id="sec-2" class="section level-2" data-nodeid="3">

        <h2><span class="secnum">2</span><span class="secnum-punct">. </span><span class="sectitle">Section 2</span></h2>

        <div class="theorem" data-nodeid="4">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 2.1<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_two_theorems_same_section_nonum():
    compare_have_want(
        have="""\
        ## Section

        :theorem:
        {:nonum:}

        ::

        :theorem:

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Section</span></h2>

        <div class="theorem" data-nodeid="2">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        <div class="theorem" data-nodeid="3">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1.1<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_theorem_inside_section_with_nonum():
    compare_have_want(
        have="""\
        ## Section
        {:nonum:}

        :theorem:

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-n1" class="section level-2" data-nodeid="1">

        <h2><span class="sectitle">Section</span></h2>

        <div class="theorem" data-nodeid="2">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_theorem_inside_subsection():
    compare_have_want(
        have="""\
        ## Section

        ### Subsection

        :theorem:

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Section</span></h2>

        <section id="sec-1.1" class="subsection level-3" data-nodeid="2">

        <h3><span class="secnum">1.1</span><span class="secnum-punct">. </span><span class="sectitle">Subsection</span></h3>

        <div class="theorem" data-nodeid="3">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1.1<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        </section>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_transformer_init_default():
    """Transformer can be initialized without root_dir or src_file."""
    from rsm.transformer import Transformer

    t = Transformer()
    assert t.root_dir is None
    assert t.src_file is None
    assert t.external_manuscripts == {}


def test_transformer_init_with_root_dir():
    """Transformer can be initialized with root_dir."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path("/some/root/directory")
    t = Transformer(root_dir=root_dir)
    assert t.root_dir == root_dir
    assert t.src_file is None
    assert t.external_manuscripts == {}


def test_transformer_init_with_src_file():
    """Transformer can be initialized with src_file."""
    from pathlib import Path

    from rsm.transformer import Transformer

    src_file = Path("/some/file.rsm")
    t = Transformer(src_file=src_file)
    assert t.root_dir is None
    assert t.src_file == src_file
    assert t.external_manuscripts == {}


def test_transformer_init_with_both():
    """Transformer can be initialized with both root_dir and src_file."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path("/root/dir")
    src_file = Path("/root/dir/my_file.rsm")
    t = Transformer(root_dir=root_dir, src_file=src_file)
    assert t.root_dir == root_dir
    assert t.src_file == src_file
    assert t.external_manuscripts == {}


def test_load_external_manuscript_no_root_dir():
    """_load_external_manuscript should raise error if root_dir not set."""
    from rsm.transformer import Transformer

    t = Transformer()
    with pytest.raises(ValueError, match="root_dir must be set"):
        t._load_external_manuscript("definitions/def.rsm")


def test_load_external_manuscript_file_not_found():
    """_load_external_manuscript should raise FileNotFoundError if file doesn't exist."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"
    t = Transformer(root_dir=root_dir)

    with pytest.raises(FileNotFoundError, match="nonexistent.rsm"):
        t._load_external_manuscript("definitions/nonexistent.rsm")


def test_load_external_manuscript_success():
    """_load_external_manuscript should successfully load and parse external file."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"
    t = Transformer(root_dir=root_dir)

    manuscript, labels_map = t._load_external_manuscript("definitions/def.rsm")

    assert manuscript is not None
    assert "test-def" in labels_map
    assert labels_map["test-def"].label == "test-def"


def test_load_external_manuscript_caching():
    """_load_external_manuscript should cache results."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"
    t = Transformer(root_dir=root_dir)

    # Load first time
    manuscript1, labels1 = t._load_external_manuscript("definitions/def.rsm")

    # Verify it's cached
    assert "definitions/def.rsm" in t.external_manuscripts

    # Load second time
    manuscript2, labels2 = t._load_external_manuscript("definitions/def.rsm")

    # Should be the same objects (from cache)
    assert manuscript1 is manuscript2
    assert labels1 is labels2


def test_label_to_node_internal():
    """_label_to_node should work for internal labels (existing behavior)."""
    from rsm.transformer import Transformer

    src = """
## Section {:label: my-label}

Content here.
"""

    parser = rsm.tsparser.TSParser()
    tree = parser.parse(src)

    t = Transformer()
    t.transform(tree)

    # Internal label lookup
    node = t._label_to_node("my-label")
    assert node.label == "my-label"
    assert node.__class__.__name__ == "Section"


def test_label_to_node_external():
    """_label_to_node should load external file and find label."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"
    t = Transformer(root_dir=root_dir)

    # Need to initialize the transformer by transforming an empty tree
    src = ""
    parser = rsm.tsparser.TSParser()
    tree = parser.parse(src)
    t.transform(tree)

    # External label lookup
    node = t._label_to_node("test-def", external_file="definitions/def.rsm")
    assert node.label == "test-def"
    assert node.__class__.__name__ == "Section"


def test_label_to_node_external_not_found():
    """_label_to_node should return Error node if external label not found."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"
    t = Transformer(root_dir=root_dir)

    # Need to initialize the transformer
    src = ""
    parser = rsm.tsparser.TSParser()
    tree = parser.parse(src)
    t.transform(tree)

    # External label that doesn't exist
    node = t._label_to_node("nonexistent-label", external_file="definitions/def.rsm")
    assert node.__class__.__name__ == "Error"


def test_label_to_node_external_file_not_found():
    """_label_to_node should return Error node if external file not found."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"
    t = Transformer(root_dir=root_dir)

    # Need to initialize the transformer
    src = ""
    parser = rsm.tsparser.TSParser()
    tree = parser.parse(src)
    t.transform(tree)

    # External file that doesn't exist
    node = t._label_to_node("any-label", external_file="nonexistent/file.rsm")
    assert node.__class__.__name__ == "Error"


def test_resolve_pending_references_external():
    """resolve_pending_references should resolve external references."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"

    # Parse the main.rsm file which contains an external reference
    src = """# Main Document

This document references :ref:definitions/def/test-def::.
"""
    parser = rsm.tsparser.TSParser()
    tree = parser.parse(src)

    # Transform with root_dir set
    t = Transformer(root_dir=root_dir)
    transformed = t.transform(tree)

    # Find the reference node
    refs = [
        node
        for node in transformed.traverse()
        if node.__class__.__name__ == "Reference"
    ]
    assert len(refs) == 1

    ref = refs[0]
    assert ref.external_file == "definitions/def.rsm"
    assert ref.target.label == "test-def"
    assert ref.target.__class__.__name__ == "Section"


def test_label_to_node_external_empty_label():
    """Empty label should resolve to the external manuscript itself."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"
    t = Transformer(root_dir=root_dir)

    src = ""
    parser = rsm.tsparser.TSParser()
    tree = parser.parse(src)
    t.transform(tree)

    node = t._label_to_node("", external_file="definitions/def.rsm")
    assert node.__class__.__name__ == "Manuscript"


def test_resolve_pending_references_external_empty_label():
    """Whole-document ref (:ref:file/::) should resolve to external manuscript."""
    from pathlib import Path

    from rsm.transformer import Transformer

    root_dir = Path(__file__).parent / "fixtures/crossref"

    src = """# Main Document

This document references :ref:definitions/def/::.
"""
    parser = rsm.tsparser.TSParser()
    tree = parser.parse(src)

    t = Transformer(root_dir=root_dir)
    transformed = t.transform(tree)

    refs = [
        node
        for node in transformed.traverse()
        if node.__class__.__name__ == "Reference"
    ]
    assert len(refs) == 1

    ref = refs[0]
    assert ref.external_file == "definitions/def.rsm"
    assert ref.target.__class__.__name__ == "Manuscript"


def test_slash_in_text_is_not_delimiter():
    """Regression: slash was treated as emphasis delimiter in the scanner, breaking
    text containing URLs or DOIs like 10.1093/comnet/cnaa007."""
    compare_have_want(
        have="""\
        # Title

        Text with doi:10.1093/comnet/cnaa007 in it.
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <h1>Title</h1>

        <div class="paragraph" data-nodeid="1">

        <p>Text with doi:10.1093/comnet/cnaa007 in it.</p>

        </div>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_bibtex_keys_do_not_leak_into_body_text():
    """Regression: bibtex field names (number, title, author, etc.) were promoted to
    global keywords by tree-sitter, causing parse errors when they appeared at the start
    of a continuation line in body text."""
    compare_have_want(
        have="""\
        # Title

        Something something
        number of paths.
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <h1>Title</h1>

        <div class="paragraph" data-nodeid="1">

        <p>Something something number of paths.</p>

        </div>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_space_kept_between_math_and_citation():
    """A citation or reference immediately after inline math must keep the
    separating space. The space-insertion pass only treated Span/Construct/Math
    as inline, so `$x$ :cite:..` and `$x$ :ref:..` rendered glued ("x[1]").
    """
    import rsm.nodes as nodes

    src = (
        "# T\n\n"
        "count by $x$ :cite:bar:: and $y$ :ref:lbl:: end.\n\n"
        "## S\n  {:label: lbl}\n\n"
        ":bibliography:\n  :bibitem:bar Foo 2020::\n::\n"
    )
    app = rsm.app.ProcessorApp(plain=src)
    app.run()
    para = next(app.translator.tree.traverse(nodeclass=nodes.Paragraph))
    kinds = [type(c).__name__ for c in para.children]
    # a separating Text (the space) must precede both the Cite and the Reference
    assert kinds[kinds.index("Cite") - 1] == "Text"
    assert kinds[kinds.index("Reference") - 1] == "Text"
