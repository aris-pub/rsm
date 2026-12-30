# Changelog

## [2.9.2] - 2026-12-30

### Changed

- On a touch screen, a folded block has its arrow at the right end of its first line, and one tap on it opens the block. A block that starts folded, with `:collapsed:`, keeps the arrow while it is open, so one tap folds it again. The arrow was hidden there, so opening a block took two taps: one on the dots and one on Expand. Collapse and Expand stay in the menu of every block that folds. An icon of the block is below the arrow.

### Fixed

- On a touch screen, a theorem, a proof or a sketch directly inside a remark, a definition, an example, an exercise, a problem or a similar block shows its dots all the time, as it does outside such a block. They were hidden until a tap on the block.

## [2.9.1] - 2026-12-24

### Fixed

- In a page that shows a paper inside its own page, as Studio does, the sidebar panel ends inside the paper's frame. It could run past the bottom of the window, which cut off the last rows of the map and of a long table of contents.
- A `:tab:` outside a `:tabs:`, a `:step:` outside a proof and a list item outside a list are reported as errors at their lines, and the rest of the document is built. The page has the error and then the content of the tag as normal text. A block other than a `:tab:` directly in a `:tabs:`, or other than a `:step:` directly in a `:calc:`, comes after the container, with an error before it. A syntax error in one of these two containers is reported right after it. Before, each of these ended the build with a Python exception.
- `--strict` stops the build at a misplaced tag: the cases above, and a `:caption:` outside a `:figure:`, a `:table:`, a `:video:` or a `:codeblock:`. The error gives the line and column of each one. Before, `--strict` built the page in spite of such a caption.
- A `<`, `>` or `&` in the text of an error on the page, such as the title of a misplaced `:tab:`, is shown as written. Before, it was read as HTML.

## [2.9.0] - 2026-12-24

### Changed

- The table of contents, the graph of sections, the map and the graph of a proof's steps have one look. Each numbered section or step has a small box with its number: filled on the top level, outlined below it. In the Contents view of the sidebar, List is one column of boxes with names, Graph has the same boxes in rows, and Map has them on the line of each column. A section with no number has no box.
- In the graphs, a section or a step is below the ones to read before it. The lines have no arrowheads, there is no dot for the paper as a whole, and the line from a section to its subsection is drawn only where no other line leads there. A pointer to a later section is a dashed grey line. In the graph of a proof, the Goal is in the last row and a result proved elsewhere has a dashed outline. The text of the boxes keeps its size, and a graph that is larger than its panel scrolls.
- A grey box marks the sections on screen in List and Graph, as in Map. The list scrolls by itself to keep that box in view, when the panel opens and while the reader reads. It stays where the reader scrolls it, until the reader goes back to the text.
- Every row and box of the Contents view has the tooltip of a reference, with its pin button. On a computer it opens beside the sidebar and covers none of it. On a touch screen the first tap on a name in Map opens the tooltip and the second one goes there, as in List and Graph.
- List and Graph are each one stop of the Tab key, and the up and down arrow keys move between the sections, as in Map.
- The list of a `:toc:` has the same boxes, with names as large as the text, in two columns where the text is wide enough. Its graph is as wide as in the sidebar, in the middle of the text. Book keeps its own list in the paper.
- The graph in the page's HTML is a `<div class="toc-tree">` that holds one link for each box and an SVG with the lines. It was one SVG.

### Fixed

- Math in a section title is drawn as math in the List and the Map of the Contents view. The list showed its LaTeX source.
- The numbers in the graph of sections no longer overlap on a paper with many subsections.
- Without `--from`, `rsm import` takes the input format from the file extension: `.tex` is LaTeX, `.md` and `.markdown` are Markdown, `.docx` is Word and `.html` is HTML. A folder or an archive is read as LaTeX. For a file with another extension, the import stops with an error that asks for `--from`. It read every file, folder and archive as Markdown, so a LaTeX paper gave an empty file with no error.
- A :caption: outside a :figure:, a :table:, a :video: or a :codeblock: is reported as an error at its line, and the rest of the document is built. The page shows the error in place of the caption. Before, the build ended with a Python exception.
- When the web fonts arrive late, the math in a reference tooltip is redrawn with them, as the math on the page is. It kept the size that it had with the fallback font.
- A page that shows a paper inside its own page, as Studio does, now shows the paper's `:typography:`, `:accent:` and `:no-minimap:`. The paper's `main` element carries its language (`lang`), `data-accent`, `data-typography` and `data-minimap`, and the tooltips, the handrail menu and the other boxes that RSM adds to the page get the paper's accent and typeface. The host page keeps its own accent, typeface and language. On an RSM page, `body` no longer carries `data-accent`, `data-lang`, `data-typography` or `data-minimap`, and the page looks the same as before.
- On a paper with `:typography: serif`, the Sans and Legible choices of the Reading panel now change the typeface, in BRAIID and Book. A reader who has not chosen a typeface still sees the author's.

## [2.8.0] - 2026-12-21

### Added

- The Contents view of the sidebar has a third choice beside List and Graph: Map. The map shows every section, subsection and figure that the minimap marks, each with its name, at its place in the paper, so that the space between two names follows the length of the paper between them. The names fill columns from top to bottom, a column ends before a section once it is about three quarters full, and the map continues in the next column. Two columns show at a time with the edge of the next one at the right, and dots under the map show which columns are showing. Readers move to other columns by swiping, by clicking the dots or with the left and right arrow keys, and the map opens on the columns that hold the reader's place. The part of the paper on screen has a grey box and highlights show as dots, as on the minimap. A click or tap on a name goes there and changes the address as a Contents entry does, and the up and down arrow keys move between names. On phones the sheet reaches the top of the screen while Map is chosen and closes after a tap on a name. On computers the panel is twice as wide while Map is chosen when the window has room for that beside the text, and otherwise shows one column at a time. The choice is remembered with the other sidebar views, and the map works when the minimap is turned off. The Book theme has the map too, drawn with its own thread and nodes.

### Changed

