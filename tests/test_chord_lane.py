# -*- coding: utf-8 -*-
"""Chord lane unit tests (card t_3417453a, v4 T1 remainder).

Covers: chord detection, interlock 2-coloring, slot-capacity removal, U
route geometry (no pairwise visual crossings, standard-anchor endpoints,
equidistant tracks), non-bipartite honest fallback, and the zero-drift
scoping (a chain with no chords keeps the pre-lane construction).
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                "..")))

from stdraw import chordlane as cl                       # noqa: E402
from stdraw import flowgridlayout as fg                  # noqa: E402
from stdraw.anchors import standard_anchors              # noqa: E402
from stdraw.metrics import _cert_visual_crossing_scan as vcs  # noqa: E402

WB = os.environ.get(
    "STDRAW_WB_DIR",
    "C:/Users/jacky/WorkBuddy/2026-12-03-19-46-25/outputs/stdraw-n10")


class Cfg:
    min_gap = 16.0
    target_w = 1400.0
    top = 92.0
    pitch = 80.0
    park_y = 40.0


def _chain_graph(chain, chord_pairs):
    """Synthetic single-row graph: chain edges (adjacent) + given chords."""
    edges = []
    for a, b in zip(chain, chain[1:]):
        edges.append((a, b))
    edges.extend(chord_pairs)
    return edges


def _place(chain, edges, widths=None, card_h=44):
    nodes = list(chain)
    widths = widths or {v: 96 for v in nodes}
    pos, y, meta = fg.place_flow_grid({"chain": list(chain)}, nodes, widths,
                                      card_h, Cfg(), edges)
    return nodes, pos, y, meta


def _routes_all(nodes, pos, y, widths, card_h, edges):
    from stdraw.routing import Router
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    return Router(nodes_px, edges, 16, 80).route_all()


# ------------------------------------------------------------- structure

def test_detect_chords_and_interlock():
    chain = ["n%d" % i for i in range(10)]
    edges = _chain_graph(chain, [(chain[2], chain[7]), (chain[6], chain[2]),
                                 (chain[4], chain[7])])
    chords = cl.detect_chords(chain, edges)
    spans = sorted(c["span"] for c in chords)
    assert spans == [3, 4, 5]
    sides = cl.assign_sides(chords)
    assert sides is not None
    by_i = {c["i"]: c for c in chords}
    inter = [c["i"] for c in chords
             if any(cl._interlocks(by_i[c["i"]], o) for o in chords
                    if o is not c)]
    # only the [2,6]/[4,7] pair interlocks; the interlocked chords are
    # 2-colored onto opposite sides
    assert len(inter) == 2
    assert len({sides[i] for i in inter}) == 2


def test_non_bipartite_interlock_returns_none():
    chain = ["n%d" % i for i in range(10)]
    # three pairwise interlocking chords -> not 2-colorable
    edges = _chain_graph(chain, [(chain[1], chain[4]), (chain[2], chain[5]),
                                 (chain[3], chain[6])])
    chords = cl.detect_chords(chain, edges)
    assert cl.assign_sides(chords) is None
    act, sides, removed = cl.plan_structure(chain, edges)
    assert act is None and sides is None


def test_slot_overflow_drops_shortest_pair():
    # bullwhip-like dense node: 4 chords share one endpoint -> shortest
    # span pair (mutual) drops together
    chain = ["n%d" % i for i in range(10)]
    edges = _chain_graph(chain, [(chain[2], chain[4]), (chain[4], chain[2]),
                                 (chain[2], chain[7]), (chain[6], chain[2]),
                                 (chain[4], chain[7]), (chain[7], chain[4])])
    act, sides, removed = cl.plan_structure(chain, edges)
    assert act is not None
    dropped = set(removed)
    span_of = {}
    for c in cl.detect_chords(chain, edges):
        span_of[c["i"]] = c["span"]
    for i in dropped:
        assert span_of[i] == min(span_of.values())


# ------------------------------------------------------------- geometry

def _lane_case(chain, chords):
    edges = _chain_graph(chain, chords)
    nodes, pos, y, meta = _place(chain, edges)
    widths = {v: 96 for v in nodes}
    routes = _routes_all(nodes, pos, y, widths, 44, edges)
    constructed, info = cl.place_lanes(chain, edges, routes, pos, y,
                                       widths, 44)
    return edges, nodes, pos, y, widths, routes, constructed, info


def test_lane_routes_crossing_free_on_interlocking_case():
    chain = ["n%d" % i for i in range(10)]
    chords = [(chain[2], chain[7]), (chain[6], chain[2]),
              (chain[4], chain[7]), (chain[7], chain[4])]
    (edges, nodes, pos, y, widths, routes, constructed, info) = \
        _lane_case(chain, chords)
    assert constructed is not None
    # inject like the trial does, then scan delivered visual crossings
    eidx = {e: i for i, e in enumerate(edges)}
    for key, cr in constructed.items():
        routes[eidx[key]] = {"kind": cr["kind"],
                             "points": [tuple(p) for p in cr["points"]],
                             "press": 0, "min_clear": 99.0}
    polys = {i: [tuple(p) for p in r["points"]] for i, r in routes.items()}
    einfos = [{"a": a, "b": b} for a, b in edges]
    vis = vcs(einfos, polys)
    assert vis == []


def test_lane_endpoints_on_standard_anchors():
    chain = ["n%d" % i for i in range(10)]
    chords = [(chain[2], chain[7]), (chain[6], chain[2])]
    (edges, nodes, pos, y, widths, routes, constructed, info) = \
        _lane_case(chain, chords)
    assert constructed is not None

    def _snap(v):
        return int(2 * round(v / 2.0))
    for key, cr in constructed.items():
        for v, end in ((key[0], cr["points"][0]),
                       (key[1], cr["points"][-1])):
            an = standard_anchors(pos[v], y[v], widths[v] / 2.0, 22.0)
            pts = {(_snap(p[1]), _snap(p[2])) for p in an}
            assert (_snap(end[0]), _snap(end[1])) in pts, (
                "lane leg endpoint off the 16-anchor set: %s" % (end,))


def test_tracks_equidistant_and_ordered_by_span():
    chain = ["n%d" % i for i in range(10)]
    chords = [(chain[2], chain[7]), (chain[6], chain[2])]
    (edges, nodes, pos, y, widths, routes, constructed, info) = \
        _lane_case(chain, chords)
    assert info["below_tracks"] + info["above_tracks"] == 2
    tracks = []
    for cr in constructed.values():
        mid = cr["points"][1][1]
        assert mid == cr["points"][2][1]
        tracks.append(abs(mid - y[chain[0]]))
    tracks.sort()
    assert abs((tracks[1] - tracks[0]) - cl.TRACK_STEP) < 1e-6


# ------------------------------------------------- bullwhip integration

@pytest.mark.skipif(not os.path.exists(os.path.join(WB, "bullwhip-10.cld")),
                    reason="WorkBuddy trio not present on this machine")
def test_bullwhip_trial_zero_crossings():
    from stdraw.dsl import parse as dsl_parse
    from stdraw.layout_auto import _flowgrid_trial, AutoConfig
    FIX = os.path.join(WB, "bullwhip-10.cld")
    graph = dsl_parse(open(FIX, encoding="utf-8").read())
    nodes = sorted(graph.node_ids())
    edges = [(e.a, e.b) for e in graph.edges]
    cfg = AutoConfig()
    from stdraw import textmetrics
    widths = {}
    for v in nodes:
        nd = graph.id2node()[v]
        w, h = textmetrics.card_size(nd.label, nd.value, cfg.fs_title,
                                     cfg.fs_value, min_w=cfg.card_min_w,
                                     value_pad=cfg.value_pad_extra)
        widths[v] = w
    widths = textmetrics.uniform_card_widths(widths)
    plan = fg.detect_flow_grid(graph, why={})
    assert plan is not None
    res = _flowgrid_trial(dict(plan), nodes, widths, 44, cfg, edges, why={})
    assert res is not None, "flow-grid trial with chord lanes must adopt"
    stats = res.get("trial_stats") or {}
    assert stats.get("router_crossings") == 0
    assert stats.get("visual_crossings") == 0
    assert res.get("constructed"), "lane polylines delivered"


# ------------------------------------------------------- zero-drift scope

def test_no_chords_keeps_pre_lane_branch_rows():
    # a chain graph whose only edges are adjacent (span 1): no chords ->
    # branch row shift must be exactly 0 (byte-for-byte pre-lane geometry)
    chain = ["n%d" % i for i in range(8)]
    branches = ["b0", "b1"]
    edges = [(a, b) for a, b in zip(chain, chain[1:])]
    edges += [(chain[2], branches[0]), (chain[5], branches[1])]
    nodes = chain + branches
    widths = {v: 96 for v in nodes}
    pos, y, meta = fg.place_flow_grid({"chain": chain}, nodes, widths, 44,
                                      Cfg(), edges)
    assert meta["chord_lane"]["chords"] == 0
    assert y[branches[0]] == Cfg().top + 2 * Cfg().pitch      # depth-1 row
    assert meta["chord_lane"]["below_tracks"] == 0
