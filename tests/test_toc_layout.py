"""The places of the boxes and lines of a graph (rsm.toc_layout).

The graph of sections and the graph of a proof's steps are drawn in layers: a
box is below the boxes to read before it. A place across the drawing goes from
0 to 1, and the row is a whole number.
"""

import json
import random

import pytest

from rsm.toc_layout import DRAWING_W, box_width, layout_tree


def _box(text, depth=None, **more):
    return {
        "text": text,
        "depth": text.count(".") + 1 if depth is None else depth,
        **more,
    }


def _dep(src, dst):
    return {"src": src, "dst": dst, "kind": "dep"}


def _fwd(src, dst):
    return {"src": src, "dst": dst, "kind": "fwd"}


def _places(layout):
    return {n["text"]: (n["x"], n["row"]) for n in layout["nodes"]}


def _lines(layout, kind):
    text = [n["text"] for n in layout["nodes"]]
    return {
        (text[e["src"]], text[e["dst"]]) for e in layout["edges"] if e["kind"] == kind
    }


def _check_apart(layout, across=False):
    """The boxes of a row do not touch, and none sticks out of the drawing."""
    width = layout["width"]
    rows = {}
    for n in layout["nodes"]:
        half = box_width(n["text"], across) / 2 / width
        rows.setdefault(n["row"], []).append((n["x"] - half, n["x"] + half))
    for spans in rows.values():
        spans.sort()
        assert spans[0][0] >= -0.001 and spans[-1][1] <= 1.001
        for (_, right), (left, _) in zip(spans, spans[1:], strict=False):
            assert left > right


# The paper of the approved pictures: 9 sections, 25 rows, with the references
# between its sections.
SPECTRA = [
    _box(t)
    for t in "1 2 2.1 2.2 2.2.1 2.3 2.4 2.5 2.6 3 4 4.1 4.2 4.3 5 6 7 7.1 7.2 7.3 "
    "8 8.1 8.2 8.3 9".split()
]
SPECTRA_REFS = [
    *(
        _dep(a, b)
        for a, b in [
            (5, 4), (6, 5), (7, 4), (7, 6), (8, 3), (8, 6), (8, 7), (13, 6), (13, 7),
            (16, 6), (16, 15), (17, 16), (18, 16), (18, 17), (19, 16), (19, 17),
            (20, 8), (24, 7), (24, 16),
        ]
    ),
    _fwd(3, 5), _fwd(7, 8), _fwd(17, 19),
]  # fmt: skip


def test_the_approved_drawing():
    # The rows and the order in each row are those of the approved picture.
    out = layout_tree(SPECTRA, SPECTRA_REFS)
    assert out["rows"] == 9
    rows = {}
    for n in sorted(out["nodes"], key=lambda n: n["x"]):
        rows.setdefault(n["row"], []).append(n["text"])
    assert rows == {
        0: ["1", "2", "3", "4", "5", "6"],
        1: ["2.1", "2.2", "4.1", "4.2"],
        2: ["2.2.1"],
        3: ["2.3"],
        4: ["2.4"],
        5: ["2.5", "7"],
        6: ["2.6", "4.3", "9", "7.1"],
        7: ["8", "7.3", "7.2"],
        8: ["8.1", "8.2", "8.3"],
    }
    places = _places(out)
    assert places["1"][0] == pytest.approx(0.0404, abs=0.001)
    assert places["2.5"][0] == pytest.approx(0.6577, abs=0.001)
    assert places["7.2"][0] == pytest.approx(0.9348, abs=0.001)
    _check_apart(out)


def test_a_box_is_below_the_boxes_to_read_first():
    out = layout_tree(SPECTRA, SPECTRA_REFS)
    row = {n["idx"]: n["row"] for n in out["nodes"]}
    for e in out["edges"]:
        if e["kind"] != "fwd":
            assert row[e["src"]] > row[e["dst"]]


def test_containment_is_drawn_only_where_no_other_line_gives_the_order():
    boxes = [_box("1"), _box("1.1"), _box("1.2"), _box("1.3")]
    out = layout_tree(boxes, [_dep(2, 1)])
    # 1.2 follows 1.1, which follows 1, so 1.2 needs no line to 1.
    assert _lines(out, "struct") == {("1.1", "1"), ("1.3", "1")}
    assert _lines(out, "dep") == {("1.2", "1.1")}


def test_there_is_no_root():
    out = layout_tree([_box("1"), _box("2")], [])
    assert [n["text"] for n in out["nodes"]] == ["1", "2"]
    assert out["edges"] == []


