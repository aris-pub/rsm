import re

import rsm
from conftest import compare_have_want


def test_simple():
    compare_have_want(
        have="""\
        :theorem:

        All $X$ are $Y$.

        ::

        :proof:

        :step: Axiom.::

        ::
        """,
        want=r"""        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <div class="theorem" data-nodeid="1">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1<span class="span label-punct">.</span></span></p>

        </div>

        <div class="paragraph" data-nodeid="2">

        <p>All <span class="math" data-nodeid="4">\(X\)</span> are <span class="math" data-nodeid="7">\(Y\)</span>.</p>

        </div>

        </div>

        <div class="proof" data-steps="1" data-nodeid="10">

        <div class="paragraph hr-label">

        <p><span class="span label">Proof<span class="span label-punct">.</span></span></p>

        </div>

        <div class="step last" data-nodeid="11">

        <div class="statement" data-nodeid="12">

        <div class="paragraph" data-nodeid="13">

        <p><span class="stepnum-runin">⟨1⟩</span>Axiom.</p>

        </div>

        </div>

        </div>

        <div class="halmos"></div>

        </div>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_empty_proof():
    compare_have_want(
        have="""\
        :theorem:

        Theorem contents.

        ::

        :proof:

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <div class="theorem" data-nodeid="1">

        <div class="paragraph hr-label">

        <p><span class="span label">Theorem 1<span class="span label-punct">.</span></span></p>

        </div>

        <div class="paragraph" data-nodeid="2">

        <p>Theorem contents.</p>

        </div>

        </div>

        <div class="proof" data-nodeid="4">

        <div class="paragraph hr-label">

        <p><span class="span label">Proof<span class="span label-punct">.</span></span></p>

        </div>

        <div class="halmos"></div>

        </div>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_sub_step():
    compare_have_want(
        have="""\
        :proof:

          :step: Top level step.

            :pf:

            :step: Sub-step.

              :pf: Sub-proof.::

            ::

            ::
          ::

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <div class="proof" data-steps="1" data-nodeid="1">

        <div class="paragraph hr-label">

        <p><span class="span label">Proof<span class="span label-punct">.</span></span></p>

        </div>

        <div class="step last" data-nodeid="2">

        <div class="statement" data-nodeid="3">

        <div class="paragraph" data-nodeid="4">

        <p><span class="stepnum-runin">⟨1⟩</span>Top level step.</p>

        </div>

        </div>

        <div class="subproof" data-nodeid="6">

        <div class="step" data-nodeid="7">

        <div class="statement" data-nodeid="8">

        <div class="paragraph" data-nodeid="9">

        <p><span class="stepnum-runin">⟨1.1⟩</span><span class="hyphenated">Sub-step.</span></p>

        </div>

        </div>

        <div class="subproof" data-nodeid="11">

        <div class="paragraph" data-nodeid="12">

        <p><span class="hyphenated">Sub-proof.</span></p>

        </div>

        </div>

        </div>

        </div>

        </div>

        <div class="halmos"></div>

        </div>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_two_steps():
    compare_have_want(
        have="""\
        :proof:

          :step: First step.::

          :step: Secon step.::

        ::
        """,
        want="""\
        <body data-lang="en" data-typography="sans-serif">

        <main class="manuscriptwrapper">

        <div class="manuscript" data-nodeid="0">

        <section class="level-1">

        <div class="proof" data-steps="2" data-nodeid="1">

        <div class="paragraph hr-label">

        <p><span class="span label">Proof<span class="span label-punct">.</span></span></p>

        </div>

        <div class="step" data-nodeid="2">

        <div class="statement" data-nodeid="3">

        <div class="paragraph" data-nodeid="4">

        <p><span class="stepnum-runin">⟨1⟩</span>First step.</p>

        </div>

        </div>

        </div>

        <div class="step last" data-nodeid="6">

        <div class="statement" data-nodeid="7">

        <div class="paragraph" data-nodeid="8">

        <p><span class="stepnum-runin">⟨2⟩</span>Secon step.</p>

        </div>

        </div>

        </div>

        <div class="halmos"></div>

        </div>

        </section>

        </div>

        </main>

        </body>
        """,
    )


def test_subproof_of_only_inline_math_before_halmos():
    src = """\
:proof:

:step: $a = 2c$.

  :pf: $a = 2c$ ::

::

::
"""
    html = rsm.render(src, handrails=False, strict=True)
    html = re.sub(r' data-nodeid="\d+"', "", html)
    subproof = html[html.index('<div class="subproof"') :]
    assert '<p><span class="math">\\(a = 2c\\)</span></p>' in subproof
