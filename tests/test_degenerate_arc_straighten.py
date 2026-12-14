#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Degenerate-arc fallback (readable-arc floor): a loop-side arc compressed
below ``routing.DEGENERATE_ARC_SAG`` px of sag is delivered as the straight
chord between its endpoints.

Coverage:
  1. a compressed arc becomes a straight line, anchors untouched, provenance
     recorded on the route (``straightened_from`` / ``straightened_sag``);
  2. a readable arc (sag >= the floor) is left byte-for-byte untouched;
  3. a straight chord that is not gate-clean keeps the arc (negative control:
     an obstacle sits on the chord);
  4. mutual pairs are never straightened (lens / rule-8 contract);
  5. frozen edges (user waypoints / anchors, constructed geometry the caller
     froze) are never re-styled;
  6. continuity: sweeping the sag across the floor flips the delivered shape
     exactly once, monotonically (no 1 -> line, 3 -> arc, 4 -> line jitter);
  7. the loop_arcs audit reports the measured reason
     ``degenerate-arc (sag=Xpx < 6.0px)`` for a straightened loop member;
   8. the raise branch (rule §20.1 branch 2): when the chord itself is not
     gate-clean, the arc is kept but its bulge is raised to the readable floor
     on the same anchors and the same side (``arc_raised_from`` /
     ``arc_raised_sag``);
  9. the caliper is the apex's own perpendicular offset off the chord (the one
     ``gates.arc_bulge`` divides by the chord): the read test and the raise
     sizing both use it, so a sheared control point cannot be read as a bow;
 10. layout() integration: the classic column-chain figure delivers the
     near-pair lines straight with the provenance marker and no non-mutual
     arc below the floor, deterministically across two runs.
 11. the row-3.0 terminal recheck (``loop_members``): a readable arc (sag
     above the floor) of a loop member is converted to the straight chord
     when the terminal chord is gate-clean
     (``straightened_from = "loop-member-recheck"``); kept verbatim (no
     raise, no blocked entry) when the chord is not gate-clean; members
     below the floor still report ``degenerate-arc``; non-members above
     the floor are untouched; the loop_arcs audit names the recheck as
     the reason.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw import routing as R
from stdraw.dsl import parse
from stdraw.layout_auto import layout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLASSIC = os.path.join(ROOT, "examples", "limits-to-growth.cld")


def _router(nodes, edges, **kw):
    return R.Router(nodes, edges, R.CLEARANCE, 80, **kw)


def _arc_route(pa, pb, sag, sign=1):
    """Quadratic-Bezier route whose apex offset from the chord is ``sag``."""
    import math
    dx, dy = pb[0] - pa[0], pb[1] - pa[1]
    d = math.hypot(dx, dy) or 1.0
    ux, uy = -dy / d, dx / d
    ctrl = [(pa[0] + pb[0]) / 2 + ux * 2.0 * sag * sign,
            (pa[1] + pb[1]) / 2 + uy * 2.0 * sag * sign]
    return {"kind": "arc", "points": [list(p) for p in R.quad_points(pa, ctrl, pb)],
            "ctrl": list(ctrl)}


# two boxes one card pitch apart, facing borders on the vertical chord
NODES_PAIR = {"a": (0.0, 0.0, 48.0, 22.0), "b": (0.0, 80.0, 48.0, 22.0)}
PA = [0.0, 22.0]
PB = [0.0, 58.0]


def test_degenerate_arc_becomes_straight():
    rtr = _router(NODES_PAIR, [("a", "b")])
    routes = {0: _arc_route(PA, PB, 2.5)}
    rep = rtr.straighten_degenerate_arcs(routes)
    r = routes[0]
    assert r["kind"] == "line"
    assert r["points"] == [PA, PB]
    assert "ctrl" not in r
    assert r["straightened_from"] == "degenerate-arc"
    assert r["straightened_sag"] == 2.5
    assert rep["straightened"][0]["sag"] == 2.5
    assert rep["blocked"] == []


def test_readable_arc_untouched():
    rtr = _router(NODES_PAIR, [("a", "b")])
    routes = {0: _arc_route(PA, PB, 8.0)}
    before = (routes[0]["kind"], [list(p) for p in routes[0]["points"]],
              list(routes[0]["ctrl"]))
    rtr.straighten_degenerate_arcs(routes)
    assert (routes[0]["kind"], routes[0]["points"],
            routes[0]["ctrl"]) == before
    assert "straightened_from" not in routes[0]


