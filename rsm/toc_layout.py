"""Build-time layered layout for the graph of sections and the graph of a proof's steps.

The transformer gives the sections (or steps) in document order, with depth, and
the references between them. This module runs a Sugiyama layered layout over
them when the paper is built, so the HTML has the final places and no layout
library ships to the browser. Pure Python (grandalf), no Node, no system binary.

A box is below the boxes to read before it. Places are plain numbers, and
braiid.css turns them into sizes: across the drawing a place goes from 0 to 1,
and down the drawing it is the number of a row.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from grandalf.graphs import Edge, Graph, Vertex
from grandalf.layouts import SugiyamaLayout

# Widths are in layout units, about one pixel each at a font size of 16px.
UNITS_PER_CHUNK = 48.0
# The width of the drawing in the sidebar's normal panel. A graph that is wider
# by itself is fitted to it, and rows that need more make the drawing wider. A
# smaller graph keeps its own width.
DRAWING_W = 250.0
GAP = 6.0  # least room between two boxes of a row, and beside a small graph
_LINE_W = 2.0  # the room of a line that passes through a row
_ACROSS_W = 12.0  # a box's share of its column when the layers go left to right

# The invisible parent of the boxes with nothing to read first. It makes one
# connected graph of the paper, and its row is not drawn.
_ROOT = -1


def box_width(text: str, across: bool = False) -> float:
    return _ACROSS_W if across else 14 + 6.2 * len(text)


class _View:
    def __init__(self, w: float, h: float) -> None:
        self.w, self.h = w, h
        self.xy = (0.0, 0.0)


class _EdgeView:
    def setpath(self, points: list) -> None:
        pass


# grandalf collects edges in plain sets, and its vertices and edges hash by
# memory address, so the set order, and with it the layout, changed from one
# build to the next. Hashing by index makes every build the same.
class _Vertex(Vertex):
    def __hash__(self) -> int:
        return hash(self.data)


class _Edge(Edge):
    def __hash__(self) -> int:
        return hash((self.v[0].data, self.v[1].data))


def _parents(boxes: list[dict]) -> dict[int, int]:
    """The box that contains each box, from the order and the depths."""
    parents: dict[int, int] = {}
    for i, box in enumerate(boxes):
        for j in range(i - 1, -1, -1):
            if boxes[j].get("type") != "result" and boxes[j]["depth"] < box["depth"]:
                parents[i] = j
                break
    return parents


def _follows(start: int, target: int, pairs: Iterable[tuple[int, int]]) -> bool:
    """Whether the (src, dst) pairs lead from start to target."""
    seen, stack = {start}, [start]
    while stack:
        at = stack.pop()
        for src, dst in pairs:
            if src == at and dst not in seen:
                if dst == target:
                    return True
                seen.add(dst)
                stack.append(dst)
    return False


def _lines(boxes: list[dict], refs: list[dict]) -> list[tuple[int, int, str]]:
    """The lines that decide the rows: every "read first" line, and a
    containment line only where no other line already gives the order.

    A box that also refers to the box that contains it gets a second line of
    the kind "same". It is not drawn, and it pulls the box right below the
    other one."""
    dep = [(e["src"], e["dst"]) for e in refs if e["kind"] == "dep"]
    inside = list(_parents(boxes).items())
    every = dep + inside
    lines = [(s, d, "dep") for s, d in dep]
    for pair in inside:
        if not _follows(*pair, [other for other in every if other != pair]):
            lines.append((*pair, "same" if pair in dep else "struct"))
    return lines


def _last_steps(boxes: list[dict], refs: list[dict]) -> list[int]:
    """The top-level steps that finish a proof: no step outside them uses them."""
    parents = _parents(boxes)

    def inside(i: int, step: int) -> bool:
        while i in parents:
            i = parents[i]
            if i == step:
                return True
        return False

    used = {
        e["dst"] for e in refs if e["kind"] == "dep" and not inside(e["src"], e["dst"])
    }
    return [
        i
        for i, box in enumerate(boxes)
        if box["depth"] == 1 and box.get("type") != "result" and i not in used
    ]


class _Rows:
    """The boxes and lines of a drawing, row by row, with their places across."""

    def __init__(
        self,
        boxes: list[dict],
        lines: list[tuple[int, int, str]],
        across: bool,
        goal_w: float = 0.0,
    ) -> None:
        self.widths = {i: box_width(b["text"], across) for i, b in enumerate(boxes)}
        verts = {i: _Vertex(i) for i in (*self.widths, _ROOT)}
        for i, v in verts.items():
            v.view = _View(self.widths.get(i, box_width("", across)) + 10, 24)
        edges = []
        for s, d, kind in lines:
            edge = _Edge(verts[d], verts[s])
            edge.view = _EdgeView()
            edges.append((edge, kind))
        placed = {s for s, _, _ in lines}
        roots = [_Edge(verts[_ROOT], verts[i]) for i in self.widths if i not in placed]

        graph = Graph(list(verts.values()), [e for e, _ in edges] + roots)
        sugiyama = SugiyamaLayout(graph.C[0])
        sugiyama.xspace = 14
        sugiyama.yspace = 40
        sugiyama.init_all(roots=[verts[_ROOT]])
        sugiyama.draw(8)

        self.rows = [
            sorted(layer, key=lambda v: v.view.xy[0]) for layer in sugiyama.layers
        ][1:]
        self.row_of = {id(v): k for k, row in enumerate(self.rows) for v in row}
        self.paths = []
        for edge, kind in edges:
            if kind == "same":
                continue
            top, bottom = edge.v
            first, last = self.row_of[id(top)] + 1, self.row_of[id(bottom)]
            # grandalf counts the root's row too.
            between = [sugiyama.ctrls[edge][r + 1] for r in range(first, last)]
            self.paths.append((bottom.data, top.data, kind, [top, *between, bottom]))
        self._place(bool(lines), across, goal_w)

    def width_of(self, v: Any) -> float:
        return self.widths.get(getattr(v, "data", None), _LINE_W)  # type: ignore[arg-type]

    def _place(self, joined: bool, across: bool, goal_w: float) -> None:
        """Fit grandalf's places to the drawing and move touching boxes apart.
        A graph that is smaller than the drawing keeps grandalf's places."""

        def need(row: list) -> float:
            return sum(map(self.width_of, row)) + GAP * (len(row) - 1)

        widest = max(map(need, self.rows))
        every = [v for row in self.rows for v in row]
        left = min(v.view.xy[0] - self.width_of(v) / 2 for v in every)
        right = max(v.view.xy[0] + self.width_of(v) / 2 for v in every)
        own: float = max(right - left, goal_w) + 2 * GAP
        self.natural = own
        margin = 0.0
        if not across and own < DRAWING_W:
            self.width, margin = own, GAP
            middle = (left + right) / 2
            self.x = {id(v): v.view.xy[0] - middle + own / 2 for v in every}
        else:
            self.width = widest if across else max(DRAWING_W, widest)
            first = min(v.view.xy[0] for v in every)
            last = max(v.view.xy[0] for v in every)
            scale = self.width / ((last - first) or 1)
            self.x = {id(v): (v.view.xy[0] - first) * scale for v in every}
        for row in self.rows:
            self._spread(row)
            self._keep_inside(row)
        if not joined:
            row = self.rows[0]
            start = margin + self.width_of(row[0]) / 2
            end = self.width - margin - self.width_of(row[-1]) / 2
            for k, v in enumerate(row):
                self.x[id(v)] = (
                    start + (end - start) * k / (len(row) - 1)
                    if len(row) > 1
                    else self.width / 2
                )

    def _apart(self, a: Any, b: Any) -> float:
        return (self.width_of(a) + self.width_of(b)) / 2 + GAP

    def _spread(self, row: list) -> None:
        """Touching boxes move apart by the same amount on both sides."""
        x = self.x
        for _ in range(80):
            moved = False
            for a, b in zip(row, row[1:], strict=False):
                short = self._apart(a, b) - (x[id(b)] - x[id(a)])
                if short > 0.01:
                    x[id(a)] -= short / 2
                    x[id(b)] += short / 2
                    moved = True
            if not moved:
                break

    def _keep_inside(self, row: list) -> None:
        x = self.x

        def push_right() -> None:
            for a, b in zip(row, row[1:], strict=False):
                x[id(b)] = max(x[id(b)], x[id(a)] + self._apart(a, b))

        first, last = row[0], row[-1]
        push_right()
        x[id(last)] = min(x[id(last)], self.width - self.width_of(last) / 2)
        for b, a in zip(reversed(row), reversed(row[:-1]), strict=False):
            x[id(a)] = min(x[id(a)], x[id(b)] - self._apart(a, b))
        x[id(first)] = max(x[id(first)], self.width_of(first) / 2)
        push_right()

    def spans(self, k: int) -> list[tuple[int, float, float]]:
        """The boxes of row k from left to right: index, left and right side."""
        return [
            (v.data, self.x[id(v)] - w / 2, self.x[id(v)] + w / 2)
            for v in self.rows[k]
            if (w := self.widths.get(getattr(v, "data", None)))  # type: ignore[arg-type]
        ]

    def beside(self, k: int, x: float) -> float:
        """The place nearest to x in row k where a line passes no box."""
        spans = self.spans(k)
        free = [x, *(p for _, a, b in spans for p in (a - GAP, b + GAP))]
        clear = [p for p in free if not any(a < p < b for _, a, b in spans)]
        return min(clear, key=lambda p: abs(p - x))


