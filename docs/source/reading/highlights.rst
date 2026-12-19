.. _reading-highlights:

Highlights
==========

A reader can highlight text on an RSM page in five colors: yellow, green,
blue, pink and purple. Highlights are saved in the reader's browser for that
page, and they are there again on the next visit.

Making a highlight
------------------

Select some text. A row of the five colors appears above the selection, or
below it when there is no room above. Click a color to highlight the text in
that color. Press ``m`` instead to highlight it in the last color used, or in
yellow before any color has been used.

On a phone, the bar at the bottom of the screen shows the five colors in
place of its buttons while text is selected. Tap a color to highlight the
text. A page built without the sidebar has no bar, and the row of colors
appears by the selection, as on a computer.

- A formula that the selection touches is highlighted whole.
- A displayed equation is colored around the formula only. Its number stays
  uncolored.
- Two highlights can overlap. The newer one shows its color where they
  overlap.
- Each highlight gets a dot in its color on the minimap, at its place in the
  page.

Changing and removing a highlight
---------------------------------

Click a highlight to show the row of colors again, with the highlight's color
circled. Click another color to change the highlight to it, or click the
trash can at the end of the row to remove the highlight. Pressing ``m`` while the
row is open also removes the highlight, and so does selecting text inside a
highlight and pressing ``m``. Where two highlights overlap, a click there
picks the newer one.

Clicking a highlight also selects its words. While the row is open, the
highlight follows the selection: Shift+click, or Shift and the arrow keys,
change which words it covers. On a phone, a tap on a highlight selects its
words, and dragging the phone's selection handles changes them. A new
selection made elsewhere ends the change, and the row of colors then makes a
new highlight. The change is saved when the row closes, by a click or tap
outside, ``Escape`` or a color. A highlight keeps its last words when the
selection is emptied or moves out of the page's text.

A link inside a highlight works as it does elsewhere: a click on it shows its
tooltip or follows it. A click on any other part of the highlight shows the
row of colors.

``Escape`` closes the row of colors. With the keyboard, ``Tab`` moves into
the row, the left and right arrow keys move between the colors, and
``Enter`` chooses one.

Highlights in pinned blocks and tooltips
----------------------------------------

Pinned blocks, the tooltips of references and the blocks in the **Proof
state** view show the same highlights as the page. A highlight can be made,
changed or removed in them in the same way as on the page, and the change
shows on the page and in every copy. A tooltip stays open while its text is
selected or the row of colors is open.

Try it on the page below: select a few words, choose a color, and then click
the highlight.

.. rsm::
   :height: 300
   :layout: stacked

   # Sums of squares

   The numbers $3$, $4$ and $5$ satisfy

   $$ {:label: eq-pyth}
   3^2 + 4^2 = 5^2,
   $$

   and so do $5$, $12$ and $13$. A triple of whole numbers $a$, $b$, $c$
   with $a^2 + b^2 = c^2$ is a Pythagorean triple.

When a page is built again
--------------------------

A highlight stays on its text when the author builds the page again. A
highlight whose text was changed or removed is deleted.

An author can build a page without highlights with
``rsm build --no-highlights``. See :ref:`cli-build`.
