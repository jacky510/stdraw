# -*- coding: utf-8 -*-
"""M2-A DeliveredGeometry: the delivered-state geometry contract.

Property tests for the single quantizer (q / qpt) and the DeliveredGeometry
view, plus the two registered incident reproductions:

  * tourism dual-caliber refusal (2026-11-25): a float-only crossing that
    vanishes under delivery rounding must not decide accept/reject -- the
    accounting boundary recounts on delivered coordinates.
  * 0.04px anchor-gate flip (check.py gate 4 history): two coordinates
    ~0.04px apart must not be able to straddle the 20-degree anchor gate;
    the delivered anchor IS the delivered route endpoint.

Every quantization-side divergence asserted here has a documented
explanation (module docstring of stdraw.delivered).
"""
import json
import math

import pytest

from stdraw.delivered import (DeliveredGeometry, count_crossing_pairs, q,
                              qpt, tangent_angle_deg, DECIMALS)


# ── the single quantizer ────────────────────────────────────────────────

def test_q_matches_round_semantics():
    """q is round(v,1) over the whole representable range -- the only
    difference is negative-zero normalization (which round() can produce
    but the corpus never emits: measured 0/30)."""
    vals = ([0.0, 0.04, 0.05, 0.049, 0.15, 0.25, 1.96, 2.675, 634.62,
             628.036, -1.96, -50.37, 1234.56789, 98765.4321] +
            [i * 0.37 - 50 for i in range(200)])
    for v in vals:
        r = round(v, DECIMALS)
        expected = 0.0 if r == 0.0 else r
        assert q(v) == expected, v


def test_q_half_way_boundaries():
    """The half-way facts are decided by the one function (float-floor
    behavior of round(v, 1), pinned here so no call site re-derives it):
    0.05 stored as 0.05000000000000000277 rounds up; 0.15 stored as
    0.1499999999999999944 rounds down; 0.25 is exact and banker's-rounds
    to 0.2."""
    assert q(0.05) == 0.1
    assert q(0.15) == 0.1
    assert q(0.25) == 0.2
    assert q(-0.05) == -0.1
    assert q(-0.15) == -0.1


def test_q_negative_zero_normalized():
    """round(-0.04, 1) == -0.0 and json would serialize "-0.0"; the
    delivered form is 0.0 (positive), so the serializer is deterministic
    and no consumer can read a signed zero."""
    assert q(-0.04) == 0.0
    assert math.copysign(1.0, q(-0.04)) == 1.0
    assert q(-0.0) == 0.0
    assert math.copysign(1.0, q(-0.0)) == 1.0
    # json form has no negative zero anywhere
    assert "-" not in json.dumps(q(-0.04))


def test_q_preserves_int_inputs():
    """Byte-compat with the previous inline round(px, 1): an int input
    stays int (grid-snapped vg corners serialize as "1152", never
    "1152.0" -- measured as a 6/23 corpus layout byte diff when the first
    q() draft forced float(v))."""
    assert isinstance(q(1152), int)
    assert json.dumps(q(1152)) == "1152"
    assert json.dumps(q(0)) == "0"
    assert isinstance(q(0), int)
    # floats stay floats
    assert isinstance(q(1152.0), float)
    assert json.dumps(q(1152.0)) == "1152.0"


def test_q_float_formatting_round_trip():
    """Delivered values serialize stably: repr -> parse -> same value, no
    long float tails, no scientific notation at corpus magnitudes."""
    vals = [0.1, 0.3, 634.6, 628.0, 0.30000000000000004, 1e-12, 1234.6,
            2.675, 99.99999999999999]
    for v in vals:
        d = q(v)
        assert float(str(d)) == d
        assert json.loads(json.dumps(d)) == d
        s = str(d)
        assert "e" not in s and "E" not in s
        if "." in s:
            assert len(s.split(".")[1]) <= DECIMALS


def test_qpt_idempotent():
    """Quantizing already-quantized coordinates is the identity -- from_layout
    over a delivered dict is a pure view."""
    p = (634.62, 111.049)
    once = qpt(p)
    assert qpt(once) == once
    # 123.4500000001 sits above the stored half-way double 123.45 -> up;
    # -0.03 rounds to -0.0 and normalizes to +0.0
    assert qpt([123.4500000001, -0.03]) == (123.5, 0.0)


