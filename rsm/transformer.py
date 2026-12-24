"""Input: abstract syntax tree -- Output: (transformed) abstract syntax tree.

The transform step is essential for the processing of the manuscript.  For exmaple,
references and citations are resolved during this time.

The transform step also adds the nodes that RSM markup leaves implicit.  For example,
the statement paragraph of a ``:step:`` is put in a :class:`rsm.nodes.Statement` node,
which the source does not write.

After the transform step, static analysis tools such as the linter may run over the
manuscript.

The convention is that the manuscript will not be modified for any reason after the
transform step is done.  **This is currently not enforced**, but merely a convention,
though it must at all times be followed.

The transform step is carried out by :class:`Transformer`, which simply executes in
sequence a number of routines that are all independent from each other.  Since the task
of each such routine is to modify the manuscript tree, the order in which they take
place is of utmost importance.

"""

import copy
import logging
import re
from collections import defaultdict
from collections.abc import Callable, Iterator
from itertools import count
from pathlib import Path
from string import ascii_lowercase, ascii_uppercase
from typing import TYPE_CHECKING, cast

from . import nodes, proof
from .rsmlogger import node_position, position_text, user_position

if TYPE_CHECKING:
    import tree_sitter

    from .tsparser import TSParser

logger = logging.getLogger("RSM").getChild("tform")


class RSMTransformerError(Exception):
    pass


class RSMStrictError(RSMTransformerError):
    """A strict build stopped because the source has syntax errors, invalid
    values or misplaced tags. The message lists them."""


def _strip_phrase(call: "nodes.NoteCall") -> None:
    """Drop the spaces at the two ends of an aside's phrase, so the underline
    covers only the words."""
    first, last = call.children[0], call.children[-1]
    if isinstance(first, nodes.Text):
        first.text = first.text.lstrip()
    if isinstance(last, nodes.Text):
        last.text = last.text.rstrip()


def _carry_reftext_nodes(
    pending: "nodes.BaseReference", ref: "nodes.Reference"
) -> None:
    """Move a pending reference's inline reftext nodes onto the resolved
    Reference so a marked-up :ref: display text survives resolution. Reparent
    directly since the nodes already have the pending node as parent."""
    nodes_list = getattr(pending, "reftext_nodes", None)
    if not nodes_list:
        return
    for child in nodes_list:
        child.parent = ref
    ref.reftext_nodes = nodes_list
    pending.reftext_nodes = []