def test_straight_blocked_keeps_arc():
    # an obstacle sits exactly on the chord: the straight line would press it
    nodes = dict(NODES_PAIR)
    nodes["c"] = (0.0, 40.0, 48.0, 22.0)
    rtr = _router(nodes, [("a", "b")])
    routes = {0: _arc_route(PA, PB, 2.5)}
    rep = rtr.straighten_degenerate_arcs(routes)
    assert routes[0]["kind"] == "arc"
    assert "ctrl" in routes[0]
    assert "straightened_from" not in routes[0]
    assert rep["blocked"] and rep["blocked"][0]["edge"] == "a->b"


def test_degenerate_arc_raise_branch():
    """Rule §20.1 branch 2: the chord is not gate-clean (a box sits inside the
    clearance band), so the arc is kept and its bulge is raised to the readable
    floor on the SAME anchors and the SAME side."""
    from stdraw import gates as G
    nodes = dict(NODES_PAIR)
    nodes["c"] = (12.0, 40.0, 2.0, 6.0)   # 12px off the chord: below the 16px band
    rtr = _router(nodes, [("a", "b")])
    routes = {0: _arc_route(PA, PB, 2.5)}
    before_side = -1                      # _arc_route(sign=1) bows to the left
    rep = rtr.straighten_degenerate_arcs(routes)
    r = routes[0]
    assert rep["straightened"] == [] and rep["blocked"] == []
    assert rep["raised"] and rep["raised"][0]["edge"] == "a->b"
    assert "straightened_from" not in r
    assert r["kind"] == "arc" and r["ctrl"] is not None
    assert r["arc_raised_from"] == 2.5
    to_sag = rep["raised"][0]["to_sag"]
    assert r["arc_raised_sag"] == to_sag
    # the delivered bulge clears the readable floor by the gate's own caliper
    ratio, side = G.arc_bulge(r["points"], r["ctrl"])
    chord = ((PB[0] - PA[0]) ** 2 + (PB[1] - PA[1]) ** 2) ** 0.5
    assert ratio * chord >= R.DEGENERATE_ARC_SAG - 0.01
    # same side as the arc it replaced (a raise must never flip the curve)
    assert side == before_side


def test_sag_caliper_ignores_the_along_chord_component():
    """sag = the apex's PERPENDICULAR offset off the chord (the caliper
    ``gates.arc_bulge`` divides by the chord).  A control point sheared along
    the chord bows the drawn curve only by its across-chord component, so a
    sheared 5px bow must not be read as the 9.4px the old euclidean /2 reported
    (which let a flat arc skip the pass entirely)."""
    rtr = _router(NODES_PAIR, [("a", "b")])
    ctrl = [10.0, 56.0]        # midpoint (0, 40): 10px across, 16px along the chord
    pts = [list(p) for p in R.quad_points(PA, ctrl, PB)]
    assert R.arc_sag(pts, ctrl) == 5.0
    euclid = ((ctrl[0] - 0.0) ** 2 + (ctrl[1] - 40.0) ** 2) ** 0.5 / 2.0
    assert euclid > R.DEGENERATE_ARC_SAG          # the retired caliper skipped this arc
    routes = {0: {"kind": "arc", "points": pts, "ctrl": ctrl}}
    rtr.straighten_degenerate_arcs(routes)
    assert routes[0]["kind"] == "line"
    assert routes[0]["straightened_sag"] == 5.0


def test_raise_branch_delivers_the_perpendicular_rung():
    """The raised arc is sized by the caliper it is judged with: a sheared input
    arc is raised to the rung measured ACROSS the chord, not along its old
    offset direction (which would land short of the rung)."""
    nodes = dict(NODES_PAIR)
    nodes["c"] = (12.0, 40.0, 2.0, 6.0)
    rtr = _router(nodes, [("a", "b")])
    ctrl = [-5.0, 48.0]        # midpoint (0, 40): 5px across, 8px along the chord
    routes = {0: {"kind": "arc",
                  "points": [list(p) for p in R.quad_points(PA, ctrl, PB)],
                  "ctrl": ctrl}}
    rep = rtr.straighten_degenerate_arcs(routes)
    r = routes[0]
    assert rep["raised"], rep
    assert r["arc_raised_sag"] == rep["raised"][0]["to_sag"]
    assert r["arc_raised_sag"] >= R.DEGENERATE_ARC_SAG
    assert abs(R.arc_sag(r["points"], r["ctrl"]) - r["arc_raised_sag"]) < 1e-9
    # the retired sizing -- step 2 * rung along the SHEARED offset direction --
    # would have delivered only |across| / 2 = 2.5px of real bulge for this arc
    sheared_ux = -5.0 / (5.0 ** 2 + 8.0 ** 2) ** 0.5
    assert 0.5 * abs(sheared_ux * 2.0 * r["arc_raised_sag"]) < R.DEGENERATE_ARC_SAG