def layout_tree(
    boxes: list[dict],
    refs: list[dict],
    across: bool = False,
    goal: str | None = None,
) -> dict | None:
    """Return the places of the boxes and the points of the lines.

    boxes: [{"text", "depth", "type"?}], index = document order. "text" is what
    the box shows. A box of the type "result" is a result proved elsewhere.
    refs: [{"src", "dst", "kind"}] with src/dst indexing `boxes`.
    across: the layers go from left to right and not from top to bottom. The
    place of a box in its layer then goes from the top to the bottom.
    goal: the text of a last box in a row of its own, below the steps that
    finish the proof. Its index is len(boxes).

    Each box has "x", "row", and the reach of its tap area on both sides of its
    middle ("before", "after"), as a share of the drawing's width. "width" is
    the width that the places are for, and "natural" the width that the graph
    has by itself. The drawing is never shown wider than that.
    """
    if not boxes:
        return None
    goal_w = 0.0 if goal is None else box_width(goal, across)
    drawn = _Rows(boxes, _lines(boxes, refs), across, goal_w)
    width, n_rows = drawn.width, len(drawn.rows)

    def share(value: float) -> float:
        return round(value / width, 4)

    out_nodes: list[dict] = []
    for k in range(n_rows):
        spans = drawn.spans(k)
        for i, (idx, left, right) in enumerate(spans):
            middle = (left + right) / 2
            before = (middle - (spans[i - 1][2] + left) / 2) if i else width
            after = (
                (right + spans[i + 1][1]) / 2 - middle if i + 1 < len(spans) else width
            )
            out_nodes.append(
                {
                    "idx": idx,
                    "text": boxes[idx]["text"],
                    "x": share(middle),
                    "row": k,
                    "before": share(before),
                    "after": share(after),
                }
            )
    out_nodes.sort(key=lambda n: n["idx"])
    at = {n["idx"]: (n["x"], n["row"]) for n in out_nodes}

    out_edges = [
        {
            "src": src,
            "dst": dst,
            "kind": kind,
            "points": [(share(drawn.x[id(v)]), drawn.row_of[id(v)]) for v in path],
        }
        for src, dst, kind, path in drawn.paths
    ]
    if goal is not None:
        ends = _last_steps(boxes, refs)
        half = goal_w / 2
        middle = sum(at[i][0] for i in ends) / len(ends) * width
        middle = max(half, min(width - half, middle))
        idx = len(boxes)
        out_nodes.append(
            {
                "idx": idx,
                "text": goal,
                "x": share(middle),
                "row": n_rows,
                "before": 1.0,
                "after": 1.0,
            }
        )
        for i in ends:
            x, row = at[i]
            between = [
                (share(drawn.beside(k, x * width)), k) for k in range(row + 1, n_rows)
            ]
            out_edges.append(
                {
                    "src": idx,
                    "dst": i,
                    "kind": "dep",
                    "points": [at[i], *between, (share(middle), n_rows)],
                }
            )
        n_rows += 1
    out_edges += [
        {
            "src": e["src"],
            "dst": e["dst"],
            "kind": "fwd",
            "points": [at[e["src"]], at[e["dst"]]],
        }
        for e in refs
        if e["kind"] == "fwd"
    ]
    return {
        "rows": n_rows,
        "width": width,
        "natural": round(drawn.natural, 1),
        "wide": width > DRAWING_W,
        "nodes": out_nodes,
        "edges": out_edges,
    }