def test_boxes_with_no_lines_share_one_row_evenly():
    out = layout_tree([_box(str(k)) for k in range(1, 8)], [])
    assert out["rows"] == 1
    xs = [n["x"] for n in out["nodes"]]
    steps = [b - a for a, b in zip(xs, xs[1:], strict=False)]
    assert steps == pytest.approx([steps[0]] * 6, abs=0.001)


def test_one_box():
    out = layout_tree([_box("1")], [])
    assert out["rows"] == 1 and len(out["nodes"]) == 1
    _check_apart(out)


def _middles(layout):
    """The middle of each box in layout units, by its text."""
    return {n["text"]: n["x"] * layout["width"] for n in layout["nodes"]}


def test_a_small_graph_is_as_wide_as_it_needs():
    # Two sections are at the library's own distance, a little more than a box
    # apart, and not at the two sides of the panel.
    out = layout_tree([_box("1"), _box("2")], [])
    assert out["width"] == out["natural"] < 100
    at = _middles(out)
    assert 40 < at["2"] - at["1"] < 50
    assert at["1"] == pytest.approx(out["width"] - at["2"], abs=0.1)


@pytest.mark.parametrize("texts", [["1"], ["1", "2"], ["1", "1.1", "1.1.1"]])
def test_one_box_in_each_row_is_in_the_middle(texts):
    refs = [_dep(k, k - 1) for k in range(1, len(texts))]
    out = layout_tree([_box(t) for t in texts], refs)
    assert out["rows"] == len(texts)
    assert {n["x"] for n in out["nodes"]} == {0.5}


def test_the_goal_fits_in_the_drawing_of_a_short_proof():
    out = layout_tree([_box("⟨1⟩", 1), _box("⟨2⟩", 1)], [_dep(1, 0)], goal="Goal")
    assert {n["x"] for n in out["nodes"]} == {0.5}
    assert out["width"] > box_width("Goal")


def test_a_graph_that_needs_the_room_fills_the_panel():
    out = layout_tree(SPECTRA, SPECTRA_REFS)
    assert out["width"] == DRAWING_W < out["natural"]


def test_boxes_in_the_middle_of_a_small_graph_have_a_whole_tap_area():
    # The area is one chunk wide, and the drawing on a touch page is cut at its
    # sides, a sixth of a chunk outside the places from 0 to 1.
    out = layout_tree([_box("1"), _box("2")], [])
    for x in _middles(out).values():
        assert min(x, out["width"] - x) + 8 >= 23.9


def test_empty():
    assert layout_tree([], []) is None


def test_forward_pointers_do_not_move_the_boxes():
    boxes = [_box("1"), _box("2"), _box("3")]
    plain = layout_tree(boxes, [_dep(2, 0)])
    out = layout_tree(boxes, [_dep(2, 0), _fwd(0, 1)])
    assert _places(out) == _places(plain)
    assert _lines(out, "fwd") == {("1", "2")}


def test_a_line_has_a_point_in_each_row_that_it_passes():
    out = layout_tree(SPECTRA, SPECTRA_REFS)
    for e in out["edges"]:
        if e["kind"] == "fwd":
            continue
        rows = [row for _, row in e["points"]]
        assert rows == list(range(rows[0], rows[-1] + 1))


def test_a_row_with_too_many_boxes_makes_the_drawing_wider():
    boxes = [_box(str(k)) for k in range(1, 31)]
    out = layout_tree(boxes, [])
    assert out["width"] > DRAWING_W
    assert out["wide"]
    _check_apart(out)
    assert not layout_tree(SPECTRA, SPECTRA_REFS)["wide"]


def test_across_draws_the_same_layers_from_left_to_right():
    down = layout_tree(SPECTRA, SPECTRA_REFS)
    out = layout_tree(SPECTRA, SPECTRA_REFS, across=True)
    assert {t: row for t, (_, row) in _places(out).items()} == {
        t: row for t, (_, row) in _places(down).items()
    }
    # Six boxes in a layer need less room one above the other.
    assert out["width"] < down["width"]
    _check_apart(out, across=True)


# ---- The Goal box of a proof

STEPS = [
    _box(f"⟨{t}⟩", t.count(".") + 1) for t in "1 2 2.1 2.2 3 3.1 3.2 4 5 6".split()
] + [_box("Lemma 2.1", 1, type="result")]
STEP_REFS = [
    _dep(a, b)
    for a, b in [
        (1, 0), (2, 0), (3, 2), (4, 0), (6, 1), (7, 0), (7, 10), (8, 0), (8, 7),
        (9, 0), (9, 4), (9, 8),
    ]
]  # fmt: skip