- On phones the minimap marks only the top-level sections, and a tap anywhere on the strip shows the name of the nearest one. A second tap on the same mark, or a tap on the name, goes there. Dragging along the strip still scrolls, and it now shows the name of the section that it passes. The name stays three seconds after the finger lifts, takes taps over a band one chunk tall, and keeps the strip showing. Highlight dots stay on the phone strip, and the strip on computers is unchanged.
- The Reading setting that hides the minimap is called Minimap, as Map is now a choice of the Contents view.

## [2.7.0] - 2026-12-19

### Added

- Readers can change which words a highlight covers. Clicking or tapping a highlight selects its words with the browser's selection, and the highlight follows the selection while its row of colors is open: Shift+click or Shift and the arrow keys on a computer, or the selection handles on a phone, change its words. A new selection made elsewhere, where both ends move at once, ends the change and shows the row for a new highlight. The change is saved when the row closes, and the selection is then removed. A page that stores readers' highlights itself gets the event `rsm:highlight` with the action `move` once, when the row closes and only if the words changed, with a copy of the whole highlight with its new `start`, `end` and `text`.

### Changed

- The reader sidebar takes the design of Studio's drawers, on computers and phones. Each view has a heading box with its name and the view sits in a card below it. The tabs and the Reading settings use Studio's segmented switches, and Rename is a smaller button. The switch between the Contents list and graph sits in the top right corner of the Contents card. Each pinned block is a card of its own. The hint line and its info button are gone. On phones the bottom bar has the shape of Studio's, and its labels and the text of unselected switch tiles are darker so that they pass the contrast check. The Book theme keeps its own look.
- The button that removes a highlight shows a trash icon in place of a cross.
- Clicking or tapping a highlight no longer gives its block the focus band. A click or tap elsewhere in the block still gives the band.

## [2.6.0] - 2026-12-19

### Added

- A page that stores readers' highlights itself, as Studio does, passes them to `onload` as `highlights`, a list in the format that RSM saves. RSM then draws those highlights and never reads or writes the page's highlights in localStorage. Each highlight that a reader makes, recolors or removes fires the event `rsm:highlight` on `main`, which bubbles, with the detail `{ action, highlight }`: the action is `create`, `recolor` or `remove`, and the highlight is a copy of the whole highlight. A given highlight whose text is no longer on the page is not drawn, and no event fires for it. Without `highlights`, highlights are saved in localStorage as before.

## [2.5.0] - 2026-12-19

### Added

- Readers can highlight text in five colors. Selecting text shows a row of colors above it, and the key m makes a highlight in the last color used. Clicking a highlight shows the row again to change its color or remove it, and m on a highlight removes it. A formula that the selection touches is highlighted whole, a newer highlight covers an older one where they overlap, and each highlight gets a dot on the minimap. Highlights are saved in the reader's browser for the page, and a highlight whose text is gone after a rebuild is deleted. `rsm build --no-highlights`, `rsm serve --no-highlights` and `rsm.build(highlights=False)` turn them off.
- Highlights on phones: while text is selected, the bottom bar shows the five colors in place of its buttons, and a tap on a highlight shows its colors and the cross there. Pinned blocks, reference tooltips and the blocks in the Proof state view show the page's highlights and take new ones, changes and removals in the same way as the page, and a tooltip stays open while its text is selected or the row of colors is open. New docs page: Reading, Highlights.
- Copying text from a page puts plain text on the clipboard with every formula in LaTeX: `$...$` in a sentence, and a displayed equation on a line of its own between `$$`, without its number. A formula that the selection only partly covers is copied whole, renamed notation is copied as the reader sees it, and step numbers and fold buttons are left out. Text fields keep the browser's own copy.

## [2.4.0] - 2026-12-19

### Added

- A page that puts RSM's HTML into an element that scrolls, as Studio does, can pass that element to `onload` as `scroller`. The minimap then follows that element and replaces its scroll bar, and CSS places the minimap against the nearest box with layout containment. Without `scroller`, HTML inside an element gets no minimap, as before.
- The minimap draws a dot for each element with a `data-minimap-mark` attribute, at the element's place in the paper. The dot carries the attribute's value as `data-mark`, so that a page can style each kind. Dots follow elements as they are added, removed or moved.

## [2.3.0] - 2026-12-18

### Changed

- Built pages have the reader sidebar unless the build turns it off. `rsm build` and `rsm serve` take `--no-sidebar` in place of `--sidebar`, and `rsm.build` has `sidebar=True` by default. `rsm render` and `rsm.render` are unchanged.

## [2.2.0] - 2026-12-18

### Added

- `rsm.build` takes `copy_source`. With `copy_source=False` the page has no hidden copy of the source, as `rsm.render` already allowed.

### Changed

- A page that puts RSM's HTML into one of its own elements, as Studio does, can call `onload` again on that element each time it replaces the HTML. Each call sets up the new HTML as on a fresh page: the author block, fold buttons, sidebar, pins, focus mode and the dependency lens all work on it. A built page calls `onload` once, as before.

## [2.1.4] - 2026-12-18

### Changed

- Reading choices now stay in sync across every Reading panel on the page. When two panels are visible at once, such as the Studio settings drawer and the preview's own sidebar, picking an option in one updates the other instead of leaving the old choice highlighted.

## [2.1.3] - 2026-12-18

### Changed

- The phone layout is now chosen based on the width of the page's own container rather than the browser window, so documents shown in narrow panels or embedded views get the compact layout even when the window itself is wide.

## [2.1.2] - 2026-12-17

### Added

- The sidebar's Reading panel can be shown outside an RSM page, as Studio shows it in its settings. `rsm.reading_panel()` returns the panel's markup, `static/reading.js` exports `wireReadingPanel`, which makes the panel's tiles work, and `braiid.css` and `book.css` style the panel wherever it is on the page. The tiles save the same choices under the same browser key as the sidebar's tiles.

## [2.1.1] - 2026-12-17

### Changed

- The scripts that set up a page before it is first drawn (the touch look, the sidebar column, asides, the table of contents' buttons, the loading screen and the reader's saved choices) are now one file, `static/prepaint.js`, loaded in the page head. A page that puts an RSM page inside its own, such as Studio, gets them by loading that file. A standalone page includes the same file inline.

## [2.1.0] - 2026-12-16

