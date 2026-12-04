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

Each reaction has a fill color and a thin outline. The fill is the same in light and dark
mode. The outline changes, so that it always stands out from the page.

| Reaction | Fill | Outline, light mode | Outline, dark mode |
|---|---|---|---|
| Delightful | `#EF4444` (Tailwind red-500) | `#991B1B` (red-800) | `#FECACA` (red-200) |
| Important | `#FB923C` (Tailwind orange-400) | `#9A3412` (orange-800) | `#FED7AA` (orange-200) |
| Inspiring | `#FACC15` (Tailwind yellow-400) | `#854D0E` (yellow-800) | `#FEF08A` (yellow-200) |
| Clear | `#2DD4BF` (Tailwind teal-400) | `#115E59` (teal-800) | `#99F6E4` (teal-200) |
| Unclear | `#F472B6` (Tailwind pink-400) | `#9D174D` (pink-800) | `#FBCFE8` (pink-200) |
| Useful | `#0E9AE9` (BRAIID blue-500) | `#075487` (BRAIID blue-800) | `#84CAF7` (BRAIID blue-900, dark) |
| Citable | `#A855F7` (Tailwind purple-500) | `#6B21A8` (purple-800) | `#E9D5FF` (purple-200) |

Why these colors:

- They come from the Tailwind v3 palette, which the BRAIID scales are based on.
- Useful uses BRAIID's own blue, unchanged, because that blue is used everywhere in BRAIID.
- These shades keep the seven colors as far apart from each other as possible. Orange and
  yellow were the hardest pair to tell apart in the current BRAIID scales.
- The BRAIID color scales themselves are not changed. These colors are only for the
  reaction icons.

## Contrast

An icon that carries meaning needs a contrast of at least 3:1 against the page (WCAG
1.4.11). The bright fills alone do not reach it, so the outline provides the contrast.

| Reaction | Outline contrast, light mode | Outline contrast, dark mode |
|---|---|---|
| Delightful | 8.3 | 12.4 |
| Important | 7.3 | 13.2 |
| Inspiring | 6.9 | 15.4 |
| Clear | 7.6 | 14.2 |
| Unclear | 7.9 | 12.9 |
| Useful | 8.0 | 10.0 |
| Citable | 8.7 | 13.1 |

Light mode is measured against white (`#FFFFFF`). Dark mode is measured against BRAIID's
dark page color (`#13181B`).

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