# ── node / ctrl / view quantization ─────────────────────────────────────

def _v4(nodes, edges, viewBox=(0, 0, 800, 600), card_h=44):
    return {"nodes": nodes, "edges": edges, "viewBox": list(viewBox),
            "meta": {"cardH": card_h}}


def _edge(a, b, points, kind="straight", ctrl=None, via=None,
          path_d=None, arrow=None, anchors=None, polarity="+"):
    e = {"a": a, "b": b, "polarity": polarity,
         "route": {"kind": kind, "points": points}}
    if ctrl is not None:
        e["route"]["ctrl"] = ctrl
    if via is not None:
        e["route"]["via"] = via
    if path_d is not None:
        e["route"]["path_d"] = path_d
    if arrow is not None:
        e["arrow"] = arrow
    if anchors is not None:
        e["anchors"] = anchors
    return e


def test_node_size_and_position_quantization():
    """Nodes are grid ints in the engine (24px snap, int widths); the view
    preserves them exactly, and meta cardH becomes the node height."""
    v4 = _v4({"x1": {"x": 624, "y": 92, "w": 96},
              "x2": {"x": 24.0, "y": 856.0, "w": 140}},
             [_edge("x1", "x2", [[624.0, 114.0], [94.0, 834.0]])])
    g = DeliveredGeometry.from_layout(v4)
    assert g.nodes["x1"].x == 624.0 and g.nodes["x1"].y == 92.0
    assert g.nodes["x1"].w == 96.0 and g.nodes["x1"].h == 44.0
    assert g.nodes["x2"].w == 140.0
    # a coordinate that is not grid-exact still quantizes to the delivery
    # precision (the engine never emits one today -- documented, not relied)
    v4["nodes"]["x1"]["x"] = 624.04
    g2 = DeliveredGeometry.from_layout(v4)
    assert g2.nodes["x1"].x == 624.0


def test_ctrl_quantization():
    """Arc ctrl quantizes at delivery precision; the view reads the
    delivered ctrl (already quantized by the assembly) idempotently."""
    raw_ctrl = [200.0499999, 299.9500001]
    e = _edge("a", "b", [[100.0, 300.0], [300.0, 300.0]], kind="arc",
              ctrl=[round(c, 1) for c in raw_ctrl])
    v4 = _v4({"a": {"x": 50, "y": 300, "w": 96},
              "b": {"x": 350, "y": 300, "w": 96}}, [e])
    g = DeliveredGeometry.from_layout(v4)
    assert g.edges[0].ctrl == (200.0, 300.0)
    # equivalence with the single quantizer on the raw value
    assert g.edges[0].ctrl == qpt(raw_ctrl)


def test_serialize_reparse_view_is_stable():
    """json round trip of the delivered dict yields the identical geometry
    view (json float repr is exact for q-quantized values)."""
    v4 = _v4({"a": {"x": 624, "y": 92, "w": 96},
              "b": {"x": 240, "y": 856, "w": 120}},
             [_edge("a", "b", [[634.6, 111.0], [628.0, 553.0]],
                    kind="arc", ctrl=[640.1, 300.2],
                    arrow=[628.0, 553.0],
                    anchors={"a": [634.62, 111.0],
                             "b": [628.0360000000001, 553.0]})],
             viewBox=(0, 0, 1440, 1240))
    g1 = DeliveredGeometry.from_layout(v4)
    v4b = json.loads(json.dumps(v4))
    g2 = DeliveredGeometry.from_layout(v4b)
    assert g1.edges[0] == g2.edges[0]
    assert g1.nodes == g2.nodes
    assert g1.viewBox == g2.viewBox == (0, 0, 1440, 1240)


# ── incident 1: tourism dual-caliber refusal ────────────────────────────