### Added

- Every pinned card has a Go to button under its Unpin button. It scrolls to the block in the text and focuses it, as following a reference does.
- A section can be pinned from its tooltip. The pinned card has the section's heading and first block, as the tooltip has.
- The linter warns "Figure with no caption" for a `:figure:` that has no caption, unless it has `:as-paragraph:`.
- The heading of a block's menu has a chevron when the block is inside other blocks or shares its dots with other blocks, such as a step, its paragraph and the equation that starts it. A click, Enter, a tap, or resting the pointer on the heading opens a box beside the menu with the blocks around the block, and, below a line, the blocks that share the dots. Picking one of those turns the menu into that block's menu. A click on shared dots opens the menu of the outermost block.
- Book, a second design system next to BRAIID. It sets the page like a printed book or journal: a serif face (Newsreader), small capital labels, hairline threads with nodes for the handrails, section numbers in the accent, step numbers at the start of each step, citations on small plates, footnote numbers in circles, and author details in the margin. It behaves like BRAIID. Book is a stylesheet of its own, `rsm_book/book.css`, shipped in the rsm-lang package, and a page loads either it or `braiid.css`. Book is for HTML only: export keeps BRAIID's LaTeX style. A standalone Book page uses a system serif face.
- New `:theme:` config key (`braiid`, the default, or `book`) and the matching build option `--theme`, which wins over the key. `rsm serve` passes it on to each rebuild. LSP completion offers the key.
- Each `:accent:` has a Book version. Book's default accent and its red are an oxblood.

### Changed

- The Unpin and Go to icons of a pinned card are half a chunk square, at the top of the card's info zone, so they no longer move its first line down. On desktop and tablets the Close button of the sidebar moves right so that its cross is centred over them.
- A figure with `:as-paragraph:` has the handrail menu of a paragraph, with Pin, and the label "Paragraph". It shows Static only when it has a still image.
- A page has `data-accent` only when the document sets `:accent:`, so each design system keeps its own default accent. BRAIID pages without an accent stay blue.
- Punctuation is in elements of its own in the HTML: the colon or period of a block label, the period after a section or contents number, and the brackets and commas of numeric citations. Section numbers and titles, and contents numbers and titles, are in spans of their own. A step number is also written at the start of the step's first line, and the table of contents has a Graph switch for Book. BRAIID pages look as before.
- `--strict` also stops the build on an invalid value of the build option `--theme`, and lists it with the invalid meta values.
- The text column is narrower. The narrow, normal and wide Reading widths are 12, 14 and 16 chunks, about 60, 74 and 89 characters per line. Screens below 768px use the Reading width too.
- Phones use a 14px root font size, the size that tablets use, in place of 12px.
- Proof keywords (LET, ASSUME, WRITE and the turnstile) are bold and slightly spaced, in the text colour instead of the link colour.
- The label of a theorem, proof or other labelled block has no line under it.
- An equation number is centred on its equation, also on the last equation of a block.
- Handrail bars are one border step wider, 4px for blocks and 6px for headings, with round ends.
- Font sizes in braiid.css come from BRAIID tokens: a UI scale in rem (`--text-xs` to `--text-base`), sizes relative to the text in em (`--text-rel-xs` to `--text-rel-lg`), the Reading panel previews (`--reading-preview-1` to `--reading-preview-4`) and the author size classes (`--size-tiny` to `--size-huger`). Some sizes move by up to about 1px.
- Letter spacing comes from two tokens, `--letter-spacing-wide` (0.04em) and `--letter-spacing-wider` (0.08em). Small uppercase labels in the sidebar are spaced a little wider.
- A fold chevron shows the block's state: it points down on an open block and right on a folded one, the author block included.
- `rsm build --standalone` makes one HTML file that fetches nothing, so the page works offline. Standalone pages use fonts that are installed on the reader's system (San Francisco on macOS, Segoe UI on Windows, and Roboto, Ubuntu, Noto Sans or Liberation Sans on Linux) in place of the Google Fonts that the folder build loads, and their Reading panel has no Legible typeface.
- `--strict` stops on an invalid meta value, whatever the key, such as `:accent: teal` or `:toc-depth: 9`. The error lists each invalid value with its line, column and allowed values. Without `--strict` the value is logged as an error and the default is used, as before.
- A `:step:` holds one statement paragraph and at most one `:pf:` after it. Anything else inside a step, such as a second paragraph, a `:calc:` or a `:step:` outside the `:pf:`, or a second `:pf:`, stops the build with an error that gives the line of the step and names the block. Sub-steps go inside the `:pf:` of their step.
- A display equation after a blank line starts a paragraph, which runs to the next blank line. Text, a list, a code block, an algorithm or a second equation right after the equation is in that paragraph, where before it was a separate block. A step's statement can start with an equation.
- A theorem-like block (theorem, lemma, proposition, corollary, porism, definition, remark, example, exercise or problem) cannot be inside a `:proof:`, a `:sketch:`, a `:step:` or a `:pf:`, at any depth. The build stops with an error that gives the line of the block and names it and the block around it.
- A standalone build stops with an error when the document has content that needs other files or the network: a video file, a YouTube video, an image from a URL, raw HTML or a figure's HTML file that loads a script, image, frame, stylesheet or other file from a URL, or a URL in the `--css` file. The error names each item and its line. The build also stops with an error when one of RSM's own files is missing, in place of loading it from a CDN.
- The three Reading widths are 4rem wider: the text column is 36rem at Narrow, 42rem at Normal and 48rem at Wide (Book: 36, 45 and 48rem). The window widths at which the margin column turns on are 4rem larger too.
- On a touch page (a phone, a tablet, or a page with the class `touch` on `html`), a tap on a block highlights it, with the look that a click or keyboard focus gives on a computer. A second tap on the block removes the highlight, a tap on another block moves it, and a tap in the text that lands on no block ends it. A tap outside the text, such as on the sidebar, the minimap, a pinned copy or a tooltip, leaves it, and so does scrolling. A tap on a link, a reference, a footnote number, a button, a notation symbol, an aside, an author name, a tab label, the reason mark of a calc row, a form control or a widget does what that control does and leaves the highlight as it is. A long press, and a tap made while text is selected, change no block. A block that gets keyboard focus on a touch page gets the same highlight, so only one block is marked. The block where a jump lands is highlighted, and a tap on it removes the highlight.
- On a touch page, the dots of a paragraph, an equation, a calc, a caption or a bibliography entry show, and take taps, only while the block is highlighted or its menu is open.
- A touch page has no hover. Pointing at a block with a mouse shows no handrail, dots, bold number or end mark, and nothing stays lit on the block that was tapped last. The items and the heading of a block's menu have no hover colour.
- A highlighted block on a touch page has its bold step or equation number and its end mark, and so have the steps and the proof around it. A tap on a figure or a table shows the handrail and dots of its caption.
- On a touch page, the menu of a block closes on a tap outside it, and that tap does nothing else. It also closes after any item is chosen, Copy link, Source, Collapse and the view switches included. Scrolling leaves it open.
- On a touch page, a tap on the fold label of a folded block, such as "3 steps hidden", opens the block. A tap elsewhere on a folded block highlights it.
- On a touch page with a margin column, a tap on the phrase of an aside or on the aside tints both, and a second tap takes the tint away. One pair is tinted at a time, so a tap on another pair moves the tint to it. The tap does not highlight the paragraph. Without a margin column, the tap that opens an aside below its paragraph tints both until the aside is closed.
- On a touch page, a node of the Contents graph or of the Proof steps graph, and an entry of the Proof view's list of proofs, take two taps, as references do: the first tap shows the tooltip and the second tap goes there. Before, one tap went there. A node whose tooltip is open has its lit path, and pointing at a node with a mouse lights nothing.
- On a touch page, the tap that closes a tooltip does nothing else: with a tooltip open, a tap outside the tooltip and outside the link that opened it selects no block, follows no link, opens no other tooltip or menu and presses no button. A tap inside the tooltip acts on what is tapped there. The same holds for the dependency lens: a tap outside the marked blocks clears it and does nothing else. One tap closes a tooltip, the name of a button, the lens and a block menu that are open together.
- On a touch page, a press of half a second on an icon button of the sidebar, on the pin button of a tooltip or on the mail or ORCID icon of an author shows the name of the button, and lifting the finger does not press it. A tap on a disabled sidebar button shows why it is disabled. The name closes on the next tap, which does nothing else, or after three seconds. Pointing at a button with a mouse shows no name on a touch page. The phone's own menu for a long press on a link does not open on the mail and ORCID icons.
- On a phone, the bar of the dependency lens is above the bottom bar. Before, it was drawn over the bottom bar. While the sheet is open, the lens bar, the Back pill and the shared view pill are above the sheet. A pill that shows while the lens is on is above the lens bar.
- On a touch page, a tap on the mark after an author's name shows the affiliation or the note in a tooltip, as a tap on the name does. The next tap closes the tooltip and does nothing else.
- On a touch page, small controls take taps on an area that is larger than what is drawn, and nothing that is drawn changes. A mark inside running text takes taps on at least two thirds of a chunk each way, which is 28px on a phone and a tablet: a citation number, a footnote marker, a notation symbol, the mark after an author's name, the DOI and the link of a bibliography entry, and the arrows from a note or a bibliography entry back to the text. A control that stands alone takes taps on one chunk each way, which is 42px on a phone and a tablet, or up to the middle of the space to the next control where two controls are closer than that: the Unpin and Go to icons of a pinned card, the pin button of a tooltip, the list and graph switch, the buttons of the Notation view, the info button, an author's mail and ORCID icons, the Back pill, the buttons of the lens bar, "show more" in the proof state, the label of a folded block, the tabs of the phone's sheet, the labels of `:tabs:`, the buttons of the tablet's icon strip, and the nodes of the Contents graph and of the Proof steps graph. On a tablet the Reading tiles take taps on a larger area too, and keep their drawn size.
- On a touch page, the rows of the block menu, of the block tree, of the Contents list and of the Proof view's list of proofs are at least two thirds of a chunk high, which is 28px on a phone and a tablet. Before, a row of the menu was 18px high.
- On a touch page, the words of a row of the Contents list and of the Proof view's list of proofs are in the middle of the row. Before, they were at the top of it.
- The block menu opens upward from its dots when it would go past the bottom of the window, or on a phone past the top of the bottom bar, and fits above. Before, on a 375 by 667 phone the menu of a step could end 13px past the bottom of the window, and its last item could not be reached. On a computer only such menus change.

