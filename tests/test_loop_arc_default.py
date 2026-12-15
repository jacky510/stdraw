#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Loop-member straight default (owner ruling 2026-11-30, CLD drawing
quality: loop-member lines deliver a straight chord by default; an arc is
drawn only where the straight chord fails the hard gates).

Coverage:
  1. loop_arc_sides: the outward side points AWAY from the loop centroid
     (union of the declared loops the line belongs to), non-member lines
     and mutual pairs are absent, a loop declared against the edge
     direction still maps to its line, loops shorter than 3 nodes ignored;
  2. Router candidate order inside the scope: straight (penalty 0) ->
     outward arc (35) -> inward arc (55), polyline (40) between them;
     outside the scope and for non-member lines the legacy order / tuple
     shape is unchanged;
  3. layout() integration: a ring-cycle figure delivers its loop-member
     lines as straight chords, layout.json meta + certificate carry the
     honest loop_arcs record, the report item is on, grade stays best,
     deterministic across two runs;
  4. a graph without declared loops and the manual (--from-layout) path
     carry no record (bytes unaffected by the default);
  5. loop_arc_audit: a line delivered straight is conforming (no fallback
     entry), template-delivered arcs are labelled, mutual-pair non-arcs
     are accounted;
  6. edge placement rules v1 amend: a loop-member R line is preset as a
     straight line (sections 21.4 / 21.8), a B line keeps the golden-point
     arc (section 21.8 item 1), a non-member R line stays straight.
