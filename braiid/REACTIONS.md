# Reader reactions

Readers of an RSM page can leave a reaction on a block (a paragraph, a theorem, a proof
step). Each reaction is a small icon, and it reaches the author of the paper. This file
records the design of the icons. Nothing here is built yet.

## The seven reactions

| Reaction | What the reader is saying | Icon (Tabler, filled) |
|---|---|---|
| Delightful | I enjoyed this. | `heart` |
| Important | This matters. | `alert-triangle` |
| Inspiring | This gave me an idea. | `star` |
| Clear | I understood this. | `circle-check` |
| Unclear | I did not understand this. | `help-square-rounded` |
| Useful | I can use this. | `bookmark` |
| Citable | I would cite this. | `quote` |

Icons come from Tabler Icons 3.44, the version that Studio uses.

## Colors

Each icon uses shades from one BRAIID color scale: a bright fill and a thin outline. The
fill looks the same in light and dark mode. The outline is dark in light mode and pale in
dark mode, so it always stands out from the page.

| Reaction | Scale | Fill, light | Fill, dark | Outline, light | Outline, dark |
|---|---|---|---|---|---|
| Delightful | red | 500 | 700 | 800 | 950 |
| Important | orange | 400 | 800 | 800 | 950 |
| Inspiring | yellow | 400 | 800 | 800 | 950 |
| Clear | green | 400 | 800 | 800 | 950 |
| Unclear | pink | 400 | 800 | 800 | 950 |
| Useful | blue | 500 | 700 | 800 | 950 |
| Citable | purple | 500 | 700 | 800 | 950 |

The dark-mode numbers differ from the light-mode ones because BRAIID's dark scales run the
other way: in dark mode, higher numbers are lighter.

The red, orange, yellow, green and purple scales were changed to Tailwind's (green is
Tailwind's teal), so the icons and the rest of BRAIID use the same colors. Blue did not
change. Pink was already Tailwind's.

## How to draw an icon

1. Draw the outer edge of the icon as a line in the outline color, 2 units wide in Tabler's
   24 by 24 box.
2. Draw the filled icon on top. It covers the inside half of the line, so a thin rim of
   about 1 pixel shows at normal size.
3. For the three icons with a mark inside (the "!" in Important, the check in Clear, the
   "?" in Unclear), fill the mark with the outline color. The mark is never a hole, so the
   page never shows through it.

Tabler draws the edge and the mark as one shape, and CSS cannot separate them. They were
separated ahead of time and saved in `reaction-icons.json`, next to this file:

- `outer_edge` is the path for step 1.
- `mark` is the path for step 3. It is empty for icons with no mark.

## Not decided yet

- Whether readers see the counts on the page, or only the author does.
- Whether a reaction carries the reader's name. The plan is that the author chooses.
- Other rules the author controls, such as how many reactions a day reach them.
- A trust reaction ("this convinced me"). It was left out until the rules on named
  reactions are settled.
- The button that opens the reactions, and where the menu sits on a phone.
- Labels and keyboard use for screen readers.
- Where reactions are stored, and whether they work on papers outside RSM, for example
  through a browser extension.
