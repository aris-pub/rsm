# Book Tokens

Book keeps BRAIID's token names and adds its own. This file lists the values that Book changes and the tokens that only Book has. For the tokens that Book shares with BRAIID, see `../braiid/TOKENS.md`. Every value in Book's own rules is a token, and `tests/test_book_tokens.py` checks it.

---

## The unit: one line of text

Book's unit is one line of body text:

```
--text-size: calc(1.0625rem * var(--reading-scale));
--line: calc(var(--text-size) * var(--body-line-height));
```

At the Normal Reading size that is 17px times 1.5, 25.5px. Every vertical space in the text column is a multiple of `--line`:

| Token | Value | Use |
|-------|-------|-----|
| `space-proof` | 0.25 line | Between the parts of a proof |
| `space-block` | 0.5 line | Below a block |
| `space-after-heading` | 0.5 line | Below a heading |
| `heading-inner` | 0.25 line | Above and below a heading's text |
| `title-inner` | 0.5 line | Above and below the title |
| `space-result` | 1 line | Above and below a theorem-like block |
| `space-subsection` | 1.5 lines | Above a subsection |
| `space-section` | 2 lines | Above a section |

Paragraphs follow each other with no space and a first line indent of `paragraph-indent` (1.5em).

The chunk (3rem) still sets the handrail zones and the widths, as in BRAIID.

---

## Type

| Token | Value | Use |
|-------|-------|-----|
| `font-size-base` | 106.25% | Text size: 17px on a 16px root, because Newsreader has a small x-height. The Reading sizes scale it. |
| `font-face-book` | Newsreader | Text and headings |
| `font-face-sans` | Source Sans 3 | The Reading panel's Sans face |
| `font-face-legible` | Atkinson Hyperlegible | The Reading panel's Legible face |
| `h1-size` | 2.5rem | Title |
| `h2-size` | 1.375rem | Section |
| `h3-size` | 1.1875rem | Subsection |
| `h4-size`, `h5-size` | 1.0625rem | Lower headings |
| `body-numerals` | old-style, proportional | Figures in the text |
| `lining`, `lining-tabular` | lining figures | Numbers in the margins, plates and circles |

Line heights other than 1 are tokens too: `menu-leading` (1.4) is the line height of the handrail menu and its box of blocks, so that the rows are as tall as BRAIID's.

Letter spacing is a `letter-spacing-*` token: `tight` (title), `label` (block labels), `caps` (author names), `caps-wide` (small capital controls), `caption` (caption labels), `panel` (sidebar titles), `eyebrow` (Abstract, Table of Contents), `circle` (footnote numbers of two or more digits).

The Normal Reading width is 15 chunks, about 75 characters of Book's text.

---

## Colour

Book's page is warm paper with dark ink. The gray ramp (`gray-0` to `gray-1000`) is warm, with a light and a dark value for each step.

### Accent ramps

Each ramp has eleven steps (50 to 950), each a light and a dark value. They share the lightness steps of the oxblood and differ in hue and chroma.

| `:accent:` | Ramp |
|------------|------|
| none | `oxblood-*` (Book's default) |
| red | `oxblood-*` |
| blue | `book-blue-*` |
| green | `book-green-*` |
| orange | `book-orange-*` |
| yellow | `book-yellow-*` |
| purple | `book-purple-*` |
| pink | `book-pink-*` |
| gray | `book-gray-*` |

`[data-accent="..."]` points `primary-*` at the ramp, and every accent colour in Book reads `primary-*`. In both themes, step 700 on the page (links, numbers), step 800 on the page (labels), step 800 on a 12% tint of step 700 (citation plates) and the page on step 700 (footnote circles) all clear 4.5:1.

### Semantic colours

| Token | Value | Use |
|-------|-------|-----|
| `surface-page` | `gray-0` | The page |
| `text-body` | `gray-950` light, `gray-900` dark | Text |
| `text-subtle` | `gray-750` | Proof labels, notes, margin text |
| `link-default` | `primary-700` | Links and references |
| `thread-color` | `gray-500` | Threads, label hairlines and closing rules |
| `thread-theorem` | `primary-600` mixed with `gray-400` | The thread and hairline of a result |
| `thread-hover` | `text-body` | The part of a thread that belongs to a hovered paragraph or equation |
| `label-color` | `primary-800` | Block labels |
| `cite-plate-fill` | 12% of `primary-700` on the page | Citation plates |
| `note-circle-fill` | `primary-700` | Footnote circles |

---

## Handrail threads

| Token | Value | Use |
|-------|-------|-----|
| `thread-weight` | 1px | Threads, hairlines and rules |
| `node-size` | 0.5rem | A block's node |
| `node-size-small` | 0.3125rem | A step's or a paragraph's node |
| `node-size-result` | 0.5625rem | A result's or a proof's node |
| `node-title`, `node-h2`, `node-h3` | 0.75, 0.625, 0.5rem | Heading nodes by level |
| `node-ring` | 1.5px | The ring of a hollow node (proofs, asides) |
| `end-tick` | 0.375rem | The tick that ends a thread |
| `end-tick-folded` | 1.5rem | The tick of a folded block |
| `end-tick-labeled` | 1.5 zones | The tick that turns into a closing rule |
| `knob-size` | 1.25rem | The round menu button on a block's node |
| `knob-ring` | 1.5px | The ring of the menu button |
| `knob-rest` | 0.4 | The button's scale before it grows out of the node |
| `knob-surface`, `knob-color` | `surface-page`, `text-body` | The button's fill and dots |
| `knob-press` | `surface-hint` | The fill of the button or chevron under the pointer |
| `knob-icon` | 0.8rem | The size of the button's dots |
| `knob-icon-turn` | 90deg | Turns the dots to lie across the thread |
| `knob-time` | 0.15s | How long the button takes to grow |
| `chevron-size`, `chevron-icon` | 1rem, 0.85rem | The fold chevron and its icon |
| `chevron-gap` | 0.125rem | The space between the chevron and the button |
| `chevron-color`, `chevron-hover-color` | `text-subtle`, `text-body` | The chevron at rest and under the pointer |
| `close-short` | 2.5rem | A result's closing rule |
| `qed-size` | 0.6em | The open square that ends a proof |