### Fixed

- A tooltip's pin button has the right state after its block is pinned or unpinned while the tooltip is closed. It kept the state from the last time the tooltip was open.
- The pin button of a tooltip is inside the tooltip's padding, level with the first line, and its icon is larger and darker. It was a small pale icon in the tooltip's corner.
- A pinned bibliography entry has its text across the Pinned panel. Its number column is as wide as the number, and the DOI and the links back to the citations are in one row at the end. The text had about half of the panel's width.
- Pinned bibliography entries, footnotes, figures and tables start at the same left edge as other pinned cards, and the gaps between pinned cards are even. A pinned card of one line is no longer as tall as three.
- In the tooltip of a calculation, a row that is too wide ends at the end of the tooltip's content. It was cut at the tooltip's edge.
- A reference entry shows LaTeX accents and letters as the letters they stand for, so `Tur\'an` and `Erd\H{o}s` read Turán and Erdős. Escaped characters such as `\&` and font commands such as `\emph` read as LaTeX prints them, `~` reads as a space that does not break, `--` and `---` read as an en dash and an em dash, and braces that protect case, as in `{DNA}`, are dropped. Math, DOIs and URLs are kept as written. RSM no longer warns about braces inside a value. A `<`, `>` or `&` in a reference field shows as that character and is not read as HTML.
- In dark mode the icons in the handrail menu (Pin, Copy link, Source, Static, View as tree, Reorder, Focus this step, Depends on and Used by), the icons that `:icon:` puts next to a block, and the icon in the "Link copied" toast are readable. Before, they were drawn in a dark gray that barely showed on a dark background. In Book these icons now use Book's darkest gray in light mode too.
- A page is drawn at once when Google Fonts is slow or does not answer. It shows in fallback fonts, and the text switches to the real fonts when they arrive. Math waits up to 3 seconds for the fonts. Math drawn without them is drawn again at its usual size when they arrive, and so is the math in pins and open tooltips. Before, the page stayed blank until Google answered. Without JavaScript the page keeps the fallback fonts.
- The documentation pages and the examples in them are drawn at once when Google Fonts is slow or does not answer, in fallback fonts until the real fonts arrive. Before, they stayed blank until Google answered.
- On touch, a tap elsewhere right after a reference, footnote or author tooltip opens closes the tooltip. On a busy page that tap could be ignored.
- On some screen widths, an equation or calculation that is shrunk to fit no longer switches between two sizes on every frame. Such a page could also stay hidden for 3 seconds before it was shown.
- Opening a block's menu closes the menu that is already open, and the new menu opens next to its own dots.
- The menu of a caption inside a theorem, proof, sub-proof or step can be opened at every width. On touch its dots line up with the dots of the paragraphs around it.
- Captions and captioned code boxes inside a theorem, proof, sub-proof or step start where the text starts, at every width. On wide screens a code box there moves 48px to the left. The caption of a code block inside a paragraph or a note does too, and a code block in a list item and its caption start where the item's text starts.
- A figure, video, HTML figure or captioned code box inside a theorem, proof, sub-proof, step or paragraph no longer scrolls sideways when its content fits.
- A block's dots show while its menu is open, also when the block is not hovered.
- A wide table in a theorem is cut off at the text edge when it is scrolled sideways. The caption of a wide table stays in place while the table scrolls.
- An equation or calculation that is a fraction of a pixel too wide shrinks to fit. Before, it scrolled by 1 pixel and was an extra Tab stop.
- With reduced motion turned on, wide math gets its size at once. Before, it could go through several sizes first.
- The tooltip of a wide table or code block is never wider than the screen or wider than other tooltips. The table or code scrolls sideways inside the tooltip, and a wide table there is a Tab stop, as in the text. On a phone the page no longer scrolls sideways and the pin button stays on screen.
- A wide table, equation or calculation row has the role `region` only if its name is its own on the page. Without a number of its own, or in a tooltip or a pin, it has the role `group`. Two regions with the same name are an accessibility error.
- A pinned equation or table is measured in its pin, as in the text. An equation that is too wide for the pin shrinks to fit, never below 80%, and a box that is still too wide scrolls and is a Tab stop. A pinned equation stays left of the pin's Unpin and Go to icons, and the icons and every number and reason mark in a pin are centred on one vertical line. Before, a pin kept the sizes and Tab stops of the block in the text. An equation that fit in the text kept its full size in a pin, was cut off at the edge of the pin and was not a Tab stop.
- A pin has no menu dots and no menu on any device, and neither do the blocks inside it. Before, on touch screens narrower than 768px, a pin and the blocks inside it showed dots, and a tap on them opened a menu. On every device, the "." key opened a menu on a block inside a pin.
- On a phone, a tap on the pin control in a reference tooltip closes the tooltip, so that the new pin in the Pinned panel can be seen at once. If the pin control had keyboard focus, focus goes back to the reference. Before, the tooltip stayed open and covered the pin. On tablets and computers the Pinned panel opens beside the text, and the tooltip stays open as before.
- On touch screens, the Pinned panel no longer scrolls sideways when it holds a calculation. Before, the tap area of a reason mark reached 6px past the right edge of the panel, so a swipe moved the pin 6px to the left.
- On a touch page, a tap on what is drawn of a control reaches that control, also where the tap area of another control lies over it. Before, a tap on the dots of a step could open the menu of the equation in it, a tap on a proof's dots could open the menu of its first step, and a tap on the lower part of a paragraph's dots could open the menu of the next paragraph.
- On a touch page, the dots of a paragraph in a step take taps on their whole tap area. Before, the right third of the area took no taps.
- Code with a `:lang:` that Pygments does not know, such as `:codeblock: {:lang: nosuchlang}`, is shown without highlighting, and the value is logged as an invalid value. `--strict` stops the build. Before, the build stopped with a Python traceback.
- A `:toc-depth:`, `:author-display-first:` or `:author-display-last:` written with a character such as a superscript 2 (²) is logged as an invalid value, and `--strict` stops the build. Before, the build stopped with a Python traceback.
- When `--strict` stops `rsm build`, `render`, `parse`, `export` or `serve` because of syntax errors or invalid values, the command prints the list of problems and exits with code 1. Before, it also printed a Python traceback.
- A code block that is wider than the text column is a Tab stop while it scrolls sideways, so keyboard users can scroll it with the arrow keys, and screen readers name it, as they do wide equations and tables. With focus it shows the same ring as they do.
- The margin column is at most 20rem wide and stays next to the text, so captions, asides and Book's author details keep short lines on a wide window. Before, the column took everything between the text and the window's right edge, 944px on a 2560px window.
- The sidebar panel is at most 20rem wide, and the strip and the panel sit next to the text on a wide window. Before, the open panel took everything between the window's left edge and the text.
- On a window wider than about 1920px the text column, the margin column and the sidebar panel grow with the window, at every Reading width. They stop growing at a window of about 2560px, where the text column is 56rem wide at the Normal width (47rem at Narrow, 65rem at Wide) and each side is at most 28rem wide. Before, the text column kept its Reading width and the sides stopped at 20rem, so the page used a small part of a wide window.
- In Book, a folded block shows its fold chevron when the pointer is away from it, as in BRAIID. Before, the chevron showed only with the pointer on the block.
- In Book, a block that has focus shows its menu button and its fold chevron, as in BRAIID. Before, a block reached with the keyboard showed neither.
- In Book, the pointer on a figure or table, or keyboard focus inside it, shows the menu button of its caption, as in BRAIID. Before, only the caption's thread showed.
- In Book, on touch screens, the Pinned panel does not scroll sideways when it holds a calculation, as in BRAIID. Before, the tap area of a reason mark reached 6px past the right edge of the panel.
- In Book, the tooltip of a wide table or code block stays within the screen, and the wide content scrolls inside the tooltip, as in BRAIID. Before, the tooltip grew as wide as its content.
- At a browser zoom such as 110%, the handrail of a folded block has one thickness. Before, the bar was one screen pixel thicker than the curved foot under it, and a step showed where the two met.

