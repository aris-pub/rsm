from conftest import compare_have_want


def test_simple():
    compare_have_want(
        have="""
        ## Foo

        :appendix:

        ## Bar
        """,
        want="""
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Foo</span></h2>

        </section>

        <section id="sec-A" class="section level-2" data-nodeid="3">

        <h2><span class="secnum">A</span><span class="secnum-punct">. </span><span class="sectitle">Bar</span></h2>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_subsection():
    compare_have_want(
        have="""
        ## Foo
        ### Sub Foo

        :appendix:

        ## Bar
        ### Sub Bar
        """,
        want="""
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Foo</span></h2>

        <section id="sec-1.1" class="subsection level-3" data-nodeid="2">

        <h3><span class="secnum">1.1</span><span class="secnum-punct">. </span><span class="sectitle">Sub Foo</span></h3>

        </section>

        </section>

        <section id="sec-A" class="section level-2" data-nodeid="4">

        <h2><span class="secnum">A</span><span class="secnum-punct">. </span><span class="sectitle">Bar</span></h2>

        <section id="sec-A.1" class="subsection level-3" data-nodeid="5">

        <h3><span class="secnum">A.1</span><span class="secnum-punct">. </span><span class="sectitle">Sub Bar</span></h3>

        </section>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_theorem():
    compare_have_want(
        have="""
        ## Foo
        ### Sub Foo

        :theorem: ::

        :appendix:

        ## Bar
        ### Sub Bar

        :theorem: ::
        """,
        want="""
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Foo</span></h2>

        <section id="sec-1.1" class="subsection level-3" data-nodeid="2">

        <h3><span class="secnum">1.1</span><span class="secnum-punct">. </span><span class="sectitle">Sub Foo</span></h3>

        <div class="theorem" data-nodeid="3">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1.1<span class="span label-punct">.</span></span></p>

        </div>

        </div>

        </section>

        </section>

        <section id="sec-A" class="section level-2" data-nodeid="5">

        <h2><span class="secnum">A</span><span class="secnum-punct">. </span><span class="sectitle">Bar</span></h2>

        <section id="sec-A.1" class="subsection level-3" data-nodeid="6">

        <h3><span class="secnum">A.1</span><span class="secnum-punct">. </span><span class="sectitle">Sub Bar</span></h3>

        <div class="theorem" data-nodeid="7">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem A.1<span class="span label-punct">.</span></span></p>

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


def test_section_reftext():
    compare_have_want(
        have="""
        :ref:app::

        :appendix:

        ## Foo bar {:label: app}
        """,
        want="""
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <div class="paragraph" data-nodeid="1">

        <p><a class="reference" href="#app">Appendix A</a></p>

        </div>

        <section id="app" class="section level-2" data-nodeid="4">

        <h2><span class="secnum">A</span><span class="secnum-punct">. </span><span class="sectitle">Foo bar</span></h2>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )
