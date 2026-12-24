.. _reading-sidebar:

The sidebar
===========

An RSM page has a sidebar with the table of contents, the notation, the proof views, the pinned blocks and the reading
settings.

On a wide window, the sidebar is a column of icons on the left. Click an icon
to open its view in a panel, and click it again, or press ``Escape``, to
close it. The text moves to the right to make room, and the part you were
reading stays in place.

On a phone, the sidebar is a bar at the bottom of the screen, with the
buttons **Document**, **Proof**, **Pinned**, **Reading** and **Copy link**. A
button opens its view in a sheet above the bar. **Document** has two tabs,
**Contents** and **Notation**, and **Proof** has two, **Steps** and
**State**.

The page remembers which view you opened last. The panel always starts
closed.


On a touch screen
-----------------

A phone or a tablet has no pointer, so taps do what pointing does on a
computer:

- In the list, the graph and the map of the Contents view, the first tap on a
  section shows its tooltip, and a second tap goes there. The steps in the
  Proof steps view and the entries of the list of proofs, which is in the
  Proof view when no proof is selected, take two taps too. In a graph, the
  first tap also lights the sections or steps that the tapped one depends on.
- A tap outside an open tooltip closes it and does nothing else.
- Press an icon button for half a second to see its name. Lifting the finger
  then does not press the button. A tap on a button that is disabled shows
  why it is disabled. The name goes away on the next tap, which does nothing
  else, or after three seconds.


Contents
--------

The sections of the document, as a list, as a graph or as a map. Switch
between the three with the buttons at the top right of the view. Each
section has a small box with its number: a filled box for a section, and an
outlined one for a subsection. A grey box marks the sections that are on
screen.

Point at a section in any of the three to read its beginning in a tooltip
next to the sidebar, and click it to go there. The tooltip has the button
that pins the section. On the keyboard, each of the three is one stop of the
``Tab`` key. The up and down arrow keys move to the next or the previous
section, and ``Enter`` goes there.

The list has every section with its name. It scrolls by itself to the
sections on screen, when you open it and while you read. When you scroll the
list yourself, it stays where you put it until you go back to the text.

In the graph, a section is below the sections to read before it. A blue line
joins a section to an earlier section that it refers to. A grey line joins a
subsection to its section, where no other line already leads there. A dashed
line leads to a later section that the text points to. Point at a section to
light the sections that it depends on.

The map shows the same marks as the map at the right edge of the window (see
:ref:`reading-minimap`): every section, subsection and figure, each with its
name, at its place in the document. The space between two names follows the
length of the document between them. The marks fill a column from top to
bottom, and a column ends before a section once it is about three quarters
full, so the map continues in the next column. Two columns show at a time,
and the edge of the next one shows at the right. The dots under the map show
which columns are showing. Swipe sideways, click a dot, or press the left and
right arrow keys to see other columns. The map opens on the columns that
hold the part you are reading, which has a grey box, as on the map at the
right edge. Highlights show as dots left of each column's line.

Click or tap a name to go there. On a phone the sheet reaches the top of the
screen while the map is chosen, and it closes when you go to a name. On a
computer the panel is twice as wide while the map is chosen, when the window
has room for that next to the text. Otherwise the panel keeps its width and
shows one column at a time.

A document without numbered sections has no Contents view, and no map.


Notation
--------

When the author declares the symbols of the document, this view lists them.
Change how a symbol is written, and the change applies everywhere in the
document:

.. rsm::
   :sidebar:
   :height: 420

   :notation:
     \eig $\lambda$ eigenvalue
   ::

   ## Spectra

   Every $\eig$ of a symmetric matrix is real, and each $\eig$ has an
   eigenvector.

Each symbol has a field with its LaTeX, a **Rename** button, a button that
scrolls to the nearest place where the symbol is used, and **↺** to go back
to the author's choice. A change applies when you press ``Enter`` or leave the
field, and every use of the symbol flashes. Click a symbol in the text to open
this view at that symbol. The page remembers your changes.


Proof steps and Proof state
---------------------------

The graph of the steps of a proof, and what is assumed and left to prove at
a step. See :ref:`reading-proofs`.


Pinned
------

Pin a block to keep a copy of it in this view while you read the rest of the
document, such as a definition that a proof keeps using. Pin a block from its
menu (**Pin**), or with the pin button at the top right of its tooltip. A
section is pinned from its tooltip, and its copy has the section's heading and
first block. Pinned blocks are listed newest first, and each can be folded on
its own. Choose **Unpin**, from the block's menu or with the button on the
copy, to remove it. Pins last until the page is reloaded.


Reading
-------

The settings for the text:

.. list-table::
   :header-rows: 1

   * - Setting
     - Choices
   * - Typeface
     - Sans, Serif, Legible
   * - Size
     - Small, Default, Large, Larger
   * - Line height
     - Tight, Normal, Loose
   * - Width
     - Narrow, Normal, Wide (not on phones)
   * - Theme
     - System, Light, Dark
   * - Minimap
     - Show or hide the map at the right edge of the window. See
       :ref:`reading-minimap`.

The settings apply to every RSM page from the same website, and the browser
remembers them. **System** follows the light or dark mode of the computer,
and pages built without the sidebar always do.


Copy a link to this view
------------------------

The last icon (**Copy link** on a phone) copies a link to the page as you
have arranged it: the blocks you folded or opened, the symbols you renamed,
the order of reordered proofs, the pinned blocks, and the place you are
reading. Someone who opens the link sees the page the same way, with a
**Shared view** label that has a **Reset to original** button. Opening such
a link does not change the settings that the browser remembers.
