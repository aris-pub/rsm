"""All tags available in RSM markup."""

from collections import namedtuple
from datetime import datetime
from pathlib import Path

############
# Block tags
############
BlockTagInfo = namedtuple("BlockTagInfo", ["shorthand"])

abstract = BlockTagInfo(None)
"""Manuscript abstract."""
algorithm = BlockTagInfo(None)
"""Algorithm listing."""
notation = BlockTagInfo(None)
r"""Declare reader-rebindable notation macros, one per line as
``\macro $default$ label``."""
appendix = BlockTagInfo(None)
"""Mark where the appendix sections begin."""
author = BlockTagInfo(None)
"""Author information."""
references = BlockTagInfo(None)
"""List of bibliography items."""
codeblock = BlockTagInfo(None)
"""Code listing. It is numbered, and takes a :caption: after its code."""
config = BlockTagInfo(None)
"""Document configuration."""
corollary = BlockTagInfo(None)
"""Corollary."""
definition = BlockTagInfo(None)
"""Definition."""
enumerate = BlockTagInfo(None)  # pylint: disable=redefined-builtin
"""Numbered list."""
example = BlockTagInfo(None)
"""Example."""
figure = BlockTagInfo(None)
"""Figure float. It holds an image, a video, or HTML: from a file named by :path:,
or from an :htmlblock: inside it."""
htmlblock = BlockTagInfo(None)
"""A block of raw HTML, written into the HTML page as is. The HTML starts on the
line after ``:htmlblock: {:alt: fallback}`` and ends at a ``::`` on a line of its
own. It is not numbered. :alt: stands in for the HTML where HTML cannot be, as for
:html:."""
itemize = BlockTagInfo(None)
"""Unnumbered list."""
lemma = BlockTagInfo(None)
"""Lemma."""
mathblock = BlockTagInfo(None)
"""Math block (a.k.a. display math)."""
proof = BlockTagInfo(None)
"""Proof of Theorem."""
calc = BlockTagInfo(None)
"""Calculation: a chain of relations, each a ``:step:`` with its reason in a ``:pf:``.

Allowed between paragraphs, inside or outside a proof, but not inside a paragraph, a
list item or a note, or in a step outside its ``:pf:``. Holds only ``:step:`` rows. A
labelled calc takes an equation number from the display math counter."""
proposition = BlockTagInfo(None)
"""Proposition."""
remark = BlockTagInfo(None)
"""Remark."""
section = BlockTagInfo(None)
"""Section."""
sketch = BlockTagInfo(None)
"""Proof sketch."""
tabs = BlockTagInfo(None)
"""A group of ``:tab:`` blocks, of which the reader sees one at a time. Holds only
``:tab:`` blocks and cannot sit inside another ``:tabs:``."""
tab = BlockTagInfo(None)
"""One tab of a ``:tabs:``. Needs a ``:title:``, which names it in the row of tabs.
Holds any blocks except proof steps."""
subsection = BlockTagInfo(None)
"""Subsection."""
subsubsection = BlockTagInfo(None)
"""Sub-subsection."""
theorem = BlockTagInfo(None)
"""Theorem."""
toc = BlockTagInfo(None)
"""Table of Contents"""
video = BlockTagInfo(None)
"""Video asset."""


################
# Paragraph tags
################
ParagraphTagInfo = namedtuple("ParagraphTagInfo", ["x"])

item = ParagraphTagInfo(None)
"""Item in enumerate or itemize."""
caption = ParagraphTagInfo(None)
"""Caption of a figure, table or code block."""
paragraph = ParagraphTagInfo(None)
"""Generic paragraph.  Use when adding meta tags to a paragraph."""


#############
# Inline tags
#############
InlineTagInfo = namedtuple("InlineTagInfo", ["shorthand"])

