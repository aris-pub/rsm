"""Nodes that make up the manuscript tree.

The manuscript tree semantically represents each element in the manuscript such as
sections, paragraphs, special regions, figures, etc.

This is opposed to the syntax tree output by tree-sitter whose nodes represent elements
with syntactic meaning such as tags, delimiters, etc.

There are two main classes of interest: :class:`Node` and :class:`NodeWithChildren`.
They implement 95% of the entire API of this module.  Other classes are mostly dummy
subclasses whose only purpose is to differentiate themselves from others via their type.

"""

import copy
import textwrap
from collections.abc import Callable, Generator, Iterable
from datetime import datetime
from pathlib import Path
from typing import (
    Any,
    ClassVar,
    Literal,
    Optional,
    TypeVar,
    Union,
    cast,
    overload,
)

NodeSubType = TypeVar("NodeSubType", bound="Node")


class RSMNodeError(Exception):
    pass


class Node:
    """A node in the manuscript tree.

    A node represents a semantically meaningful element of the manuscript.

    Parameters
    ----------
    label
        Unique identifier for this node.
    classes
        CSS classes for this node.
    number
        Node number.
    nonum
        Whether this node should be automatically given a number.
    reftext_template
        If not empty, replaces :attr:`classreftext`.

    See Also
    --------
    :class:`Manuscript` : The class of the root node of a manuscript tree.
    :class:`NodeWithChildren` : Subclass that implements methods to handle children.

    Notes
    -----
    An instance of Node cannot have children.  Only instances of (subclasses) of
    :class:`NodeWithChildren` may have them.  However, for the sake of having a uniform
    API, Node implements the property :attr:`children`, which always returns an empty
    tuple.

    """

    classreftext: ClassVar[str] = "{nodeclass} {number}"

    possible_parents: ClassVar[set[type["NodeWithChildren"]]] = set()
    """Allowed types of parent Nodes.

    When setting the parent of a Node, this attribute is checked to see whether the
    intended parent has an admissible type.

    Examples
    --------
    This is a class variable

    >>> nodes.Item.possible_parents == {nodes.Itemize, nodes.Enumerate, nodes.Contents}
    True

    This variable is checked when setting the parent directly.

    >>> it = nodes.Item()
    >>> it.parent = nodes.Paragraph()
    Traceback (most recent call last):
    rsm.nodes.RSMNodeError: Node of type <class 'rsm.nodes.Item'> cannot have parent of type <class 'rsm.nodes.Paragraph'>

    This is also used when setting the parent in some other indirect way, for example
    when calling :meth:`~NodeWithChildren.append` on the desired parent.

    >>> nodes.Paragraph().append(it)
    Traceback (most recent call last):
    rsm.nodes.RSMNodeError: Node of type <class 'rsm.nodes.Item'> cannot have parent of type <class 'rsm.nodes.Paragraph'>

    Allowed parents proceed without raising.

    >>> nodes.Itemize().append(it)
    Itemize(parent=None, [Item])

    """

    autonumber: ClassVar[bool] = False
    """Whether to automatically assign a number to this node during transform step.

    Examples
    --------
    >>> msc, thm1, thm2 = nodes.Manuscript(), nodes.Theorem(), nodes.Theorem()
    >>> (thm1.number, thm2.number) == (None, None)
    True
    >>> tform = rsm.transformer.Transformer()
    >>> tform.transform(msc.append([thm1, thm2]))  # doctest: +IGNORE_RESULT
    >>> thm1.number, thm2.number
    (1, 2)

    """

    _number_within: ClassVar[type["Node"] | tuple[type["Node"], ...] | None] = None
    # see property number_within for documentation

    _number_as: ClassVar[type["Node"] | None] = None
    # see property number_as for documentation

    newmetakeys: ClassVar[set] = {"label", "classes", "nonum", "collapsed", "reftext"}
    """Meta keys to add to those of the parent class.

    .. important::
       Only use this when defining a new Node subclass.  When dealing with Node
       isntances, do not access this attribute directly neither for reading nor writing.
       Always use :meth:`metakeys` in that case.

    See Also
    --------
    :meth:`metakeys`

    Examples
    --------
    The keys in `newmetakeys` are added to the meta keys of the parent class.

    >>> nodes.Heading.newmetakeys
    {'title'}
    >>> nodes.Heading.metakeys() == nodes.Node.metakeys() | {"title"}
    True

    The intended use, and only supported use, of `newmetakeys` is at the time of class
    definition.

    >>> class NewNode(nodes.Node):
    ...     newmetakeys = {"newkey"}
    >>> NewNode.metakeys() == nodes.Node.metakeys() | {"newkey"}
    True

    """

    has_handrail: ClassVar[bool] = False
    """Whether nodes of this class are rendered with a handrail."""

    # Set by the translator on some nodes only, so they are declared without a
    # value.
    _body_start: int
    fold_label: str
    # Set by the transformer when the manuscript uses document-wide numbering.
    _number_within_override: type["Node"]

    def __init__(
        self,
        label: str = "",
        classes: list[str] | None = None,
        number: int | None = None,
        nonum: bool = False,
        collapsed: bool = False,
        reftext_template: str = "",
        start_point: tuple[int, int] = (-1, -1),
        end_point: tuple[int, int] = (-1, -1),
    ) -> None:
        self.nodeid: int | None = None
        """Node id - always exists (unlike label), automatically assigned, unique within the tree."""
        self.label: str = label
        """Unique identifier."""
        self.classes: list[str] = classes or []
        """CSS classes for this node."""
        self.handrail_depth = 0
        """The number of ancestors of this node that have a handrail."""
        self.number: int | str | None = number
        """Node number."""
        self.nonum: bool = nonum
        """Whether this node should be automatically given a number."""
        self.collapsed: bool = collapsed
        """Whether this node's handrail should start collapsed (applied by JS on load)."""
        self.reftext_template: str = reftext_template or self.classreftext
        """Reftext template, or "" to use :attr:`classreftext`."""
        # The inline nodes of a :reftext: or a :blockname: that holds markup, for
        # the HTML. reftext_template and blockname then hold the plain text.
        self.reftext_template_nodes: list[Node] = []
        self.blockname_nodes: list[Node] = []
        # Plain tuples, not tree-sitter Points: tree-sitter 0.26's Point cannot
        # be copied or unpickled, and RSM deep-copies heading titles.
        self.start_point: tuple[int, int] = (start_point[0], start_point[1])
        """The start point of the corresponding concrete syntax tree node."""
        self.end_point: tuple[int, int] = (end_point[0], end_point[1])
        """The end point of the corresponding concrete syntax tree node."""
        self._parent: NodeWithChildren | None = None

    def _attrs_for_repr_and_eq(self) -> list[str]:
        return ["label", "classes", "nonum", "number", "parent"]

    def __repr__(self) -> str:
        cls = self.__class__.__name__
        d = {
            att: getattr(self, att)
            for att in self._attrs_for_repr_and_eq()
            if att != "children"
        }
        d["parent"] = (
            "None" if self.parent is None else f"{self.parent.__class__.__name__}"
        )
        d_str = ", ".join(f"{k}={v}" for k, v in d.items() if v)
        return f"{cls}({d_str})"

    def __eq__(self, other: Any) -> bool:
        attrs = self._attrs_for_repr_and_eq()
        try:
            return all(
                (mine is getattr(other, a))
                if isinstance(mine := getattr(self, a), Node)
                else (mine == getattr(other, a))
                for a in attrs
            )
        except AttributeError:
            return False

    def sexp(
        self,
        tab_width: int = 2,
        meta: bool = False,
        ignore_meta_keys: set | None = None,
    ) -> str:
        """Represent this node as an S expression.

        Parameters
        ----------
        tab_width
            How many spaces of indentation at each depth level.
        meta
            Whether to include meta in the output.
        ignore_meta_keys
            When `meta` is ``True``, this controls which meta keys to include.

        Returns
        -------
        A string representation of the Node and its descendents.

        See Also
        --------
        :meth:`traverse`

        Examples
        --------
        >>> p1, p2, p3, p4 = [nodes.Paragraph().append(nodes.Text()) for _ in range(4)]
        >>> msc = nodes.Manuscript().append(
        ...     [
        ...         nodes.Section().append(p1),
        ...         nodes.Section().append([nodes.Subsection().append([p2, p3])]),
        ...         nodes.Section().append(p4),
        ...     ]
        ... )

        By default, meta keys are not included in the output.

        >>> print(msc.sexp())
        (Manuscript
          (Section
            (Paragraph
              (Text)))
          (Section
            (Subsection
              (Paragraph
                (Text))
              (Paragraph
                (Text))))
          (Section
            (Paragraph
              (Text))))

        :meth:`sexp` is useful when transforming the tree.

        >>> p3.replace_self(nodes.Paragraph().append(nodes.Span(strong=True).append(nodes.Text())))
        >>> print(msc.sexp())
        (Manuscript
          (Section
            (Paragraph
              (Text)))
          (Section
            (Subsection
              (Paragraph
                (Text))
              (Paragraph
                (Span
                  (Text)))))
          (Section
            (Paragraph
              (Text))))

        Output meta for even more debugging information.

        >>> print(msc.sexp(meta=True))
        (Manuscript { :citation_style: numeric, :lang: en, :numbering: section, :reftext: Manuscript, :typography: sans-serif }
          (Section { :reftext: Section }
            (Paragraph { :reftext: Paragraph }
              (Text { :reftext: Text })))
          (Section { :reftext: Section }
            (Subsection { :reftext: Section }
              (Paragraph { :reftext: Paragraph }
                (Text { :reftext: Text }))
              (Paragraph { :reftext: Paragraph }
                (Span { :reftext: Span, :strong: True }
                  (Text { :reftext: Text })))))
          (Section { :reftext: Section }
            (Paragraph { :reftext: Paragraph }
              (Text { :reftext: Text }))))

        Use `ignore_meta_keys` for a less verbose output.

        >>> print(msc.sexp(meta=True, ignore_meta_keys={"reftext"}))
        (Manuscript { :citation_style: numeric, :lang: en, :numbering: section, :typography: sans-serif }
          (Section {  }
            (Paragraph {  }
              (Text {  })))
          (Section {  }
            (Subsection {  }
              (Paragraph {  }
                (Text {  }))
              (Paragraph {  }
                (Span { :strong: True }
                  (Text {  })))))
          (Section {  }
            (Paragraph {  }
              (Text {  }))))

        """
        ignore_meta_keys = set() if ignore_meta_keys is None else set(ignore_meta_keys)
        exp = ""
        stack: list[tuple[int, Node | None]] = [(0, self)]
        while stack:
            indent, node = stack.pop()
            if node is None:
                exp += ")"
                continue
            spaces = " " * indent
            exp += f"\n{spaces}({node.__class__.__name__}"
            if meta:
                meta_str = (
                    "{ "
                    + ", ".join(
                        [
                            f":{('class' if key == 'classes' else key)}: {val}"
                            for key in sorted(node.metakeys())
                            if key not in ignore_meta_keys
                            and (val := getattr(node, key))
                        ]
                    )
                    + " }"
                )
                exp += f" {meta_str}"
            stack.append((indent, None))
            if node.children:
                stack += [(indent + tab_width, c) for c in reversed(node.children)]
        return exp[1:]  # get rid of an extra newline at the start

    def to_dict(self) -> dict:
        """Serialize this node and its descendants to a JSON-compatible dictionary.

        Returns
        -------
        A dictionary representation of the Node and its descendants, suitable for JSON serialization.

        The dictionary includes:
        - nodeclass: The class name of the node
        - start_point: (row, column) tuple for CST start position
        - end_point: (row, column) tuple for CST end position
        - label: Unique identifier (if present)
        - number: Node number (if assigned)
        - children: List of child node dictionaries (for NodeWithChildren)
        - text: Text content (for Text nodes)
        - All metadata keys defined in metakeys()

        Examples
        --------
        >>> p = nodes.Paragraph().append(nodes.Text(text="Hello"))
        >>> p.to_dict()['nodeclass']
        'Paragraph'
        >>> p.to_dict()['children'][0]['text']
        'Hello'

        """
        result: dict[str, Any] = {
            "nodeclass": self.__class__.__name__,
            "start_point": self.start_point,
            "end_point": self.end_point,
        }

        # Add all metadata
        for key in self.metakeys():
            value = getattr(self, key, None)
            if value:
                # Convert lists and complex types to serializable forms
                if isinstance(value, list):
                    result[key] = value
                elif isinstance(value, (str, int, bool, float)):
                    result[key] = value
                elif value is not None:
                    # For other types, use string representation
                    result[key] = str(value)

        # Add children (if this is a NodeWithChildren)
        if self.children:
            result["children"] = [child.to_dict() for child in self.children]

        # Add text content for Text nodes
        if hasattr(self, "text") and isinstance(self.text, str):
            result["text"] = self.text

        # Add nodeid if present
        if self.nodeid is not None:
            result["nodeid"] = self.nodeid

        return result

    @classmethod
    def metakeys(cls: type["Node"]) -> set[str]:
        """The valid meta keys of the given class.

        Returns
        -------
        The valid meta keys.

        Examples
        --------
        >>> all_nodes_meta = {"label", "classes", "nonum", "collapsed", "reftext"}
        >>> nodes.Node.metakeys() == all_nodes_meta
        True
        >>> nodes.Span.metakeys() - all_nodes_meta == {"strong", "emphas", "little", "insert", "delete"}
        True
        >>> nodes.Author.metakeys()  - all_nodes_meta == {"name", "affiliation", "email", "orcid", "author_note"}
        True

        """
        return cls.newmetakeys.union(
            *[b.metakeys() for b in cls.__bases__ if hasattr(b, "metakeys")]
        )

    @property
    def parent(self) -> Optional["NodeWithChildren"]:
        """The parent of this Node, or None."""
        return self._parent

    @parent.setter
    def parent(self, node: Optional["NodeWithChildren"]) -> None:
        if node is None:
            self._parent = None
            return
        possible_parents = self.__class__.possible_parents
        if possible_parents and type(node) not in possible_parents:
            raise RSMNodeError(
                f"Node of type {type(self)} cannot have parent of type {type(node)}"
            )
        possible_children = getattr(node.__class__, "possible_children", None)
        if possible_children and type(self) not in possible_children:
            raise RSMNodeError(
                f"Node of type {type(node)} cannot have child of type {type(self)}"
            )
        self._parent = node

    @property
    def children(self) -> tuple:
        """Tuple with this Node's children."""
        return ()  # necessary for methods such as Nodes.traverse

    @property
    def number_within(self) -> type["Node"] | tuple[type["Node"], ...]:
        # Check instance attribute first (for config overrides), then class attribute
        return (
            getattr(self, "_number_within_override", None)
            or self.__class__._number_within
            or Manuscript
        )

    @property
    def number_as(self) -> type["Node"]:
        return self._number_as or self.__class__

    @property
    def full_number(self) -> str | None:
        if self.nonum:
            return None
        ancestor = self.first_ancestor_of_type(self.number_within)
        if not ancestor:
            ancestor = self.first_ancestor_of_type(Manuscript)
        if ancestor and ancestor.full_number:
            return f"{ancestor.full_number}.{self.number}"
        return f"{self.number}" if self.number else ""

    @property
    def kindname(self) -> str:
        """The name this node is called by in the text: "Theorem" in "Theorem 1".

        It is the class name. A theorem-like block, an asset or a table may set its own
        with :blockname:.
        """
        return self.__class__.__name__

    @property
    def reftext(self) -> str:
        # full_number is None for a node with no number (:nonum:, or numbering turned
        # off), which would print "Theorem None".
        return self.reftext_template.format(
            nodeclass=self.kindname, number=self.full_number or ""
        ).strip()

    def reftext_markup(self) -> list["Node"]:
        """A copy of :attr:`reftext` as inline nodes, when its :reftext: or its
        :blockname: holds markup, or an empty list otherwise."""
        if self.reftext_template_nodes:
            return copy.deepcopy(self.reftext_template_nodes)
        if self.reftext_template != self.classreftext:
            return []
        return self.kindname_markup(self.classreftext)

    def kindname_markup(self, template: str) -> list["Node"]:
        """A copy of `template`, filled in with the kind name and the number, as
        inline nodes, when :blockname: holds markup, or an empty list otherwise."""
        if not self.blockname_nodes:
            return []
        mark = "\0"
        filled = template.format(nodeclass=mark, number=self.full_number or "").strip()
        before, _, after = filled.partition(mark)
        result: list[Node] = [Text(before)] if before else []
        result += copy.deepcopy(self.blockname_nodes)
        if after:
            result.append(Text(after))
        return result

    @overload
    def traverse(
        self,
        *,
        condition: Callable[["Node"], bool] | None = None,
        nodeclass: type[NodeSubType],
    ) -> Generator[NodeSubType, None, None]: ...

    @overload
    def traverse(
        self,
        *,
        condition: Callable[["Node"], bool] | None = None,
        nodeclass: None = None,
    ) -> Generator["Node", None, None]: ...

    def traverse(
        self,
        *,
        condition: Callable[["Node"], bool] | None = None,
        nodeclass: type["Node"] | None = None,
    ) -> Generator["Node", None, None]:
        """Generate the descendents of this Node in depth-first order.

        By default, yield this node and then every descendent in depth-first order.  If
        `condition` is given, yield only those Nodes that satisfy the condition.  If
        `nodeclass` is given, it overrides `condition` and only those descendents of the
        specified type are yielded.

        Parameters
        ----------
        condition
            Callable that receives a single argument, a descendent Node, and returns
            whether it should be yielded.
        nodeclass
            A Node subclass of the desired yielded descendent Nodes.  If not None,
            `condition` is ignored.

        Yields
        -------
        :class:`Node`

        See Also
        --------
        :meth:`sexp`

        Notes
        -----
        Passing ``nodeclass=<NodeSubType>`` is equivalent to passing ``condition=lambda
        n: isinstance(n, <NodeSubType>)``.

        Examples
        --------
        >>> p1, p2, p3, p4 = [nodes.Paragraph().append(nodes.Text()) for _ in range(4)]
        >>> msc = nodes.Manuscript().append(
        ...     [
        ...         nodes.Section().append(p1),
        ...         nodes.Section().append([nodes.Subsection().append([p2, p3])]),
        ...         nodes.Section().append(p4),
        ...     ]
        ... )

        Visit every descendent, including self.

        >>> for n in msc.traverse(): print(n)
        Manuscript(parent=None, [Section, Section, Section])
        Section(parent=Manuscript, [Paragraph])
        Paragraph(parent=Section, [Text])
        Text("")
        Section(parent=Manuscript, [Subsection])
        Subsection(parent=Section, [Paragraph, Paragraph])
        Paragraph(parent=Subsection, [Text])
        Text("")
        Paragraph(parent=Subsection, [Text])
        Text("")
        Section(parent=Manuscript, [Paragraph])
        Paragraph(parent=Section, [Text])
        Text("")

        Use `nodeclass` to yield only nodes of a specified type.  Note that subclasses
        are also yielded.

        >>> for n in msc.traverse(nodeclass=nodes.Section): print(n)
        Section(parent=Manuscript, [Paragraph])
        Section(parent=Manuscript, [Subsection])
        Subsection(parent=Section, [Paragraph, Paragraph])
        Section(parent=Manuscript, [Paragraph])

        Yield only nodes satisfying an arbitrary condition

        >>> msc.children[1].nonum = True
        >>> for n in msc.traverse(condition=lambda n: n.nonum): print(n)
        Section(nonum=True, parent=Manuscript, [Subsection])

        """
        if condition is None:

            def condition(n: Node) -> bool:
                return True

        if nodeclass is not None:
            if issubclass(nodeclass, Node):

                def condition(n: Node) -> bool:
                    return isinstance(n, nodeclass)
            else:
                raise RSMNodeError("nodeclass must inherit from Node")

        stack = [self]
        while stack:
            node = stack.pop()
            if condition(node):
                yield node
            stack += node.children[::-1]

    @overload
    def first_of_type(
        self, cls: type[NodeSubType], return_idx: Literal[False] = False
    ) -> NodeSubType | None: ...

    @overload
    def first_of_type(
        self, cls: tuple[type["Node"], ...], return_idx: Literal[False] = False
    ) -> Optional["Node"]: ...

    @overload
    def first_of_type(
        self, cls: type[NodeSubType], return_idx: Literal[True]
    ) -> tuple[NodeSubType | None, int | None]: ...

    @overload
    def first_of_type(
        self, cls: tuple[type["Node"], ...], return_idx: Literal[True]
    ) -> tuple[Optional["Node"], int | None]: ...

    def first_of_type(
        self, cls: type["Node"] | tuple[type["Node"], ...], return_idx: bool = False
    ) -> Optional["Node"] | tuple[Optional["Node"], int | None]:
        """First child of the specified type.

        Parameters
        ----------
        cls
            Desired class of the child.
        return_idx
            Whether to return the index of the child among this node's children.

        Returns
        -------
        Node
            The first child of the specified type, or None.
        Node, int
            If `return_idx` is True, return (child, index), or (None, None).


        See Also
        --------
        :meth:`last_of_type`
        :meth:`first_ancestor_of_type`

        Examples
        --------
        >>> p = nodes.Paragraph().append([nodes.Text("one"), nodes.Text("two")])
        >>> p.first_of_type(nodes.Text)
        Text("one")
        >>> p.first_of_type(nodes.Text, return_idx=True)
        (Text("one"), 0)

        The index counts all existing children.

        >>> p.prepend(nodes.Span())
        Paragraph(parent=None, [Span, Text, Text])
        >>> p.first_of_type(nodes.Text, return_idx=True)
        (Text("one"), 1)

        """
        for idx, child in enumerate(self.children):
            if isinstance(child, cls):
                return (child, idx) if return_idx else child
        return (None, None) if return_idx else None

    @overload
    def last_of_type(
        self, cls: type[NodeSubType], return_idx: Literal[False] = False
    ) -> NodeSubType | None: ...

    @overload
    def last_of_type(
        self, cls: tuple[type["Node"], ...], return_idx: Literal[False] = False
    ) -> Optional["Node"]: ...

    @overload
    def last_of_type(
        self, cls: type[NodeSubType], return_idx: Literal[True]
    ) -> tuple[NodeSubType | None, int | None]: ...

    @overload
    def last_of_type(
        self, cls: tuple[type["Node"], ...], return_idx: Literal[True]
    ) -> tuple[Optional["Node"], int | None]: ...

    def last_of_type(
        self, cls: type["Node"] | tuple[type["Node"], ...], return_idx: bool = False
    ) -> Optional["Node"] | tuple[Optional["Node"], int | None]:
        """Last child of the specified type.

        For details, see :meth:`first_of_type`.

        Examples
        --------
        >>> p = nodes.Paragraph().append([nodes.Span(), nodes.Text("one"), nodes.Text("two")])
        >>> p.last_of_type(nodes.Text, return_idx=True)
        (Text("two"), 2)

        """
        for idx, child in enumerate(reversed(self.children)):
            if isinstance(child, cls):
                return (child, len(self.children) - idx - 1) if return_idx else child
        return (None, None) if return_idx else None

    def _siblings(self) -> list["Node"]:
        """This node and its siblings, in order. The nodes of a link's text have
        the link as their parent but are kept in its reftext_nodes, not among
        its children."""
        # The callers return early when self.parent is None.
        assert self.parent is not None
        children = self.parent.children
        if any(c is self for c in children):
            return list(children)
        return list(getattr(self.parent, "reftext_nodes", None) or children)

    def prev_sibling(self, cls: type["Node"] | str | None = None) -> Optional["Node"]:
        """The previous sibling, optionally of a specified type.

        Parameters
        ----------
        cls
            The type of the desired sibling.  If ``"self"``, search for the previous
            sibling with the same type as this node.  If ``None``, return the
            immediately preceding sibling, regardless of its type.

        Returns
        -------
            The desired sibling, or None.

        See Also
        --------
        :meth:`first_ancestor_of_type`
        :meth:`next_sibling`

        Examples
        --------
        >>> p, s, t1, t2 = nodes.Paragraph(), nodes.Span(), nodes.Text("one"), nodes.Text("two")
        >>> p.append([t1, s, t2])  # doctest: +IGNORE_RESULT
        >>> t2.prev_sibling()
        Span(parent=Paragraph)
        >>> t2.prev_sibling(nodes.Text)
        Text("one")
        >>> t1.prev_sibling() is None
        True

        Use ``"self"`` to find nodes of the same type.

        >>> s2 = nodes.Span()
        >>> p.append(s2)
        Paragraph(parent=None, [Text, Span, Text, Span])
        >>> s2.prev_sibling() is t2
        True
        >>> s2.prev_sibling("self") is s
        True

        """
        if self.parent is None:
            return None

        siblings = self._siblings()
        index = [id(c) for c in siblings].index(id(self))

        if cls is None and index:
            return siblings[index - 1]

        if cls == "self":
            cls = self.__class__
        cls = cast(type["Node"], cls)

        prev_sibs = siblings[:index]
        for node in reversed(prev_sibs):
            if isinstance(node, cls):
                return node
        return None

    def next_sibling(self, cls: type["Node"] | None = None) -> Optional["Node"]:
        """The next sibling, optionally of a specified type.

        For details, see :meth:`prev_sibling`.

        See Also
        --------
        :meth:`prev_sibling`

        """
        if self.parent is None:
            return None

        siblings = self._siblings()
        index = [id(c) for c in siblings].index(id(self))

        if cls is None and index < len(siblings) - 1:
            return siblings[index + 1]

        if cls == "self":
            cls = self.__class__
        cls = cast(type["Node"], cls)

        next_sibs = siblings[index + 1 :]
        for node in next_sibs:
            if isinstance(node, cls):
                return node
        return None

    @overload
    def first_ancestor_of_type(self, cls: type[NodeSubType]) -> NodeSubType | None: ...

    @overload
    def first_ancestor_of_type(
        self, cls: tuple[type["Node"], ...]
    ) -> Optional["Node"]: ...

    def first_ancestor_of_type(
        self, cls: type["Node"] | tuple[type["Node"], ...]
    ) -> Optional["Node"]:
        """First ancestor of the specified type.

        Parameters
        ----------
        cls
            Desired class of the ancestor.

        Returns
        -------
        The first ancestor of the specified type, or None.

        See Also
        --------
        :attr:`parent`
        :meth:`first_of_type`

        Examples
        --------
        Given the tree

        >>> t = nodes.Text("Hello")
        >>> p = nodes.Paragraph().append(nodes.Span().append(t))
        >>> print(p.sexp())
        (Paragraph
          (Span
            (Text)))

        Find an ancestor of a desired type.

        >>> t.first_ancestor_of_type(nodes.Paragraph)
        Paragraph(parent=None, [Span])

        Always check the return value against ``None``.

        >>> t.first_ancestor_of_type(nodes.Manuscript) is None
        True

        """
        ancestor = self.parent
        # We use `type is not cls` instead of the recommended `isinstance()` because we
        # are looking for an exact type, not a subtype.  For example, we may want to
        # find the enclosing Section of a Theorem, bypassing any Subsections that may
        # lie in between.
        while ancestor and (
            all(type(ancestor) is not c for c in cls)
            if isinstance(cls, tuple)
            else (type(ancestor) is not cls)
        ):
            ancestor = ancestor.parent
        return ancestor  # the root node has parent None

    def get_child_by_id(self, nodeid: int) -> Optional["Node"]:
        for node in self.traverse(condition=lambda n: n.nodeid == nodeid):
            return node
        else:
            return None

    def replace_self(self, replacement: Union["Node", Iterable["Node"]]) -> None:
        """Replace this node in its parent's children.

        This is mostly useful during the transform step.

        Parameters
        ----------
        replacement
            The Node or Nodes to replace this with.

        Raises
        ------
        RSMNodeError
            If this Node's parent is None.

        See Also
        --------
        :meth:`remove_self`

        Examples
        --------
        Wrap a Text in a strong Span to render it in bold face.

        >>> p, t = nodes.Paragraph(), nodes.Text("one")
        >>> p.append(t)         # doctest: +IGNORE_RESULT
        >>> print(p.sexp())
        (Paragraph
          (Text))
        >>> s = nodes.Span(strong=True)
        >>> t.replace_self(s)
        >>> s.append(t)         # doctest: +IGNORE_RESULT
        >>> print(p.sexp())
        (Paragraph
          (Span
            (Text)))

        Note the call to :meth:`replace_self` must happen *before* the Text is added to
        the Span.

        May also replace with a list of Nodes.

        >>> t.replace_self([nodes.Text("new one"), nodes.Text("two")])
        >>> print(p.sexp())
        (Paragraph
          (Span
            (Text)
            (Text)))

        The following recipe uses the above example to wrap every Text within ``root``
        in a strong Span.  Note this is done to each Text descendent of ``root``,
        regardless of depth, and without any reference to their original immediate
        parents.

        >>> root = nodes.Manuscript().append(...)    # doctest: +SKIP
        >>> for t in root.traverse(nodeclass=Text):  # doctest: +SKIP
        ...     s = nodes.Span(strong=True)
        ...     t.replace_self(s)
        ...     s.append(t)

        """
        if not self.parent:
            raise RSMNodeError("Can only call replace_self on a node with parent")
        ids = [id(c) for c in self.parent.children]
        index = ids.index(id(self))
        parent = self.parent
        self.parent.remove(self)
        if not isinstance(replacement, Node):
            for idx, rep in enumerate(replacement):
                parent._children.insert(index + idx, rep)
                rep.parent = parent
        else:
            parent._children.insert(index, replacement)
            replacement.parent = parent

    def remove_self(self) -> None:
        """Remove this Node from its parent's children.

        See Also
        --------
        :meth:`replace_self`

        Examples
        --------
        >>> t = nodes.Text("remove me")
        >>> p = nodes.Paragraph().append(t)
        >>> p.children
        (Text("remove me"),)
        >>> t.remove_self()
        >>> p.children
        ()

        """
        if self.parent is not None:
            self.parent.remove(self)
            self.parent = None

    def ingest_dict_as_meta(self, meta: dict) -> None:
        if "reftext" in meta:
            meta["reftext_template"] = meta["reftext"]
            del meta["reftext"]
        if "class" in meta:
            meta["classes"] = meta["class"]
            del meta["class"]
        for key, value in meta.items():
            setattr(self, str(key), value)