def test_mutual_pair_never_straightened():
    rtr = _router(NODES_PAIR, [("a", "b"), ("b", "a")])
    routes = {0: _arc_route(PA, PB, 2.5, sign=1),
              1: _arc_route(PB, PA, 2.5, sign=-1)}
    rep = rtr.straighten_degenerate_arcs(routes)
    assert routes[0]["kind"] == routes[1]["kind"] == "arc"
    assert rep["straightened"] == []


def test_frozen_edge_untouched():
    rtr = _router(NODES_PAIR, [("a", "b")])
    routes = {0: _arc_route(PA, PB, 2.5)}
    rep = rtr.straighten_degenerate_arcs(routes, frozen={0})
    assert routes[0]["kind"] == "arc"
    assert rep["straightened"] == []


def test_sag_sweep_single_monotone_flip():
    """Continuity proof: one flip point at DEGENERATE_ARC_SAG, no jitter."""
    out = []
    for sag in (1.0, 2.0, 3.0, 4.0, 5.0, 5.99, 6.0, 7.0, 9.0, 12.0):
        rtr = _router(NODES_PAIR, [("a", "b")])
        routes = {0: _arc_route(PA, PB, sag)}
        rtr.straighten_degenerate_arcs(routes)
        out.append((sag, routes[0]["kind"]))
    kinds = [k for _, k in out]
    # monotone: all lines below the floor, then all arcs from the floor up
    first_arc = kinds.index("arc")
    assert kinds[:first_arc] == ["line"] * first_arc
    assert set(kinds[first_arc:]) == {"arc"}
    assert out[first_arc][0] == R.DEGENERATE_ARC_SAG == 6.0


def test_loop_arcs_audit_reports_degenerate_reason():
    """The certificate block carries the measured reason, not a guess."""
    from stdraw import routing as _R
    import types
    loop = types.SimpleNamespace(nodes=["a", "b", "c"], kind="R", id="R1")
    nodes = dict(NODES_PAIR)
    nodes["c"] = (200.0, 40.0, 48.0, 22.0)
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    pa, pb = PA, PB
    routes = {
        0: {"kind": "line", "points": [list(pa), list(pb)]},
        1: _arc_route([48.0, 80.0], [152.0, 40.0], 20.0),
        2: _arc_route([152.0, 40.0], [48.0, 0.0], 20.0),
    }
    rec = _R.loop_arc_audit(nodes, edges, [loop], routes, R.CLEARANCE, 80,
                            straightened={0: 2.5})
    reasons = {f["edge"]: f["preferred_arc"] for f in rec["fallbacks"]}
    assert reasons["a->b"] == "degenerate-arc (sag=2.50px < 6.0px)"


def test_loop_member_terminal_recheck_converts_readable_arc():
    """Row 3.0 (registry #18.4 F2): a readable arc (sag above the floor) of a
    loop member whose TERMINAL chord is gate-clean has no reason to stay an
    arc -- the exit-phase recheck delivers the straight chord."""
    rtr = _router(NODES_PAIR, [("a", "b")])
    routes = {0: _arc_route(PA, PB, 8.0)}      # sag 8.0 >= floor 6.0
    rep = rtr.straighten_degenerate_arcs(routes, loop_members={0})
    r = routes[0]
    assert r["kind"] == "line"
    assert r["points"] == [PA, PB]
    assert "ctrl" not in r
    assert r["straightened_from"] == "loop-member-recheck"
    assert r["straightened_sag"] == 8.0
    assert rep["straightened"][0]["reason"] == "loop-member-recheck"
    assert rep["raised"] == [] and rep["blocked"] == []


def test_loop_member_recheck_blocked_keeps_arc_verbatim():
    """Negative control: the terminal chord is NOT gate-clean (an obstacle
    sits on it) -- the readable arc is the forced fallback and is restored
    byte-for-byte: no raise (already readable), no blocked entry (the
    loop_arcs audit measures the chord defects itself)."""
    nodes = dict(NODES_PAIR)
    nodes["c"] = (0.0, 40.0, 48.0, 22.0)
    rtr = _router(nodes, [("a", "b")])
    routes = {0: _arc_route(PA, PB, 8.0)}
    before = (routes[0]["kind"], [list(p) for p in routes[0]["points"]],
              list(routes[0]["ctrl"]))
    rep = rtr.straighten_degenerate_arcs(routes, loop_members={0})
    assert (routes[0]["kind"], routes[0]["points"],
            routes[0]["ctrl"]) == before
    assert rep["straightened"] == [] and rep["raised"] == []
    assert rep["blocked"] == []
    assert "straightened_from" not in routes[0]