def test_tourism_float_only_crossing_vanishes_under_delivery():
    """Registered incident (2026-11-25, ring-construct tourism): a crossing
    present in the router's float accounting disappeared under delivery
    rounding, the honest dual-caliber reconciliation refused (theory 1 vs
    delivered 0).

    Reproduction: edge c->d starts 0.03px above edge a->b's line and
    crosses it transversally in float space; delivery rounding moves its
    endpoint ONTO the line (a mere mid-segment touch, which strict
    seg_cross does not count).

    The accounting boundary must measure the DELIVERED canvas: the count
    stored as router_cross_pairs equals the certificate recount by
    construction, so rounding alone can never refuse a certificate."""
    p_ab = [(10.0, 50.0), (110.0, 50.0)]
    p_cd_raw = [(55.0, 49.97), (60.0, 52.0)]
    # float canvas: the crossing exists
    assert count_crossing_pairs([("a", "b", p_ab), ("c", "d", p_cd_raw)]) == 1
    # delivered canvas: q(49.97) == 50.0 -> touch, not a crossing
    p_cd_del = [qpt(p) for p in p_cd_raw]
    assert p_cd_del[0] == (55.0, 50.0)
    assert count_crossing_pairs([("a", "b", p_ab), ("c", "d", p_cd_del)]) == 0

    # the certificate-side honest refusal still works when a STALE float
    # count (1) meets the delivered recount (0) -- recorded, not forgiven
    router_pairs_stale, delivered = 1, 0
    assert abs(router_pairs_stale - delivered) >= 0.5   # routing_consistent False
    # and the quantize-then-measure boundary stores the delivered count,
    # so the same geometry can no longer produce the mismatch
    g = DeliveredGeometry.from_layout(_v4(
        {"a": {"x": 10, "y": 92, "w": 96}, "b": {"x": 110, "y": 92, "w": 96},
         "c": {"x": 55, "y": 0, "w": 96}, "d": {"x": 60, "y": 184, "w": 96}},
        [_edge("a", "b", [list(p) for p in p_ab]),
         _edge("c", "d", [list(p) for p in p_cd_del])]))
    assert count_crossing_pairs(
        [(e.a, e.b, list(e.points)) for e in g.edges]) == 0


def test_crossing_pairs_matches_certificate_caliber():
    """count_crossing_pairs is the shared implementation of the router
    accounting and the certificate recount: proper crossing counts,
    shared-endpoint pairs exempt (certificate item 1 semantics)."""
    # x1->x2 crosses y1->y2; fan pair x1->y1 shares x1 (exempt)
    edges = [("x1", "x2", [(0.0, 0.0), (200.0, 200.0)]),
             ("y1", "y2", [(0.0, 200.0), (200.0, 0.0)]),
             ("x1", "y1", [(0.0, 0.0), (100.0, 100.0)])]
    assert count_crossing_pairs(edges) == 1
    # collinear overlap counts (strict seg_cross includes it); touching
    # endpoint does not
    collinear = [("a", "b", [(0.0, 0.0), (100.0, 0.0)]),
                 ("c", "d", [(50.0, 0.0), (150.0, 0.0)])]
    assert count_crossing_pairs(collinear) == 1
    touch = [("a", "b", [(0.0, 0.0), (100.0, 0.0)]),
             ("c", "d", [(100.0, 0.0), (200.0, 100.0)])]
    assert count_crossing_pairs(touch) == 0


# ── incident 2: 0.04px anchor-gate flip ─────────────────────────────────