## [2.0.0] - 2026-11-22

### Added

- New `:tabs:` and `:tab:` environment. LSP completion offers both tags.
- New `:plain-title:` key, which sets the plain text for the page's `<title>`.
- New `:as-paragraph:` option, which places a figure, widget or video at the level of a paragraph.
- New `:blockname:` key, which sets the name used for a theorem-like block, figure, widget, video or table.
- An eyebrow: a short label above the manuscript title.
- Raw HTML in documents: `:html:` for inline HTML and `:htmlblock:` for block HTML, both with an `:alt:` fallback. Figures can hold HTML. The pandoc import turns raw HTML into these tags and drops HTML comments.
- Readers can pin several blocks at once. The panel stays open while any pins remain.
- Asides now appear in the margin. On narrow screens, readers tap a phrase to open its aside, and asides also open without JavaScript.
- Notes and asides are written as a call and a definition, and are numbered in the order of their calls. Footnotes are collected in one Notes list, and readers can hover or tap a note to preview it.
- Captions move to a right-hand margin column when the page has room.
- A document minimap replaces the browser's scrollbar.
- Readers can tap a reference to preview its target.
- A calc can go anywhere that a display equation can go.
- `:toc: :orientation: horizontal` lays out the table of contents graph from left to right.
- List and graph buttons on the table of contents heading line and in the sidebar's Contents view.
- A redesigned sidebar with an icon strip, a panel that pushes the page aside, and a bar for phones. The new `--sidebar` build option controls it.
- Author-year citations, set with the `:citation-style:` config key.
- Nested lists.
- A collapsed proof header shows the number of top-level steps.
- When no proof is selected, the proof panel lists the document's proofs.
- A fold label names the content that a folded block hides.
- Headings, `:title:` values, and the link text of `:url:` and `:ref:` can contain inline markup.
- Macros defined in a `:mathblock:` `{:preamble:}` also apply to inline math. A preamble does not get an equation number.
- Keyboard users can scroll a display equation that is wider than its column.
- On load, the page lists every notation macro that differs from its default. Figures are told when a symbol changes. The no-JavaScript math source uses the notation defaults.
- Built pages show a spinner while they load, and the page appears once it is ready.
- The pandoc import now handles tables, preamble `\newcommand` macros, bibliographies, cross-references, abstracts, dates, author blocks, nested lists, figure and table labels, escaped colons, and the `:problem:`, `:exercise:` and `:porism:` blocks.
- The pandoc export includes a video's still image.
- A warning for a cite of a label that is not a bibliography entry.
- Meta values are checked, and bad values are logged. Unknown meta keys are logged by name and ignored.
- Parse errors that the parser repairs with a missing node are now reported.
- Lint messages include end positions, and JSON log records include positions.
- rsmify, a host service that converts arXiv papers to RSM, at the `/r` URL.
- Equations can carry CSS classes through `\class`.