class NodeWithChildren(Node):
    """A :class:`Node` that may have children Nodes."""

    possible_children: ClassVar[set[type[Node]]] = set()
    """Allowed types of children Nodes, or empty to allow any.

    The mirror of :attr:`Node.possible_parents`. It is checked whenever a node's
    parent is set, which is what :meth:`append`, :meth:`prepend` and the other
    ways of adding a child do.

    Examples
    --------
    >>> nodes.Calc.possible_children == {nodes.Step}
    True
    >>> nodes.Calc().append(nodes.Paragraph())
    Traceback (most recent call last):
    rsm.nodes.RSMNodeError: Node of type <class 'rsm.nodes.Calc'> cannot have child of type <class 'rsm.nodes.Paragraph'>

    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._children: list[Node] = []

    def _attrs_for_repr_and_eq(self) -> list[str]:
        return super()._attrs_for_repr_and_eq() + ["children"]

    def __repr__(self) -> str:
        if not self._children:
            return super().__repr__()
        children_repr = ", ".join(f"{c.__class__.__name__}" for c in self._children)
        children_repr = "[" + children_repr + "]"
        ret = super().__repr__()
        return ret[:-1] + ", " + children_repr + ")"

    @property
    def children(self) -> tuple[Node, ...]:
        """Tuple with this Node's children."""
        return tuple(self._children)

    def clear(self) -> None:
        """Remove all children."""
        for c in self._children:
            c.parent = None
        self._children = []

    def append(self, child: Node | Iterable[Node]) -> "NodeWithChildren":
        """Add a child or children after all current children.

        Parameters
        ----------
        child
            Node or iterable or nodes to append.

        Returns
        -------
        self

        Raises
        ------
        RSMNodeError
            When attempting to add as a child a node that already has a parent.

        See Also
        --------
        :meth:`prepend`

        Examples
        --------

        Append one or many children.

        >>> p, t1, t2, t3 = nodes.Paragraph(), nodes.Text("one"), nodes.Text("two"), nodes.Text("three")
        >>> p.append(t1)        # doctest: +IGNORE_RESULT
        >>> p.append([t2, t3])  # doctest: +IGNORE_RESULT
        >>> p.children
        (Text("one"), Text("two"), Text("three"))

        Calls can be chained.

        >>> p, t1, t2, t3 = nodes.Paragraph(), nodes.Text("one"), nodes.Text("two"), nodes.Text("three")
        >>> p.append(t1).append([t2, t3])  # doctest: +IGNORE_RESULT
        >>> p.children
        (Text("one"), Text("two"), Text("three"))

        Will raise when trying to append a node that already has a parent.

        >>> p2 = nodes.Paragraph()
        >>> p2.append(t1)
        Traceback (most recent call last):
        rsm.nodes.RSMNodeError: Attempting to append child to a new parent

        This is the case even when appending to the same parent.

        >>> t4 = nodes.Text("four")
        >>> p2.append(t4)       # doctest: +IGNORE_RESULT
        >>> p2.append(t4)
        Traceback (most recent call last):
        rsm.nodes.RSMNodeError: Attempting to append child to a new parent

        """
        if isinstance(child, Iterable):
            for c in child:
                self.append(c)
        elif isinstance(child, Node):
            if child.parent:
                raise RSMNodeError("Attempting to append child to a new parent")
            self._children.append(child)
            child.parent = self
        else:
            raise TypeError("Can only append a Node or iterable of Nodes as children")
        return self

    def prepend(self, child: Node | Iterable[Node]) -> "NodeWithChildren":
        """Add a child or children before all current children.

        For details, see :meth:`append`.

        See Also
        --------
        :meth:`append`

        """
        if isinstance(child, list):
            for c in reversed(child):
                self.prepend(c)
        elif isinstance(child, Node):
            if child.parent and child.parent is not self:
                raise RSMNodeError("Attempting to prepend child to a different parent")
            self._children.insert(0, child)
            child.parent = self
        else:
            raise TypeError("Can only prepend a Node or iterable of Nodes as children")
        return self

    def remove(self, child: "Node") -> None:
        """Remove child."""
        ids = [id(c) for c in self._children]
        index = ids.index(id(child))
        del self._children[index]
        child.parent = None


