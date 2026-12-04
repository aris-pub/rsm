from conftest import compare_have_want


def test_simple():
    compare_have_want(
        have="""\
        ## Section

        Lorem ipsum.
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Section</span></h2>

        <div class="paragraph" data-nodeid="2">

        <p>Lorem ipsum.</p>

        </div>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_subsections():
    compare_have_want(
        have="""\
        ## Section

        Lorem ipsum.

        ### Sub section

        Foo

        #### Sub sub section

        Bar

        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <section id="sec-1" class="section level-2" data-nodeid="1">

        <h2><span class="secnum">1</span><span class="secnum-punct">. </span><span class="sectitle">Section</span></h2>

        <div class="paragraph" data-nodeid="2">

        <p>Lorem ipsum.</p>

        </div>

        <section id="sec-1.1" class="subsection level-3" data-nodeid="4">

        <h3><span class="secnum">1.1</span><span class="secnum-punct">. </span><span class="sectitle">Sub section</span></h3>

        <div class="paragraph" data-nodeid="5">

        <p>Foo</p>

        </div>

        <section id="sec-1.1.1" class="subsubsection level-4" data-nodeid="7">

        <h4><span class="secnum">1.1.1</span><span class="secnum-punct">. </span><span class="sectitle">Sub sub section</span></h4>

        <div class="paragraph" data-nodeid="8">

        <p>Bar</p>

        </div>

        </section>

        </section>

        </section>

        </section>

        </div>

        </main>

        </body>
        """,
    )
