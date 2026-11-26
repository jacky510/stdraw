# -*- coding: utf-8 -*-
"""DeliveredGeometry: the delivered-state geometry contract (roadmap v3 M2-A).

One geometry, three consumers (layout.json / SVG / certificate+check), one
rounding function.  Before this module every consumer re-derived "the
geometry" from the v4 dict and the engine kept three divergent copies:

  - route.points / ctrl / arrow / via   quantized to 0.1px by the assembly
  - edge anchors                        RAW router floats (up to 0.05px off
                                        the delivered endpoint they mirror)
  - router accounting (router_cross_pairs) counted on UNROUNDED float routes

That divergence produced the two registered incident classes this module
exists to kill:

  * tourism (2026-11-25): a hotspot-accepted placement had one crossing in
    the router's float accounting that vanished under delivery rounding;
    the dual-caliber reconciliation honestly refused the certificate
    (theory 1 vs delivered 0).  The acceptance decision was measured on a
    geometry that was never delivered.
  * 0.04px (anchor gate): the delivered route endpoint sits ~0.04px off the
    raw anchor it was rounded from; measuring the 20° anchor gate at the
    rounded point vs the raw anchor flipped a 20.00° arrival to 19.999°
    (check.py gate 4 now pins the delivered anchor; this module makes the
    whole class unrepresentable instead).

Contract (all of it is EXPLAINABLE-diff discipline, not new math):

  q(v)      THE coordinate quantizer: round(v, 1) with -0.0 normalized to
            +0.0 (negative zero never occurs in the corpus -- measured
            0/30 -- and json would serialize it as "-0.0").  Every
            delivered coordinate passes through exactly this function; no
            consumer re-rolls its own rounding.
  anchors   The delivered anchor IS the delivered route endpoint:
            anchor_a == points[0], anchor_b == points[-1].  The raw router
            anchor is a routing-stage artifact and is not part of the
            delivered geometry.
  accounting  Accept/reject-relevant crossing counts are recounted on
            delivered coordinates (quantize-then-measure, roadmap §3
            three-tier contract: only the delivered canvas has verdict
            authority).  The search-time float counts stay float -- only
            the accounting boundary quantizes.

DeliveredGeometry.from_layout(v4) is a pure view over an already-delivered
dict: reading it is byte-neutral and idempotent.  Engine write-side wiring
(assembly emitting anchors through q, final_crossing_pairs recounting on
delivered points) lands through the corpus gate so every byte shift is
measured and explained.
"""
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

DECIMALS = 1   # delivered coordinate precision (0.1px), matches the assembly


def q(v):
    """THE coordinate quantizer: round(v, DECIMALS), float -0.0 normalized
    away, INT INPUTS STAY INT.

    Byte-compat rule: the delivered file previously wrote the inline
    ``round(px, 1)``, which preserves int-ness (a grid-snapped corner at
    1152 serializes as "1152", not "1152.0" -- measured byte diff on 6/23
    corpus graphs when the first q() draft forced float(v)).  Half-way
    behavior is the float-floor fact of round(v, 1) (banker's rounding
    over the binary representation, e.g. round(0.05, 1) == 0.1 but
    round(0.15, 1) == 0.1 only because 0.15 is stored as 0.1499999...;
    round(0.25, 1) == 0.2 exactly).  The point of the single function is
    that these facts are decided HERE once, not re-derived at each call
    site.
    """
    r = round(v, DECIMALS)
    if r == 0 and isinstance(r, float):
        r = 0.0            # float -0.0 -> +0.0 (serialize as "0.0"; int 0 stays int)
    return r


def qpt(p) -> Tuple[float, float]:
    """Quantize one (x, y) point."""
    return (q(p[0]), q(p[1]))


@dataclass(frozen=True)
class DeliveredNode:
    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class DeliveredEdge:
    a: str
    b: str
    polarity: str
    kind: str
    points: Tuple[Tuple[float, float], ...]
    ctrl: Optional[Tuple[float, float]]
    via: Tuple[Tuple[float, float], ...]
    path_d: Optional[str]
    arrow: Tuple[float, float]
    # delivered anchors == delivered route endpoints (see module contract)
    anchor_a: Tuple[float, float]
    anchor_b: Tuple[float, float]