class Text(Node):
    """Plain text node.  Cannot contain children."""

    # Set by the translator on some nodes only.
    _nojs_text: str

    def __init__(self, text: str = "", asis: bool = False, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.text = text
        self.asis = asis

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}("{textwrap.shorten(self.text, 60)}")'


class Error(Text):
    """Error node.

    Notes
    -----
    When the parser encounters an error, this node is created at the location where the
    error is found.  Note this inherits from :class:`Text`; the text contents of this
    Node should indicate where in the source file the error occurred.

    """


class Span(NodeWithChildren):
    newmetakeys: ClassVar[set] = {"strong", "emphas", "little", "insert", "delete"}
    attr_to_tag: ClassVar[dict] = {
        "strong": "strong",
        "emphas": "em",
        "little": "small",
        "insert": "ins",
        "delete": "del",
    }

    def __init__(
        self,
        strong: bool = False,
        emphas: bool = False,
        little: bool = False,
        insert: bool = False,
        delete: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.strong = strong
        self.emphas = emphas
        self.little = little
        self.insert = insert
        self.delete = delete


class Heading(NodeWithChildren):
    newmetakeys: ClassVar[set] = {"title"}

    def __init__(self, title: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.title = title
        # The inline nodes of a title that holds markup, for the HTML. title then
        # holds the plain text, for places that cannot hold markup.
        self.title_nodes: list[Node] = []


class Manuscript(Heading):
    # Set by the transformer when it builds the author block.
    total_unique_affiliations: int
    total_unique_notes: int
    newmetakeys: ClassVar[set] = {
        "accent",
        "citation_style",
        "date",
        "eyebrow",
        "lang",
        "numbering",
        "plain_title",
        "theme",
        "typography",
    }
    nonum = True
    # The design systems of the HTML page. The first is the default.
    themes: ClassVar[tuple[str, ...]] = ("braiid", "book")

    @property
    def reftext(self) -> str:
        if self.title:
            return self.title
        return super().reftext

    def __init__(
        self,
        src: str = "",
        date: datetime | None = None,
        numbering: str = "section",
        accent: str | None = None,
        theme: str | None = None,
        lang: str = "en",
        typography: str = "sans-serif",
        citation_style: str = "numeric",
        eyebrow: str = "",
        plain_title: str = "",
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.src = src
        self.date = date
        self.eyebrow = eyebrow
        self.eyebrow_nodes: list[Node] = []
        self.plain_title = plain_title
        self.numbering = numbering
        # None leaves the choice to the design system, whose stylesheet has its
        # own default accent.
        self.accent = accent
        self.theme = theme
        self.lang = lang
        self.typography = typography
        self.citation_style = citation_style
        # The document's section graph with every heading level, for the
        # sidebar. It is a Contents node that is not in the tree, separate
        # from any :toc:. Set by the transformer.
        self.section_graph: Contents | None = None

    @property
    def full_number(self) -> str:
        return ""


class Author(Node):
    """An author of the manuscript.

    Notes
    -----
    A Manuscript may have more than one Author node.

    Examples
    --------
    .. rsm::

       :author: {
         :name: Melvin J. Noir
         :affiliation: ACME University
         :email: mel@acme.edu
       }
       ::

    """

    newmetakeys: ClassVar[set] = {
        "name",
        "affiliation",
        "email",
        "orcid",
        "author_note",
    }

    def __init__(
        self,
        name: str = "",
        affiliation: str = "",
        email: str = "",
        orcid: str = "",
        author_note: str = "",
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.name: str = name
        """Full name of the author."""
        self.affiliation: str = affiliation
        """Institutional affiliation."""
        self.email: str = email
        """Contact information."""
        self.orcid: str = orcid
        """ORCID identifier."""
        self.author_note: str = author_note
        """Author note (e.g., 'Equal contribution')."""
        # The inline nodes of a value that holds markup, for the HTML. The value
        # above then holds the plain text.
        self.name_nodes: list[Node] = []
        self.affiliation_nodes: list[Node] = []
        self.author_note_nodes: list[Node] = []

        self.affiliation_number: int | None = None
        """Affiliation number assigned by transformer (auto-deduped)."""
        self.note_symbol: str = ""
        """Note symbol assigned by transformer (*, †, ‡, §, ¶, ‖, **, ††, etc.)."""


class AuthorBlock(NodeWithChildren):
    """Container for all authors and their collective metadata.

    Children are Author nodes followed by a single AuthorNotes node.
    Created by the transformer from individual Author nodes.
    """

    pass


class AuthorNotes(Node):
    """Deduplicated author metadata: affiliations, notes, emails, ORCIDs.

    This node is a child of AuthorBlock and holds the collective
    information needed to render the affiliations/notes section.
    """

    def __init__(
        self,
        affiliation_map: dict[str, int] | None = None,
        note_map: dict[str, str] | None = None,
        emails: list[tuple[str, str]] | None = None,
        orcids: list[tuple[str, str]] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.affiliation_map: dict[str, int] = affiliation_map or {}
        self.note_map: dict[str, str] = note_map or {}
        self.emails: list[tuple[str, str]] = emails or []
        self.orcids: list[tuple[str, str]] = orcids or []


class Abstract(NodeWithChildren):
    """Manuscript abstract.

    Notes
    -----
    By convention, abstracts contain only paragraphs and not other blocks.  This
    convention is not enforced, but it may be assumed to be the case during the
    translation step.

    Examples
    --------
    .. rsm::

       :abstract: {
         :keywords: cosmology, general relativity, black holes
       }

       Black holes emit radiation.

       ::

    """

    newmetakeys: ClassVar[set] = {"keywords", "msc"}

    def __init__(
        self,
        keywords: list[str] | None = None,
        msc: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.keywords = keywords or []
        """Manuscript keywords."""
        self.msc = msc or []
        """Mathematics Subject Classification (MSC) codes."""


class Section(Heading):
    autonumber = True
    level: ClassVar[int] = 2


class Subsection(Section):
    _number_within = Section
    level: ClassVar[int] = 3
    classreftext: ClassVar[str] = "Section {number}"


class Subsubsection(Section):
    _number_within = Subsection
    level: ClassVar[int] = 4
    classreftext: ClassVar[str] = "Section {number}"


class BaseParagraph(Heading):
    """Foo."""


class Paragraph(BaseParagraph):
    # Set by the transformer on a paragraph that it made to hold a math block, code
    # block or algorithm that stands on its own. Such a paragraph adds nothing to
    # the page, so the block looks the same as before it was wrapped.
    wraps_block: bool = False


class Note(BaseParagraph):
    """Definition of a footnote, written as ``:note: {:label: lbl} content ::``.

    The definition holds the content. Its number is the number of its
    :class:`NoteCall`. The transformer numbers footnotes 1, 2, 3 in call order.
    Asides take no number.
    """

    kind: ClassVar[str] = "note"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.call: NoteCall | None = None
        """The call that points to this definition, set by the transformer."""


class Aside(Note):
    """Definition of an aside, written as ``:aside: {:label: lbl} content ::``."""

    kind: ClassVar[str] = "aside"


class NotesList(NodeWithChildren):
    """The list of footnotes shown at the end of the document.

    The transformer creates it and moves every called footnote into it, in the
    order of their numbers. Asides are not moved.
    """


class NoteCall(NodeWithChildren):
    """Call site of a note or aside.

    A footnote call is written ``:note:lbl::``. An aside call also names the
    phrase the aside is about, ``:aside:lbl,some words::``, and the phrase is
    the children of the call. Whether the call is shown as a footnote or as an
    aside is decided by the definition it points to, not by the tag of the call.
    """

    def __init__(self, target: str = "", tag: str = "note", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target = target
        """Label of the definition."""
        self.tag = tag
        """Tag used at the call site, either ``"note"`` or ``"aside"``."""
        self.definition: Note | None = None
        """The definition this call points to, set by the transformer."""
        self.malformed = False
        """Whether the call holds something the grammar does not allow."""
        self.order: int = 0
        """Position of the call among all note and aside calls, set by the
        transformer. Footnotes and asides are counted together here, unlike
        :attr:`number`, which only footnotes have."""

    @property
    def kind(self) -> str:
        return self.definition.kind if self.definition is not None else self.tag

    def _attrs_for_repr_and_eq(self) -> list[str]:
        return super()._attrs_for_repr_and_eq() + ["target", "tag"]


class TerminalBlock(NodeWithChildren):
    """A block that may stand inside a paragraph, between two runs of its text.

    Display math, code blocks, lists and algorithms are terminal blocks. Inside a
    paragraph, the HTML output closes the paragraph's <p> before the block and
    opens a new one after it when more text follows.
    """


class Enumerate(TerminalBlock):
    classreftext: ClassVar[str] = "List"


class Itemize(TerminalBlock):
    classreftext: ClassVar[str] = "List"


class Keyword(Span):
    pass


class Construct(NodeWithChildren):
    kind_to_keyword: dict[str, str] = {
        "let": "LET",
        "define": "DEFINE",
        "write": "WRITE",
        "case": "CASE",
        "then": "THEN",
        "new": "NEW",
        "assume": "ASSUME",
        "suppose": "SUPPOSE",
        "wlog": "WLOG",
        "prove": "PROVE",
        "pick": "PICK",
        "suffices": "SUFFICES",
        "claim": "⊢",
        "claimblock": "⊢",
        "qed": "QED",
        "st": "SUCH THAT",
    }

    def __init__(self, kind: str = "", **kwargs: Any):
        super().__init__(**kwargs)
        self.kind = kind

    @property
    def keyword(self) -> str:
        return self.kind_to_keyword[self.kind]


class ClaimBlock(Construct):
    def __init__(self, **kwargs: Any):
        super().__init__(kind="claimblock", **kwargs)


class Math(NodeWithChildren):
    newmetakeys: ClassVar[set] = {"preamble"}
    # Set by the translator on some nodes only.
    _trailing_punct: str

    def __init__(self, preamble: bool = False, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.preamble = preamble


def _equation_reftext(node: "Node") -> str | None:
    """The reference text of an equation that has no number and no :reftext:.

    Without it, the reference would read "()".
    """
    if node.full_number or node.reftext_template != node.classreftext:
        return None
    return "the equation"


class MathBlock(TerminalBlock):
    autonumber = True
    _number_within = Section
    classreftext: ClassVar[str] = "({number})"
    newmetakeys: ClassVar[set] = {"isclaim", "preamble"}
    # Set by the translator on some nodes only.
    _number_in_step: bool

    def __init__(
        self, isclaim: bool = False, preamble: bool = False, **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.isclaim = isclaim
        self.preamble = preamble

    @property
    def reftext(self) -> str:
        return _equation_reftext(self) or super().reftext

    @property
    def long_reftext(self) -> str:
        return f"Equation {self.reftext}".strip()


class SourceCode(Text):
    def __init__(self, text: str = "", lang: str = "", **kwargs: Any) -> None:
        kwargs.pop("asis", None)
        super().__init__(text, asis=True, **kwargs)
        self.lang = lang

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}("{textwrap.shorten(self.text, 60)}", lang="{self.lang}")'


class Code(NodeWithChildren):
    newmetakeys: ClassVar[set] = {"lang"}

    def __init__(self, source: str = "", lang: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.lang = lang
        self.source = SourceCode(source, lang)


class RawHtml(NodeWithChildren):
    """Inline raw HTML, written into the HTML page as is.

    The HTML is kept in :attr:`html`, not as a child, so that nothing that
    reads text out of the tree ever sees the markup. The children are the
    fallback made from :attr:`alt` (text and inline math). They stand for the
    HTML wherever it cannot be: output other than HTML, link text, and the
    copies the page makes of its own content.
    """

    newmetakeys: ClassVar[set] = {"alt"}
    # Set by the translator on some nodes only.
    _trailing_punct: str

    def __init__(self, html: str = "", alt: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.html = html
        self.alt = alt

    def to_dict(self) -> dict:
        result = super().to_dict()
        result["html"] = self.html
        return result


class HtmlBlock(NodeWithChildren):
    """A block of raw HTML, written into the HTML page as is.

    As with :class:`RawHtml`, the HTML is kept in :attr:`html` and the children
    are the fallback made from :attr:`alt`.
    """

    newmetakeys: ClassVar[set] = {"alt"}

    def __init__(self, html: str = "", alt: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.html = html
        self.alt = alt

    def to_dict(self) -> dict:
        result = super().to_dict()
        result["html"] = self.html
        return result


class CodeBlock(TerminalBlock):
    autonumber = True
    _number_within = Section
    newmetakeys: ClassVar[set] = {"lang", "blockname"}

    def __init__(
        self, source: str = "", lang: str = "", blockname: str = "", **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.lang = lang
        self.source = SourceCode(source, lang)
        self.blockname = blockname

    @property
    def kindname(self) -> str:
        return self.blockname or "Code Block"


class Algorithm(TerminalBlock):
    r"""Algorithm pseudocode.

    Notes
    -----
    The contents of an Algorithm node are not RSM markup.  They must be written in
    LaTeX-style notation using the `algorithmic` [1]_ environment.


    RSM uses `pseudocode.js` [2]_ to render algorithms in the frontend.

    References
    ----------
    .. [1] https://www.overleaf.com/learn/latex/Algorithms#The_algpseudocode_and_algorithm_packages
    .. [2] https://saswat.padhi.me/pseudocode.js/

    Examples
    --------
    .. rsm::

       :algorithm:
         \begin{algorithm}
         \caption{Quicksort}
         \begin{algorithmic}
         \PROCEDURE{Quicksort}{$A, p, r$}
             \IF{$p < r$}
                 \STATE $q = $ \CALL{Partition}{$A, p, r$}
                 \STATE \CALL{Quicksort}{$A, p, q - 1$}
                 \STATE \CALL{Quicksort}{$A, q + 1, r$}
             \ENDIF
         \ENDPROCEDURE
         \PROCEDURE{Partition}{$A, p, r$}
             \STATE $x = A[r]$
             \STATE $i = p - 1$
             \FOR{$j = p$ \TO $r - 1$}
                 \IF{$A[j] < x$}
                     \STATE $i = i + 1$
                     \STATE exchange
                     $A[i]$ with $A[j]$
                 \ENDIF
                 \STATE exchange $A[i]$ with $A[r]$
             \ENDFOR
         \ENDPROCEDURE
         \end{algorithmic}
         \end{algorithm}
       ::
    """

    autonumber = True
    _number_within = Section
    has_handrail = True


class Notation(NodeWithChildren):
    r"""Reader-rebindable notation macros.

    The contents are raw lines, each declaring one macro as
    ``\macro $default$ label``. The transformer parses them into ``entries``
    (macro name, default LaTeX, human label); the frontend defines the macro
    from the default and lets the reader swap its rendering. Not RSM markup;
    this is presentation-layer only.
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.entries: list[dict] = []


class Appendix(Node):
    """Mark the start of the Appendix sections.

    The Appendix node currently has no visible output in the manuscript.  Instead, it
    affects how subsequent sections are numbered.

    Notes
    -----
    The Appendix must not contain children.  In fact, its parent subclass is
    :class:`Node`, not :class:`NodeWithChildren`.  Sections "in" the Appendix should
    simply appear after an Appendix node.

    Examples
    --------
    In RSM markup, the Appendix is a stamp, i.e. it does not need a closing Halmos.

    .. code-block:: text

       # Before Appendix

       # Before Appendix

       ## Subsec

       :appendix:

       # After Appendix

    The above source is parsed into a Manuscript tree equivalent to the following.

    >>> msc = nodes.Manuscript().append(
    ...     [
    ...         nodes.Section(title="Before Appendix"),
    ...         nodes.Section(title="Before Appendix").append(nodes.Subsection(title="Subsec")),
    ...         nodes.Appendix(),
    ...         nodes.Section(title="After Appendix"),
    ...     ]
    ... )
    >>> print(msc.sexp())
    (Manuscript
      (Section)
      (Section
        (Subsection))
      (Appendix)
      (Section))

    Run the transform step on this Manuscript so the Sections will be autonumbered.

    >>> tform = rsm.transformer.Transformer()
    >>> tform.transform(msc)
    Manuscript(parent=None, [Section, Section, Appendix, Section])

    By default, Sections appearing after the Appendix receive letter numerals.

    >>> for sec in msc.traverse(nodeclass=nodes.Section):
    ...     print(f'{sec.full_number}. {sec.title}')
    1. Before Appendix
    2. Before Appendix
    2.1. Subsec
    A. After Appendix

    """


class BaseReference(Node):
    def __init__(
        self,
        target: str | Node | None = None,
        overwrite_reftext: str = "",
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.overwrite_reftext = overwrite_reftext
        self.target = target
        # Inline nodes for the display text when the reftext of :ref: or :url:
        # carries markup (emphasis, math, code, span). Empty for a plain-text
        # reftext, which still uses overwrite_reftext. Kept off this node's
        # children so a reference stays a leaf for traversal and equality;
        # overwrite_reftext holds the plain-text flattening for string contexts.
        self.reftext_nodes: list[Node] = []

    def _attrs_for_repr_and_eq(self) -> list[str]:
        return super()._attrs_for_repr_and_eq() + ["target", "overwrite_reftext"]


class PendingReference(BaseReference):
    def __init__(self, target: str = "", **kwargs: Any) -> None:
        super().__init__(target, **kwargs)

    @property
    def external_file(self) -> str | None:
        """Extract external file path from target, or None if internal reference."""
        if "/" in str(self.target):
            file_part = str(self.target).rsplit("/", 1)[0]
            if not file_part.endswith(".rsm"):
                file_part += ".rsm"
            return file_part
        return None

    @property
    def target_label(self) -> str:
        """Extract label from target."""
        if "/" in str(self.target):
            return str(self.target).rsplit("/", 1)[1]
        return str(self.target)


class Reference(BaseReference):
    # A resolved reference, so the target is a node, never a label.
    target: Node

    def __init__(
        self,
        target: Node,
        external_file: str | None = None,
        external_manuscript: "Manuscript | None" = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(target, **kwargs)
        self.external_file = external_file
        self.external_manuscript = external_manuscript


class PendingPrev(BaseReference):
    def __init__(self, target: str = "", **kwargs: Any) -> None:
        super().__init__(target, **kwargs)


class URL(BaseReference):
    def __init__(self, target: str = "", **kwargs: Any) -> None:
        super().__init__(target, **kwargs)


class PendingCite(Node):
    def __init__(self, targetlabels: list[str] | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.targetlabels = targetlabels or []


class Cite(Node):
    # Set by the parser and the translator on some nodes only.
    overwrite_reftext: str

    def __init__(
        self,
        targets: "list[Bibitem] | None" = None,
        targetlabels: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.targets = targets or []
        self.targetlabels = targetlabels or []

    def to_dict(self) -> dict:
        result = super().to_dict()
        result["targetlabels"] = list(self.targetlabels)
        unknown = [
            label
            for label, target in zip(self.targetlabels, self.targets, strict=True)
            if type(target).__name__ == "UnknownBibitem"
        ]
        if unknown:
            result["unknownTargetlabels"] = unknown
        return result


class Statement(NodeWithChildren):
    pass


class Proof(NodeWithChildren):
    has_handrail = True
    # Label of the result this proof establishes, for proofs detached from their
    # theorem (e.g. several proofs of one theorem under separate sections).
    newmetakeys: ClassVar[set] = {"of"}
    # Set by the proof model only when :of: is given, so it is declared here
    # without a value and read with getattr.
    proves: Node

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        # Filled by the transformer for the floating proof-tree view, mirroring
        # the TOC tree: ordered step nodes, prerequisite/containment edges, and
        # the title of the result being proved (the tree's root).
        self.tree_nodes: list[dict] = []
        self.tree_edges: list[dict] = []
        self.tree_root_title: str = "Proof"
        # False when the proof has no theorem before it and no section around
        # it, so tree_root_title is only a placeholder.
        self.tree_root_named: bool = True
        # Per-step proof state for the rail's "State" view: each entry is
        # {"goal": nodeid, "hyps": [nodeid, ...]} indexed like tree_nodes, where
        # goal is the step's claim and hyps is the full in-scope context.
        self.step_state: list[dict] = []
        # Count of top-level steps, set by the proof model's step numbering. The
        # fold label of a collapsed proof names it so the reader sees how much is hidden.
        self.num_steps: int = 0


class Subproof(NodeWithChildren):  # importantly, NOT a subclass of Proof!
    # Set by the proof model's step numbering.
    num_steps: int


class Sketch(NodeWithChildren):
    has_handrail = True


class Tabs(NodeWithChildren):
    """A group of :class:`Tab` blocks, of which the reader sees one at a time.

    .. code-block:: text

       :tabs: {:label: tabs-turan}

         :tab: {:title: Sketch}
           :sketch: Make $G$ complete multipartite. ::
         ::

         :tab: {:title: Proof}
           :proof: ... ::
         ::

       ::

    A group holds only :tab: blocks and cannot sit inside another group. It has
    no handrail and no number. Blocks inside its tabs keep their own numbers.

    """


class Tab(Heading):
    """One tab of a :class:`Tabs` group. Its :title: names it in the row of tabs,
    and a :ref: to its label prints the title."""

    possible_parents: ClassVar[set[type["NodeWithChildren"]]] = {Tabs}

    @property
    def reftext(self) -> str:
        return self.title


Tabs.possible_children = {Tab}


class Calc(NodeWithChildren):
    """A calculation: a chain of relations, each with its justification.

    A ``:calc:`` can go between paragraphs, inside or outside a proof. It cannot
    go inside a paragraph, a list item or a note, or in a step outside its
    ``:pf:``. Each row is a ``:step:`` that holds one relation, followed by a
    ``:pf:`` with the reason for it. A ``:calc:`` holds only ``:step:`` children.

    .. code-block:: text

       :calc: {:label: eq-bound}

         :step: $\\|F(x)-F(y)\\|^2 \\ge c_0\\sum_j a_j^2$

           :pf: Reason for the first relation. ::

         ::

         :step: $\\ge \\frac{c_0}{4L} d(x,y)^2$

           :pf: Reason for the second. ::

         ::

       ::

    The relations render at display size and the reasons start folded: a
    control at the right of each row shows its reason. A labelled ``:calc:``
    takes an equation number from the same counter as display math, and a
    ``:ref:`` to it prints that number. Only the whole chain is numbered: its
    rows have no number and cannot be labelled. Outside a proof the chain lays
    out on the text column like a display equation. Inside a proof it reads as
    one step, so its rows are kept out of the proof's step graph.

    """

    has_handrail = True
    autonumber = True
    _number_within = Section
    _number_as = MathBlock
    classreftext: ClassVar[str] = "({number})"

    @property
    def reftext(self) -> str:
        return _equation_reftext(self) or super().reftext

    @property
    def long_reftext(self) -> str:
        return f"Equation {self.reftext}".strip()


class Step(Paragraph):
    autonumber = True
    classreftext: ClassVar[str] = "Step ⟨{number}⟩"
    possible_parents: ClassVar[set[type["NodeWithChildren"]]] = {Proof, Subproof}
    has_handrail = True

    @property
    def in_calc(self) -> bool:
        """Whether this step is a row of a :class:`Calc`."""
        return isinstance(self.parent, Calc)

    @property
    def full_number(self) -> str | None:
        if self.in_calc:
            return None
        return super().full_number

    @property
    def reftext(self) -> str:
        if self.in_calc:
            return "Relation"
        # Without a number the template would leave empty brackets, "Step ⟨⟩".
        if not self.full_number and self.reftext_template == self.classreftext:
            return "Step"
        return super().reftext


Step.possible_parents.add(Step)
Step.possible_parents.add(Calc)
Step._number_within = (Proof, Step)
Calc.possible_children = {Step}


class Theorem(Heading):
    autonumber = True
    title = ""
    _number_within = Section
    newmetakeys: ClassVar[set] = {"title", "goals", "stars", "clocks", "blockname"}
    has_handrail = True

    def __init__(
        self,
        title: str = "",
        goals: list[BaseReference] | None = None,
        stars: int = 0,
        clocks: int = 0,
        blockname: str = "",
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.title = title
        self.blockname = blockname
        self.goals = goals or []
        self.stars = stars
        self.clocks = clocks

    @property
    def kindname(self) -> str:
        return self.blockname or super().kindname


class Lemma(Theorem):
    _number_as = Theorem


class Corollary(Theorem):
    _number_as = Theorem


class Example(Theorem):
    _number_as = Theorem


class Exercise(Theorem):
    _number_as = Theorem


class Proposition(Theorem):
    _number_as = Theorem


class Problem(Theorem):
    _number_as = Theorem


class Porism(Theorem):
    _number_as = Theorem


class Remark(Theorem):
    _number_as = Theorem


class Definition(Theorem):
    _number_as = Theorem


class Bibliography(NodeWithChildren):
    pass


class Bibitem(Node):
    autonumber = True
    classreftext: ClassVar[str] = "{number}"
    newmetakeys: ClassVar[set] = {
        "kind",
        "author",
        "title",
        "year",
        "journal",
        "volume",
        "issue",
        "publisher",
        "doi",
        "booktitle",
        "pages",
        "note",
        "howpublished",
        "institution",
        "school",
        "editor",
        "url",
        "verbatim",
    }

    def __init__(
        self,
        kind: str = "",
        author: str = "",
        title: str = "",
        year: int | None = None,
        journal: str = "",
        volume: int | None = None,
        issue: int | None = None,
        publisher: str = "",
        doi: str = "",
        booktitle: str = "",
        pages: str = "",
        note: str = "",
        howpublished: str = "",
        institution: str = "",
        school: str = "",
        editor: str = "",
        url: str = "",
        verbatim: str = "",
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.kind = kind
        self.author = author
        self.title = title
        self.year = year
        self.journal = journal
        self.volume = volume
        # The BibTeX issue number is kept as `issue`, not `number`, because
        # `number` is the autonumber citation index set during transform and
        # would otherwise overwrite it.
        self.issue = issue
        self.publisher = publisher
        self.doi = doi
        self.booktitle = booktitle
        self.pages = pages
        self.note = note
        self.howpublished = howpublished
        self.institution = institution
        self.school = school
        self.editor = editor
        self.url = url
        self.verbatim = verbatim
        self.backlinks: list[str] = []
        # Set during transform for author-year citations: "a", "b", ... when
        # this work shares an author and year with another cited work, else "".
        self.year_suffix = ""

    def short_author(self) -> str:
        """The author display for an author-year citation: one, two, or three
        surnames spelled out, four or more collapsed to the first surname plus
        "et al." The author field is bibtex-style "Family, Given and Family,
        Given", so the surname is the text before the first comma."""
        authors = [a.strip() for a in (self.author or "").split(" and ") if a.strip()]
        surnames = [a.split(",")[0].strip() for a in authors]
        if not surnames:
            return ""
        if len(surnames) == 1:
            return surnames[0]
        if len(surnames) == 2:
            return f"{surnames[0]} and {surnames[1]}"
        if len(surnames) == 3:
            return f"{surnames[0]}, {surnames[1]} and {surnames[2]}"
        return f"{surnames[0]} et al."


class UnknownBibitem(Bibitem):
    def __init__(self, number: str | int = "?", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.number = number


class Asset(NodeWithChildren):
    autonumber = True
    _number_within = Section
    newmetakeys: ClassVar[set] = {
        "path",
        "scale",
        "alt",
        "dark",
        "static",
        "blockname",
        "as_paragraph",
    }

    def __init__(
        self,
        path: Path | str = "",
        scale: float = 1.0,
        alt: str = "",
        dark: Path | str = "",
        static: Path | str = "",
        blockname: str = "",
        as_paragraph: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.path = Path(path)
        self.scale = scale
        self.alt = alt
        self.dark = Path(dark) if dark else None
        self.static = Path(static) if static else None
        self.blockname = blockname
        self.as_paragraph = as_paragraph

    @property
    def kindname(self) -> str:
        return self.blockname or super().kindname


class Figure(Asset):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        # An :htmlblock: written inside the figure. The parser moves it here,
        # out of the children, so that it is rendered where HTML from a file is.
        self.htmlblock: HtmlBlock | None = None

    @property
    def holds_html(self) -> bool:
        """Whether the figure shows HTML, from a file or an :htmlblock:."""
        return str(self.path).lower().endswith(".html") or self.htmlblock is not None


class Video(Asset):
    pass


class Draft(NodeWithChildren):
    pass


class Table(NodeWithChildren):
    autonumber = True
    _number_within = Section
    newmetakeys: ClassVar[set] = {"blockname"}

    def __init__(self, blockname: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.blockname = blockname

    @property
    def kindname(self) -> str:
        return self.blockname or super().kindname


class TableHead(NodeWithChildren):
    pass


class TableBody(NodeWithChildren):
    pass


class TableRow(NodeWithChildren):
    pass


class TableDatum(NodeWithChildren):
    pass


class Caption(Paragraph):
    possible_parents: ClassVar[set[type["NodeWithChildren"]]] = {
        Figure,
        Video,
        Table,
        CodeBlock,
    }


class Contents(Itemize):
    classreftext: ClassVar[str] = "{nodeclass} {number}"
    newmetakeys: ClassVar[set] = {"view", "orientation"}
    orientations: ClassVar[tuple[str, ...]] = ("horizontal", "vertical")

    def __init__(
        self, view: str = "list", orientation: str = "vertical", **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.view = view
        self.orientation = orientation
        # Filled by the transformer: cross-section reference edges as dicts
        # {"src": row, "dst": row, "count": n, "kind": "dep" | "fwd"}, where
        # rows index the TOC entries in document order.
        self.toc_edges: list[dict] = []
        # Filled by the transformer: ordered TOC entries as dicts
        # {"num", "title", "label", "depth"}, index = document order.
        self.tree_nodes: list[dict] = []
        # Filled by the transformer: the manuscript title, shown as the root
        # node of the dependency graph so no section is left isolated.
        self.tree_root_title: str = ""


class Item(BaseParagraph):
    possible_parents: ClassVar[set[type["NodeWithChildren"]]] = {
        Itemize,
        Enumerate,
        Contents,
    }

    @property
    def full_number(self) -> str | None:
        """The marker of an item of a numbered list, such as "2.a.i", or None.

        RSM does not number list items: the browser draws the markers from the
        list-style-type rules in braiid.css (decimal, then lower-alpha, then
        lower-roman). This computes the same markers, so that a reference to an
        item matches the page.
        """
        markers = []
        item = self
        while isinstance(item.parent, Enumerate):
            siblings = [c for c in item.parent.children if isinstance(c, Item)]
            markers.append(siblings.index(item) + 1)
            if not isinstance(item.parent.parent, Item):
                break
            item = item.parent.parent
        if not markers:
            return None
        markers.reverse()
        return ".".join(_list_marker(n, depth) for depth, n in enumerate(markers))


def _list_marker(number: int, depth: int) -> str:
    """The marker that braiid.css draws for item ``number`` of a numbered list at
    ``depth`` (0 for the outer list). Every list from the third level down is
    lower-roman."""
    if depth == 0:
        return str(number)
    if depth == 1:
        letters = ""
        while number:
            number, rest = divmod(number - 1, 26)
            letters = chr(ord("a") + rest) + letters
        return letters
    numerals = ""
    for value, numeral in _ROMAN_NUMERALS:
        count, number = divmod(number, value)
        numerals += numeral * count
    return numerals


_ROMAN_NUMERALS = (
    (1000, "m"),
    (900, "cm"),
    (500, "d"),
    (400, "cd"),
    (100, "c"),
    (90, "xc"),
    (50, "l"),
    (40, "xl"),
    (10, "x"),
    (9, "ix"),
    (5, "v"),
    (4, "iv"),
    (1, "i"),
)


def all_node_subtypes() -> list[type[Node]]:
    return [
        obj
        for name, obj in globals().items()
        if type(obj) is type and issubclass(obj, Node)
    ]