def test_loop_member_below_floor_still_reports_degenerate():
    rtr = _router(NODES_PAIR, [("a", "b")])
    routes = {0: _arc_route(PA, PB, 2.5)}
    rep = rtr.straighten_degenerate_arcs(routes, loop_members={0})
    assert routes[0]["straightened_from"] == "degenerate-arc"
    assert rep["straightened"][0]["reason"] == "degenerate-arc"


def test_loop_arcs_audit_reports_recheck_reason():
    """The certificate block names the terminal recheck, not the floor pass,
    when the conversion happened above DEGENERATE_ARC_SAG."""
    from stdraw import routing as _R
    import types
    loop = types.SimpleNamespace(nodes=["a", "b", "c"], kind="R", id="R1")
    nodes = dict(NODES_PAIR)
    nodes["c"] = (200.0, 40.0, 48.0, 22.0)
    edges = [("a", "b"), ("b", "c"), ("c", "a")]
    routes = {
        0: {"kind": "line", "points": [list(PA), list(PB)],
            "straightened_from": "loop-member-recheck",
            "straightened_sag": 7.78},
        1: _arc_route([48.0, 80.0], [152.0, 40.0], 20.0),
        2: _arc_route([152.0, 40.0], [48.0, 0.0], 20.0),
    }
    rec = _R.loop_arc_audit(nodes, edges, [loop], routes, R.CLEARANCE, 80,
                            straightened={0: 7.78})
    reasons = {f["edge"]: f["preferred_arc"] for f in rec["fallbacks"]}
    assert reasons["a->b"] == ("loop-member terminal recheck (sag=7.78px; "
                              "the terminal chord is gate-clean, so the "
                              "straight chord is delivered)")
    assert reasons["a->b"].startswith("loop-member terminal recheck")


def test_layout_integration_and_determinism():
    with open(CLASSIC, encoding="utf-8") as f:
        graph = parse(f.read())
    a = layout(graph)
    b = layout(parse(open(CLASSIC, encoding="utf-8").read()))
    assert a == b                      # deterministic, same bytes
    edges = a["edges"]
    # loop-member straight default (owner ruling 2026-11-30) x the 16-anchor
    # default attachment caliber (owner ruling 2026-11-09): loop-member vg
    # members whose midline chord is gate-dirty now get the 16-anchor
    # straight-chord search in the terminal recheck (section 21.11) -- their
    # marker is "loop-member-recheck", NOT "degenerate-arc": the degenerate
    # floor machinery must stay silent on this figure (its corpus coverage
    # lives in the template-arc figures, fixes-that-fail below).
    marked = [e for e in edges if e["route"].get("straightened_from")]
    for e in marked:
        assert e["route"]["straightened_from"] == "loop-member-recheck", \
            (e["a"], e["b"], e["route"]["straightened_from"])
        assert e["route"]["kind"] == "line"
    fixes = os.path.join(ROOT, "benchmarks", "corpus", "classic",
                         "fixes-that-fail.cld")
    v4 = layout(parse(open(fixes, encoding="utf-8").read()))
    marked = [e for e in v4["edges"] if e["route"].get("straightened_from")]
    assert marked, "expected straightened template arcs in fixes-that-fail"
    for e in marked:
        assert e["route"]["kind"] == "line"
        why = e["route"]["straightened_from"]
        if why == "degenerate-arc":
            assert e["route"]["straightened_sag"] < R.DEGENERATE_ARC_SAG
        else:
            # row-3.0 terminal recheck (registry #18.4 F2): a readable
            # template arc whose terminal chord is gate-clean
            assert why == "loop-member-recheck", why
    # no non-mutual arc below the readable floor survives (perpendicular
    # caliper -- the one gates.arc_bulge and the pass itself share)
    edges = v4["edges"]
    for e in edges:
        r = e["route"]
        if r["kind"] != "arc" or not r.get("ctrl"):
            continue
        anc = e["anchors"]
        pts = [list(anc["a"]), list(anc["b"])]
        sag = R.arc_sag(pts, r["ctrl"])
        assert sag >= R.DEGENERATE_ARC_SAG - 0.01, (e["a"], e["b"], sag)