def test_the_goal_is_alone_in_the_last_row_below_the_last_step():
    out = layout_tree(STEPS, STEP_REFS, goal="Goal")
    goal = out["nodes"][-1]
    assert (goal["text"], goal["idx"], goal["row"]) == ("Goal", 11, out["rows"] - 1)
    assert [n["text"] for n in out["nodes"] if n["row"] == goal["row"]] == ["Goal"]
    ends = {(s, d) for s, d in _lines(out, "dep") if "Goal" in (s, d)}
    assert ends == {("Goal", "⟨6⟩")}
    assert goal["x"] == pytest.approx(_places(out)["⟨6⟩"][0])


def test_the_approved_drawing_of_a_proof():
    places = _places(layout_tree(STEPS, STEP_REFS, goal="Goal"))
    approved = {
        "⟨1⟩": (0.3985, 0), "Lemma 2.1": (0.8604, 0), "⟨2⟩": (0.1862, 1),
        "⟨3⟩": (0.432, 1), "⟨4⟩": (0.9348, 1), "⟨2.1⟩": (0.09, 2),
        "⟨3.2⟩": (0.294, 2), "⟨3.1⟩": (0.498, 2), "⟨5⟩": (0.9236, 2),
        "⟨2.2⟩": (0.09, 3), "⟨6⟩": (0.7709, 3), "Goal": (0.7709, 4),
    }  # fmt: skip
    assert places.keys() == approved.keys()
    for text, (x, row) in approved.items():
        assert places[text][1] == row, text
        assert places[text][0] == pytest.approx(x, abs=0.001), text


def test_the_goal_rests_on_each_top_level_step_that_no_later_step_uses():
    out = layout_tree(
        [_box("⟨1⟩", 1), _box("⟨2⟩", 1), _box("⟨3⟩", 1)], [_dep(1, 0)], goal="Goal"
    )
    assert {d for s, d in _lines(out, "dep") if s == "Goal"} == {"⟨2⟩", "⟨3⟩"}


def test_a_step_used_only_by_its_own_substep_still_finishes_the_proof():
    out = layout_tree([_box("⟨1⟩", 1), _box("⟨1.1⟩", 2)], [_dep(1, 0)], goal="Goal")
    assert {d for s, d in _lines(out, "dep") if s == "Goal"} == {"⟨1⟩"}


def test_the_line_to_the_goal_passes_beside_the_boxes_between():
    # Step 1 has a chain of substeps below it, so the Goal is four rows down.
    boxes = [_box("⟨1⟩", 1), *(_box(f"⟨1.{k}⟩", 2) for k in range(1, 4))]
    out = layout_tree(boxes, [_dep(2, 1), _dep(3, 2)], goal="Goal")
    line = next(e for e in out["edges"] if e["src"] == 4)
    for x, row in line["points"][1:-1]:
        for n in out["nodes"]:
            if n["row"] == row:
                assert abs(x - n["x"]) * out["width"] >= box_width(n["text"]) / 2


# ---- Tap areas


def _cells(layout):
    """The stretch of its row that takes the taps of each box, by row."""
    rows = {}
    for n in layout["nodes"]:
        rows.setdefault(n["row"], []).append(
            (n["x"] - n["before"], n["x"] + n["after"], n)
        )
    return rows


@pytest.mark.parametrize("across", [False, True])
def test_tap_areas_do_not_overlap_and_hold_their_own_box(across):
    out = layout_tree(SPECTRA, SPECTRA_REFS, across=across)
    for cells in _cells(out).values():
        cells.sort(key=lambda c: c[2]["x"])
        for left, right, n in cells:
            half = box_width(n["text"], across) / 2 / out["width"]
            assert left <= n["x"] - half and right >= n["x"] + half
        for (_, right, _), (left, _, _) in zip(cells, cells[1:], strict=False):
            # The space between two boxes is shared out between them.
            assert right == pytest.approx(left, abs=0.0002)


def test_a_box_with_no_neighbour_has_room_on_both_sides():
    out = layout_tree([_box("1")], [])
    assert out["nodes"][0]["before"] == out["nodes"][0]["after"] == 1


# ---- Builds


def test_the_layout_does_not_depend_on_set_order(monkeypatch):
    """grandalf keeps edges in sets, and its objects hash by memory address, so
    the layout could change from one build to the next. Random hashes give a
    different set order on each run, and the layout must not change."""
    from grandalf import graphs

    outs = set()
    for seed in range(8):
        rng = random.Random(seed)
        table = {}

        def rand_hash(self, table=table, rng=rng):
            return table.setdefault(id(self), rng.getrandbits(48))

        monkeypatch.setattr(graphs.Vertex, "__hash__", rand_hash)
        monkeypatch.setattr(graphs.Edge, "__hash__", rand_hash)
        out = layout_tree(SPECTRA, SPECTRA_REFS)
        outs.add(json.dumps(out, sort_keys=True))
    assert len(outs) == 1