aside = InlineTagInfo(None)
"""Aside. Call it inline on the phrase it is about, ``:aside:lbl,some words::``, and
define it as a block with ``:aside: {:label: lbl} content ::``. Asides are not
numbered."""
code = InlineTagInfo(None)
"""Inline code."""
cite = InlineTagInfo(None)
"""Citation."""
claim = InlineTagInfo(None)
"""Mathematical claim."""
draft = InlineTagInfo(None)
"""A visible comment."""
math = InlineTagInfo(None)
"""Inline math."""
note = InlineTagInfo(None)
"""Footnote. Call it inline with ``:note:lbl::`` and define it as a block with
``:note: {:label: lbl} content ::``. Footnotes are numbered 1, 2, 3 in call order."""
html = InlineTagInfo(None)
"""Raw HTML inside a sentence, written into the HTML page as is:
``:html:{:alt: fallback} <span>...</span> ::``. The HTML runs up to the first
``::``, so it cannot contain one. :alt: (text and inline math) stands in for the
HTML in output other than HTML and in the copies the page makes of its own content,
such as reference previews."""
ref = InlineTagInfo(None)
"""Link to internal label."""
span = InlineTagInfo(None)
"""Text span."""
url = InlineTagInfo(None)
"""Link to external URL."""


###########
# Meta tags
###########


MetaTagInfo = namedtuple("MetaTagInfo", ["parent", "type"])

accent = MetaTagInfo(None, str)
"""Accent color for the manuscript (blue, red, green, orange, yellow, purple, pink, gray)."""
theme = MetaTagInfo(None, str)
"""Design system of the HTML page (braiid, book). The build option --theme wins
over it."""
lang = MetaTagInfo(None, str)
"""Language code for the manuscript (e.g., en, es, fr, de, en-US)."""
typography = MetaTagInfo(None, str)
"""Typography style for the manuscript (sans-serif, serif)."""
citation_style = MetaTagInfo(None, str)
"""Citation style for the manuscript (numeric, parens-author-year, author-parens-year)."""
eyebrow = MetaTagInfo(None, str)
"""Short label set above the manuscript title, such as "Note" or "Preprint"."""
plain_title = MetaTagInfo(None, str)
"""Plain text for the page's <title> (the browser tab), in place of the manuscript
title. It allows no markup: a $ or a tag in it is an error, and so is another key
on the same line. Without it, <title> holds the title's text with math as $TeX$."""
affiliation = MetaTagInfo(None, datetime)
"""Author institutional affiliation."""
author_display_first = MetaTagInfo(None, int)
"""Number of authors shown at the start of a shortened author list."""
author_display_last = MetaTagInfo(None, int)
"""Number of authors shown at the end of a shortened author list."""
no_minimap = MetaTagInfo(None, bool)
"""Turn the minimap off, set in the config block."""
author_note = MetaTagInfo(None, str)
"""Author note (e.g., 'Equal contribution')."""
as_paragraph = MetaTagInfo(None, bool)
"""Whether a figure or video sits at the level of a paragraph: no number, no
caption, and a handrail like a paragraph's."""
blockname = MetaTagInfo(None, str)
"""A name to use in place of the block's type name, such as "Hint". Theorem-like
blocks, assets (figure, video), tables and code blocks take it."""
email = MetaTagInfo(None, str)
"""Author email."""
emphas = MetaTagInfo(None, bool)
"""Whether span is emphasized."""
little = MetaTagInfo(None, bool)
"""Whether span is in a <small> tag."""
insert = MetaTagInfo(None, bool)
"""Whether span is in an <ins> tag."""
delete = MetaTagInfo(None, bool)
"""Whether span is in a <del> tag."""
goal = MetaTagInfo(None, "?")
"""Theorem goal."""
icon = MetaTagInfo(None, list)
"""Icon assigned to the block."""
isclaim = MetaTagInfo(None, bool)
"""Whether a math block is a claim."""
preamble = MetaTagInfo(None, bool)
"""Whether a math/mathblock contains LaTeX preamble (macro definitions)."""
keywords = MetaTagInfo(None, list)
"""Abstract keywords."""
label = MetaTagInfo(None, str)
"""Tag label."""
lang = MetaTagInfo(None, str)
"""Specify language in code and code blocks."""
msc = MetaTagInfo(None, list)
"""Mathematics Subject Classification."""
name = MetaTagInfo(None, str)
"""Author name."""
nonum = MetaTagInfo(None, bool)
"""Whether to number the tag."""
collapsed = MetaTagInfo(None, bool)
"""Whether the tag's handrail should start collapsed (applied by JS on load)."""
of = MetaTagInfo(None, str)
"""The label of the result a detached :proof: establishes (sets the proof tree root, the State pane goal, and the linked "Proof of ..." lead)."""
numbering = MetaTagInfo(None, str)
"""Numbering mode for sections and numbered blocks (section, document, or none). With document, sections keep their section numbering. Citations are always numbered."""
orientation = MetaTagInfo(None, str)
"""Table of contents graph direction: vertical (default) or horizontal (left to right from 768px, vertical on phones)."""
orcid = MetaTagInfo(None, str)
"""Author ORCID identifier."""
override_date = MetaTagInfo(None, datetime)
"""Override manuscript date via config block."""
alt = MetaTagInfo(None, str)
"""Alt text for figure images, and the fallback of :html: and :htmlblock:."""
dark = MetaTagInfo(None, Path)
"""Path to alternate figure image rendered in dark mode."""
path = MetaTagInfo(None, Path)
"""Figure path."""
reftext = MetaTagInfo(None, str)
"""Label reftext."""
scale = MetaTagInfo(None, str)
"""Figure scale."""
static = MetaTagInfo(None, Path)
"""Path to alternate figure for static/PDF export."""
strong = MetaTagInfo(None, bool)
"""Whether span is strong."""
title = MetaTagInfo(None, str)
"""Title of the manuscript, a section, a theorem or a ``:tab:``."""
toc_depth = MetaTagInfo(None, int)
"""Table of contents depth."""
view = MetaTagInfo(None, str)
"""Table of contents view: list (default) or tree."""
class_ = MetaTagInfo(None, list)
"""CSS classes for this tag."""