### Changed


- RSM now requires tree-sitter 0.26 (below 0.27) and uses an ABI 15 grammar.
- Python 3.10 is no longer supported.
- MathJax is once again RSM's math renderer. Math is set in Latin Modern, and the font is served from `static/`.
- Builds use relative `static/` and `assets/` folders, and the math libraries are pinned copies in `static/`.
- Standalone builds include braiid.css, jQuery and the tooltipster JavaScript in the file and no longer load them from a CDN.
- The page `<title>` is written as plain text, with math written as `$TeX$`.
- Block titles are translated with the document's notation.
- Hyphenated words are kept on one line, including across markup, links and front matter.
- Bibliography entries are shown as cards. On narrow screens, the DOI and back links sit on one row.
- A figure image that is wider than the text column shrinks to fit.
- On touch screens, handrails sit on one line and the text gets 12px more width on each side.
- The back pill hides after 8 seconds without use.
- An unknown tag in body text produces one parse error, and that error covers the whole tag.
- Positions in parse error logs and in error text on the page start at 1.
- Node positions are stored as plain tuples.
- An app returns `None` when the source cannot be parsed, and the parser error is raised again.
- The dark theme works without JavaScript.
- The unused `:theme:` option and the theme toggle styles have been removed.
- Accessibility: the sidebar has keyboard folding and a skip link, and the Notation panel has better contrast.

### Fixed

- A reference to a file that cannot be parsed shows an error.
- An HTML file that is not UTF-8 shows the HTML asset error box.
- Text content is HTML-escaped, so math source cannot open tags. Titles and reference text are escaped too.
- Lines of text that start with a number parse again.
- A list written inside a paragraph stays in that paragraph.
- A comma before a closing brace is dropped in both block and inline meta.
- A parse error inside a meta is logged instead of dropped.
- The space between a note or aside call and the next inline node is kept.
- Blocks with no number get no "None" in captions or reference text. For example, a reference reads "Theorem", not "Theorem None".
- Raw HTML and inline math keep the punctuation that follows them on the same line.
- Long links wrap with the text, and link text keeps every line when it wraps.
- Math in link text renders on pages with handrails.
- Wide display math scrolls in its own box. Figures and table wrappers no longer show a vertical scrollbar, and figure content that is too tall is clipped.
- Every content zone of a block shrinks to fit the column.
- A reference to content inside a collapsed fold opens the fold.
- A shared view lands on the right block, keeps the pin, and applies its notation before the first typeset.
- A link's target is placed before the 3-second fallback shows the page, and the reader's place is kept if they act before the page finishes loading.
- Pinned and previewed blocks show widgets as their still images. Previews of a calc show the calc instead of an empty box.
- Text in an `:as-paragraph:` block can be selected, and a click on its content does not select the block around it.
- Closing the pinned block also closes the sidebar panel on desktop.
- The `:accent:` color applies to links, keywords, action colors and the active handrail, in body-only output too.
- Handrail pill colors follow the rail and the page. The Source menu item is disabled for an element that has no source.
- Dark mode: chevron color and a stronger aside line and tint. The source window is dark under the dark theme.
- Sidebar colors follow the document's colors, and faded sidebar map labels are easier to read.
- The table of contents graph has the same layout on every build and closer spacing when it is tall. Its root is a muted dot, a long root collapses to "Top" on narrow screens, every listed section is a link, and switching the table of contents view no longer throws an error. The main graph previews blocks the way the sidebar graph does.
- A broken reference keeps its error style.
- Caption links have better contrast, the static fallback image has alt text, and spacing around link text is correct.
- Videos fit their figure.
- A labeled image figure no longer has its id twice.
- Bibliography entries show the volume and issue, and DOIs are normalized.
- Proof state section markers read "§n" instead of "(n)".
- Folder builds copy figure media, so the folder works on its own. A `src="#id"` is no longer copied as a file.
- The pandoc export keeps a widget `:blockname:` that starts with "Widget", and keeps hand-written `:ref:` text that points to a static widget.
- LSP tag completions match the tags and meta keys in the grammar, and completion continues after a hyphen or digit.
- Removing a display equation no longer leaves it watched by the math scrolling code.
- Text next to an error in the parse tree keeps its red error style.
- Tooltip CSS no longer overrides document styles.
- Space is kept for the drawer bar at the end of the document.

