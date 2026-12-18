.. _reading-copying:

Copying text
============

Text copied from an RSM page is plain text, with every formula written in
LaTeX, so it can be pasted into a LaTeX document, an email or a chat. This
works with the keyboard shortcut, the Copy item of the right-click menu, and
the Copy button that a phone shows for selected text.

- A formula in a sentence is copied between single dollar signs, such as
  ``$a^2 + b^2$``.
- A displayed equation is copied on a line of its own between double dollar
  signs, without its number.
- A formula that the selection only partly covers is copied whole.
- A symbol that the reader renamed in the Notation view is copied as the
  reader sees it.
- Numbers and controls that RSM draws around blocks, such as step numbers and
  fold buttons, are left out. A reference keeps its text, such as "Step ⟨1⟩".
- Blocks are separated by a blank line, and code keeps its spaces and lines.

Select a few lines below, copy them, and paste them anywhere to see the
result.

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

Text typed into a field on the page, such as a search box, is copied as the
browser copies it.