###########
# Math tags
###########
MathTagInfo = namedtuple("MathTagInfo", ["shorthand"])

assume = MathTagInfo(None)
"""Introduce an assumption."""
case = MathTagInfo(None)
"""Prove special case of the goal."""
define = MathTagInfo(None)
"""Introduce a variable and assumption."""
exercise = MathTagInfo(None)
"""Introduce an exercise."""
let = MathTagInfo(None)
"""Introduce a variable and assumption."""
new = MathTagInfo(None)
"""Introduce a variable and assumption."""
pf = MathTagInfo(None)
"""Sub-proof."""
pick = MathTagInfo(None)
"""Introduce a variable with a specific property (see 'st')."""
porism = MathTagInfo(None)
"""Corollary of a proof."""
prev = MathTagInfo(None)
"""Reference the previous step."""
prev2 = MathTagInfo(None)
"""Reference the step before last."""
prev3 = MathTagInfo(None)
"""Reference the step two steps before."""
previous = MathTagInfo(None)
"""Reference the previous step."""
problem = MathTagInfo(None)
"""Introduce a problem."""
prove = MathTagInfo(None)
"""Set goal."""
qed = MathTagInfo(None)
"""State the goal is proven."""
st = MathTagInfo(None)
"""'Such that', part of 'pick'."""
step = MathTagInfo(None)
"""Proof step."""
suffices = MathTagInfo(None)
"""Change goal."""
suppose = MathTagInfo(None)
"""Introduce an assumption."""
then = MathTagInfo(None)
"""State a claim under an assumption."""
wlog = MathTagInfo(None)
"""Without loss of generality (introduce an assupmtion)."""
write = MathTagInfo(None)
"""Introduce a symbol."""


############
# Table tags
############
TableTagInfo = namedtuple("TableTagInfo", ["shorthand"])

table = TableTagInfo(None)
"""Table."""
tbody = TableTagInfo(None)
"""Table body."""
td = TableTagInfo(None)
"""Table datum."""
thead = TableTagInfo(None)
"""Table head."""
tr = TableTagInfo(None)
"""Table row."""