class Transformer:
    """Apply transformations to the abstract syntax tree.

    A transformation is any operation on the manuscript tree that modifies its
    structure.  This class keeps a register of transformations and applies them in
    sequence.  Order of application is of the utmost importance since each transform
    modifies the tree in some way.

    Notes
    -----
    If an operation is being carried out not to transform the tree, but merely to check
    it in some way, consider implementing it as a linter operation instead.

    Examples
    --------
    Consider the following manuscript.

    >>> src = \"\"\"
    ... Here comes a :span:{:label:lbl} word :: with a label,
    ... and a reference to the :ref:lbl,word::.
    ... \"\"\"

    The transform step comes after the parsing step.  After parsing, the manuscript
    looks as follows.

    >>> parser = rsm.tsparser.TSParser()
    >>> sans_transform = parser.parse(src)
    >>> print(sans_transform.sexp())
    (Manuscript
      (Paragraph
        (Text)
        (Span
          (Text))
        (Text)
        (PendingReference)
        (Text)))

    The :class:`rsm.nodes.PendingReference` node is created as a placeholder.  One can
    inspect its desired target.

    >>> sans_transform.children[0].children[3].target
    'lbl'

    The target is the string ``'lbl'``.  Note this is the label of the target node.

    After the transform step, the tree is modified and the reference is resolved.

    >>> tform = rsm.transformer.Transformer()
    >>> with_transform = tform.transform(sans_transform)
    >>> print(with_transform.sexp())
    (Manuscript
      (Paragraph
        (Text)
        (Span
          (Text))
        (Text)
        (Reference)
        (Text)))

    Accordingly, its target is now no longer a string, but the actual node.

    >>> with_transform.children[0].children[3].target
    Span(label=lbl, parent=Paragraph, [Text])

    """

    def __init__(
        self,
        root_dir: Path | None = None,
        src_file: Path | None = None,
        strict: bool = False,
        parser: "TSParser | None" = None,
        theme: str | None = None,
    ) -> None:
        # Set by transform() (or by hand, as in the doctests); each transform
        # below asserts that it is set.
        self.tree: nodes.Manuscript | None = None
        self.labels_to_nodes: dict[str, nodes.Node] = {}
        self.root_dir = root_dir
        self.src_file = src_file
        self.external_manuscripts: dict[str, tuple[nodes.Manuscript, dict]] = {}
        self.strict = strict
        self.parser = parser
        # The build option --theme, which wins over the :theme: key.
        self.theme = theme
        self.invalid_values: list[str] = []

    def transform(self, tree: nodes.Manuscript) -> nodes.Manuscript:
        """Transform a manuscript tree.

        For examples see class docstring.

        Parameters
        ----------
        tree
            Manuscript tree to be transformed.

        Returns
        -------
        tree
            The transformed tree.  All transformations occur in place.

        Notes
        -----
        *tree* is stored as ``self.tree``.

        """
        logger.info("Transforming...")
        self.tree = tree

        self.prepare_paragraph_assets()
        self.wrap_standalone_blocks()
        self.check_calc_rows()
        self.check_tabs()
        self.collect_labels()
        self.parse_notation()
        self.resolve_pending_references()
        self.resolve_notes()
        self.place_asides()
        self.collect_notes_list()
        self.assign_author_affiliations()
        self.assign_author_note_symbols()
        self.build_author_block()
        self.autonumber_nodes()
        self.sort_author_year_bibliography()
        self.make_toc()
        self.analyze_proofs()
        self.add_keywords_to_constructs()
        self.add_handrail_depth()
        self.assign_node_ids()
        self.apply_theme_option()
        self.check_for_cst_errors()
        self.check_for_invalid_values()
        self.check_for_misplaced_tags()
        return tree

    def apply_theme_option(self) -> None:
        """Let the build option --theme win over the :theme: key. An unknown
        value is logged, and the key (or the default) is used."""
        if self.theme is None:
            return
        assert self.tree is not None
        if self.theme in nodes.Manuscript.themes:
            self.tree.theme = self.theme
            return
        allowed = ", ".join(nodes.Manuscript.themes)
        message = (
            f"Invalid value for the build option --theme: {self.theme!r}. "
            f"Allowed values: {allowed}."
        )
        logger.error(f"{message} The value is ignored.")
        self.invalid_values.append(message)

    def _load_external_manuscript(
        self, filepath: str
    ) -> tuple[nodes.Manuscript, dict[str, nodes.Node]]:
        """Load and parse an external RSM file.

        Parameters
        ----------
        filepath
            Path to external RSM file, relative to root_dir

        Returns
        -------
        tuple
            (manuscript, labels_to_nodes dict)

        Raises
        ------
        ValueError
            If root_dir is not set
        FileNotFoundError
            If the file doesn't exist
        """
        # Check cache first
        if filepath in self.external_manuscripts:
            return self.external_manuscripts[filepath]

        # Validate root_dir is set
        if self.root_dir is None:
            raise ValueError("root_dir must be set to load external manuscripts")

        # Resolve filepath relative to root_dir
        full_path = self.root_dir / filepath

        # Check file exists
        if not full_path.exists():
            raise FileNotFoundError(f"External manuscript not found: {full_path}")

        # Parse external file using ParserApp
        from .app import ParserApp

        app = ParserApp(srcpath=full_path)
        app.run()

        # Extract manuscript and labels
        manuscript = app.transformer.tree if app.transformer else None
        if manuscript is None:
            raise ValueError(f"External manuscript could not be parsed: {full_path}")
        labels_map = app.transformer.labels_to_nodes.copy()

        # Cache the result
        result = (manuscript, labels_map)
        self.external_manuscripts[filepath] = result

        return result

    def check_for_cst_errors(self) -> None:
        """Check the concrete syntax tree for parse errors.

        Walks the CST (not the AST) because some ERROR nodes may not survive
        the abstractify step if they are nested inside node types not in
        PUSH_THESE_TYPES.

        Raises
        ------
        RSMStrictError
            If strict mode is enabled and ERROR nodes are present in the CST.
        """
        if not self.strict:
            return
        if not self.parser or not self.parser.cst:
            return

        error_nodes: list[tree_sitter.Node] = []

        def _find_errors(node: "tree_sitter.Node") -> None:
            if node.type == "ERROR":
                error_nodes.append(node)
            for child in node.children:
                _find_errors(child)

        _find_errors(self.parser.cst.root_node)
        # Invalid input that the parser repaired with an inserted token
        # (rsm-pn7).
        from .tsparser import _calls_after_a_word, _missing_to_report

        error_nodes += _missing_to_report(self.parser.cst.root_node)
        after_word = _calls_after_a_word(self.parser.cst.root_node)
        covered = {call.error_byte for call in after_word}
        error_nodes = [n for n in error_nodes if n.start_byte not in covered]

        def _where(start: tuple[int, int], end: tuple[int, int]) -> str:
            return position_text(user_position(start, end))

        if error_nodes or after_word:
            error_messages = [
                f"  - {_where(call.start_point, call.end_point)}: {call.message}"
                for call in after_word
            ]
            for node in error_nodes:
                if node.is_missing:
                    what = f"missing {node.type}"
                elif node.text:
                    what = node.text.decode("utf-8", errors="replace")
                else:
                    what = "unknown error"
                error_messages.append(
                    f"  - {_where(node.start_point, node.end_point)}: {what}"
                )

            error_summary = "\n".join(error_messages)
            raise RSMStrictError(
                f"Strict mode enabled: CST errors detected in manuscript:\n{error_summary}"
            )

    def check_for_invalid_values(self) -> None:
        """Check that the parser found no invalid meta values and that the build
        options have valid values.

        Raises
        ------
        RSMStrictError
            If strict mode is enabled and the source or the build options have
            invalid values.
        """
        if not self.strict:
            return
        invalid = (self.parser.invalid_values if self.parser else []) + list(
            self.invalid_values
        )
        if not invalid:
            return
        summary = "\n".join(f"  - {item}" for item in invalid)
        raise RSMStrictError(
            f"Strict mode enabled: invalid values in manuscript:\n{summary}"
        )

    def check_for_misplaced_tags(self) -> None:
        """Check that the parser found no tag in the wrong place, such as a :step:
        outside a proof.

        Raises
        ------
        RSMStrictError
            If strict mode is enabled and the source has a tag in the wrong place.
        """
        if not self.strict or not self.parser or not self.parser.misplaced:
            return
        summary = "\n".join(f"  - {item}" for item in self.parser.misplaced)
        raise RSMStrictError(
            f"Strict mode enabled: misplaced tags in manuscript:\n{summary}"
        )

    def wrap_standalone_blocks(self) -> None:
        """Put each list, math block, code block and algorithm that is not part of
        a paragraph into a paragraph of its own.

        A list after a blank line starts a paragraph that holds only the list, and
        the paragraph (not the list) gets the handrail. A math block, code block or
        algorithm keeps its own handrail, so its paragraph adds nothing to the page.
        """
        self._wrap_standalone(
            (
                nodes.Itemize,
                nodes.Enumerate,
                nodes.MathBlock,
                nodes.CodeBlock,
                nodes.Algorithm,
            )
        )

    def _wrap_standalone(self, kinds: tuple[type[nodes.Node], ...]) -> None:
        assert self.tree is not None
        blocks = [
            node
            for node in self.tree.traverse()
            if isinstance(node, kinds)
            and not isinstance(node, nodes.Contents)
            # A preamble is not shown, so it is not part of any paragraph.
            and not (isinstance(node, nodes.MathBlock) and node.preamble)
            and not isinstance(node.parent, nodes.BaseParagraph)
            and node.first_ancestor_of_type(nodes.Contents) is None
        ]
        for block in blocks:
            par = nodes.Paragraph()
            par.wraps_block = not isinstance(block, (nodes.Itemize, nodes.Enumerate))
            block.replace_self(par)
            par.append(block)

    def prepare_paragraph_assets(self) -> None:
        """Give each asset with :as-paragraph: no number and no caption.

        It runs first so that a dropped caption leaves no labels, notes or references
        behind for the later steps to collect.
        """
        assert self.tree is not None
        for node in self.tree.traverse(nodeclass=nodes.Asset):
            if not node.as_paragraph:
                continue
            node.nonum = True
            for caption in [c for c in node.children if isinstance(c, nodes.Caption)]:
                tag = node.__class__.__name__.lower()
                name = f' "{node.label}"' if node.label else ""
                logger.warning(
                    f"Ignoring the caption of :{tag}:{name}, which has :as-paragraph:",
                    extra=node_position(caption),
                )
                node.remove(caption)

    def check_calc_rows(self) -> None:
        """Reject a label on a row of a :calc:.

        Only the whole chain is numbered, so a row has nothing for a reference
        to print.

        Raises
        ------
        RSMTransformerError
            If a step inside a calc has a label.
        """
        assert self.tree is not None
        for calc in self.tree.traverse(nodeclass=nodes.Calc):
            for row in calc.children:
                if row.label:
                    raise RSMTransformerError(
                        f"A :step: inside a :calc: cannot have a label "
                        f"(found '{row.label}'). Label the :calc: instead."
                    )

    def check_tabs(self) -> None:
        """Reject a :tab: without a :title: and a :tabs: inside another :tabs:.

        The title is the only name a tab has in the row of tabs.

        Raises
        ------
        RSMTransformerError
            If a tab has no title, or a group of tabs sits inside another one.
        """
        assert self.tree is not None
        for group in self.tree.traverse(nodeclass=nodes.Tabs):
            if group.first_ancestor_of_type(nodes.Tabs) is not None:
                raise RSMTransformerError("A :tabs: cannot sit inside another :tabs:.")
            for tab in group.children:
                # Tabs.possible_children allows only Tab.
                if not cast(nodes.Tab, tab).title:
                    raise RSMTransformerError("Every :tab: needs a :title:.")

    def collect_labels(self) -> None:
        """Find all nodes with labels.

        Find all nodes with a non-empty *label* attribute and build a label-to-node
        mapping.  This mapping is later used by other transforms.

        Warnings
        --------
        If two nodes with the same label are found, only the first node is assigned the
        label and the second (and later, if any) nodes' labels are erased and ignored.

        Notes
        -----
        This transform does not actually modify the tree, but is necessary for the
        execution of other transforms that may modify it.  Therefore, this must be
        executed before all other ones.

        """
        assert self.tree is not None
        for node in self.tree.traverse(condition=lambda n: bool(n.label)):
            if node.label in self.labels_to_nodes:
                logger.warning(
                    f"Duplicate label {node.label}, using first encountered",
                    extra=node_position(node),
                )
                node.label = ""
                continue
            self.labels_to_nodes[node.label] = node

    def analyze_proofs(self) -> None:
        assert self.tree is not None
        proof.analyze_proofs(self.tree, self.labels_to_nodes)

    def _label_to_node(
        self,
        label: str,
        external_file: str | None = None,
        default: Callable[[str], nodes.Node] = nodes.Error,
        source: nodes.Node | None = None,
    ) -> nodes.Node:
        where = node_position(source)
        # Handle external file references
        if external_file:
            try:
                manuscript, labels_map = self._load_external_manuscript(external_file)
                if not label:
                    return manuscript
                try:
                    return labels_map[label]
                except KeyError:
                    logger.warning(
                        f'Label "{label}" not found in external file "{external_file}"',
                        extra=where,
                    )
                    return default(f'[unknown label "{label}" in "{external_file}"]')
            except (ValueError, FileNotFoundError) as e:
                logger.warning(
                    f'Failed to load external file "{external_file}": {e}', extra=where
                )
                return default(f'[error loading "{external_file}": {e}]')

        # Handle internal references (existing behavior)
        try:
            return self.labels_to_nodes[label]
        except KeyError:
            logger.warning(f'Reference to nonexistent label "{label}"', extra=where)
            return default(f'[unknown label "{label}"]')

    def resolve_pending_references(self) -> None:
        assert self.tree is not None
        classes = [
            nodes.PendingReference,
            nodes.PendingCite,
            nodes.PendingPrev,
        ]

        counter = count()
        for pending in self.tree.traverse(condition=lambda n: type(n) in classes):
            if isinstance(pending, nodes.PendingReference):
                target = self._label_to_node(
                    pending.target_label,
                    external_file=pending.external_file,
                    source=pending,
                )
                if isinstance(target, nodes.Error):
                    pending.replace_self(target)
                else:
                    ext_ms = None
                    if pending.external_file and pending.target_label:
                        try:
                            ext_ms, _ = self._load_external_manuscript(
                                pending.external_file
                            )
                        except Exception:
                            pass
                    ref = nodes.Reference(
                        target=target,
                        external_file=pending.external_file,
                        external_manuscript=ext_ms,
                        overwrite_reftext=pending.overwrite_reftext,
                    )
                    _carry_reftext_nodes(pending, ref)
                    pending.replace_self(ref)
            elif isinstance(pending, nodes.PendingCite):
                targets: list[nodes.Bibitem] = []
                for label in pending.targetlabels:
                    tgt = self._label_to_node(
                        label, default=nodes.UnknownBibitem, source=pending
                    )
                    if not isinstance(tgt, nodes.Bibitem):
                        logger.warning(
                            f'Citation of "{label}", which is not a bibliography'
                            " entry. Use :ref: to link to it.",
                            extra=node_position(pending),
                        )
                        tgt = nodes.UnknownBibitem(
                            f'[label "{label}" is not a bibliography entry]'
                        )
                    targets.append(tgt)
                cite = nodes.Cite(
                    targets=targets, targetlabels=list(pending.targetlabels)
                )
                cite.label = f"cite-{next(counter)}"
                pending.replace_self(cite)
                for tgt in targets:
                    tgt.backlinks.append(cite.label)
            elif isinstance(pending, nodes.PendingPrev):
                try:
                    step = pending.first_ancestor_of_type(nodes.Step)
                except AttributeError:
                    step = None
                if step is None:
                    raise RSMTransformerError("Found :prev: tag outside proof step")

                target = step
                for _ in range(int(str(pending.target))):
                    prev = target.prev_sibling(nodes.Step)
                    if prev is None:
                        raise RSMTransformerError(
                            f"Did not find previous {pending.target} step(s)"
                        )
                    target = prev

                ref = nodes.Reference(
                    target=target, overwrite_reftext=pending.overwrite_reftext
                )
                _carry_reftext_nodes(pending, ref)
                pending.replace_self(ref)

        for _pending in self.tree.traverse(condition=lambda n: type(n) in classes):
            raise RSMTransformerError("Found unresolved pending reference")

    def resolve_notes(self) -> None:
        """Link each note or aside call to its definition and number the footnotes.

        Footnotes are numbered 1, 2, 3 in the order of their calls. Asides take no
        number. A call that cannot be resolved is replaced by an error node: when
        its label has no note or aside definition, when the definition was already
        called, when it would put an aside in a caption, when a call to an aside
        does not name its phrase, and when a call to a footnote has a phrase. A
        call that holds something the grammar does not allow is also replaced by
        an error node. A definition that is never called is removed with a
        warning.
        """
        assert self.tree is not None
        number = count(start=1)
        order = count(start=1)
        for call in list(self.tree.traverse(nodeclass=nodes.NoteCall)):
            label = call.target
            definition = self.labels_to_nodes.get(label)
            message = ""
            if call.malformed:
                message = f"malformed :{call.tag}: call"
                if call.tag == "aside":
                    logmsg = (
                        "An :aside: call takes a label and a phrase, as in "
                        ":aside:my-label,some words::"
                    )
                else:
                    logmsg = (
                        f"A :{call.tag}: call takes only a label, as in "
                        f":{call.tag}:my-label::"
                    )
            elif not isinstance(definition, nodes.Note):
                message = f'unknown note "{label}"'
                logmsg = f'Note call to nonexistent note or aside "{label}"'
            elif definition.call is not None:
                message = f'note "{label}" called more than once'
                logmsg = f'The note or aside "{label}" is called more than once'
            elif (
                isinstance(definition, nodes.Aside) or call.tag == "aside"
            ) and call.first_ancestor_of_type(nodes.Caption) is not None:
                message = f'aside "{label}" in a caption'
                logmsg = f'The aside "{label}" is called inside a caption'
            elif isinstance(definition, nodes.Aside) and not call.children:
                message = f'aside "{label}" called without a phrase'
                logmsg = (
                    f'The call to the aside "{label}" must name the phrase the '
                    f"aside is about, as in :aside:{label},some words::"
                )
            elif not isinstance(definition, nodes.Aside) and call.children:
                message = f'footnote "{label}" called with a phrase'
                logmsg = (
                    f'"{label}" is a footnote, and a footnote call takes only a '
                    f"label, as in :note:{label}::"
                )

            if message:
                logger.error(logmsg, extra=node_position(call))
                call.replace_self(
                    nodes.Error(
                        f"[{message}]",
                        start_point=call.start_point,
                        end_point=call.end_point,
                    )
                )
                continue

            # Every branch above that does not hold a Note sets message.
            assert isinstance(definition, nodes.Note)
            call.definition = definition
            definition.call = call
            call.order = next(order)
            if isinstance(definition, nodes.Aside):
                _strip_phrase(call)
                continue
            call.number = definition.number = next(number)
            # The marker sits against the word before it, as footnote numbers do.
            prev = call.prev_sibling()
            if isinstance(prev, nodes.Text) and not isinstance(prev, nodes.Error):
                prev.text = prev.text.rstrip()

        for definition in list(self.tree.traverse(nodeclass=nodes.Note)):
            if definition.call is None:
                logger.warning(
                    f'The {definition.kind} "{definition.label}" is never called '
                    "and will not be shown",
                    extra=node_position(definition),
                )
                definition.remove_self()

    def place_asides(self) -> None:
        """Move each aside definition to the end of the block that calls it.

        The block is the paragraph or list item holding the call (for a proof step,
        the paragraph of its statement). Asides of one block end up in call order.
        The HTML then has each aside right below the text that calls it, inside the
        block's handrail, which is where it is shown without scripts or on narrow
        screens. An aside called from inside a note or aside definition, or from
        anywhere that is not such a block, stays where it is written.
        """
        assert self.tree is not None
        calls = [
            d.call
            for d in self.tree.traverse(nodeclass=nodes.Aside)
            if d.call is not None
        ]
        for call in sorted(calls, key=lambda c: c.order):
            host = call.first_ancestor_of_type(
                (nodes.Paragraph, nodes.Item, nodes.Note)
            )
            if host is None or isinstance(
                host, (nodes.Note, nodes.Step, nodes.Caption)
            ):
                continue
            definition = call.definition
            # resolve_notes sets call.definition before definition.call.
            assert definition is not None
            definition.remove_self()
            # host is one of the three classes passed above.
            cast(nodes.NodeWithChildren, host).append(definition)

    def collect_notes_list(self) -> None:
        """Move every footnote definition into one list at the end of the document.

        The list holds the footnotes in the order of their numbers. It goes just
        before the bibliography, or at the end of the manuscript when there is none.
        Asides are not moved here, see place_asides(). No list is made when there are no
        footnotes.
        """
        assert self.tree is not None
        footnotes = [
            n
            for n in self.tree.traverse(nodeclass=nodes.Note)
            if not isinstance(n, nodes.Aside)
        ]
        if not footnotes:
            return
        notes_list = nodes.NotesList()
        # resolve_notes numbers every footnote that it does not remove.
        for note in sorted(footnotes, key=lambda n: cast(int, n.number)):
            note.remove_self()
            notes_list.append(note)
        bibliography = self.tree.first_of_type(nodes.Bibliography)
        if bibliography is not None:
            bibliography.replace_self([notes_list, bibliography])
        else:
            self.tree.append(notes_list)

    def assign_author_affiliations(self) -> None:
        """Deduplicate affiliations and assign superscript numbers to authors.

        This transform iterates through all Author nodes and:
        1. Collects unique affiliations in order of first appearance
        2. Assigns a number (1, 2, 3, ...) to each unique affiliation
        3. Sets the affiliation_number attribute on each Author node
        4. Stores the total count of unique affiliations on the Manuscript node

        Authors with the same affiliation text get the same number.
        Authors without an affiliation get affiliation_number = None.

        Examples
        --------
        Two authors with the same affiliation get the same number:

        >>> from rsm import nodes
        >>> from rsm.transformer import Transformer
        >>> tree = nodes.Manuscript()
        >>> a1 = nodes.Author(name="Alice", affiliation="MIT")
        >>> a2 = nodes.Author(name="Bob", affiliation="MIT")
        >>> _ = tree.append(a1).append(a2)
        >>> tform = Transformer()
        >>> tform.tree = tree
        >>> tform.assign_author_affiliations()
        >>> a1.affiliation_number
        1
        >>> a2.affiliation_number
        1

        """
        assert self.tree is not None
        affiliation_map: dict[str, int] = {}
        next_num = 1

        for author in self.tree.traverse(nodeclass=nodes.Author):
            if author.affiliation:
                if author.affiliation not in affiliation_map:
                    affiliation_map[author.affiliation] = next_num
                    next_num += 1
                author.affiliation_number = affiliation_map[author.affiliation]

        self.tree.total_unique_affiliations = len(affiliation_map)

    def assign_author_note_symbols(self) -> None:
        r"""Assign symbols (\*, †, ‡, §, ¶, ‖, \*\*, ††, ...) to author notes.

        This transform iterates through all Author nodes and:
        1. Collects unique note texts in order of first appearance
        2. Assigns a symbol to each unique note
        3. Sets the note_symbol attribute on each Author node
        4. Stores the total count of unique notes on the Manuscript node

        Symbol progression: \*, †, ‡, §, ¶, ‖, \*\*, ††, ‡‡, §§, ¶¶, ‖‖, \*\*\*, †††, ...

        Authors with the same note text get the same symbol.
        Authors without a note get note_symbol = "".

        Examples
        --------
        Two authors with the same note get the same symbol:

        >>> from rsm import nodes
        >>> from rsm.transformer import Transformer
        >>> tree = nodes.Manuscript()
        >>> a1 = nodes.Author(name="Alice", author_note="Equal contribution")
        >>> a2 = nodes.Author(name="Bob", author_note="Equal contribution")
        >>> _ = tree.append(a1).append(a2)
        >>> tform = Transformer()
        >>> tform.tree = tree
        >>> tform.assign_author_note_symbols()
        >>> a1.note_symbol
        '*'
        >>> a2.note_symbol
        '*'

        """
        assert self.tree is not None
        SYMBOLS = ["*", "†", "‡", "§", "¶", "‖"]

        # Collect unique notes in order of appearance
        note_map: dict[str, str] = {}
        symbol_idx = 0

        for author in self.tree.traverse(nodeclass=nodes.Author):
            if author.author_note and author.author_note not in note_map:
                # Assign next symbol
                if symbol_idx < len(SYMBOLS):
                    symbol = SYMBOLS[symbol_idx]
                else:
                    # Generate repeated symbols: **, ††, ‡‡, etc.
                    base_idx = (symbol_idx - len(SYMBOLS)) % len(SYMBOLS)
                    repeat_count = ((symbol_idx - len(SYMBOLS)) // len(SYMBOLS)) + 2
                    symbol = SYMBOLS[base_idx] * repeat_count

                note_map[author.author_note] = symbol
                symbol_idx += 1

        # Assign symbols to all authors
        for author in self.tree.traverse(nodeclass=nodes.Author):
            if author.author_note:
                author.note_symbol = note_map[author.author_note]

        self.tree.total_unique_notes = len(note_map)

    def build_author_block(self) -> None:
        """Create an AuthorBlock node containing all Authors and an AuthorNotes child."""
        assert self.tree is not None
        all_authors = list(self.tree.traverse(nodeclass=nodes.Author))
        authors = [
            a
            for a in all_authors
            if a.name or a.affiliation or a.email or a.orcid or a.author_note
        ]
        if not authors:
            return

        affiliation_map: dict[str, int] = {}
        for author in authors:
            if author.affiliation and author.affiliation_number is not None:
                affiliation_map[author.affiliation] = author.affiliation_number

        note_map: dict[str, str] = {}
        for author in authors:
            if author.author_note and author.note_symbol:
                note_map[author.author_note] = author.note_symbol

        emails = [(a.name, a.email) for a in authors if a.email]
        orcids = [(a.name, a.orcid) for a in authors if a.orcid]

        block = nodes.AuthorBlock()

        for author in authors:
            # Each author was found by walking the tree, so it has a parent.
            assert author.parent is not None
            author.parent.remove(author)
            block.append(author)

        notes = nodes.AuthorNotes(
            affiliation_map=affiliation_map,
            note_map=note_map,
            emails=emails,
            orcids=orcids,
        )
        block.append(notes)

        self.tree.prepend(block)

    def autonumber_nodes(self) -> None:
        assert self.tree is not None
        counts: dict[
            type[nodes.Node] | tuple[type[nodes.Node], ...],
            dict[type[nodes.Node], Iterator[int | str]],
        ] = defaultdict(lambda: defaultdict(lambda: count(start=1)))
        within_appendix = False

        # Check manuscript numbering config
        numbering_mode = getattr(
            self.tree, "numbering", "section"
        )  # default to 'section'

        for node in self.tree.traverse():
            if isinstance(node, nodes.Appendix):
                counts[nodes.Manuscript][nodes.Section] = iter(ascii_uppercase)
                within_appendix = True
                continue
            if isinstance(node, nodes.Proof | nodes.Subproof):
                continue
            if isinstance(node, nodes.Step):
                continue
            # A calc is numbered only when labelled, unlike display math.
            if isinstance(node, nodes.Calc) and not node.label:
                node.nonum = True
            if isinstance(node, nodes.MathBlock) and node.preamble:
                node.nonum = True

            if node.autonumber and not node.nonum:
                number_within: type[nodes.Node] | tuple[type[nodes.Node], ...]
                # The bibliography is not a block, so :numbering: leaves the
                # citation numbers alone. Sections keep their own numbering
                # (2.1, 2.1.1) in every mode except none.
                is_bibitem = isinstance(node, nodes.Bibitem)
                is_section = isinstance(node, nodes.Section)
                if numbering_mode == "none" and not is_bibitem:
                    node.nonum = True
                    continue
                elif numbering_mode == "document" and not is_section:
                    number_within = nodes.Manuscript
                    # full_number reads number_within to build the prefix.
                    node._number_within_override = nodes.Manuscript
                else:
                    number_within = node.number_within

                counts[type(node)] = defaultdict(lambda: count(start=1))
                num = next(counts[number_within][node.number_as])
                node.number = num
                if within_appendix and isinstance(node, nodes.Section):
                    node.reftext_template = node.reftext_template.replace(
                        "{nodeclass}", "Appendix"
                    )

    def sort_author_year_bibliography(self) -> None:
        """In author-year citation modes, order the bibliography by author then
        year (not citation order) and assign a/b/c year suffixes to works that
        would otherwise cite identically (same displayed author and year). The
        suffix follows the sorted order and is reused in the citation text."""
        assert self.tree is not None
        style = getattr(self.tree, "citation_style", "numeric")
        if style not in ("parens-author-year", "author-parens-year"):
            return

        bib = None
        for node in self.tree.traverse(nodeclass=nodes.Bibliography):
            bib = node
            break
        if bib is None:
            return

        items = [c for c in bib.children if isinstance(c, nodes.Bibitem)]

        def sort_key(item: nodes.Bibitem) -> tuple:
            surnames = [
                a.split(",")[0].strip().lower()
                for a in (item.author or "").split(" and ")
                if a.strip()
            ]
            return (
                surnames[0] if surnames else "",
                str(item.year or ""),
                (item.title or "").lower(),
                item.label or "",
            )

        items.sort(key=sort_key)
        # Node equality is value-based, so order the real children by identity.
        order = {id(item): i for i, item in enumerate(items)}
        bib._children.sort(key=lambda c: order.get(id(c), -1))

        # Group the sorted items by what the reader sees (author plus year). A
        # group of more than one needs a/b/c to tell its members apart.
        groups: dict[tuple, list[nodes.Bibitem]] = defaultdict(list)
        for item in items:
            groups[(item.short_author(), str(item.year or ""))].append(item)
        for members in groups.values():
            if len(members) < 2:
                continue
            for suffix, item in zip(ascii_lowercase, members, strict=False):
                item.year_suffix = suffix

    def make_toc(self) -> None:
        assert self.tree is not None
        toc: nodes.Contents | None = None
        for node in self.tree.traverse(nodeclass=nodes.Contents):
            if toc is None:
                toc = node
            else:
                logger.warning(
                    "Multiple Tables of Content found, using only first one",
                    extra=node_position(node),
                )
                node.remove_self()
        # The section graph is computed whether or not the author asked for a
        # table of contents: the sidebar's Contents view draws it too, and the
        # sidebar is a build option independent of :toc:. It is a separate
        # node because the sidebar shows every level whatever :toc-depth: is.
        # Edges are computed before the TOC's own Reference nodes are made, so
        # those are not counted as edges.
        graph = nodes.Contents()
        self._compute_toc_edges(graph)
        self.tree.section_graph = graph
        if toc is None:
            return

        # :toc: is a standard block grammatically, but its contents are
        # auto-generated here; author-written content is not allowed.
        if toc.children:
            logger.warning(
                "The :toc: tag takes no content; discarding it",
                extra=node_position(toc),
            )
            for child in list(toc.children):
                child.remove_self()

        # The parser has already checked that :toc-depth: is 1, 2 or 3.
        depth = int(getattr(self.tree, "toc_depth", 3))
        self._compute_toc_edges(toc, depth)

        current_parent: nodes.NodeWithChildren = toc
        for sec in self.tree.traverse(nodeclass=nodes.Section):
            if isinstance(sec, nodes.Subsubsection) and depth < 3:
                continue
            if isinstance(sec, nodes.Subsection) and depth < 2:
                continue
            item = nodes.Item()
            reftext = f"{sec.title}" if sec.nonum else f"{sec.full_number}. {sec.title}"
            ref = nodes.Reference(target=sec, overwrite_reftext=reftext)
            # The number, its period and the title each sit in a span, so that
            # a design system can set them apart (Book hangs the numbers in a
            # column and hides the period). The period stays text, so copy
            # and paste keeps it.
            title = nodes.Span(classes=["toc-title"])
            # A copy, because rendering a title changes its nodes (math takes
            # the punctuation after it), and the heading renders them too. A
            # title holds no links, so the copy holds nothing else.
            for child in (
                copy.deepcopy(sec.title_nodes)
                if sec.title_nodes
                else [nodes.Text(text=sec.title)]
            ):
                # The copy keeps a copy of the title's holder as its parent.
                child.parent = None
                title.append(child)
            entry: list[nodes.Node] = [title]
            if not sec.nonum:
                num = nodes.Span(classes=["toc-num"])
                num.append(nodes.Text(text=str(sec.full_number)))
                punct = nodes.Span(classes=["toc-punct"])
                punct.append(nodes.Text(text=". "))
                entry = [num, punct, title]
            ref.reftext_nodes = entry
            item.append(ref)

            # The order of the `if isinstance(...)` statements here matters because all
            # Subsections are also Sections so isinstance(sec, nodes.Section) evaluates
            # to True even when sec is a Subsection.  Thus, we have to go from smallest
            # (Subsubsection) to largest (Section).
            if isinstance(sec, nodes.Subsubsection):
                current_parent.append(item)
                # A section found by walking the tree has a parent, and here
                # current_parent is an Itemize inside an Item inside a list.
                assert sec.parent is not None
                if sec.parent.last_of_type(nodes.Subsubsection) is sec:
                    assert current_parent.parent is not None
                    assert current_parent.parent.parent is not None
                    current_parent = current_parent.parent.parent
            elif isinstance(sec, nodes.Subsection):
                current_parent.append(item)
                if depth >= 3 and sec.first_of_type(nodes.Subsubsection):
                    itemize = nodes.Itemize()
                    item.append(itemize)
                    current_parent = itemize
                else:
                    # Same reasons as for the Subsubsection above.
                    assert sec.parent is not None
                    if sec.parent.last_of_type(nodes.Subsection) is sec:
                        assert current_parent.parent is not None
                        assert current_parent.parent.parent is not None
                        current_parent = current_parent.parent.parent
            elif isinstance(sec, nodes.Section):
                toc.append(item)
                if depth >= 2 and sec.first_of_type(nodes.Subsection):
                    itemize = nodes.Itemize()
                    item.append(itemize)
                    current_parent = itemize
            else:
                raise RSMTransformerError("How did we get here?")

    def _compute_toc_edges(self, toc: nodes.Contents, depth: int = 3) -> None:
        """Derive cross-section reference edges for the TOC tree view.

        Each resolved Reference contributes an edge between the nearest
        enclosing Section of its location and that of its target (the target
        itself when it is a Section). Intra-section references are dropped,
        parallel references collapse into a count, and references to an
        earlier section are dependencies ("dep") while references to a later
        section are forward pointers ("fwd").

        Only sections down to heading level *depth* get a row. An edge that
        starts or ends in a deeper section is moved to its nearest ancestor
        section that has a row.
        """
        assert self.tree is not None

        def depth_of(sec: nodes.Section) -> int:
            if isinstance(sec, nodes.Subsubsection):
                return 3
            if isinstance(sec, nodes.Subsection):
                return 2
            return 1

        # Unnumbered sections (a colophon, say) are back-matter and stay out
        # of the table of contents.
        sections = [
            sec
            for sec in self.tree.traverse(nodeclass=nodes.Section)
            if not sec.nonum and depth_of(sec) <= depth
        ]
        row_of = {id(sec): row for row, sec in enumerate(sections)}

        toc.tree_nodes = [
            {
                "num": "" if sec.nonum else str(sec.full_number),
                "title": sec.title,
                "label": sec.label or "",
                "depth": depth_of(sec),
                "node": sec,
            }
            for sec in sections
        ]

        def nearest_section(node: nodes.Node) -> nodes.Section | None:
            # first_ancestor_of_type matches exact types by design; here the
            # nearest enclosing TOC entry of ANY section level is wanted.
            ancestor = node.parent
            while ancestor is not None and not isinstance(ancestor, nodes.Section):
                ancestor = ancestor.parent
            return ancestor

        def shown(sec: nodes.Section | None) -> nodes.Section | None:
            while sec is not None and depth_of(sec) > depth:
                sec = nearest_section(sec)
            return sec

        counts: dict[tuple[int, int], int] = {}
        for ref in self.tree.traverse(nodeclass=nodes.Reference):
            src = nearest_section(ref)
            target = ref.target
            dst: nodes.Section | None
            if isinstance(target, nodes.Section):
                dst = target
            elif isinstance(target, nodes.Node):
                dst = nearest_section(target)
            else:
                dst = None
            src, dst = shown(src), shown(dst)
            if src is None or dst is None or src is dst:
                continue
            # A reference touching an unnumbered (out-of-TOC) section has no row.
            if id(src) not in row_of or id(dst) not in row_of:
                continue
            key = (row_of[id(src)], row_of[id(dst)])
            counts[key] = counts.get(key, 0) + 1

        toc.toc_edges = [
            {
                "src": s,
                "dst": d,
                "count": c,
                "kind": "dep" if d < s else "fwd",
            }
            for (s, d), c in sorted(counts.items())
        ]

    _NOTATION_LINE = re.compile(r"^\s*(\\[A-Za-z]+)\s*\$(.+?)\$\s*(.*?)\s*$")

    def parse_notation(self) -> None:
        """Parse each :notation: block's raw lines into entries:
        `\\macro $default$ label` -> {macro, default, label}."""
        assert self.tree is not None
        for notn in self.tree.traverse(nodeclass=nodes.Notation):
            text_node = next(iter(notn.traverse(nodeclass=nodes.Text)), None)
            if text_node is None:
                continue
            entries = []
            for line in text_node.text.splitlines():
                if not line.strip():
                    continue
                m = self._NOTATION_LINE.match(line)
                if not m:
                    logger.warning(
                        f"Unparseable :notation: line: {line!r}",
                        extra=node_position(notn),
                    )
                    continue
                entries.append(
                    {
                        "macro": m.group(1),
                        "default": m.group(2).strip(),
                        "label": m.group(3).strip(),
                    }
                )
            notn.entries = entries
            # the raw lines are now captured in `entries`; drop them so they
            # don't render as literal text.
            notn.clear()

    def add_keywords_to_constructs(self) -> None:
        assert self.tree is not None
        for construct in self.tree.traverse(nodeclass=nodes.Construct):
            kind = construct.kind
            assert kind
            construct.classes.append(kind)
            if kind not in {"then", "suffices", "claim", "claimblock", "qed", "prove"}:
                construct.classes.append("assumption")

    def add_handrail_depth(self) -> None:
        for nc in nodes.all_node_subtypes():
            if nc.has_handrail:
                self._add_handrail_depth_for_class(nc)

    def _add_handrail_depth_for_class(self, nodeclass: type[nodes.Node]) -> None:
        assert self.tree is not None
        for node in self.tree.traverse(nodeclass=nodeclass):
            for desc in node.traverse():
                if desc == node:
                    continue
                desc.handrail_depth += 1

    def assign_node_ids(self) -> None:
        assert self.tree is not None
        nodeid = 0
        for node in self.tree.traverse():
            if isinstance(node, (nodes.AuthorBlock, nodes.AuthorNotes)):
                continue
            # The page has no tag for such a paragraph, so the ids of the tags
            # stay as they were before the block was wrapped.
            if isinstance(node, nodes.Paragraph) and node.wraps_block:
                continue
            node.nodeid = nodeid
            nodeid += 1
