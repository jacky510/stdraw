# -*- coding: utf-8 -*-
"""Anchor language T1 -- the manual mode's default anchor derivation
(engine card 2026-12-05, jacky ruling: 固化手动模式默认行为; rules
distilled from the three interaction rounds, see
docs/stdraw20-handoff-dense-levers.md §锚位设计语言; the corner/gold
mapping ports w0/tools/credit_pipeline.py).

Rules (default derivation; a manual-JSON edge with ANY explicit anchor
stays exactly as exported -- user choices win at edge granularity, and
partial specs keep the engine's nearest-anchor caliber for the
unspecified sibling end):

  R1  same row / same column -> face midpoints (s/n for V, e/w for H).
      Midpoints are forced even on multi-line frames: rule 1 outranks the
      avoid-midpoint habit (jacky's interaction ruling, handoff rule 1).

  R2  diagonal -> corner-to-corner, the corners FACING each other along
      the travel quadrant.  Covers the ±1±1 hops and the accepted long
      shallow diagonals (groundwater v12's four corner pairs; credit's
      capital/risk->credit at ~17° incidence, empirically compliant).

  R3  (per-end gate fallback) when a corner end fails the anchor-angle
      gate at delivered precision (>= ANCHOR_MIN_DEG = 20°, the
      certificate caliber: corner anchors measure against the vertical
      border face, metrics._anchor_tangent_angle) the edge falls back to
      the travel-direction-perpendicular face's golden points, biased
      toward the target row/column (credit_pipeline.face_id mapping).
      Golden points pass exactly where corners fail: a steep line that
      is near-parallel to the corner's vertical face reads >= 20° on the
      horizontal face of the s/n golden points.

  R4  frame line-count midpoint habits (2-line frame double midpoint,
      >=3-line frame avoid midpoints) are OVERRIDE territory in this
      version: the accepted final corpus exercises them only through
      jacky's explicit choices (the invest "0.5列" frame's midpoint
      arrivals, handoff rule 4's exception clause "以 jacky 交互层最终
      选择为准"), which win via the manual JSON.

  R5  symmetry-axis choices are position edits (editor / structure
      annotation), not anchor derivations -- out of scope here.

The dense-mode trap (handoff 密图模式陷阱): un-pinned endpoints get moved
by the dense anchor_snap probe.  Language-derived anchors join the T1
frozen set exactly like explicit ones (same ua_ends machinery), so an
interaction-pipeline layout is fully pinned even with no explicit
anchors -- 全边 T1 钉死 becomes the pipeline's default, not a hand
discipline.  The feature is scoped to that pipeline (solve-grid / grid
form / explicit opt-in): a plain x,y --from-layout replay may carry
auto-delivered positions under the round-trip contract, where router
anchors must stay router anchors -- AutoConfig.manual_anchor_language
defaults False.

Pure module: imports anchors (the 16-point set) and reuses the
certificate's angle caliber from metrics; consumed by layout_auto's
manual path.  Deterministic: same input, same output.
"""
import math

from .routing import ANCHOR_MIN_DEG

# Acceptance guard for the language's own gate check: a candidate ON the
# gate boundary is rejected (same lesson as layout_auto.MANUAL_ARC_GUARD --
# float noise must not deliver a <20° arrival as "compliant").
ANGLE_GUARD = 0.05


def _quadrant_corners(dc, dr):
    """Corner-to-corner pair facing each other along the travel quadrant:
    returns (src_id, dst_id)."""
    if dc > 0 and dr < 0:
        return 'ne', 'sw'
    if dc > 0 and dr > 0:
        return 'se', 'nw'
    if dc < 0 and dr < 0:
        return 'nw', 'se'
    return 'sw', 'ne'


def _gold_pair(dc, dr):
    """Travel-direction-perpendicular face's golden points, biased toward
    the target row/column (credit_pipeline.face_id, ported verbatim)."""
    if abs(dc) > abs(dr):                     # shallow: vertical faces (e/w)
        if dc > 0:
            return ('e-g2', 'w-g1') if dr > 0 else ('e-g1', 'w-g2')
        return ('w-g1', 'e-g2') if dr > 0 else ('w-g2', 'e-g1')
    if dr > 0:                                # steep: horizontal faces (s/n)
        return ('s-g1', 'n-g2') if dc > 0 else ('s-g2', 'n-g1')
    return ('n-g2', 's-g1') if dc > 0 else ('n-g1', 's-g2')