## [1.5.2] - 2026-10-08

### Changed


- `rsm.render` and the build apps no longer take `add_source`. That one flag bundled two unrelated behaviors, so it is now two independent flags. `source_offsets` stamps `data-source-start` and `data-source-end` on blocks and inline spans. `copy_source` emits the hidden full-source div that the copy-source modal reads. `render()` defaults both to False. The interactive build apps default both to True. Callers that passed `add_source=True` should pass `source_offsets=True, copy_source=True`, or just the one they need.

## [1.5.1] - 2026-07-13

### Added

- The language server now emits an `rsm/indexReady` notification once the document index is built, and navigation requests are guarded against a stale syntax tree so features like go-to-definition no longer act on outdated parse results.

### Fixed

- Brand assets are now fetched from the `aris-pub/brand` source, with support for overriding the location.
- Syntax highlighting now resolves `highlights.scm` from the `tree-sitter-rsm` package root, so highlighting works reliably regardless of where the language server is installed.

## [1.5.0] - 2026-06-29

### Added
- Drag-to-reorder proof steps: logic-preserving reordering with scoped dependencies, a handle that replaces the step dots, and Esc to cancel. When a reorder would break the proof, the rejection now names the blocking dependency. Disabled on touch devices (labeled "desktop only"), with screen-reader and reduced-motion support.
- New `:calc:` construct for calculational proofs.
- Dependency lens: a sticky upstream/downstream cone projected from any step or result.
- Reader-rewritable parameterized notation.
- Shareable links that capture the current presentation state.
- Reversible in-document jumps using the browser's native Back button, plus a "back pill" affordance over native Back.
- Reworked focus mode (prose trigger, accessibility, native collapse), off by default.
- Reader type controls in a new Reading sidebar tab.
- Proof rail upgrades: a document-wide State panel with uniform jump rows and provenance markers, a more legible proof DAG with goal previews, external named-result dependencies surfaced in the DAG, and the ability to pin a referenced block into the rail.
- Mobile bottom-drawer for the proof rail on narrow screens (1100px and below).
- Reader collapse state now persists across visits for all blocks, including section headings.
- Print/PDF stylesheet for clean paper export.
- Math is now typeset in reference tooltips.

### Fixed
- DAG labels keep a constant on-screen size at any zoom.
- Collapsed handrail shows a short curved tick instead of a misaligned rule, and proof tombstones align to a single content-edge column.
- Static-fallback (`:static:`) sizing, no-JS reveal, and dark variant.
- Sidebar tooltips no longer overflow into full-width banners.
- Reference tooltips now appear on cloned State-panel entries.
- The space between a construct keyword and a leading reference is preserved.
- Pandoc export emits tables and figure references in a portable encoding.
- Renamed the proof-structure sub-tab to "Steps".

### Changed

- Responsive proof rail that shrinks, then pushes content aside, then collapses to a drawer; the collapsed rail now shrinks to just the toggle handle, with handrail controls and touch-device collapse.
- Accessibility pass: front-matter headings, a TOC navigation landmark with named links, focus-visible styles, a 54rem default measure, and WCAG-AA contrast on quiet text, keyword tags, and step chips.
- Sidebar TOC-DAG readability, with a selection-driven (rather than scroll-driven) proof rail.
- Step numbers stay in a single column under nesting.

## [1.4.0] - 2026-06-19

### Added
- A floating proof-tree rail that maps a proof's structure, highlights the step you're currently reading, and offers a focus mode that dims everything else. Switch between its Map and State tabs to follow the proof's outline or inspect the assumptions and claims in scope at each step.
- A two-scope floating sidebar with a built-in notation reader, redesigned as floating cards with a tooltip on every control. Proofs you've collapsed are now mirrored in its Proof tab.
- Reader-rebindable notation macros, so readers can change how a document's notation is rendered for them.
- A `:collapsed:` metakey that starts any block in its collapsed state.
- A `:of:` metakey for declaring which result a detached proof proves.
- Improved proof-scope analysis: introductions such as `let` and `assume` now carry past a co-located claim instead of being cut off by it.

### Fixed
- Assumptions introduced in an `ASSUME...PROVE` step now stay local to that step, while `let`/`assume` introductions correctly remain in scope for later sibling steps.
- Copying from handrails now re-focuses the window first, so clipboard writes no longer silently fail.
- Nested step text now clears the right-hand info zone, clicking a handrail's menu controls no longer selects the whole block, and the collapse-menu labels and figure static toggle have been restored.
- Figures and embeds get a chromeless alignment handrail.
- Keyboard shortcuts: menu shortcuts work again for the single shared menu (with Escape to dismiss), and shortcuts are ignored while a modifier is held or an editable field is focused.
- Unnumbered sections are excluded from the table of contents.
- Pathless `:html:` blocks no longer emit a spurious empty `<img>`.
- Accessibility: bibliography DOI and URL links now have accessible names, plus a broader accessibility pass over the floating sidebar.