"""
import json
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw import edgerules
from stdraw import routing as R
from stdraw.dsl import parse
from stdraw.layout_auto import layout
from stdraw.metrics import certificate_auto, scene_from_auto

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RING = os.path.join(ROOT, "tests", "golden", "limits-to-growth.cld")

NO_LOOP = 'graph "noloop"\nvar a "A"\nvar b "B"\nvar c "C"\na -> + b\nb -> + c\n'


def _boxes():
    # a, b on one row, c below the chord a->b (y grows downwards)
    return {"a": (0.0, 0.0, 100.0, 40.0), "b": (200.0, 0.0, 100.0, 40.0),
            "c": (100.0, 140.0, 100.0, 40.0)}


def _loop(*nodes):
    return types.SimpleNamespace(nodes=list(nodes), kind="R", id="R1")


# -- 1. side assignment -------------------------------------------------------
def test_pref_bulges_away_from_loop_centroid():
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    pref = R.loop_arc_sides({"a": (50.0, 20.0), "b": (250.0, 20.0),
                             "c": (150.0, 160.0)}, edges, [_loop("a", "b", "c")])
    assert set(pref) == {0, 1, 2}
    # the loop centroid sits below the a->b chord: the OUTWARD arc ctrl
    # point is on the opposite side (above the chord, y < 20)
    pa, pb = (50.0, 20.0), (250.0, 20.0)
    assert R._bulge_sign(pa, pb, (150.0, 0.0)) == pref[0]
    assert pref[0] != 0


def test_non_member_mutual_and_short_loops_absent():
    edges = [("a", "b"), ("b", "a"), ("b", "c"), ("c", "d")]
    centers = {"a": (50.0, 20.0), "b": (250.0, 20.0), "c": (150.0, 160.0),
               "d": (400.0, 160.0)}
    pref = R.loop_arc_sides(centers, edges,
                            [_loop("a", "b", "c"), _loop("a", "b")])
    # a<->b is a mutual pair (lens contract), d is in no loop
    assert set(pref) == {2}


def test_loop_declared_against_edge_direction_maps_to_the_line():
    edges = [("a", "b"), ("c", "b"), ("c", "a")]
    pref = R.loop_arc_sides({"a": (50.0, 20.0), "b": (250.0, 20.0),
                             "c": (150.0, 160.0)}, edges,
                            [_loop("a", "b", "c")])
    assert set(pref) == {0, 1, 2}


# -- 2. candidate order -------------------------------------------------------
def _router(scope):
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    loops = [_loop("a", "b", "c")] if scope else None
    return R.Router(_boxes(), edges, 16.0, 56.0, loop_arcs=loops), edges


def test_candidate_order_straight_first_then_fallbacks():
    rtr, edges = _router(True)
    assert set(rtr.arc_pref) == {0, 1, 2}
    cands = rtr._candidates("a", "b", 0)
    pref = rtr.arc_pref[0]
    # the straight chord leads with NO rule penalty; the outward arc (35)
    # ranks below the 40 polyline kind cost, the inward arc (55) behind it
    assert cands[0][0] == "line" and not (len(cands[0]) > 5 and cands[0][5])
    arcs = [c for c in cands if c[0] == "arc"]
    lines = [c for c in cands if c[0] == "line"]
    assert arcs and lines
    for c in lines:
        assert not (len(c) > 5 and c[5])
    for c in arcs:
        side = R._bulge_sign(c[2], c[3], c[4])
        if side == pref:
            assert c[5] == R.ARC_NEAR_PENALTY
        else:
            assert side == -pref and c[5] == R.ARC_LOOP_OPPOSITE_PENALTY
    assert len(lines) * 11 == len(arcs) + len(lines)   # 5 ks x 2 sides + 1 line
    assert R.ARC_NEAR_PENALTY < 40.0      # outward forced arc before polyline
    assert 40.0 < R.ARC_LOOP_OPPOSITE_PENALTY   # inward arc behind polyline


def test_outside_scope_legacy_order_and_shape():
    rtr, edges = _router(False)
    assert rtr.arc_pref == {}
    cands = rtr._candidates("a", "b", 0)
    assert cands[0][0] == "line"
    for c in cands:
        if c[0] in ("line", "arc"):
            # legacy line/arc candidates carry no rule penalty
            assert not (len(c) > 5 and c[5] in (R.ARC_NEAR_PENALTY,
                                                R.ARC_LOOP_OPPOSITE_PENALTY))
    other, _ = _router(True)
    assert other._candidates("a", "b", 0)[0][0] == "line"


def test_context_var_feeds_every_router_in_scope():
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    assert R.Router(_boxes(), edges).arc_pref == {}
    with R.loop_arc_context([_loop("a", "b", "c")]):
        assert set(R.Router(_boxes(), edges).arc_pref) == {0, 1, 2}
    assert R.Router(_boxes(), edges).arc_pref == {}


# -- 3. layout integration ----------------------------------------------------
def _ring_layout():
    g = parse(open(RING, encoding="utf-8").read())
    v4 = layout(g)
    return g, v4, certificate_auto(scene_from_auto(v4), graph_name="ring",
                                   graph=g)


def test_ring_cycle_loop_lines_are_straight_with_record():
    g, v4, cert = _ring_layout()
    rec = v4["meta"]["loop_arcs"]
    assert rec["preferred"] >= 2
    assert rec["straight_delivered"] == rec["preferred"]
    assert rec["arced"] == 0
    # 2026-12-07 mutual form normalization: the ring fixture's mutual pair
    # (action<->state) now delivers straight under the lens / rule-8
    # contract, and the loop-arc ledger honestly records the two not-scored
    # notes instead of shipping an empty fallbacks list.
    assert [(fb["edge"], fb["delivered"]) for fb in rec["fallbacks"]] == [
        ("action->state", "line"),
        ("state->action", "line")]
    assert all("not scored" in fb["preferred_arc"] for fb in rec["fallbacks"])
    assert rec["mutual_pair_non_arc"] == 2
    assert rec["opposite_side_arcs"] == 0
    assert cert["grade"] == "best"
    assert cert["loop_arcs"] == rec
    assert cert["reports"]["loop_lines_straight"] is True
    assert "loop_lines_note" in cert["reports"]
    kinds = cert["metrics"]["line_kind_counts"]
    assert kinds.get("line", 0) >= rec["preferred"]
    assert "straight chord" in rec["rule"]


def test_ring_cycle_deterministic_two_runs():
    _, a, _ = _ring_layout()
    _, b, _ = _ring_layout()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


# -- 4. no-loop graph / manual path carry no record ---------------------------
def test_no_loop_graph_has_no_record():
    g = parse(NO_LOOP)
    v4 = layout(g)
    assert "loop_arcs" not in v4["meta"]
    cert = certificate_auto(scene_from_auto(v4), graph_name="noloop", graph=g)
    assert "loop_arcs" not in cert
    assert "loop_lines_straight" not in cert["reports"]


def test_manual_path_is_outside_the_scope():
    g = parse(open(RING, encoding="utf-8").read())
    manual = {"nodes": {"action": [80, 60], "state": [320, 60],
                        "limit": [320, 220]},
              "viewBox": [0, 0, 480, 320], "source": "test"}
    v4 = layout(g, manual=manual)
    assert "loop_arcs" not in v4["meta"]


# -- 5. audit -----------------------------------------------------------------
def test_audit_straight_delivery_is_conforming():
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    nodes = _boxes()
    rtr = R.Router(nodes, edges, 16.0, 56.0, loop_arcs=[_loop("a", "b", "c")])
    routes = rtr.route_all()
    rec = R.loop_arc_audit(nodes, edges, [_loop("a", "b", "c")], routes,
                           clearance=16.0, pitch=56.0)
    # every in-scope member delivered straight = conforming, no fallback
    assert rec["preferred"] == 3 and rec["straight_delivered"] == 3
    assert rec["arced"] == 0 and rec["fallbacks"] == []
    assert rec["opposite_side_arcs"] == 0 and rec["templated"] == 0


def test_audit_labels_a_template_arc():
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    nodes = _boxes()
    rtr = R.Router(nodes, edges, 16.0, 56.0, loop_arcs=[_loop("a", "b", "c")])
    routes = rtr.route_all()
    # a template-labelled arc delivery on one member: template geometry,
    # not a scored fallback
    routes[0] = {"kind": "arc", "points": routes[0]["points"],
                 "press": 0, "min_clear": None, "cross": 0,
                 "cross_edges": 0, "ang_a": 0.0, "ang_b": 0.0}
    rec = R.loop_arc_audit(nodes, edges, [_loop("a", "b", "c")], routes,
                           clearance=16.0, pitch=56.0, templated=[0])
    assert rec["templated"] == 1 and rec["straight_delivered"] == 2
    assert len(rec["fallbacks"]) == 1
    fb = rec["fallbacks"][0]
    assert fb["edge"] == "a->b" and fb["delivered"] == "arc (mode template)"
    assert "not scored" in fb["preferred_arc"]


def test_audit_is_none_without_loop_member_lines():
    edges = [("a", "b"), ("b", "a"), ("b", "c")]
    rtr = R.Router(_boxes(), edges, 16.0, 56.0, loop_arcs=[_loop("a", "b")])
    assert rtr.arc_pref == {}
    assert R.loop_arc_audit(_boxes(), edges, [_loop("a", "b")],
                            rtr.route_all()) is None


# -- 6. edgerules presets ------------------------------------------------------
def test_edgerules_presets_loop_member_r_line_as_straight():
    nodes = {"a": (0.0, 0.0, 100.0, 40.0), "b": (200.0, 0.0, 100.0, 40.0),
             "c": (100.0, 140.0, 100.0, 40.0)}
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    loops = [_loop("a", "b", "c")]
    presets, _ = edgerules.assign(nodes, edges, ["R", "R", "R"], loop_arcs=loops)
    for i in range(3):
        assert presets[i]["style"] == "line"


def test_edgerules_b_line_keeps_the_golden_arc():
    nodes = {"a": (0.0, 0.0, 100.0, 40.0), "b": (200.0, 0.0, 100.0, 40.0),
             "c": (100.0, 140.0, 100.0, 40.0)}
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    loops = [_loop("a", "b", "c")]
    pref = R.loop_arc_sides({v: (p[0], p[1]) for v, p in nodes.items()},
                            edges, loops)
    presets, _ = edgerules.assign(nodes, edges, ["B", "B", "B"], loop_arcs=loops)
    for i in range(3):
        assert presets[i]["style"] == "arc"
        assert presets[i]["arc_side"] == pref[i]
    legacy, _ = edgerules.assign(nodes, edges, ["B", "B", "B"])
    for i in range(3):
        assert legacy[i]["style"] == "arc"


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