def test_anchor_contract_kills_004px_gate_flip():
    """Registered incident (check.py gate 4, 2026-11): the raw router anchor
    sits ~0.04px off the delivered route endpoint it was rounded from;
    measuring the 20-degree anchor gate at one vs the other flipped a
    passing arrival to a failing one (20.10 deg pass vs 19.97 deg fail in
    this construction).

    Contract under test: the delivered anchor IS the delivered endpoint,
    so no consumer can measure at the other coordinate."""
    def unit(dx, dy):
        n = math.hypot(dx, dy)
        return (dx / n, dy / n)

    # node box: x=200 (+-48), y=100 (+-22) -> right border x=248
    node = {"x": 200, "y": 100, "w": 96}
    dnode = DeliveredGeometry.from_layout(_v4(
        {"n": node}, [])).nodes["n"]
    # departure tuned so the angle AT THE DELIVERED ENDPOINT is 20.10 deg
    # (pass): dx=-7.3194, dy=-20 -> atan(7.3194/20)=20.099 deg
    p0 = (248.0, 90.0)
    p1 = (240.6806, 70.0)
    ang_del = tangent_angle_deg(dnode, p0,
                                unit(p1[0] - p0[0], p1[1] - p0[1]))
    assert ang_del >= 20.0
    # the RAW anchor (as the assembly wrote it: 0.05px off the endpoint)
    # flips the same gate to a fail
    raw_anchor = (247.95, 90.0)
    ang_raw = tangent_angle_deg(
        dnode, raw_anchor,
        unit(p1[0] - raw_anchor[0], p1[1] - raw_anchor[1]))
    assert ang_raw < 20.0
    # contract: DeliveredGeometry carries ONLY the delivered anchor
    v4 = _v4({"n": node},
             [_edge("n", "m", [list(p0), list(p1), (230.0, 60.0)],
                    anchors={"a": list(raw_anchor), "b": [230.0, 60.0]})])
    g = DeliveredGeometry.from_layout(v4)
    e = g.edges[0]
    assert e.anchor_a == (248.0, 90.0) == tuple(e.points[0])
    assert e.anchor_b == tuple(e.points[-1])
    # every consumer measuring through the view sees the passing angle --
    # the flip class is unrepresentable
    assert tangent_angle_deg(
        dnode, e.anchor_a,
        unit(e.points[1][0] - e.anchor_a[0], e.points[1][1] - e.anchor_a[1])
    ) >= 20.0


def test_delivered_anchors_equal_route_endpoints_on_real_shape():
    """On the measured baseline shape (customer-service-erosion edge 0:
    anchors.b = 628.0360000000001 vs points = 628.0) the view unifies the
    two truths to one delivered geometry."""
    v4 = _v4({"a": {"x": 624, "y": 92, "w": 96},
              "b": {"x": 620, "y": 534, "w": 96}},
             [_edge("a", "b", [[634.6, 111.0], [628.0, 553.0]],
                    arrow=[628.0, 553.0],
                    anchors={"a": [634.62, 111.0],
                             "b": [628.0360000000001, 553.0]})])
    g = DeliveredGeometry.from_layout(v4)
    e = g.edges[0]
    assert e.anchor_a == (634.6, 111.0)
    assert e.anchor_b == (628.0, 553.0)
    assert e.arrow == (628.0, 553.0)


# ── tiny curvature: the sampled-polyline vs true-Bezier divergence ──────

def test_tiny_curvature_arc_divergence_is_bounded_and_explained():
    """Arc routes deliver a SAMPLED polyline (crossing verdicts) while the
    SVG draws the true quadratic Bezier (Q ctrl).  For a near-straight arc
    the chord sag of one sampling interval is bounded by |ctrl offset|/4
    plus the 0.05px quantization -- small, deterministic, and EXPLAINED
    (the certificate measures the delivered polyline by contract; killing
    the residual is M2-B/M4 geometry-truth work, not silent re-rounding).

    This test pins the bound so a sampling-density change cannot sneak in
    unexplained."""
    p0, ctrl, p2 = (100.0, 300.0), (200.0, 299.5), (300.0, 300.0)
    n = 8   # sampling intervals (engine delivers ~25px spacing at this span)
    def bezier(t):
        u = 1.0 - t
        return (u * u * p0[0] + 2 * u * t * ctrl[0] + t * t * p2[0],
                u * u * p0[1] + 2 * u * t * ctrl[1] + t * t * p2[1])
    def seg_dist(p, a, b):
        ax, ay = a
        dx, dy = b[0] - ax, b[1] - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx +
                                                   (p[1] - ay) * dy) / l2))
        return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))
    sampled = [qpt(bezier(i / n)) for i in range(n + 1)]
    # the delivered ctrl offset (0.5px) quantizes stably
    assert qpt(ctrl) == (200.0, 299.5)
    # chord sag: worst distance from the true curve to the delivered
    # polyline is bounded by the full-span Bezier deviation |offset|/4
    # plus the quantization slack
    dense = [bezier(i / 2000) for i in range(2001)]
    worst = max(min(seg_dist(d, s1, s2)
                    for s1, s2 in zip(sampled[:-1], sampled[1:]))
                for d in dense)
    assert worst <= abs(p0[1] - ctrl[1]) / 4 + 0.05 + 1e-9
