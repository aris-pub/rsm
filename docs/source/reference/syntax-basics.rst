.. _ref-syntax-basics:

Syntax basics
=============

An RSM file is plain text. Paragraphs are separated by blank lines, and most
of the markup is made of tags: words between colons, such as ``:theorem:``.


Blocks and inline tags
----------------------

A **block** is a part of the document of its own, such as a theorem, a
figure or a list. It starts with its tag and ends with ``::``, and can hold
paragraphs and other blocks.

.. rsm::
   :source-only:

   :remark:
   <paragraphs and blocks>
   ::

An **inline tag** marks a piece of text inside a paragraph, such as a
reference or a span. It also ends with ``::``.

.. rsm::
   :source-only:

   Text with :span: {:strong:} <words> :: in it.

A few tags are written differently:

- Headings start with ``#``, ``##``, ``###`` or ``####``, and a section runs
  until the next heading. See :ref:`ref-sections`.
- ``$...$``, ``$$...$$``, ``**...**``, ``*...*`` and backticks are short
  forms for math, bold, italic and code. See :ref:`ref-math-code` and
  :ref:`ref-inline`.
- List items start with ``:-:`` and end at the next blank line. See
  :ref:`ref-lists`.
- ``:appendix:``, ``:qed:``, ``:prev:``, ``:prev2:`` and ``:prev3:`` stand
  alone, with no ``::``.


.. _ref-misplaced-tags:

Misplaced tags
--------------

Some tags can only be inside certain blocks:

- a ``:tab:`` inside a ``:tabs:``
- a ``:step:`` inside a ``:proof:``, a ``:pf:`` or a ``:calc:``
- a list item inside an ``:itemize:`` or an ``:enumerate:``
- a ``:caption:`` inside a ``:figure:``, a ``:table:``, a ``:video:`` or a
  ``:codeblock:``

Anywhere else, the tag is logged as an error with its line, and the page has
the same message in its place. The content of the tag comes after the message
as normal text, except for a ``:caption:``, which is left out.

A ``:tabs:`` can hold only ``:tab:`` blocks, and a ``:calc:`` only ``:step:``
blocks. Any other block written directly inside one of them comes after it on
the page, with a message before the block.

With ``--strict``, a misplaced tag stops the build. See :ref:`cli-build`.


Meta keys
---------

Meta keys go in braces right after a tag, and add information to it, such as
a label or a title. See :ref:`ref-meta-keys`.

.. rsm::

   :theorem: {:label: thm-two, :title: Two is prime}
   The number 2 is prime.
   ::

   :ref:thm-two:: is short.


Special characters
------------------

A word between colons is read as a tag, and an unknown tag is an error. To
write a colon, a dollar sign or an asterisk as itself where RSM would read it
as markup, put a backslash before it: ``\:``, ``\$``, ``\*``. A colon between
digits or letters, as in 3:4, needs no backslash.

``%`` starts a comment, which runs to the end of the line. To write a percent
sign, write ``\%``.

.. rsm::

   The tag \:theorem\: starts a theorem. It costs \$5, or 50\% off.