## [1.3.1] - 2026-06-14

### Fixed

- Pointed the bundled tree-sitter-rsm grammar at the ABI-14 parser, restoring compatibility with the language server.

## [1.3.0] - 2026-06-14

### Added
- The table of contents now offers a dependency-graph tree view, letting you navigate your document by how its sections relate to one another.

### Fixed
- Binary image assets are now read correctly as raw bytes instead of UTF-8 text, so images no longer get corrupted during processing.
- Documents that contain no math are skipped during math typesetting rather than producing a spurious warning.

## [1.2.0] - 2026-04-07

### Added

- Static view toggle for figures and HTML widgets, allowing readers to switch between interactive and static renderings
- Complete LaTeX export with braiid styling matching Typst output, including theorem environments via Lua filter
- Braiid Typst template for PDF export with figure styling, numbering, and author extraction
- Clickable cross-references and citation links in PDF export
- Blue left border on theorem blocks and Halmos square on proofs in PDF
- Static fallback images for Html and Video assets in PDF export
- Shared figure counter between Figure and Html assets
- Tree-sitter syntax highlighting in documentation RSM examples
- Singleton handrail menu, reducing DOM complexity by 43%
- SVG icon deduplication via `<defs>`/`<symbol>`/`<use>`
- Images served by URL in non-standalone mode (base64 only in standalone)
- Source-only mode for the RSM directive
- LSP requests for source/preview navigation
- Support for `:preamble:` meta key on math and mathblock nodes
- External cross-references prefixed with manuscript title
- Responsive side padding for mobile viewports
- Source offset attributes on inline elements
- Batch math typesetting with `requestAnimationFrame` yields for better performance

### Fixed

- Handrail menu stays open when moving between items
- Icon clipping in handrail menu SVGs
- Inline math and cross-references wrapping to a new line separately from trailing punctuation
- Codeblock indentation and syntax highlighting in standalone mode
- Figure children overflowing their container
- iframe ResizeObserver for interactive content
- Strict mode now checks CST for errors instead of AST
- Equation numbers rendered as overlay instead of grid wrapper
- Image assets resolved through asset resolver as data URIs
- Bibliography items breaking across pages
- Orphaned theorem/proof titles and headings at page bottom
- Duplicate TOC emission removed — only one TOC rendered after abstract
- Handrail and heading colors unified to blue-700/blue-900
- Tighter spacing on first page, headings, and abstract
- LaTeX output compiles without setup (braiid.sty copied alongside output)
- LaTeX standalone output, section numbering, and align environments
- Pandoc translator missing handlers and caption format
- Semantic token spans use character length and split multi-line tokens correctly
- Invalid child positions handled in `rsm/nodePosition`
- Uniform text color before document load

### Changed


- Replaced pyfilesystem2 dependency with pathlib and shutil
- Unified inline-math-wrapper and inline-ref-wrapper into a single inline-wrapper

## [1.1.0] - 2026-03-17

### Added

- Auto-generate `id` attributes on unlabeled sections for deep linking
- Handrails support for algorithm blocks
- Temml-KaTeX alias for algorithm rendering
- Meta keys to `:ref:` role
- New BibTeX entry types, fields, and URL fallback in the BibTeX parser

### Fixed

- Tooltip handrails, bibitem URL icons, and appendix appearing before references
- Tooltip whitelist, equation centering, and citation spacing
- Caption styling, asset resolver, and mathblock handrail visibility
- BibTeX keywords leaking into body text as global tokens
- `rsm serve` CSS auto-detect and file watching
- Slash character breaking text parsing
- Missing tooltipster shadow theme in CSS bundle
- Stray `</p>` tag for mathblocks with non-paragraph parents
- Duplicate `</div>` in caption translator breaking section collapse
- Mathblock rendering under Section nodes
- Orphan brackets in inline citations
- Table caption centering by moving caption outside `<table>`
- On-demand Temml loading when no math renderer exists
- Handrail focus highlight appearing during text selection
- Duplicate `<script>` tags increasing page load time

### Changed


- Selected handrail background now uses `--blue-100`
- Pseudocode.js fonts now inherit from document body font and design tokens
- Html asset display label renamed to Widget in captions
- Author rendering redesigned to compact inline format with AuthorBlock/AuthorNotes nodes
- External reference syntax updated

## [1.0.5] - 2026-02-21

### Fixed

- Include braiid directory in rsm-lang package distribution. Previously braiid assets (CSS, MD files) were missing from PyPI package, causing production deployments to fail.

## [1.0.4] - 2026-02-21

### Fixed

- Require tree-sitter-rsm>=1.0.3 to pick up fix for version-specific wheel tagging (resolves Python 3.13 compatibility in production).

## [1.0.3] - 2026-02-21

_No user-visible changes._

## [1.0.2] - 2026-02-21

### Fixed

- Replace `npx tree-sitter` version detection with `sed` in the release recipe, fixing releases in environments without `npx` available.

## [1.0.2] - 2026-02-21

_No user-visible changes._

## [1.0.1] - 2026-02-21

### Added

- Semantic tokens and document symbols support in the LSP server.
- Automated CHANGELOG generation and GitHub release notes.

### Fixed

- LSP runtime error caused by outdated tree-sitter dependency (upgraded to 0.25.0).
- Support for patch-level version bumps in the release recipe.
- Tree-sitter-rsm now builds before LSP tests run in CI.

## [1.0.0] - 2026-02-19

### Added

- Switch to temml for math rendering, with MathJax as fallback
- Pandoc bridge: export RSM documents to other formats and import from them (`rsm export` / `rsm import`)
- Code blocks can now appear inline within paragraphs
- `:figure:` directive supports new `:alt:`, `:dark:`, and `:static:` options
- New `--no-theme-toggle` CLI flag to disable the dark mode toggle in rendered output

### Fixed

- Restore standalone JS bundle as IIFE (with `window.RSM` global)
- Math renders with consistent CDN fonts instead of system fonts
- temml stylesheet no longer loads on pages without math
- Math block spacing regression and undefined citation detection
- LSP navigation used incorrect grammar node type names