def _hv_pair(dc, dr):
    """Face midpoints for same-row / same-column lines (R1)."""
    if dc == 0:
        return ('s', 'n') if dr > 0 else ('n', 's')
    return ('e', 'w') if dc > 0 else ('w', 'e')


def _angle_ok(node, ax, ay, dx, dy):
    """Delivered-precision arrival-angle gate at a corner anchor.

    Mirrors metrics._anchor_tangent_angle exactly (the certificate
    caliber): corner anchors sit inset 3px on both faces, so the border
    tangent is the VERTICAL face (abs() ties compare with <=, the same
    convention metrics uses).  (dx, dy) is the chord direction; the abs()
    in the caliber makes it sign-agnostic.  Returns True when the anchor
    reads >= ANCHOR_MIN_DEG + ANGLE_GUARD."""
    from .metrics import _anchor_tangent_angle
    n = math.hypot(dx, dy)
    if n < 1e-9:
        return False
    ang = _anchor_tangent_angle({"x": node[0], "y": node[1],
                                 "w": node[2], "h": node[3]},
                                [ax, ay], (dx / n, dy / n))
    return ang >= ANCHOR_MIN_DEG + ANGLE_GUARD


def derive_edge_anchors(a, b, pa, pb):
    """The language for ONE edge.

    pa/pb: (cx, cy, w, h) of both frames (delivered coordinates).
    Returns {"src": aid, "dst": aid} (both ends always present -- the
    caller merges per end over explicit anchors)."""
    dc = pb[0] - pa[0]
    dr = pb[1] - pa[1]
    if abs(dc) < 0.5 and abs(dr) < 0.5:
        return None                      # coincident frames: router's problem
    if abs(dc) < 0.5 or abs(dr) < 0.5:
        src, dst = _hv_pair(dc, dr)      # R1: forced face midpoints
        return {"src": src, "dst": dst}
    src, dst = _quadrant_corners(dc, dr)  # R2: corner-to-corner
    # R3 gate: measure both corner ends at delivered precision
    sax, say = _corner_xy(pa, src)
    dax, day = _corner_xy(pb, dst)
    if (_angle_ok(pa, sax, say, dc, dr) and
            _angle_ok(pb, dax, day, -dc, -dr)):
        return {"src": src, "dst": dst}
    src, dst = _gold_pair(dc, dr)         # R3 fallback: perpendicular gold
    return {"src": src, "dst": dst}


def _corner_xy(node, aid):
    """A corner anchor's (x, y) on the inset rectangle."""
    inset = 3.0
    a = node[2] / 2.0 - inset
    b = node[3] / 2.0 - inset
    x = node[0] + (a if 'e' in aid else -a)
    y = node[1] + (b if 's' in aid else -b)
    return x, y


def merge_language_anchors(manual_anchors, edges, nodes_px, skip=()):
    """Merge language-derived anchors under the explicit ones (per EDGE).

    manual_anchors: {(a,b): {"src": .., "dst": ..}} from
    layout_auto._manual_anchors (user T1 designations).  An edge the
    user touched stays EXACTLY as exported -- any explicit anchor entry,
    or an entry in `skip` (the edge's style/waypoint keys: a shaped edge
    is a user-shaped edge, its ends belong to the export), keeps the
    engine's own calibers (nearest-anchor sibling / style replay), so
    archived partial specs replay byte-for-byte.  The language derives
    only for edges with NO customization at all -- the untouched lines,
    which are the dense-trap exposure (un-pinned endpoints the
    anchor_snap probe may move).

    Returns (merged {(a,b): {..}}, source {(a,b): "user"|"language"})."""
    merged = {}
    source = {}
    for (a, b) in edges:
        explicit = manual_anchors.get((a, b))
        if explicit or (a, b) in skip:
            if explicit:
                merged[(a, b)] = dict(explicit)
                source[(a, b)] = "user"
            continue
        derived = derive_edge_anchors(a, b, nodes_px[a], nodes_px[b])
        if derived:
            merged[(a, b)] = derived
            source[(a, b)] = "language"
    return merged, source