@dataclass(frozen=True)
class DeliveredGeometry:
    """The delivered canvas: the only geometry acceptance may measure."""
    nodes: Dict[str, DeliveredNode]
    edges: Tuple[DeliveredEdge, ...]
    viewBox: Tuple[int, int, int, int]
    card_h: float

    @classmethod
    def from_layout(cls, v4: dict) -> "DeliveredGeometry":
        """Pure view over a delivered v4 layout dict (idempotent, byte-neutral).

        Anchors are re-formed to the contract (== delivered endpoints); the
        dict's own anchor values are raw router floats and are deliberately
        not read (that divergence is the 0.04px incident).
        """
        nodes = {}
        card_h = v4.get("meta", {}).get("cardH", 44)
        for v, p in v4["nodes"].items():
            nodes[v] = DeliveredNode(x=q(p["x"]), y=q(p["y"]),
                                     w=q(p.get("w", 140)), h=q(card_h))
        edges = []
        for e in v4["edges"]:
            r = e["route"]
            pts = tuple(qpt(p) for p in r["points"])
            ctrl = qpt(r["ctrl"]) if r.get("ctrl") is not None else None
            via = tuple(qpt(p) for p in (r.get("via") or ()))
            anc = e.get("anchors") or {}
            edges.append(DeliveredEdge(
                a=e["a"], b=e["b"],
                polarity=e.get("polarity", "+"),
                kind=r.get("kind", "straight"),
                points=pts,
                ctrl=ctrl,
                via=via,
                path_d=r.get("path_d"),
                arrow=qpt(e["arrow"]) if e.get("arrow") is not None
                else pts[-1],
                # contract: delivered anchor == delivered route endpoint
                anchor_a=pts[0],
                anchor_b=pts[-1]))
        vb = tuple(v4["viewBox"])
        return cls(nodes=nodes, edges=tuple(edges), viewBox=vb,
                   card_h=card_h)


def count_crossing_pairs(edge_pts) -> int:
    """Router-theory crossing pairs ON THE GIVEN geometry (strict
    seg_cross, shared-endpoint pairs exempt -- the shared caliber of
    routing.final_crossing_pairs and certificate_auto item 1).

    edge_pts: iterable of (a, b, points) with points the delivered
    polyline.  Feeding it DeliveredGeometry edges is the quantize-then-
    measure accounting boundary: the number stored as router_cross_pairs
    and the number the certificate recounts become the same by
    construction, so the tourism refusal class (float-only crossing
    disappearing under rounding) cannot fire on pure rounding artifacts.
    """
    items = list(edge_pts)
    total = 0
    from .routing import seg_cross   # lazy: routing imports delivered.q at
    # module level (M2-A.2) -- the dependency points one way only at load
    # time, and the crossing predicate is routing's shared implementation.
    for i in range(len(items)):
        ai, bi, pi = items[i]
        for j in range(i + 1, len(items)):
            aj, bj, pj = items[j]
            if ai in (aj, bj) or bi in (aj, bj):
                continue
            hit = False
            for s1 in zip(pi[:-1], pi[1:]):
                for s2 in zip(pj[:-1], pj[1:]):
                    if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                        hit = True
                        break
                if hit:
                    break
            if hit:
                total += 1
    return total


def tangent_angle_deg(node: DeliveredNode, anchor, dep) -> float:
    """Angle (degrees) between the departure direction at an anchor and the
    tangent of the owning box border -- the shared measure of the
    certificate's anchors_smooth gate and check.py gate 4 (same math they
    run; pulled here so the anchor-coordinate contract has one reader).

    `dep` is the UNIT departure vector (same signature contract as
    metrics._anchor_tangent_angle, so the wiring is a drop-in swap).
    """
    import math
    cx, cy = node.x, node.y
    hw, hh = node.w / 2, node.h / 2
    on_x_border = abs(abs(anchor[0] - cx) - hw) <= abs(abs(anchor[1] - cy) - hh)
    tx, ty = (0.0, 1.0) if on_x_border else (1.0, 0.0)
    c = abs(dep[0] * tx + dep[1] * ty)
    return math.degrees(math.acos(max(0.0, min(1.0, c))))
