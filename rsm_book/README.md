# Book

**A second design system for RSM pages, next to BRAIID**

Book sets an RSM page in the manner of a printed book or journal: one serif face for text and headings, small capital labels, a warm paper page with dark ink, and an oxblood accent. Handrails are hairline threads with a node on the first line of each block. Book behaves like BRAIID everywhere: the same handrails, menus, folding, sidebar, tooltips, touch rules and print layout. Only the look is different.

---

## Choosing Book

A document chooses its design system with the `:theme:` key in its config block:

```
:config: {
  :theme: book
}
::
```

The build option `--theme book` (or `--theme braiid`) wins over the key. Without either, the page uses BRAIID. An unknown value is logged and the default is used, and under `--strict` it stops the build.

The translator writes the choice on the page as `data-theme` on the html element. Scripts read the design system from that attribute.

---

## One stylesheet or the other

Book is a complete stylesheet of its own, `book.css`, and not an override on BRAIID. A page loads either `braiid.css` or `book.css`, never both. `book.css` started as a copy of `braiid.css`. Its token block at the top holds Book's palette, accent ramps and faces, and the section "Book components" at the end holds Book's own rules. That section is outside any cascade layer, so it wins over the rules that Book keeps from its BRAIID start.

The two design systems read the same HTML. Punctuation stays in the page as text, in elements of its own, so copy and paste keeps it: the colon or period of a block label, the period after a section or contents number, and the brackets and commas of numeric citations. BRAIID shows it and Book hides it. A step number is written in the number column and at the start of the step's first line, and each design system hides one. The contents carry both BRAIID's list and graph buttons and Book's Graph switch.

---

## What Book looks like

- **Handrails**: a hairline thread runs the length of each block, with a node on its first line. The node's shape tells the kind of block, and a heading's node size shows its level. A short tick marks where a block ends.
- **Headings**: the section number in the accent at the left of the text column, with every title at the same indent after it.
- **Theorems and proofs**: the label in small capitals on a hairline that runs to the right edge. A result closes with a short rule, a proof with a full rule that ends in an open square. A sketch has no closing mark. Statements are upright.
- **Step numbers** open the first line of the step, in bold accent figures.
- **Scale**: text is 17px with a leading of 1.5. Paragraphs follow each other with no gap and a first line indent.
- **Title page**: the title, the authors and the abstract heading are centred. Author details are margin items, like asides and figure captions: in the margin column where it fits, under the names where it does not. The author block never folds.
- **Contents**: the list is always shown, with hanging numbers, italic subsections and dotted leaders. One switch labelled Graph adds the graph beside the list, or under it on a phone.
- **Tooltips**: a flat paper slip with a hairline border and an accent rule along its top.
- **Citations**: numeric citations are numbers on pale accent plates. Author-year citations stay text in parentheses, in the link colour.
- **Footnotes**: numbers in solid accent circles, for any number of digits.
- **Asides** hang from a hairline thread with a hollow node, in italic.
- **Figures**: a run-in caption label in accent small capitals.
- **Bibliography**: large light accent numerals.
- **Minimap**: a thread with round nodes for sections and small squares for figures.

---

## Accents

Each `:accent:` value has a Book ramp. Book's red is its oxblood, which is also its default accent. The other ramps use the same lightness steps as the oxblood with their own hue. See `TOKENS.md`.

---

## Fonts

Book's face is Newsreader, loaded from Google Fonts. The Typeface row of the Reading panel stays and switches Book's text face: Serif is Newsreader, Sans is Source Sans 3, and Legible is Atkinson Hyperlegible. A standalone page fetches nothing, so it uses a system serif stack instead (`system-fonts.css`), as BRAIID's standalone page uses system fonts. A folder build loads Book's fonts the way it loads BRAIID's: the page head loads them without making the page wait, its copy of book.css has no font imports, and the page shows in fallback fonts until they arrive.

---

## HTML only

Book is a design system for HTML pages. Export to LaTeX and PDF keeps BRAIID's LaTeX style (`braiid/braiid.sty`).

---

## Files

| File | Contents |
|------|----------|
| `book.css` | The whole stylesheet |
| `system-fonts.css` | The system font stacks of a standalone Book page |
| `TOKENS.md` | Book's tokens and its unit |
