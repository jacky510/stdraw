# -*- coding: utf-8 -*-
"""Quality certificate (this project's moat) — placement metrics + honest grading.

All verification runs on the **delivered coordinates** (the rounded/exported
copy); this is discipline, not an optimization option.
Metric implementations: seg_cross / Liang-Barsky seg_hits_rect / rect_gap /
row alignment rate.
Plus the first-priority placement metric: spacing coefficient of variation (CV).

Honest grading (never masquerade as a finished product), v2-hardgates caliber:
  best = all placement hard gates pass + 0 line crossings
  uncertified = everything else (stated honestly, never downgraded to fake it)
  (the retired v1-legacy caliber and its `second` branch were removed by
   owner ruling, 2026-11-24)
"""
import json
import math
from typing import Dict, List, Optional

from . import __version__ as _PKG_VERSION
from .gates import LENS_BULGE_MIN, arc_bulge
from .anchors import rounded_tip as _rounded_tip
# mutual-pair wedge tolerance (placement-balance acceptance band: wedge 0;
# the corpus fixture measures chord tilt diff <= 1 deg as wedge-free)
MUTUAL_WEDGE_DEG = 1.0
from .themes import DEFAULT_STATIC_THEME as _CERT_THEME, get as _cert_theme_get
from .repair import certificate_repair_hints, hints_block
from .anchor_designations import designations_block as _designations_block

EPS = 1e-9
ROW_EPS = 4          # visual same-row test: y difference <= 4px counts as one row
INFLATE = 4          # card-piercing caliber: card box outward inflation px
                     # (a softened substitute for the 16px inflation caliber)


def seg_cross(p1, p2, p3, p4):
    """Strict intersection test (incl. collinear overlap; endpoint touch excluded)."""
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) < EPS else (1 if v > 0 else -1)
    d1, d2 = orient(p3, p4, p1), orient(p3, p4, p2)
    d3, d4 = orient(p1, p2, p3), orient(p1, p2, p4)
    if d1 != d2 and d3 != d4 and d1 != 0 and d3 != 0:
        return True
    if d1 == 0 and d2 == 0 and d3 == 0 and d4 == 0:
        def on(a, b, c):
            return (min(a[0], b[0]) - EPS <= c[0] <= max(a[0], b[0]) + EPS and
                    min(a[1], b[1]) - EPS <= c[1] <= max(a[1], b[1]) + EPS)
        if on(p3, p4, p1) or on(p3, p4, p2) or on(p1, p2, p3) or on(p1, p2, p4):
            near = [q for q in (p3, p4) for p in (p1, p2)
                    if abs(q[0] - p[0]) < EPS and abs(q[1] - p[1]) < EPS]
            if len(near) >= 1:
                return False
            return True
    return False


def seg_hits_rect(x1, y1, x2, y2, cx, cy, hw, hh):
    """Liang-Barsky: whether a segment crosses a rectangle (positive-length
    entry counts; merely touching the border does not)."""
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - (cx - hw)), (dx, (cx + hw) - x1),
                 (-dy, y1 - (cy - hh)), (dy, (cy + hh) - y1)):
        if abs(p) < EPS:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t1 - t0 > EPS


def rect_gap(x1, y1, w1, h1, x2, y2, w2, h2):
    """Rectangular gap between two cards (hypot of components; 0 when overlapping)."""
    dx = abs(x1 - x2) - (w1 + w2) / 2
    dy = abs(y1 - y2) - (h1 + h2) / 2
    return math.hypot(max(dx, 0.0), max(dy, 0.0))


def scene_from_grid(nodes: dict, edges: list, card_h: int) -> dict:
    """Center-coordinate graph (viewer grid/ring forms) -> generic scene
    (segments = center-to-center lines)."""
    segs = {}
    for i, e in enumerate(edges):
        a, b = nodes[e["a"]], nodes[e["b"]]
        segs[i] = ((a["x"], a["y"]), (b["x"], b["y"]))
    return {"nodes": {v: dict(p, h=card_h) for v, p in nodes.items()},
            "edges": edges, "segments": segs}


def _interpolate(si, sj):
    """Approximate intersection coordinates of two segments (generic for
    vertical/straight lines: solve the two line equations)."""
    (x1, y1), (x2, y2) = si
    (x3, y3), (x4, y4) = sj
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < EPS:
        return [round(si[1][0]), round(si[1][1])]
    px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
    py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
    return [round(px), round(py)]


# ═══ (2) 2026-11-05 six-point rework: auto recipe v2 certificate (new hard gates) ═══
# (the retired v1-legacy ortho certificate() was removed by owner ruling,
# 2026-11-24; auto goes through certificate_auto.)

from .routing import (sample_polyline, dist_point_rect, seg_cross as _rc_seg_cross,
                      min_pair_dist,
                      PRESS_MARGIN, ANCHOR_MIN_DEG, CLEARANCE,
                      DENSE_ANCHOR_MIN_DEG, DENSE_GRID_STEP,
                      span_one_way_segs, COINCIDE_THR, COINCIDE_SPAN,
                      LENS_PAIR_MIN_SEP, lens_tilt_max_deg,
                      ARRIVAL_TARGET_DEG, LENS_PAIR_ANCHORS, LENS_SIDE_VEC)
from .anchors import standard_anchors as _std_anchors


def scene_from_auto(v4: dict) -> dict:
    """Auto layout JSON -> v2 scene (polyline/arc discretized sampling + anchors)."""
    nodes = {}
    ch = v4["meta"].get("cardH", 44)
    for v, p in v4["nodes"].items():
        nodes[v] = {"x": p["x"], "y": p["y"], "w": p.get("w", 140), "h": ch}
    edges, polylines, anchors, ctrls = [], {}, {}, {}
    rail_form, rail_polys = {}, {}
    vg_corners = {}
    designated = set()
    for i, e in enumerate(v4["edges"]):
        edges.append({"a": e["a"], "b": e["b"]})
        polylines[i] = [tuple(p) for p in e["route"]["points"]]
        anchors[i] = e["anchors"]
        if e["route"].get("ctrl") is not None:
            ctrls[i] = tuple(e["route"]["ctrl"])
        # user-designated anchors (DSL @anchors / --from-layout): the ends
        # the user picked stay honestly deliverable -- the corner-hit
        # criterion (gate blind spot A1) exempts them
        _ua = e.get("anchor_ids") or {}
        if _ua.get("src"):
            designated.add((i, "a"))
        if _ua.get("dst"):
            designated.add((i, "b"))
        # table 1.2 rail: the lens contract does not apply to an axis mutual
        # pair delivered as two parallel straight lines -- the certificate
        # needs the form and the drawn polylines to account for it
        if e["route"].get("lens_form"):
            rail_form[i] = e["route"]["lens_form"]
        if e["route"].get("rail"):
            rail_polys[i] = [tuple(q) for q in e["route"]["rail"]]
        # vg raw corners (the fillet family's true segment boundaries --
        # the dense points cannot carry the final-approach exemption)
        if (e["route"].get("kind") == "vg"
                and len(e["route"].get("via") or ()) >= 3):
            vg_corners[i] = [tuple(q) for q in e["route"]["via"]]
    return {"nodes": nodes, "edges": edges, "polylines": polylines,
            "anchors": anchors,
            "rail_form": rail_form, "rail_polys": rail_polys,
            # user-designated anchor ends (i, "a"/"b") -- corner-hit exempt
            "designated": designated,
            # Q-arc control points by edge index (lens closed-ring bulge
            # accounting; absent on non-arc routes)
            "ctrls": ctrls,
            # vg raw corners by edge index (fillet family; the endpoint-box
            # body-clearance caliber derives its segments from these, not
            # from the dense geometry)
            "vg_corners": vg_corners,
            "router_pairs": v4["meta"].get("router_cross_pairs"),
            # ref-scrubbed finalize: dense-snap deferral pass-through (None on
            # normal graphs) -- certificate_auto annotates anchors_standard.
            "anchor_snap_deferred": v4["meta"].get("anchor_snap_deferred"),
            # closed-ring rebuild record for mutual pairs on non-lens engines
            # (Router.mutual_lens_construct; absent without a mutual pair)
            "mutual_lens": v4["meta"].get("mutual_lens"),
            # planarization degrade ladder pass-through (L1 witness-marked
            # caliber / L2 honest downgrade record; None/absent on L0)
            "planarization": v4["meta"].get("planarization"),
            # dense-mode audit meta pass-through (absent on non-dense
            # graphs; certificate annotates it, face unchanged)
            "dense_mode": v4["meta"].get("dense_mode"),
            # reverse-form gate pass-through (absent unless a structural
            # form was detected but abandoned; certificate degrades it)
            "form_fallback": v4["meta"].get("form_fallback"),
            # edge placement rules v1 pass-through (certificate records it)
            "edge_rules": v4["meta"].get("edge_rules"),
            # loop-direction arc default pass-through (absent when no
            # loop-member line is in scope)
            "loop_arcs": v4["meta"].get("loop_arcs"),
            "line_style": v4["meta"].get("line_style", "straight"),
            "deg0": set(v4["meta"].get("deg0", [])),
            # ring placement caliber: certificate picks metrics per placement mode
            "placement": v4["meta"].get("placement"),
            "ring_nodes": (v4["meta"].get("ring") or {}).get("nodes"),
            # radial (hub-centered spokes) certificate caliber
            "radial": v4["meta"].get("radial"),
            # column-chain / symmetric placement calibers
            "column_spine": (v4["meta"].get("column") or {}).get("spine"),
            "symmetry": v4["meta"].get("symmetry"),
            # spine-wing mode certificate caliber
            "spine_wing": v4["meta"].get("spine_wing"),
            # comb-bilateral mode certificate caliber (v0.7.7)
            "comb": v4["meta"].get("comb"),
            # lens-chain mode certificate caliber (pure 2-cycle figures)
            "lens": v4["meta"].get("lens"),
            # family-rule mode certificate calibers (v4 rule table):
            # flow-grid chain/branch + axial-web axis/mirror + the rule row
            "flow_grid": v4["meta"].get("flow_grid"),
            "axial_web": v4["meta"].get("axial_web"),
            "family_rule": v4["meta"].get("family_rule"),
            # ref-scrubbed: deterministic mode-decision audit trail (which rule
            # hit, why, trial gate, legacy band exemption)
            "mode_decision_trace": v4["meta"].get("mode_decision_trace"),
            # @anchors designation accounting pass-through (0.10.1): the
            # engine verdict per declared edge rides layout.json meta
            "anchor_designations": v4["meta"].get("anchor_designations"),
            # @bow delivered-status accounting pass-through (user bow
            # override layer, docs/adr/ADR-0021; absent without requests):
            # the bow_delivered gate re-measures every applied claim on
            # the delivered sampled points (never trusts the request)
            "bow_requests": v4["meta"].get("bow_requests"),
            # delivered edges[].anchor_ids of layout.json (per edge, None
            # absent): the certificate re-checks every "applied" @anchors
            # claim against them (never trusts the engine verdict alone)
            "anchor_ids": [e.get("anchor_ids") for e in v4["edges"]],
            # T1: --from-layout provenance (anchor source auto vs user) --
            # present only on the manual path; the auto path carries None
            # (scene-level pass-through, output bytes unchanged).
            "from_layout": v4["meta"].get("from_layout"),
            # line-kind statistics (arc > straight > polyline hierarchy report)
            "line_kinds": [e["route"].get("kind") for e in v4["edges"]],
            # delivered arrowhead poses (edge.arrow / edge.arrow_angle):
            # the certificate re-verifies each pose against the route's
            # midpoint (owner rule 2026-12-06, report item below); legacy
            # layouts without arrow_angle keep their bytes (absent row)
            "arrow_poses": [(e.get("arrow"), e.get("arrow_angle"))
                            for e in v4["edges"]],
            # annotation pass-through: the corner legend rect shipped in
            # layout.json (re-verified in certificate_auto; always present),
            # the canvas it must sit inside, and the indices of the @delay
            # links (mark geometry is re-verified)
            "legend": (v4.get("annotations") or {}).get("legend"),
            # .get: caller-built minimal scenes (unit fixtures) carry no
            # canvas; the legend gate reads it only when a rect exists.
            "viewBox": v4.get("viewBox"),
            "delay_edges": [i for i, e in enumerate(v4["edges"]) if e.get("delay")],
            }


def _anchor_tangent_angle(node, anchor, direction):
    """Angle (degrees) between the route direction at an anchor and the tangent
    of the owning box border. Direction is the unit vector leaving the anchor."""
    cx, cy, hw, hh = node["x"], node["y"], node["w"] / 2, node["h"] / 2
    on_x_border = abs(abs(anchor[0] - cx) - hw) <= abs(abs(anchor[1] - cy) - hh)
    tx, ty = (0.0, 1.0) if on_x_border else (1.0, 0.0)
    c = abs(direction[0] * tx + direction[1] * ty)
    return math.degrees(math.acos(max(0.0, min(1.0, c))))


# ── Line-line visual coincidence (machine-checkable detection) ─────────────
# Caliber constants (COINCIDE_THR=1.0 within-1px adherence / COINCIDE_SPAN=8.0
# over-8px counts as coincident, endpoint-meeting exempted) live in
# routing.py — routing penalty and certificate must share one source.

def _coincidence_span(sa, sb, step, thr=COINCIDE_THR):
    """Length (px) over which two sampled polylines run in parallel within
    <thr distance (max of both directions; deterministic).

    Both directions delegate to routing.span_one_way_segs (same source as the
    routing re-routing caliber; a copy would drift). The momentary adherence
    at endpoint anchors is only ~1-2px and never crosses the 8px span gate;
    true coincidence (long-span parallel adherence) is captured stably by
    either direction.
    """
    return max(span_one_way_segs(sa, list(zip(sb[:-1], sb[1:])), step, thr),
               span_one_way_segs(sb, list(zip(sa[:-1], sa[1:])), step, thr))


def _bbox_gap(pa, pb):
    """Gap between the bounding boxes of two polylines (0 = intersect/overlap)."""
    ax0 = min(p[0] for p in pa); ax1 = max(p[0] for p in pa)
    ay0 = min(p[1] for p in pa); ay1 = max(p[1] for p in pa)
    bx0 = min(p[0] for p in pb); bx1 = max(p[0] for p in pb)
    by0 = min(p[1] for p in pb); by1 = max(p[1] for p in pb)
    return max(0.0, max(bx0 - ax1, ax0 - bx1, by0 - ay1, ay0 - by1))


def _witness_match(xpts, wit_pts, radius=4.0):
    """Bijective nearest-match of geometric crossing points to witness
    marker points (L1 crossings_witnessed caliber, contract section
    4.6).  Both lists carry [x, y] int-rounded coordinates."""
    import math as _m
    if len(xpts) != len(wit_pts) or not wit_pts:
        return False
    remaining = list(range(len(wit_pts)))
    for p in xpts:
        if p is None:
            return False
        best, bi = None, None
        for ri in remaining:
            q = wit_pts[ri]
            d = _m.hypot(p[0] - q[0], p[1] - q[1])
            if best is None or d < best:
                best, bi = d, ri
        if best is None or best > radius:
            return False
        remaining.remove(bi)
    return True




def _cert_crossing_scan(edges, polys, plz_l1):
    """Pairwise polyline crossing scan (strict, shared-endpoint exempt).
    Pure move from certificate_auto."""
    crossings = []
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            ei, ej = edges[i], edges[j]
            if ei["a"] in (ej["a"], ej["b"]) or ei["b"] in (ej["a"], ej["b"]):
                continue
            for s1 in zip(polys[i][:-1], polys[i][1:]):
                for s2 in zip(polys[j][:-1], polys[j][1:]):
                    if _rc_seg_cross(s1[0], s1[1], s2[0], s2[1]):
                        crossings.append({
                            "edges": [f"{ei['a']}->{ei['b']}",
                                      f"{ej['a']}->{ej['b']}"],
                            # L1 witness caliber only: the crossing point
                            # coordinates for the witness-match check
                            # (L0 scenes keep the old dict bytes)
                            **({"point": _interpolate(s1, s2)}
                               if plz_l1 else {}),
                        })
                        break
                else:
                    continue
                break

    # 1a. Visual crossings (reported metric, NOT a hard gate): pairwise
    # polyline intersection over ALL delivered edge pairs, INCLUDING pairs
    # sharing an endpoint (fan pairs). The graph-theory caliber above exempts
    # shared-endpoint pairs, which misses fan lines visibly crossing mid-air
    # under the same box (ref-scrubbed blind spot: classic-cld showed an X under
    # the adopter box while crossings=0). Repo principle: honest grading —
    # never masquerade as zero crossings. Strict seg_cross already excludes
    # mere endpoint touch, so edges that only meet at their anchors add
    # nothing here; only real mid-air intersections count.
    return crossings


def _cert_visual_crossing_scan(edges, polys):
    """All-edge-pair visual crossing scan (incl. fan pairs).
    Pure move from certificate_auto."""
    visual_crossings = []
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            ei, ej = edges[i], edges[j]
            shared = ({ei["a"], ei["b"]} & {ej["a"], ej["b"]})
            hit = None
            for s1 in zip(polys[i][:-1], polys[i][1:]):
                for s2 in zip(polys[j][:-1], polys[j][1:]):
                    if _rc_seg_cross(s1[0], s1[1], s2[0], s2[1]):
                        hit = (s1, s2)
                        break
                else:
                    continue
                break
            if hit is not None:
                visual_crossings.append({
                    "edges": [f"{ei['a']}->{ei['b']}",
                              f"{ej['a']}->{ej['b']}"],
                    "at": _interpolate(hit[0], hit[1]),
                    "fan_pair": bool(shared)})

    # 1b. Mutual-pair separation (F1): minimum two-line distance for
    # bidirectional edge pairs (counted per "edge pair"; None when no mutual pair)
    return visual_crossings


def _cert_mutual_scan(scene, edges, polys, nodes):
    """Mutual-pair separation info + closed-ring accounting rows.
    Pure move from certificate_auto."""
    pair_infos = []
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            ei, ej = edges[i], edges[j]
            if (ei["a"], ei["b"]) != (ej["b"], ej["a"]):
                continue
            md = min_pair_dist(sample_polyline(polys[i]), sample_polyline(polys[j]))
            pair_infos.append({"pair": [f"{ei['a']}<->{ei['b']}",
                                        round(md, 1) if md is not None else None]})
    mutual_min_sep = (min(p["pair"][1] for p in pair_infos if p["pair"][1] is not None)
                      if any(p["pair"][1] is not None for p in pair_infos) else None)

    # 1b'. Closed-ring contract for mutual pairs on non-lens engines (B2/B4):
    # the delivery pass (Router.mutual_lens_construct) rebuilds each mutual
    # pair as the lens-chain double arc and reports the delivered status per
    # pair (meta.mutual_lens).  The gate re-reads the DELIVERED geometry --
    # a pair is closed only when both lines are Q arcs bowing
    # >= LENS_BULGE_MIN to opposite sides of the chord and staying
    # >= LENS_PAIR_MIN_SEP apart -- and accepts an exemption only for an
    # accounted reason: chord tilt beyond lens_tilt_max_deg (re-measured
    # from the node centres here), a user-frozen route or designated
    # anchors.  The arrow-normal channel's own closed form (a slim lens:
    # both arcs on opposite sides, >= LENS_PAIR_MIN_SEP apart, every arrow
    # within ARRIVAL_TARGET_DEG of its border normal -- re-measured here
    # from the delivered ctrl) counts as closed too.  No report (no mutual
    # pair, or the lens engine whose lenses are constructed before routing)
    # -> the gate holds trivially.
    _ct = scene.get("ctrls") or {}
    _ml_rows = (scene.get("mutual_lens") or {}).get("pairs") or []
    mutual_closed_rows, mutual_exempt_rows, mutual_open_rows = [], [], []

    def _arrival_dev(v, p, ctrl):
        cx, cy = nodes[v]["x"], nodes[v]["y"]
        hw, hh = nodes[v]["w"] / 2.0, nodes[v]["h"] / 2.0
        on_x = abs(abs(p[0] - cx) - hw) <= abs(abs(p[1] - cy) - hh)
        nx, ny = ((1.0, 0.0) if p[0] > cx else (-1.0, 0.0)) if on_x \
            else ((0.0, 1.0) if p[1] > cy else (0.0, -1.0))
        tx, ty = p[0] - ctrl[0], p[1] - ctrl[1]
        n = math.hypot(tx, ty)
        if n < 1e-9:
            return 180.0
        c = abs(tx * nx + ty * ny) / n
        return math.degrees(math.acos(max(0.0, min(1.0, c))))
    for _row in _ml_rows:
        _A, _B = _row.get("pair", [None, None])
        _ia = next((k for k, e in enumerate(edges)
                    if (e["a"], e["b"]) == (_A, _B)), None)
        _ib = next((k for k, e in enumerate(edges)
                    if (e["a"], e["b"]) == (_B, _A)), None)
        _st = _row.get("status")
        # table 1.2: a mutual pair on the figure's axis is delivered as a rail
        # (two parallel straight lines).  It is closed by construction, so it
        # is accounted as closed with its own variant instead of failing the
        # lens bulge test it was never asked to meet.
        _rf = scene.get("rail_form") or {}
        _rp = scene.get("rail_polys") or {}
        if (_ia is not None and _ib is not None
                and _rf.get(_ia) == "offset-pair" and _rf.get(_ib) == "offset-pair"):
            _pa = _rp.get(_ia) or polys[_ia]
            _pb = _rp.get(_ib) or polys[_ib]
            mutual_closed_rows.append({
                "pair": [_A, _B], "status": _st, "variant": "offset-pair",
                "sep": round(min_pair_dist(sample_polyline(_pa),
                                           sample_polyline(_pb)), 1)})
            continue
        if (_st in ("lens", "built", "slim") and _ia is not None and _ib is not None
                and _ct.get(_ia) is not None and _ct.get(_ib) is not None):
            _ra, _sa = arc_bulge(polys[_ia], _ct[_ia])
            _rb, _sb = arc_bulge(polys[_ib], _ct[_ib], flip=True)
            _ms = min_pair_dist(sample_polyline(polys[_ia]),
                                sample_polyline(polys[_ib]))
            _arcs = (_ra is not None and _rb is not None and _ra > 1e-9
                     and _rb > 1e-9 and _sa != 0 and _sa != _sb
                     and _ms is not None and _ms >= LENS_PAIR_MIN_SEP)
            if _arcs and _ra >= LENS_BULGE_MIN and _rb >= LENS_BULGE_MIN:
                mutual_closed_rows.append({"pair": [_A, _B], "status": _st,
                                           "variant": "lens",
                                           "sep": round(_ms, 1),
                                           "bulge": [round(_ra, 3), round(_rb, 3)]})
            elif _arcs and _st == "slim" and _A in nodes and _B in nodes:
                _dev = max(_arrival_dev(edges[_ia]["a"], polys[_ia][0], _ct[_ia]),
                           _arrival_dev(edges[_ia]["b"], polys[_ia][-1], _ct[_ia]),
                           _arrival_dev(edges[_ib]["a"], polys[_ib][0], _ct[_ib]),
                           _arrival_dev(edges[_ib]["b"], polys[_ib][-1], _ct[_ib]))
                if _dev <= ARRIVAL_TARGET_DEG + 1e-6:
                    mutual_closed_rows.append({"pair": [_A, _B], "status": _st,
                                               "variant": "slim",
                                               "sep": round(_ms, 1),
                                               "arrival_dev_deg": round(_dev, 1),
                                               "bulge": [round(_ra, 3), round(_rb, 3)]})
                else:
                    mutual_open_rows.append({"pair": [_A, _B], "status": _st,
                                             "reason": "slim lens arrival not within target",
                                             "arrival_dev_deg": round(_dev, 1)})
            else:
                mutual_open_rows.append({"pair": [_A, _B], "status": _st,
                                         "reason": "delivered lines are not a closed lens",
                                         "sep": round(_ms, 1) if _ms is not None else None})
        elif _st == "tilt" and _A in nodes and _B in nodes:
            # reproduce the engine's chord measure: the pair direction from
            # the node centres, then the facing corner-anchor chord (the
            # anchors a horizontal pair's rebuild would use -- a steep
            # corner chord cannot yield an arrival-compliant arc either).
            _dx = nodes[_B]["x"] - nodes[_A]["x"]
            _dy = nodes[_B]["y"] - nodes[_A]["y"]
            _L = max(math.hypot(_dx, _dy), 1e-9)
            _d = ("E" if _dx >= 0 else "W") if abs(_dx) >= abs(_dy) \
                else ("S" if _dy >= 0 else "N")
            _n = LENS_SIDE_VEC[_d]
            _tilt_c = math.degrees(math.acos(min(1.0, abs(_dx * _n[0] + _dy * _n[1]) / _L)))
            _anc = {}
            for _v in (_A, _B):
                _anc[_v] = {a[0]: (a[1], a[2]) for a in _std_anchors(
                    nodes[_v]["x"], nodes[_v]["y"],
                    nodes[_v]["w"] / 2.0, nodes[_v]["h"] / 2.0)}
            _tilt_k = 0.0
            for _var in ("corner", "golden"):
                for _pair in LENS_PAIR_ANCHORS.get(_var, {}).get(_d, ()):
                    _s, _e = _pair
                    _ps, _pd = _anc[_A][_s], _anc[_B][_e]
                    _k = max(math.hypot(_pd[0] - _ps[0], _pd[1] - _ps[1]), 1e-9)
                    _tilt_k = max(_tilt_k, math.degrees(math.acos(min(1.0, abs(
                        (_pd[0] - _ps[0]) * _n[0] + (_pd[1] - _ps[1]) * _n[1]) / _k))))
            _tilt = max(_tilt_c, _tilt_k)
            if _tilt > lens_tilt_max_deg() + 1e-6:
                mutual_exempt_rows.append({"pair": [_A, _B], "status": "tilt",
                                           "tilt_deg": round(_tilt, 1),
                                           "centre_tilt_deg": round(_tilt_c, 1)})
            else:
                mutual_open_rows.append({"pair": [_A, _B], "status": "tilt",
                                         "reason": "tilt exemption not reproducible",
                                         "tilt_deg": round(_tilt, 1)})
        elif _st in ("frozen", "designated"):
            mutual_exempt_rows.append({"pair": [_A, _B], "status": _st})
        elif _st in ("blocked", "claimed") and _row.get("reasons"):
            # the construct ran and refused every anchor variant under the
            # delivery gates (reasons listed): an honest non-lens, accounted
            # like the loop-arc fallbacks -- the gate catches pairs delivered
            # without a construct row and closed claims the geometry denies
            mutual_exempt_rows.append({"pair": [_A, _B], "status": _st,
                                       "reasons": _row.get("reasons")})
        else:
            mutual_open_rows.append({"pair": [_A, _B], "status": _st,
                                     "reasons": _row.get("reasons")})
    # owner ruling 2026-12-07 ledger: the terminal delivery-form pass
    # (Router.mutual_form_normalize) stamps delivered_form / reason / sag on
    # the meta rows; the certificate mirrors them onto its own rows so the
    # ledger and the delivery share one source (straight-rail /
    # lens-double-arc / forced-arc; arcs always carry a measured reason).
    _form_by_pair = {}
    for _row in _ml_rows:
        _p = _row.get("pair") or []
        if len(_p) == 2 and _row.get("delivered_form"):
            _form_by_pair[tuple(sorted(_p))] = _row
    for _lst in (mutual_closed_rows, mutual_exempt_rows, mutual_open_rows):
        for _r in _lst:
            _p = _r.get("pair") or []
            _src = _form_by_pair.get(tuple(sorted(_p)))
            if _src is not None:
                _r["delivered_form"] = _src.get("delivered_form")
                _r["reason"] = _src.get("reason")
                _r["sag"] = _src.get("sag")
    mutual_pairs_closed = not mutual_open_rows
    return (pair_infos, mutual_min_sep, mutual_closed_rows,
            mutual_exempt_rows, mutual_open_rows, mutual_pairs_closed,
            _ml_rows)


def _cert_coincide_scan(edges, polys, crossings, plz_l1):
    """Line-line visual coincidence scan. Pure move from certificate_auto."""
    coincide_pairs = []
    _step = 4.0
    # L1 witness caliber: a witnessed pair's thin crossing approaches
    # within 1px over a long stretch by geometry — that is the crossing,
    # not parallel adherence (L0: empty set, behavior unchanged)
    _wit_pairs = ({frozenset(c["edges"]) for c in crossings}
                  if plz_l1 else set())
    for i in range(len(edges)):
        sa = sample_polyline(polys[i])
        for j in range(i + 1, len(edges)):
            if _wit_pairs and frozenset(
                    [f"{edges[i]['a']}->{edges[i]['b']}",
                     f"{edges[j]['a']}->{edges[j]['b']}"]) in _wit_pairs:
                continue
            sb = sample_polyline(polys[j])
            if _bbox_gap(sa, sb) > COINCIDE_THR:
                continue
            span = _coincidence_span(sa, sb, _step)
            if span > COINCIDE_SPAN:
                coincide_pairs.append(
                    {"pair": [f"{edges[i]['a']}->{edges[i]['b']}",
                              f"{edges[j]['a']}->{edges[j]['b']}"],
                     "span_px": round(span, 1)})

    # 2. Box press (1px margin) + edge-box clearance + own-box endpoint compliance
    return coincide_pairs


def _cert_press_clear_scan(edges, polys, nodes, ids, anchors, dense_on,
                           dense_hub, ctrls=None, designated=None,
                           closed_edge=None, vg_corners=None,
                           lens_chain=None):
    """Box press / own-box / anchor smoothness / anchors_standard scan
    (criterion: on-border + angle达标).  Pure move from certificate_auto.

    Gate blind spots A1/A2 (owner ruling 2026-12-05):
    - corner-hit (A1): a delivered arrival tip that lands on the rounded
      corner arc of its target box (tip-to-corner-centre distance equals
      the theme card radius -- recomputed with the same rounded_tip
      projection the renderer draws with, so the measured number IS the
      drawn one) violates anchors_standard, unless that end is a
      user-designated anchor or the edge belongs to a closed-lens pair
      (the documented horizontal-lens corner design).
    - endpoint-box body clearance (A2): the >= 16px clearance caliber now
      also reads the ENDPOINT boxes -- exemption covers only the final
      approach segment (the last raw segment) plus the 6px attachment
      zone; earlier segments of a multi-segment polyline/wrap must clear
      both endpoint boxes like any other box.  Arc bodies keep the
      endpoint-box exemption (a lens / loop bow's proximity to its own
      cards is form-inherent and gated by the bulge / separation
      calibers)."""
    press, clear_details, anchor_bad = [], [], []
    anchor_standard_bad = 0          # criterion: on-border + angle-met (below)
    anchor_standard_details = []
    anchor_exemptions = []
    endpoint_body_bad = 0
    min_clear = None
    card_r = float(_cert_theme_get(_CERT_THEME)["card_radius"])
    designated = designated or set()
    # closed-pair exemption set: edge indexes of mutual pairs the closed-ring
    # accounting (run by the caller BEFORE this scan) accepted as lens /
    # slim / offset-pair -- their corner tips are the documented lens / rail
    # design, not the stabbed-corner morphology
    closed_edge = closed_edge or set()
    for i, e in enumerate(edges):
        pts = sample_polyline(polys[i])
        for v in ids:
            p = nodes[v]
            hw, hh = p["w"] / 2, p["h"] / 2
            if v in (e["a"], e["b"]):
                continue
            dmin = min(dist_point_rect(px, py, p["x"], p["y"], hw, hh)
                       for (px, py) in pts)
            dmin1 = min(dist_point_rect(px, py, p["x"], p["y"], hw + PRESS_MARGIN, hh + PRESS_MARGIN)
                        for (px, py) in pts)
            # Card-piercing counting is deduped per "edge x card": the same
            # (edge, card) pair is recorded once (a 0-margin hit is not
            # double-recorded as a 1px-margin entry)
            if dmin <= 0:
                press.append({"edge": f"{e['a']}->{e['b']}", "card": v})
            elif dmin1 <= 0:
                press.append({"edge": f"{e['a']}->{e['b']}", "card": v, "margin": 1})
            min_clear = dmin if min_clear is None else min(min_clear, dmin)
        # Own box: no other sampled point may enter the box (incl. 1px margin);
        # anchors must sit on the box border.
        # ref-scrubbed: standard anchors sit INSET 3px inside the border, so the
        # attachment zone (samples within 6px of the endpoint, before the
        # departure clears the 1px-inflated margin) is part of the attachment
        # by construction and is exempt -- the same accounting as
        # Router._own_press (anchor_snap gate).  What this gate still catches
        # is the route BODY (beyond the attachment zone) stabbing into the box.
        std_fail = {}    # end -> "off-border" | "angle" (anchors_standard criterion)
        for v, end_key in ((e["a"], "a"), (e["b"], "b")):
            p = nodes[v]
            hw, hh = p["w"] / 2, p["h"] / 2
            a0 = anchors.get(i, {}).get(end_key)
            if a0 is None or dist_point_rect(a0[0], a0[1], p["x"], p["y"], hw, hh) > 0.75:
                anchor_bad.append({"edge": f"{e['a']}->{e['b']}", "end": end_key,
                                   "why": "anchor off-border"})
                std_fail[end_key] = "off-border"
                continue
            q0, q1 = pts[0], pts[-1]
            interior = any(dist_point_rect(px, py, p["x"], p["y"], hw + PRESS_MARGIN, hh + PRESS_MARGIN) <= 0
                           for (px, py) in pts[1:-1]
                           if math.hypot(px - q0[0], py - q0[1]) > 6.0 and
                           math.hypot(px - q1[0], py - q1[1]) > 6.0)
            if interior:
                press.append({"edge": f"{e['a']}->{e['b']}", "card": v, "why": "own-box"})
        # Gate blind spot A2: endpoint-box body clearance -- MIDDLE
        # segments of a multi-segment route must clear BOTH endpoint
        # boxes (the departure and the final approach segments are the
        # attachment; their own-box proximity is governed by the general
        # clearance metric and the anchor angle gates; arcs are
        # form-exempt, see the docstring).  vg (fillet) family: the
        # segments derive from the RAW CORNERS -- the dense geometry
        # would shred the approach into fillet fragments and void the
        # exemption the caliber documents.
        _raw_i = polys[i]
        if (ctrls is None or i not in ctrls) and (vg_corners or {}).get(i):
            _corners = vg_corners[i]
            _q0, _q1 = _corners[0], _corners[-1]
            _segs = [(_corners[k], _corners[k + 1])
                     for k in range(1, len(_corners) - 2)]
        elif (ctrls is None or i not in ctrls) and len(_raw_i) >= 3:
            _q0, _q1 = _raw_i[0], _raw_i[-1]
            _segs = [(_raw_i[_k], _raw_i[_k + 1])
                     for _k in range(1, len(_raw_i) - 2)]
        else:
            _segs = []
        if _segs:
            for _sa, _sb in _segs:
                _seglen = math.hypot(_sb[0] - _sa[0], _sb[1] - _sa[1])
                _n = max(2, int(_seglen / 4.0) + 1)
                _seg_pts = [(_sa[0] + (_sb[0] - _sa[0]) * t / _n,
                             _sa[1] + (_sb[1] - _sa[1]) * t / _n)
                            for t in range(_n + 1)]
                _seg_pts = [q for q in _seg_pts
                            if math.hypot(q[0] - _q0[0], q[1] - _q0[1]) > 6.0
                            and math.hypot(q[0] - _q1[0], q[1] - _q1[1]) > 6.0]
                if not _seg_pts:
                    continue
                for v in (e["a"], e["b"]):
                    _p = nodes[v]
                    _hw, _hh = _p["w"] / 2, _p["h"] / 2
                    _dmin = min(dist_point_rect(q[0], q[1], _p["x"], _p["y"], _hw, _hh)
                                for q in _seg_pts)
                    if _dmin <= 0:
                        press.append({"edge": f"{e['a']}->{e['b']}", "card": v,
                                      "why": "endpoint-body"})
                    min_clear = (_dmin if min_clear is None
                                 else min(min_clear, _dmin))
                    if _dmin < CLEARANCE:
                        endpoint_body_bad += 1
        # Gate blind spot A1: corner-hit -- the delivered arrival tip on the
        # rounded corner arc of its target box (same rounded_tip projection
        # the renderer draws with).  User-designated ends, closed-lens pair
        # members and delivery-true lens-chain pairs are exempt -- and every
        # exemption is RECORDED (the certificate never exempts silently).
        if ctrls is not None:
            _exempt_why = None
            if (i, "b") in designated:
                _exempt_why = "user-designated"
            elif i in closed_edge:
                _exempt_why = "closed-lens-pair"
            elif i in (lens_chain or ()):
                _exempt_why = "lens-chain"
            _p = nodes[e["b"]]
            _hw, _hh = _p["w"] / 2, _p["h"] / 2
            _tip = _rounded_tip(_raw_i[-2], _raw_i[-1],
                                _p["x"], _p["y"], _hw, _hh, card_r)
            _dx, _dy = abs(_tip[0] - _p["x"]), abs(_tip[1] - _p["y"])
            _hit = (_dx > _hw - card_r and _dy > _hh - card_r
                    and dist_point_rect(_tip[0], _tip[1], _p["x"], _p["y"],
                                        _hw, _hh) <= 0.5)
            _ccx = _p["x"] + (_hw - card_r) * (1.0 if _tip[0] >= _p["x"] else -1.0)
            _ccy = _p["y"] + (_hh - card_r) * (1.0 if _tip[1] >= _p["y"] else -1.0)
            _cdist = math.hypot(_tip[0] - _ccx, _tip[1] - _ccy)
            _hit = _hit and _cdist <= card_r + 0.5
            if _exempt_why is None:
                if _hit:
                    anchor_standard_bad += 1
                    if len(anchor_standard_details) < 10:
                        anchor_standard_details.append(
                            {"edge": f"{e['a']}->{e['b']}", "end": "b",
                             "why": "corner-hit",
                             "tip": [round(_tip[0], 1), round(_tip[1], 1)],
                             "corner_center": [round(_ccx, 1), round(_ccy, 1)],
                             "dist": round(_cdist, 2)})
            elif _hit:
                anchor_exemptions.append(
                    {"edge": f"{e['a']}->{e['b']}", "end": "b",
                     "why": "corner-hit", "exempt": _exempt_why,
                     "tip": [round(_tip[0], 1), round(_tip[1], 1)],
                     "corner_center": [round(_ccx, 1), round(_ccy, 1)],
                     "dist": round(_cdist, 2)})
        # Anchor smoothness (angle recomputed independently)
        poly = polys[i]
        for end_key, p_idx, nxt_idx in (("a", 0, 1), ("b", len(poly) - 1, len(poly) - 2)):
            a0 = anchors.get(i, {}).get(end_key)
            if a0 is None:
                continue
            dx, dy = poly[nxt_idx][0] - a0[0], poly[nxt_idx][1] - a0[1]
            n = math.hypot(dx, dy)
            if n < EPS:
                anchor_bad.append({"edge": f"{e['a']}->{e['b']}", "end": end_key,
                                   "why": "zero-length departure"})
                continue
            v = e["a"] if end_key == "a" else e["b"]
            ang = _anchor_tangent_angle(nodes[v], a0, (dx / n, dy / n))
            _ang_floor = (DENSE_ANCHOR_MIN_DEG
                          if dense_on and v == dense_hub else ANCHOR_MIN_DEG)
            if ang < _ang_floor:
                anchor_bad.append({"edge": f"{e['a']}->{e['b']}", "end": end_key,
                                   "angle": round(ang, 1)})
                std_fail.setdefault(end_key, "angle")
        # anchors_standard criterion (owner approval 2026-11-26, grounded in
        # the stdraw20 manual-calibration lessons §4 / W9 evaluation; docs/adr/ADR-0018): the
        # legacy 16-set membership blocked ~80% of manually calibrated
        # figures because human g-slot endpoints sit off the 16-point set):
        # an endpoint is compliant when it sits ON its box border (<= 0.75px,
        # the same tolerance as the on-border check above) AND its
        # departure/arrival angle meets the anchor-angle floor recomputed
        # above.  The 16-set membership requirement and the dense slot-grid
        # exemption are retired -- dense hubs keep only their relaxed angle
        # floor.  No threshold loosened: both legs of the criterion are the
        # pre-existing on-border and anchors_smooth accounting.
        for end_key in ("a", "b"):
            why = std_fail.get(end_key)
            if why is None:
                continue
            anchor_standard_bad += 1
            if len(anchor_standard_details) < 10:
                a0 = anchors.get(i, {}).get(end_key)
                anchor_standard_details.append(
                    {"edge": f"{e['a']}->{e['b']}", "end": end_key, "why": why,
                     "anchor": ([round(a0[0], 1), round(a0[1], 1)]
                                if a0 is not None else None)})

    return (press, clear_details, anchor_bad, anchor_standard_bad,
            anchor_standard_details, min_clear, endpoint_body_bad,
            anchor_exemptions)


def _cert_distribution(polys, nodes, ids, ring_mode, radial_mode):
    """Average edge length / row alignment / card gap / spacing CV.
    Pure move from certificate_auto."""
    # 3. Average edge length / row alignment / card gap / CV (same caliber as v1)
    avg_len = sum(sum(math.dist(polys[i][k], polys[i][k + 1])
                      for k in range(len(polys[i]) - 1))
                  for i in polys) / len(polys) if polys else 0.0
    if ring_mode or radial_mode:
        row_rate = None          # ring/radial placement: row alignment inapplicable (caliber stated honestly)
    else:
        ysorted = sorted(p["y"] for p in nodes.values())
        aligned, i2 = 0, 0
        while i2 < len(ysorted):
            j = i2
            while j + 1 < len(ysorted) and ysorted[j + 1] - ysorted[j] <= ROW_EPS:
                j += 1
            if j > i2:
                aligned += j - i2 + 1
            i2 = j + 1
        row_rate = aligned / len(ids) if ids else 0.0
    gaps = []
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            va, vb = nodes[ids[a]], nodes[ids[b]]
            gaps.append(rect_gap(va["x"], va["y"], va["w"], va["h"],
                                 vb["x"], vb["y"], vb["w"], vb["h"]))
    min_gap = min(gaps) if gaps else 0.0
    nn = []
    for a in ids:
        dists = [math.dist((nodes[a]["x"], nodes[a]["y"]),
                           (nodes[b]["x"], nodes[b]["y"]))
                 for b in ids if b != a]
        if dists:
            nn.append(min(dists))
    mean_nn = sum(nn) / len(nn) if nn else 0.0
    cv = (math.sqrt(sum((d - mean_nn) ** 2 for d in nn) / len(nn)) / mean_nn) if nn and mean_nn else 0.0

    return avg_len, row_rate, min_gap, cv


def nn_center_cv(cen):
    """Global nearest-center-distance CV over node centers -- the
    certificate ``spacing_cv`` caliber, exposed as a single source so the
    layout-layer regularity penalty (ring family, ADR-0022 fix 3)
    measures the SAME number the certificate reports.  ``cen`` maps node
    id -> (x, y) center."""
    ids = list(cen)
    nn = []
    for a in ids:
        dists = [math.dist(cen[a], cen[b]) for b in ids if b != a]
        if dists:
            nn.append(min(dists))
    mean_nn = sum(nn) / len(nn) if nn else 0.0
    return (math.sqrt(sum((d - mean_nn) ** 2 for d in nn) / len(nn)) / mean_nn) \
        if nn and mean_nn else 0.0


def _cert_regularity(scene, nodes, ids, ring_mode, radial_mode, ring_nodes,
                     radial, column_mode, column_spine, comb_mode, comb,
                     sym_mode, bowtie_mode, spine_mode, spine_wing, symmetry):
    """Per-mode regularity calibers (pitch/snap/simple + deviation metrics).
    Pure move from certificate_auto."""
    # Regularity (simple graph <=10 nodes): uniform row pitch + 24px column
    # snap share (parking-lane nodes excluded from row pitch).
    # Ring placement: regularity caliber switches to on-ring equal spacing CV +
    # regular-polygon template fit error.
    # Column placement: uniform row pitch judged on main-chain rows (branch
    # half-row offsets excluded); column snap inapplicable.
    # Symmetric placement: regularity caliber = mirror-axis error (left/right
    # vertices equidistant to the axis + y on the same row).
    deg0 = scene.get("deg0", set())
    ring_spacing_cv = None
    ring_template_dev = None
    radial_hub_dev = None
    radial_cv = None
    col_axis_dev = None
    sym_mirror_err = None
    sw_spine_axis_dev = None
    sw_midline_dev = None
    if radial_mode:
        # radial regularity caliber: HUB center deviation <= 2px + azimuth
        # equal-spacing CV <= 0.05 (certificate = check.py = ci_checks one
        # caliber; rotation invariant like the ring CV)
        rnodes = radial.get("ring_nodes") or []
        rc = radial.get("center")
        if radial.get("hub") in nodes and isinstance(rc, list) and len(rc) == 2:
            radial_hub_dev = math.hypot(nodes[radial["hub"]]["x"] - rc[0],
                                        nodes[radial["hub"]]["y"] - rc[1])
        if len(rnodes) >= 3 and isinstance(rc, list) and len(rc) == 2:
            try:
                from . import radellayout as _rl
                radial_cv = _rl.azimuth_cv(
                    radial.get("ring_groups") or rnodes,
                    {v: nodes[v]["x"] for v in nodes},
                    {v: nodes[v]["y"] for v in nodes}, rc[0], rc[1])
            except Exception:
                radial_cv = None
    if ring_mode and len(ring_nodes) >= 3:
        rpts = [(nodes[v]["x"], nodes[v]["y"]) for v in ring_nodes
                if v in nodes]
        if len(rpts) >= 3:
            dists = [math.dist(rpts[i], rpts[(i + 1) % len(rpts)])
                     for i in range(len(rpts))]
            md = sum(dists) / len(dists)
            ring_spacing_cv = (math.sqrt(sum((d - md) ** 2 for d in dists)
                                         / len(dists)) / md) if md else 0.0
            try:
                from . import regularity as _reg
                ring_template_dev = _reg.cycle_polygon_deviation(
                    {v: (nodes[v]["x"], nodes[v]["y"]) for v in ring_nodes},
                    ring_nodes)
            except Exception:
                ring_template_dev = None
    if ring_mode or radial_mode:
        pitch_uniform, snap_rate, simple, regularity_ok = True, None, False, True
    elif column_mode and len(column_spine) >= 2:
        ys = [nodes[v]["y"] for v in column_spine if v in nodes]
        pitch_uniform = (len(set(b - a for a, b in zip(ys, ys[1:]))) <= 1
                         if len(ys) > 1 else True)
        axis_x = (sum(nodes[v]["x"] for v in column_spine if v in nodes) /
                  max(1, len([v for v in column_spine if v in nodes])))
        col_axis_dev = max(abs(nodes[v]["x"] - axis_x)
                           for v in column_spine if v in nodes) if column_spine else None
        snap_rate, simple = None, len(ids) <= 10
        regularity_ok = pitch_uniform and (col_axis_dev or 0.0) <= 2.0
    elif comb_mode and comb.get("column"):
        # comb-bilateral: sources in one vertical column (x on-axis <=2px,
        # constant column pitch), hubs in mirrored left/right slots at the
        # column middle row (pair symmetric about the column axis)
        col_ids = [v for v in comb["column"] if v in nodes]
        axis_x = comb.get("axis_x", 0.0)
        ys = [nodes[v]["y"] for v in col_ids]
        pitch_uniform = (len(set(b - a for a, b in zip(ys, ys[1:]))) <= 1
                         if len(ys) > 1 else True)
        col_axis_dev = max(abs(nodes[v]["x"] - axis_x)
                           for v in col_ids) if col_ids else None
        hub_sym_err = None
        hl, hr = comb.get("hubs") or (None, None)
        if hl in nodes and hr in nodes:
            hub_sym_err = max(abs((nodes[hl]["x"] + nodes[hr]["x"]) / 2 - axis_x),
                              abs(nodes[hl]["y"] - nodes[hr]["y"]))
        snap_rate, simple = None, len(ids) <= 10
        regularity_ok = (col_axis_dev is not None and col_axis_dev <= 2.0
                         and hub_sym_err is not None and hub_sym_err <= 2.0
                         and pitch_uniform)
    elif sym_mode and symmetry.get("mirror_pairs"):
        axis_x = (symmetry.get("axis_x") if symmetry.get("axis_x") is not None
                  else 0.0)
        pairs = symmetry.get("mirror_pairs")
        errs = []
        for l, r in pairs:
            if l in nodes and r in nodes:
                errs.append(abs((nodes[l]["x"] + nodes[r]["x"]) / 2 - axis_x))
                errs.append(abs(nodes[l]["y"] - nodes[r]["y"]))
        sym_mirror_err = max(errs) if errs else None
        ys = sorted({p["y"] for v, p in nodes.items() if v not in deg0})
        pitch_uniform = (len(set(b - a for a, b in zip(ys, ys[1:]))) <= 1
                         if len(ys) > 1 else True)
        snap_rate, simple = None, len(ids) <= 10
        regularity_ok = (sym_mirror_err is not None and sym_mirror_err <= 2.0
                         and pitch_uniform)
    elif spine_mode and spine_wing.get("spine"):
        # spine-wing: spine x on-axis (<=2px) + wings hugging the midline band
        # (<=2px) + mirror-pair error (x equal + y symmetric about the
        # horizontal axis, <=2px); uniform row pitch judged on wing row pitch
        # (constructed row_pitch, all-node y difference set is constant)
        axis_x = (spine_wing.get("axis_x") if spine_wing.get("axis_x") is not None
                  else 0.0)
        axis_y = (spine_wing.get("axis_y") if spine_wing.get("axis_y") is not None
                  else 0.0)
        spine_ids = [s for s in spine_wing.get("spine") or [] if s in nodes]
        wing_ids = [w for w in spine_wing.get("wings") or [] if w in nodes]
        errs = []
        if spine_ids:
            sw_spine_axis_dev = max(abs(nodes[s]["x"] - axis_x)
                                    for s in spine_ids)
            errs.append(sw_spine_axis_dev)
        if wing_ids:
            sw_midline_dev = max(abs(nodes[w]["y"] - axis_y)
                                 for w in wing_ids)
            errs.append(sw_midline_dev)
        for up, down in spine_wing.get("mirror_pairs") or []:
            if up in nodes and down in nodes:
                errs.append(abs(nodes[up]["x"] - nodes[down]["x"]))
                errs.append(abs((nodes[up]["y"] + nodes[down]["y"]) / 2
                                - axis_y))
        sym_mirror_err = max(errs) if errs else None
        ys = sorted({p["y"] for v, p in nodes.items() if v not in deg0})
        pitch_uniform = (len(set(b - a for a, b in zip(ys, ys[1:]))) <= 1
                         if len(ys) > 1 else True)
        snap_rate, simple = None, len(ids) <= 10
        regularity_ok = (sym_mirror_err is not None and sym_mirror_err <= 2.0
                         and pitch_uniform)
    elif bowtie_mode and symmetry.get("mirror_pairs"):
        # bowtie-vertex: upper/lower ring mirrored (equidistant to the vertical
        # axis in x + symmetric about the horizontal axis in y), shared node centered
        axis_x = (symmetry.get("axis_x") if symmetry.get("axis_x") is not None
                  else 0.0)
        axis_y = (symmetry.get("axis_y") if symmetry.get("axis_y") is not None
                  else 0.0)
        pairs = symmetry.get("mirror_pairs")
        errs = []
        for l, r in pairs:
            if l in nodes and r in nodes:
                errs.append(abs(nodes[l]["x"] - nodes[r]["x"]))
                errs.append(abs((nodes[l]["y"] + nodes[r]["y"]) / 2 - axis_y))
        sh = symmetry.get("shared_node")
        if sh in nodes:
            errs.append(abs(nodes[sh]["x"] - axis_x))
            errs.append(abs(nodes[sh]["y"] - axis_y))
        sym_mirror_err = max(errs) if errs else None
        ys = sorted({p["y"] for v, p in nodes.items() if v not in deg0})
        pitch_uniform = (len(set(b - a for a, b in zip(ys, ys[1:]))) <= 1
                         if len(ys) > 1 else True)
        snap_rate, simple = None, len(ids) <= 10
        regularity_ok = (sym_mirror_err is not None and sym_mirror_err <= 2.0
                         and pitch_uniform)
    else:
        ys = sorted({p["y"] for v, p in nodes.items() if v not in deg0})
        pitch_uniform = (len(set(b - a for a, b in zip(ys, ys[1:]))) <= 1
                         if len(ys) > 1 else True)
        snap_n = sum(1 for p in nodes.values() if abs(p["x"] % 24) < EPS)
        snap_rate = snap_n / len(ids) if ids else 0.0
        simple = len(ids) <= 10
        regularity_ok = pitch_uniform and (snap_rate >= 0.6 if simple else snap_rate >= 0.0)

    if not comb_mode:
        hub_sym_err = None          # behavior-neutral init (only read under comb_mode)
    return (pitch_uniform, snap_rate, simple, regularity_ok, ring_spacing_cv,
            ring_template_dev, radial_hub_dev, radial_cv, col_axis_dev,
            sym_mirror_err, sw_spine_axis_dev, sw_midline_dev, hub_sym_err)


def _cert_metrics_extensions(metrics, scene, nodes, edges, _ml_rows,
                             mutual_closed_rows, mutual_exempt_rows,
                             mutual_open_rows, ring_mode, ring_spacing_cv,
                             ring_template_dev, radial_mode, radial_hub_dev,
                             radial_cv, radial, W, H, column_mode,
                             col_axis_dev, comb_mode, hub_sym_err, sym_mode,
                             bowtie_mode, spine_mode, sym_mirror_err,
                             sw_spine_axis_dev, sw_midline_dev):
    """Mode-triggered metrics rows (trigger-writes-the-key).
    Pure move from certificate_auto."""
    if _ml_rows:
        # closed-ring accounting rows (B2/B4; trigger-written like the
        # annotation gates -- graphs without a mutual pair keep their bytes)
        metrics["mutual_pairs_closed_count"] = len(mutual_closed_rows)
        # per-pair delivered-form ledger (owner ruling 2026-12-07): the
        # certificate carries every pair's form + measured reason, not just
        # the count -- same rows the delivery pass stamped
        metrics["mutual_pairs_closed"] = mutual_closed_rows
        metrics["mutual_pairs_exempt"] = mutual_exempt_rows
        metrics["mutual_pairs_open"] = mutual_open_rows
    if ring_mode:
        metrics["ring_spacing_cv"] = (round(ring_spacing_cv, 4)
                                      if ring_spacing_cv is not None else None)
        metrics["ring_template_deviation"] = (round(ring_template_dev, 4)
                                              if ring_template_dev is not None else None)
    if radial_mode:
        metrics["radial_hub_center_dev"] = (round(radial_hub_dev, 2)
                                            if radial_hub_dev is not None
                                            else None)
        metrics["radial_spacing_cv"] = (round(radial_cv, 4)
                                        if radial_cv is not None else None)
        rc = radial.get("center")
        if isinstance(rc, list) and len(rc) == 2:
            # report item (not a gate): ring center vs the canvas geometric
            # center (the read-view centering criterion)
            metrics["radial_center_offset"] = round(
                math.hypot(rc[0] - W / 2.0, rc[1] - H / 2.0), 1)
        # manual-calibrated form battery report items (2026-11-15; the
        # GATE rows carry the pass/fail — these are the measured values)
        try:
            from . import radellayout as _rlr
            _ch = float(next(iter(nodes.values())).get("h", 44))
            _fmr = _rlr.form_metrics(nodes, _ch, radial,
                                     [(e["a"], e["b"]) for e in edges])
            for _k in ("centroid_dev", "radius_cv", "long_edge_rate",
                       "min_pair_gap", "fit_ratio"):
                if _fmr.get(_k) is not None:
                    metrics[f"radial_{_k}"] = round(_fmr[_k], 4)
        except Exception:
            pass
    if column_mode:
        metrics["column_axis_deviation"] = (round(col_axis_dev, 2)
                                            if col_axis_dev is not None else None)
    if comb_mode:
        metrics["column_axis_deviation"] = (round(col_axis_dev, 2)
                                            if col_axis_dev is not None else None)
        metrics["hub_symmetry_err"] = (round(hub_sym_err, 2)
                                       if hub_sym_err is not None else None)
    if sym_mode or bowtie_mode or spine_mode:
        metrics["symmetry_mirror_err"] = (round(sym_mirror_err, 2)
                                          if sym_mirror_err is not None else None)
    if spine_mode:
        metrics["spine_axis_deviation"] = (round(sw_spine_axis_dev, 2)
                                           if sw_spine_axis_dev is not None else None)
        metrics["midline_deviation"] = (round(sw_midline_dev, 2)
                                        if sw_midline_dev is not None else None)



def _cert_out_extensions(out, ring_mode, ring_nodes, metrics, manual_mode,
                         layered_mode, column_mode, column_spine, sym_mode,
                         symmetry, bowtie_mode, spine_mode, spine_wing,
                         lens_mode, lens):
    """Mode caliber honest-notes + out extensions. Pure move from
    certificate_auto."""
    if ring_mode:
        out["honest_notes"] = out["honest_notes"] + [
            "Ring placement caliber: row alignment / 24px column snap are "
            "inapplicable to ring placement; the regularity gates switch to "
            "on-ring equal spacing CV <= 0.05 + regular-polygon template fit "
            "error <= 0.05; the main ring follows regular-polygon slots in ring "
            "order with chords inside the ring, and loop polarity (R/B) badges "
            "stay readable along the ring"]
        out["ring"] = {
            "nodes": list(ring_nodes),
            "spacing_cv": metrics.get("ring_spacing_cv"),
            "template_deviation": metrics.get("ring_template_deviation"),
        }
    if manual_mode and layered_mode:
        out["honest_notes"] = out["honest_notes"] + [
            "Manual coordinates: uniform row pitch / 24px column snap are "
            "automatic-pipeline structural checks, not applicable to manual "
            "layouts (same caliber as the geometry self-check 6a/9 \"manual: "
            "N/A\"); the gate slots read N/A and the measured values remain "
            "in metrics"]
    if column_mode:
        out["honest_notes"] = out["honest_notes"] + [
            "Column placement caliber: the main chain aligns vertically in one "
            "column (column-axis deviation <= 2px gate) with a uniform "
            "main-chain row-pitch gate; branches hang on the main chain's "
            "nearest side (half-row offsets excluded from the main-chain "
            "row-pitch gate); the main-chain closing edge is constructed as a "
            "large left arc (loop cohesion / ring feel); row alignment / column "
            "snap reports inapplicable (honestly None)"]
        out["column"] = {
            "spine": list(column_spine),
            "axis_deviation": metrics.get("column_axis_deviation"),
            "loop_cohesion_spread": metrics.get("loop_cohesion_spread"),
        }
    if sym_mode:
        out["honest_notes"] = out["honest_notes"] + [
            "Symmetric placement caliber: bowtie (two triangles sharing an edge) "
            "structure made explicitly symmetric — shared-edge endpoints on the "
            "vertical axis, left/right vertices mirrored (mirror-axis error "
            "<= 2px gate); line-kind consistency hard rule: axis edges straight "
            "+ side edges all arcs (no mixing); row alignment / column snap "
            "reports inapplicable (honestly None)"]
        out["symmetry"] = {
            "mirror_pairs": symmetry.get("mirror_pairs"),
            "mirror_err": metrics.get("symmetry_mirror_err"),
        }
    if bowtie_mode:
        out["honest_notes"] = out["honest_notes"] + [
            "Bowtie-vertex caliber (aesthetics v3): two loops sharing a single "
            "node made explicitly symmetric — shared node centered, the two "
            "loops occupying the upper/lower half-planes mirrored "
            "(mirror-axis error <= 2px gate, cross-checked against the "
            "hand-pulled reference sample wage-price-spiral); detection = "
            "enumerated simple cycles (exactly 2 loops sharing exactly 1 "
            "node), declared loops are not a detection input; line-kind "
            "consistency hard rule: all straight lines (outer edges horizontal "
            "+ spokes direct, shared-side anchor edges symmetrically spread "
            "at edge midpoint +/-14px); row alignment / column snap reports "
            "inapplicable (honestly None)"]
        out["symmetry"] = {
            "shared_node": symmetry.get("shared_node"),
            "mirror_pairs": symmetry.get("mirror_pairs"),
            "mirror_err": metrics.get("symmetry_mirror_err"),
        }
    if spine_mode:
        out["honest_notes"] = out["honest_notes"] + [
            "Spine-wing caliber (v0.7.1): hub pair strictly vertical on the "
            "spine axis (x alignment <= 2px gate), wings pressed onto the "
            "midline horizontal band (adherence <= 2px gate), outer mirror "
            "pairs symmetric top-to-bottom (mirror error <= 2px gate) — "
            "cross-checked against the hand-pulled reference sample "
            "classic-cld-growth-and-burden; detection = deterministic "
            "topological metrics (hub pair with >= 3 common neighbors + "
            "pairable rest secondary clusters + main-chain length share "
            "<= 0.5), see docs/layout-modes.md; spine edges constructed as "
            "vertical straight lines, the rest through the Router; row "
            "alignment / column snap reports inapplicable (honestly None)"]
        out["spine_wing"] = {
            "spine": spine_wing.get("spine"),
            "wings": spine_wing.get("wings"),
            "mirror_pairs": spine_wing.get("mirror_pairs"),
            "rest_single": spine_wing.get("rest_single"),
            "spine_axis_deviation": metrics.get("spine_axis_deviation"),
            "midline_deviation": metrics.get("midline_deviation"),
            "mirror_err": metrics.get("symmetry_mirror_err"),
        }
    if lens_mode:
        out["honest_notes"] = out["honest_notes"] + [
            "Lens-chain caliber (auto-v2 structural tier): every loop of the "
            "figure is a mutual pair a<->b over a forest (pure 2-cycle "
            "figure); each pair is placed as a LENS on constructed "
            "coordinates and delivered as two Q arcs bowing to opposite "
            "sides of the chord (one closed ring per 2-node loop: both arcs "
            "bow >= LENS_BULGE_MIN x chord to opposite sides and stay "
            ">= 12px apart, gates = lens_pairs_closed + "
            "lens_pair_min_sep_ge_12), non-lens links are constructed "
            "straight segments between facing standard anchors; the layered "
            "regularity set still gates (spacing CV <= 0.35, uniform row "
            "pitch, 24px column snap >= 0.6); trial gate falls back to the "
            "layered path silently (docs/layout-modes.md, lens-chain)"]
        out["lens"] = {
            "pairs": lens.get("pairs"),
            "gap": lens.get("gap"),
            "k": lens.get("k"),
            "link_gap": lens.get("link_gap"),
            "lens_pair_min_sep": metrics.get("lens_pair_min_sep"),
        }


def _closed_pair_edges(edges, mutual_closed_rows):
    """Edge indexes of the mutual pairs the closed-ring accounting accepted
    (lens / slim / built / offset-pair rows) -- the corner-hit criterion's
    documented-design exemption set."""
    names = set()
    for row in mutual_closed_rows or []:
        pair = row.get("pair") or []
        if len(pair) == 2:
            names.add((pair[0], pair[1]))
            names.add((pair[1], pair[0]))
    out = set()
    for i, e in enumerate(edges):
        if (e["a"], e["b"]) in names:
            out.add(i)
    return out


def _lens_chain_edges(edges, lens, ctrls=None):
    """Edge indexes of the lens-chain placement's constructed lens pairs
    (engine lens-construct) that DELIVER as arcs -- the exemption is
    delivery-true: a placement pair the routing later refused (delivered
    as plain lines) is not exempt, its corner slots would be genuine
    corner hits (the meter-homogeneity card found this coverage too
    wide)."""
    out = set()
    names = set()
    for pair in (lens or {}).get("pairs") or []:
        if len(pair) >= 2:
            names.add((pair[0], pair[1]))
            names.add((pair[1], pair[0]))
    if names:
        for i, e in enumerate(edges):
            if (e["a"], e["b"]) in names:
                if ctrls is not None and i not in ctrls:
                    continue     # refused pair delivered as plain lines
                out.add(i)
    return out


def certificate_auto(scene: dict, graph_name: str = "", layer: str = "2D",
                     gates: Optional[dict] = None,
                     notes: Optional[List[str]] = None,
                     graph=None, exactness: Optional[dict] = None,
                     interactive: str = "no", drag_layer: str = "no",
                     deliverable: bool = False,
                     annotation_layer: bool = True,
                     hint_status: Optional[dict] = None) -> dict:
    """v2 quality certificate: five metrics + new hard gates + honest grading.
    All verification runs on delivered coordinates.

    New hard gates (v0.2 quality rework):
      box_press_zero      box press = 0 (any edge at any angle, incl. 1px
                          margin; endpoints only touch their own box border)
      edge_box_clear_ge16 edge-box clearance >= 16px (non-endpoint boxes,
                          sampled minimum distance)
      anchors_smooth      anchor smoothness: departure direction vs border
                          tangent angle >= ANCHOR_MIN_DEG
      regularity_simple   simple graph (<=10 nodes) placement regularity:
                          uniform row pitch + 24px column snap >= 60%

    hint_status: per-declaration delivered status for the ``hints`` block
      (``stdraw.hints.measure_status``). Absent -> the block honestly says
      ``unmeasured`` / ``measurement-not-run``; the CLI delivery path always
      measures by ablation on the delivered geometry.
    """
    nodes = scene["nodes"]
    edges = scene["edges"]
    polys = scene["polylines"]
    anchors = scene.get("anchors", {})
    ids = list(nodes)
    notes = list(notes or [])
    line_style = scene.get("line_style", "straight")
    # Ring placement caliber: row alignment / column snap are naturally
    # inapplicable to ring placement; metrics are picked per placement mode
    # (ring = on-ring equal spacing CV + regular-polygon template fit error).
    ring_mode = scene.get("placement") == "ring-cycle"
    ring_nodes = scene.get("ring_nodes") or []
    # radial (hub-centered spokes) certificate caliber: HUB center deviation
    # + azimuth equal-spacing CV (the ring equal-spacing caliber, rotation
    # invariant)
    radial_mode = scene.get("placement") == "radial"
    radial = scene.get("radial") or {}
    # column-chain / symmetric placement calibers
    column_mode = scene.get("placement") == "column-chain"
    sym_mode = scene.get("placement") == "symmetric"
    # bowtie-vertex mode certificate caliber: mirror-axis error (upper/lower
    # ring mirrored)
    bowtie_mode = scene.get("placement") == "bowtie-vertex"
    # spine-wing mode certificate caliber: spine x alignment + midline
    # adherence + mirror symmetry error (outer mirror pairs)
    spine_mode = scene.get("placement") == "spine-wing"
    spine_wing = scene.get("spine_wing") or {}
    column_spine = scene.get("column_spine") or []
    symmetry = scene.get("symmetry") or {}
    # comb-bilateral mode certificate caliber (v0.7.7): column axis alignment
    # + constant column pitch + hub-pair mirror symmetry + all-straight fan
    comb_mode = scene.get("placement") == "comb-bilateral"
    comb = scene.get("comb") or {}
    # lens-chain mode certificate caliber: pure 2-cycle figures (every
    # loop a mutual pair, simple graph a forest) -- each pair a closed arc
    # ring; gates = the layered regularity set + the lens contract
    lens_mode = scene.get("placement") == "lens-chain"
    lens = scene.get("lens") or {}
    # family-rule modes (v4 rule table, 2026-12-16): flow-grid / axial-web
    # certificate calibers (chain pitch CV + branch columns / axis
    # adherence + line mirror); the mechanical-grid regularity family is
    # demoted for both (owner v3-B4 ruling; ADR-0018/0019 analogy).
    flow_grid_mode = scene.get("placement") == "flow-grid"
    axial_web_mode = scene.get("placement") == "axial-web"
    flow_grid = scene.get("flow_grid") or {}
    axial_web = scene.get("axial_web") or {}
    # P1-2 (owner ruling; docs/adr/ADR-0008): manual coordinates (--from-layout) are
    # exempt from the two automatic-pipeline structural checks — same caliber
    # as check.py 6a/9 ("manual: N/A"). Layered-mode gate slots read "N/A";
    # the measured values stay in metrics.
    manual_mode = bool(scene.get("from_layout"))
    # dense-mode caliber (dense card, Q2/Q3): hub-box endpoints/edges read
    # the dense-adapted floors (12 deg anchor smoothness / slot-grid
    # membership); every other node and every non-dense scene keeps the
    # legacy thresholds byte-for-byte.
    dense = scene.get("dense_mode") or {}
    dense_on = bool(dense.get("triggered"))
    dense_hub = dense.get("hub")
    layered_mode = not (ring_mode or column_mode or sym_mode or bowtie_mode
                        or spine_mode or comb_mode or radial_mode or lens_mode
                        or flow_grid_mode or axial_web_mode)
    # planarization degrade ladder (docs/planarization-degrade-contract.md):
    # L1 = witness-marked planarized drawing (crossed-certified caliber);
    # L2 = generic path + honest planarization_deferred record.  L0 scenes
    # carry no planarization key and keep every byte of today's behavior.
    plz = scene.get("planarization") or {}
    plz_l1 = plz.get("mode") == "L1"
    plz_l2 = plz.get("mode") == "L2"

    # 1. Crossings (pairwise polyline intersection)
    crossings = _cert_crossing_scan(edges, polys, plz_l1)


    visual_crossings = _cert_visual_crossing_scan(edges, polys)


    (pair_infos, mutual_min_sep, mutual_closed_rows,
     mutual_exempt_rows, mutual_open_rows, mutual_pairs_closed,
     _ml_rows) = _cert_mutual_scan(scene, edges, polys, nodes)


    coincide_pairs = _cert_coincide_scan(edges, polys, crossings, plz_l1)


    (press, clear_details, anchor_bad, anchor_standard_bad,
     anchor_standard_details, min_clear, endpoint_body_bad,
     anchor_exemptions) = _cert_press_clear_scan(
        edges, polys, nodes, ids, anchors, dense_on, dense_hub,
        ctrls=scene.get("ctrls"), designated=scene.get("designated"),
        closed_edge=_closed_pair_edges(edges, mutual_closed_rows),
        lens_chain=_lens_chain_edges(edges, lens, scene.get("ctrls")),
        vg_corners=scene.get("vg_corners"))


    avg_len, row_rate, min_gap, cv = _cert_distribution(
        polys, nodes, ids, ring_mode, radial_mode)


    (pitch_uniform, snap_rate, simple, regularity_ok, ring_spacing_cv,
     ring_template_dev, radial_hub_dev, radial_cv, col_axis_dev,
     sym_mirror_err, sw_spine_axis_dev, sw_midline_dev,
     hub_sym_err) = _cert_regularity(
        scene, nodes, ids, ring_mode, radial_mode, ring_nodes, radial,
        column_mode, column_spine, comb_mode, comb, sym_mode,
        bowtie_mode, spine_mode, spine_wing, symmetry)
    W = max(p["x"] + p["w"] / 2 for p in nodes.values()) - min(p["x"] - p["w"] / 2 for p in nodes.values())
    H = max(p["y"] + p["h"] / 2 for p in nodes.values()) - min(p["y"] - p["h"] / 2 for p in nodes.values())

    # WS3 dual crossing accounting: routing-theory caliber (crossing edge pairs
    # of the final unrounded route) vs delivered-geometry recheck (item 1 of
    # this section, strict intersection / Liang-Barsky). The certificate is
    # issued only when both agree; disagreement -> uncertified (both values
    # recorded honestly).
    router_xe = scene.get("router_pairs")
    routing_consistent = None
    router_pairs = None
    if router_xe is not None:
        router_pairs = router_xe
        routing_consistent = abs(router_pairs - len(crossings)) < 0.5

    # Loop cohesion: each declared loop = max center distance / full-graph
    # diagonal (smaller = more cohesive; large distances read as semantic
    # disconnection). Center offset: horizontal offset between the node bbox
    # center and the edge-inclusive geometry bbox center (a centering
    # normalization report item).
    loop_cohesion = None
    if graph is not None:
        try:
            diag = math.hypot(W, H) or 1.0
            loop_cohesion = {}
            for lp in getattr(graph, "loops", []):
                pts_l = [(nodes[v]["x"], nodes[v]["y"])
                         for v in lp.nodes if v in nodes]
                if len(pts_l) >= 2:
                    spread = max(math.dist(p, q) for i, p in enumerate(pts_l)
                                 for q in pts_l[i + 1:])
                    loop_cohesion[lp.id] = round(spread / diag, 4)
        except Exception:
            loop_cohesion = None
    nodes_cx = ((max(p["x"] + p["w"] / 2 for p in nodes.values()) -
                 min(p["x"] - p["w"] / 2 for p in nodes.values())) / 2 +
                min(p["x"] - p["w"] / 2 for p in nodes.values()))
    all_cx = ((max(px for pl in polys.values() for px, _ in pl) +
               min(px for pl in polys.values() for px, _ in pl)) / 2
              if polys else nodes_cx)
    center_offset = round(abs(nodes_cx - all_cx), 1)
    # mutual-pair wedge accounting (placement-balance caliber): a mutual
    # pair whose two delivered chords tilt apart by more than WEDGE_DEG
    # reads as a twisted pair (the manual house baseline measures 0; the
    # corpus fixture acceptance band is wedge == 0).  Measured on the
    # delivered anchors -- the same polylines the renderer draws.
    _mut = {}
    for i, e in enumerate(scene["edges"]):
        _mut.setdefault(tuple(sorted((e["a"], e["b"]))), []).append(i)
    mutual_wedge = []
    for _k, _idx in sorted(_mut.items()):
        if len(_idx) < 2:
            continue
        _tilts = []
        for _i in _idx:
            _a, _b = scene["anchors"][_i]["a"], scene["anchors"][_i]["b"]
            _tilts.append(math.degrees(math.atan2(abs(_b[1] - _a[1]),
                                                  abs(_b[0] - _a[0]))))
        if abs(_tilts[0] - _tilts[1]) > MUTUAL_WEDGE_DEG:
            mutual_wedge.append(list(_k))
    line_kind_counts = {}
    for k in scene.get("line_kinds") or []:
        line_kind_counts[k] = line_kind_counts.get(k, 0) + 1

    metrics = {
        "crossings": len(crossings),
        "crossing_details": crossings[:10],
        "visual_crossings": len(visual_crossings),
        "fan_visual_crossings": sum(1 for v in visual_crossings
                                    if v["fan_pair"]),
        "visual_crossing_details": visual_crossings[:10],
        "box_press_1px": len(press),
        "routing_router_pairs": router_pairs,
        "press_details": press[:10],
        "edge_box_min_clear": round(min_clear, 1) if min_clear is not None else None,
        "anchor_violations": len(anchor_bad),
        "anchor_details": anchor_bad[:10],
        # anchors_standard criterion (owner ruling 2026-11-26; docs/adr/ADR-0018): endpoint ON the box
        # border + departure/arrival angle >= floor -- the vocabulary is the
        # multi-slot anchors.py set, not a membership table
        "anchor_standard_violations": anchor_standard_bad,
        "anchor_standard_details": anchor_standard_details[:10],
        # gate blind spot A1 (meter-homogeneity card): every corner-hit
        # exemption with its reason -- the certificate never exempts
        # silently (user-designated / closed-lens-pair / lens-chain)
        "anchor_exemptions": anchor_exemptions[:10],
        # gate blind spot A2 (owner ruling 2026-12-05): endpoint-box body
        # clearance breaches (non-final segments of straight multi-segment
        # routes closer than CLEARANCE to either endpoint box)
        "endpoint_box_body_bad": endpoint_body_bad,
        "avg_edge_length": round(avg_len, 1),
        "row_align_rate": round(row_rate, 3) if row_rate is not None else None,
        "min_card_gap": round(min_gap, 1),
        "spacing_cv": round(cv, 3),
        "column_snap24_rate": round(snap_rate, 3) if snap_rate is not None else None,
        "mutual_pair_min_sep": mutual_min_sep,
        "mutual_pair_details": pair_infos[:10],
        "line_line_coincident_pairs": len(coincide_pairs),
        "line_line_coincident_details": coincide_pairs[:10],
        "loop_cohesion_spread": loop_cohesion,
        "center_offset_x": center_offset,
        "line_kind_counts": line_kind_counts,
        # mutual-pair wedge count (placement-balance caliber; report metric
        # AND candidate-guard element -- the delivery ladder prefers a
        # wedge-free candidate when one exists)
        "mutual_wedge_pairs": len(mutual_wedge),
        "mutual_wedge_details": mutual_wedge[:5],
        "bbox": [round(W), round(H)],
    }
    _cert_metrics_extensions(
        metrics, scene, nodes, edges, _ml_rows, mutual_closed_rows,
        mutual_exempt_rows, mutual_open_rows, ring_mode,
        ring_spacing_cv, ring_template_dev, radial_mode, radial_hub_dev,
        radial_cv, radial, W, H, column_mode, col_axis_dev, comb_mode,
        hub_sym_err, sym_mode, bowtie_mode, spine_mode, sym_mirror_err,
        sw_spine_axis_dev, sw_midline_dev)
    # Crossing caliber adjustment: crossings_zero demoted from hard gate to
    # report item (<=2 crossings allowed when placement regularity holds —
    # "some line intersection is acceptable; order and elegance come first");
    # grading semantics (best = all hard gates + 0 crossings; the former
    # second tier was removed in v0.7.15+ as a logically unreachable dead
    # branch: every counted crossing also counts in visual_crossings, so
    # hard_ok already forces 0).
    # ── gates: registry-driven (T17 refactor, pure move) ──
    # The historical ``if ring_mode: ... elif ... else:`` chain now lives as
    # data in stdraw/cert_gates.py (MODE_GATE_SETS, first match wins, order
    # = the old elif order) with one check function per gate and ordered
    # overlays.  First-version values replicate the historical branches
    # byte-for-byte; move map: docs/refactor-move-map.md.
    from .cert_gates import GateContext, build_gates
    _gctx = GateContext(
        scene=scene, metrics=metrics, nodes=nodes, edges=edges, ids=ids,
        crossings=crossings, plz=plz, exactness=exactness,
        gates_param=gates, routing_consistent=routing_consistent,
        annotation_layer=annotation_layer, notes=notes,
        ring_mode=ring_mode, radial_mode=radial_mode, column_mode=column_mode,
        sym_mode=sym_mode, bowtie_mode=bowtie_mode, spine_mode=spine_mode,
        comb_mode=comb_mode, lens_mode=lens_mode, layered_mode=layered_mode,
        manual_mode=manual_mode, plz_l1=plz_l1,
        ring_nodes=ring_nodes, radial=radial,
        comb=comb, lens=lens, spine_wing=spine_wing, symmetry=symmetry,
        pitch_uniform=pitch_uniform, snap_rate=snap_rate,
        mutual_min_sep=mutual_min_sep,
        mutual_pairs_closed=mutual_pairs_closed,
        pair_infos=pair_infos,
        flow_grid_mode=flow_grid_mode, axial_web_mode=axial_web_mode,
        flow_grid=flow_grid, axial_web=axial_web)
    g = build_gates(_gctx)
    g_pass = sum(1 for v in g.values() if v is True)
    # n_gates counts REAL boolean gates only: audit annotation entries
    # (dense_mode meta dict, dense card Q3) are truthy dicts, not gates.
    n_gates = sum(1 for v in g.values() if isinstance(v, bool))
    reports = {
        "crossings_zero": metrics["crossings"] == 0,
        "crossings_note": ("soft target: <=2 crossings allowed when placement "
                           "regularity holds (product call: some line "
                           "intersection is acceptable; order and elegance "
                           "come first); grading caliber unchanged "
                           "(best = all hard gates + 0 crossings)"),
        "row_align_ge_060": (metrics["row_align_rate"] is None
                             or metrics["row_align_rate"] >= 0.60),
        "row_align_note": ("report item: row alignment is no longer a "
                           "veto (hand-pulled samples show row_align delta ~= 0)"),
    }
    if _gctx.demoted_gates:
        # regularity demotion transport -- two rulings, one channel:
        # AUTO n>10 (owner ruling 2026-11-26; docs/adr/ADR-0018) demotes
        # all three mechanical-grid gates; MANUAL (owner ruling
        # 2026-11-27; docs/adr/ADR-0019) demotes cv_le_035 only.  Either
        # way the demoted gate reports its measured boolean here instead of
        # gating; metrics rows keep the underlying numbers (spacing_cv /
        # snap rate).
        for _dk, _dv in _gctx.demoted_gates.items():
            reports[_dk] = _dv
        if _gctx.manual_mode:
            # manual caliber (owner ruling 2026-11-27; docs/adr/ADR-0019):
            # a hand-drawn layout is not a mechanical grid -- the
            # spacing-CV gate never gates it.  The wording must never read
            # like the n>10 automatic caliber (two separate rulings,
            # separate evidence, separate ADRs).
            reports["regularity_demoted_note"] = (
                "report item (manual caliber, owner ruling 2026-11-27): the "
                "mechanical-grid spacing-CV gate cv_le_035 is demoted from a "
                "hard gate on --from-layout replays per the stdraw20 "
                "manual-calibration evidence (the gate rewards mechanical "
                "grids and penalizes human arrangements); measured value "
                "above, the pitch_uniform / column_snap24_ge_060 slots keep "
                "their P1-2 N/A caliber, all other gates and grade semantics "
                "unchanged")
            notes.append("manual caliber: mechanical-grid spacing-CV gate "
                         "cv_le_035 demoted to a report item per owner "
                         "ruling 2026-11-27 (pitch_uniform / "
                         "column_snap24_ge_060 keep their N/A slots)")
        else:
            reports["regularity_demoted_note"] = (
                "report items (n>10, owner ruling 2026-11-26): the "
                "mechanical-grid regularity gates cv_le_035 / pitch_uniform / "
                "column_snap24_ge_060 are demoted from hard gates per the "
                "stdraw20 manual-calibration evidence (they reward mechanical "
                "grids and penalize human arrangements); measured values above, "
                "all other gates and grade semantics unchanged")
            notes.append("n>10 caliber: mechanical-grid regularity gates "
                         "(cv_le_035 / pitch_uniform / column_snap24_ge_060) "
                         "demoted to report items per owner ruling 2026-11-26")
    # order-layer report items (round-2 spec v2 tasks 1/2/4/6 + v3 task B;
    # measurement ONLY, conditional emission -- golden-8 certificate bytes
    # untouched by construction)
    try:
        from . import order_reports as _ordr
        _aa = _ordr.anchor_alloc_report(scene, nodes, edges, polys)
        if _aa:
            reports["anchor_alloc"] = _aa
        reports.update(_ordr.arc_length_cv_report(
            ring_mode, ring_nodes, radial_mode, radial, nodes,
            metrics.get("ring_spacing_cv")))
        _ra = _ordr.role_alignment_report(scene, spine_wing, comb, nodes,
                                          spine_mode, comb_mode)
        if _ra:
            reports["role_alignment"] = _ra
        _ax = _ordr.axial_line_reports(nodes, [(e["a"], e["b"])
                                               for e in edges])
        if _ax:
            reports["axial_web_reports"] = _ax
    except Exception as _exc:
        import sys as _sys
        print("[order-reports] measure failed: %s: %s"
              % (type(_exc).__name__, _exc), file=_sys.stderr)
    _la = scene.get("loop_arcs")
    if _la:
        # loop-member straight default (owner ruling 2026-11-30, rules-v1
        # sections 21.4 / 21.8; report item, not a gate): loop-member lines
        # that are not mutual pairs should arrive as straight chords; an
        # arc is drawn only where the straight chord fails the hard gates.
        # The honest counts and the measured forced-arc reasons ride in the
        # certificate loop_arcs block.
        reports["loop_lines_straight"] = (_la.get("arced", 0) == 0)
        reports["loop_lines_note"] = (
            "report item: %d/%d loop-member lines delivered as straight "
            "chords (owner ruling 2026-11-30), %d by the placement mode's "
            "constructed template; %d forced arc(s) (%d bulging into the "
            "loop) and %d other non-straight delivery(ies) with measured "
            "reasons in loop_arcs.fallbacks"
            % (_la.get("straight_delivered", 0), _la.get("preferred", 0),
               _la.get("templated", 0), _la.get("arced", 0),
               _la.get("opposite_side_arcs", 0),
               len(_la.get("fallbacks") or []) - _la.get("templated", 0)
               - _la.get("mutual_pair_non_arc", 0))
            + ("; %d mutual-pair loop member(s) delivered as a non-arc "
               "(lens / rule-8 contract, not scored)"
               % _la.get("mutual_pair_non_arc", 0)
               if _la.get("mutual_pair_non_arc", 0) else ""))
    _ap = scene.get("arrow_poses")
    if _ap and any(arr is not None for arr, _a in _ap):
        # arrows on the segment midpoint (owner rule 2026-12-06; report
        # item, not a gate): every delivered arrow pose is re-measured
        # against the route's midpoint with the SAME single source the
        # delivery layer used (annotations.edge_arrow_pose) -- the drawn
        # arrowhead and the checked number cannot disagree.  Occlusion
        # semantics: with the pose off the border there is no "tip buried
        # in the card body" face anymore; direction is carried by the
        # heading alone.
        from .annotations import edge_arrow_pose as _eap
        _bad = []
        for _i, (arr, _ang) in enumerate(_ap):
            if arr is None:
                continue
            # rail-form edges draw the offset rail, not the centre chord --
            # the re-measure reads the DRAWN polyline (same source rule)
            _rail = (scene.get("rail_polys") or {}).get(_i)
            _poly = _rail if _rail is not None else scene["polylines"][_i]
            _ctrl = None if _rail is not None else \
                scene.get("ctrls", {}).get(_i)
            _pose = _eap(_poly, _ctrl)
            if _pose is None:
                continue
            if (math.hypot(_pose[0] - arr[0], _pose[1] - arr[1]) > 1.0
                    or abs((_pose[2] - (_ang or 0.0) + 180.0) % 360.0
                           - 180.0) > 1.0):
                _bad.append(scene["edges"][_i]["a"] + "->"
                            + scene["edges"][_i]["b"])
        reports["arrows_at_midpoint"] = (not _bad)
        reports["arrows_midpoint_note"] = (
            "report item (owner rule 2026-12-06): all delivered arrowheads "
            "sit on the path midpoint with the heading carrying direction; "
            "%d edge(s) off-pose: %s" % (len(_bad), ", ".join(_bad[:5]) or "none"))

    if ring_mode:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["anchors_smooth"] and g["min_gap_ge_16"] and
                   g["ring_spacing_cv_le_050"] and g["ring_template_fit_le_070"] and
                   g["mutual_pairs_closed"])
    elif radial_mode:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["anchors_smooth"] and g["radial_min_gap_ge_pack_floor"] and
                   g["radial_hub_center_le_2px"] and
                   g["radial_centroid_dev_le_24px"] and
                   g["radial_azimuth_cv_le_050"] and
                   g["radial_radius_cv_le_015"] and
                   g["radial_long_edge_rate_zero"] and
                   g["radial_total_edge_fit_le_125"] and
                   g["mutual_pairs_closed"])
    elif comb_mode:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["anchors_smooth"] and g["min_gap_ge_16"] and
                   g["column_axis_aligned"] and g.get("column_pitch_uniform", True) and
                   g["hub_symmetry_le_2px"] and g["hub_edges_straight"] and
                   g["mutual_pairs_closed"])
    elif column_mode:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["anchors_smooth"] and g["min_gap_ge_16"] and
                   g.get("cv_le_035", True) and g["column_axis_aligned"] and
                   g.get("spine_pitch_uniform", True) and g["mutual_pairs_closed"])
    elif sym_mode or bowtie_mode:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["anchors_smooth"] and g["min_gap_ge_16"] and
                   g.get("cv_le_035", True) and g["symmetry_mirror_le_2px"] and
                   g["mutual_pairs_closed"])
    elif spine_mode:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["anchors_smooth"] and g["min_gap_ge_16"] and
                   g.get("cv_le_035", True) and g["spine_axis_le_2px"] and
                   g["midline_adherence_le_2px"] and
                   g["symmetry_mirror_le_2px"] and g["mutual_pairs_closed"])
    elif lens_mode:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["anchors_smooth"] and g["min_gap_ge_16"] and
                   g.get("cv_le_035", True) and g.get("pitch_uniform", True) and
                   g.get("column_snap24_ge_060", True) and g["lens_pairs_closed"] and
                   g["lens_pair_min_sep_ge_12"])
    else:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["anchors_smooth"] and g["min_gap_ge_16"] and
                   g.get("cv_le_035", True) and
                   (manual_mode or g.get("pitch_uniform", True)) and
                   g["mutual_pairs_closed"])
    # .get(..., True) reads above: the mechanical-grid regularity keys
    # (cv_le_035 / pitch_uniform family / column_snap24_ge_060) are absent
    # from g exactly when the registry ``when`` policies demoted them for
    # n>10 (owner ruling 2026-11-26; docs/adr/ADR-0018) -- a demoted gate no longer blocks the
    # grade; its measured value travels in reports (block below).  For
    # n<=10 / manual figures the keys are present and the reads are
    # identical to the historical direct indexing (zero byte change).
    # ref-scrubbed finalize (approved 2026-11-09): honest dense-snap
    # deferral annotation -- the anchors_standard gate value stays MEASURED
    # (False when endpoints remain off-anchor on a deferred dense graph);
    # the deferral record documents the approved downgrade with its measured
    # regressions.  No gate fudging: grade reflects the deferral honestly.
    if scene.get("anchor_snap_deferred"):
        g["anchors_standard_deferred"] = scene["anchor_snap_deferred"]
    if scene.get("dense_mode"):
        # dense-mode audit annotation (Q3 meta pass-through): the gate
        # VALUES above stay measured — dense hub endpoints are graded
        # under the dense adaptations (anchors_smooth 12 deg floor /
        # anchors_standard slot-grid membership); the certificate face
        # does not display this field (a face change needs acceptance).
        g["dense_mode"] = scene["dense_mode"]
    if plz_l2:
        # L2 honest downgrade record (same transport pattern as
        # anchors_standard_deferred; the gate values stay measured)
        g["planarization_deferred"] = plz.get("deferred")
    if plz_l1:
        hard_ok = (g["box_press_zero"] and g["edge_box_clear_ge_16"] and
                   g["min_gap_ge_16"] and g["lines_no_coincidence"] and
                   g["crossings_witnessed"] and g["three_account_consistent"])
    else:
        hard_ok = (hard_ok and g["anchors_standard"]       # on-border + angle-met
                   and g["visual_crossings_zero"])
        # annotation gates (present only on drawings that carry the
        # annotation; absent keys are neutral).  The loop-label layer is
        # retired (its criterion is an explicit N/A slot in the registry);
        # the corner legend gate and the @delay mark gate are live.
        hard_ok = (hard_ok and g.get("legend_clear", True)
                   and g.get("delay_marks_clear", True)
                   # user bow override delivery (docs/adr/ADR-0021): a
                   # degenerate-arc or off-request delivery must not grade
                   # through; absent on graphs without bow requests
                   # (neutral, zero byte change).
                   and g.get("bow_delivered", True))
    dual_ok = routing_consistent is not False   # dual-accounting mismatch -> refuse the certificate
    if plz_l1:
        if hard_ok and dual_ok:
            grade = "crossed-certified"
            grade_note = ("planarized witness-marked drawing: all L1 hard "
                          "gates passed and the three accounts agree "
                          f"(geometric {len(crossings)} == witnesses "
                          f"{len(plz.get('markers') or [])} == cr UB "
                          f"{(exactness or {}).get('crossing_number')})")
        else:
            grade = "uncertified"
            grade_note = ("planarized witness certification failed: "
                          + ", ".join(k for k, v in g.items() if v is False)
                          + " — honestly ungraded")
    elif metrics["crossings"] == 0 and hard_ok and dual_ok:
        grade = "best"
        grade_note = ("all hard gates passed (box press 0 / clearance >=16 / "
                      "anchors smooth / regularity) + 0 line crossings")
    elif not dual_ok:
        grade = "uncertified"
        grade_note = (f"dual crossing accounting mismatch (routing theory "
                      f"{router_pairs} vs geometric recheck {len(crossings)}) "
                      f"— theory and geometry must agree before a certificate "
                      f"is issued")
    else:
        grade = "uncertified"
        grade_note = ("hard gates not all passed or crossings > 2 — honestly "
                      "ungraded; a certificate bought with a relaxed budget "
                      "never poses as a finished product")
    # reverse-form gate (owner ruling; docs/adr/ADR-0009): a structural form that
    # was detected but abandoned (trial gate fail -> layered fallback)
    # disqualifies the certificate regardless of geometric hygiene --
    # "form misplacement is failing before any hygiene metric".  The
    # abandoned readings ride in on the meta form_fallback block; the
    # gate row is added here and best is never issued on a fallback.
    _form_fallback = scene.get("form_fallback")
    if _form_fallback:
        g["topology_form_fallback"] = False
        if grade == "best":
            grade = "uncertified"
        grade_note = (grade_note
                      + " | reverse-form gate: structural form detected "
                        "but abandoned -> "
                      + "; ".join(f"{f.get('mode')}: {f.get('reason')}"
                                  for f in _form_fallback))

    out = {
        "tool": "stdraw", "version": _PKG_VERSION, "layer": layer,
        "graph": graph_name,
        "n": len(ids), "m": len(edges),
        "coords": "delivered/rounded",
        "recipe": "auto-v2",
        "line_style": line_style,
        "placement": (scene.get("placement")
                      or ("ring-cycle" if ring_mode else
                          "column-chain" if column_mode else
                          "symmetric" if sym_mode else
                          "bowtie-vertex" if bowtie_mode else
                          "spine-wing" if spine_mode else
                          "comb-bilateral" if comb_mode else
                          "radial" if radial_mode else
                          "lens-chain" if lens_mode else "layered")),
        # ref-scrubbed: which structural rule fired and why, trial-gate outcome,
        # and whether the registered anchor-band legacy exemption applies —
        # the trigger-template audit trail (None for scenes without the trace,
        # e.g. hand-built scenes in tests).
        "mode_decision_trace": scene.get("mode_decision_trace"),
        # T1: --from-layout anchor provenance (auto vs user) — emitted only
        # when present (the manual path); the auto certificate stays
        # byte-for-byte unchanged.
        **({"from_layout": scene["from_layout"]}
           if scene.get("from_layout") else {}),
        # edge placement rules v1 certificate block (spec §6): emitted only
        # when the decision layer ran (auto path); violations recorded,
        # grading untouched (D4-A).
        **({"edge_rules": scene["edge_rules"]} if scene.get("edge_rules") else {}),
        # T14: DSL semantic hints record — emitted only when the graph
        # declares hints (hints-free graphs keep their bytes byte-for-byte)
        **({"hints": _hints_blk} if (_hints_blk := hints_block(graph, hint_status)) else {}),
        # @anchors designation accounting (0.10.1): emitted only when the
        # graph declares @anchors; per-edge request + delivered status +
        # fallback reason code, every "applied" claim re-checked against the
        # delivered artifact (anchor-free graphs keep their bytes).
        **({"anchor_designations": _anchors_blk}
           if (_anchors_blk := _designations_block(graph, scene)) else {}),
        # loop-direction arc default record (emitted only when the scope has
        # a loop-member line): honest delivery counts + fallback reasons
        **({"loop_arcs": scene["loop_arcs"]} if scene.get("loop_arcs") else {}),
        # @bow delivered-status accounting (user bow override layer): the
        # per-edge request/source/status records; the measured request vs
        # delivery sag numbers live in metrics.bow_delivery and the
        # bow_delivered gate.  Key absent without bow requests (bytes).
        **({"bow_requests": scene["bow_requests"]}
           if scene.get("bow_requests") else {}),
        "metrics": metrics,
        "gates": g,
        "gates_passed": f"{g_pass}/{n_gates}",
        "reports": reports,
        "grade": grade,
        "grade_note": grade_note,
        "proven_optimal": None,          # WS2 exact layer: see the exactness block
        "gap": None,
        "exactness": _exactness_block(exactness),
        "regularity": _regularity_block(graph, nodes),
        "honest_notes": notes + [
            "Hard-gate caliber: box press = 0 (1px margin), edge-box clearance >= 16px, "
            "smooth anchors, simple-graph regularity",
            "Mutual pairs (a<->b bidirectional edges): two-line minimum distance >= 4px "
            "(lens double-arc / parallel offset / outer detour; merging back into a "
            "double-arrowhead line is forbidden; card-piercing counting deduped per "
            "edge x card)",
            "Line-line visual coincidence pairs = 0 (any two lines running in parallel "
            "within <1px over >8px count as coincident; momentary meetings at endpoint "
            "anchors excluded; machine-checkable metric)",
            "Dual crossing accounting: the routing-theory per-edge hit count sum / 2 "
            "must equal the delivered-geometry recheck count; on mismatch the "
            "certificate is refused",
            "Routing math: obstacle avoidance = clearance-inflated obstacle visibility "
            "graph Dijkstra shortest path (exactly optimal on the graph; vs the true "
            "continuous-space shortest path around rounded-corner obstacles, at most "
            "(2 - pi/2) x inflation margin px more per hugging corner); smoothing = "
            "tangent arcs at bends (G1 tangent-continuous, bounded curvature); convex "
            "tangent arcs dip toward the obstacle side by r*(1/cos(theta/2) - 1), "
            "bounded by the inflation margin"],
        "no_zero_crossing_claim_for_all_graphs": (
            "CLDs are often non-planar; the crossing count is an objective-function "
            "minimization term, not a theorem guarantee. This certificate holds only "
            "for this graph and this layout"),
    }
    _cert_out_extensions(out, ring_mode, ring_nodes, metrics,
                         manual_mode, layered_mode, column_mode,
                         column_spine, sym_mode, symmetry, bowtie_mode,
                         spine_mode, spine_wing, lens_mode, lens)
    # Delivery-face confession (same caliber as certificate()):
    out["interactive"] = interactive
    out["drag_layer"] = drag_layer
    # Caliber confession (D1=C, WorkBuddy task 2026-11-11): additive
    # self-describing fields; grading implementation untouched.
    out["caliber"] = "v2-hardgates"
    out["grade_semantics"] = (
        "v2-hardgates caliber: best = 0 line crossings AND all "
        "placement-specific hard gates AND anchors_standard AND "
        "visual_crossings_zero AND dual crossing accounting; else "
        "uncertified (honest no-grade). Soft targets (crossings <= 2, row "
        "alignment) are layout objective-function report items, NOT "
        "certificate gates. Tokens: best | uncertified (2D certificate "
        "field); `3d` is a historical read-back token only, so pre-0.10.0 "
        "certificates still validate -- the 3D delivery path it described "
        "was removed in 0.10.0. "
        "second was removed in v0.7.15+ (logically unreachable). Single "
        "source: docs/grading-contract.md")
    out["blocking_gates"] = [k for k, v in g.items() if v is False]
    out["deliverable"] = bool(deliverable)
    if plz_l1:
        # additive L1 caliber annotation (L0 certificates keep the
        # original grade_semantics string byte-for-byte)
        out["grade_semantics"] = (
            out["grade_semantics"]
            + " | planarized L1 (docs/planarization-degrade-contract.md): "
            "crossed-certified = all L1 hard gates AND crossings_witnessed "
            "AND three_account_consistent (geometric recount == witness "
            "count == cr UB); anchors/regularity gates are N/A for the "
            "straight-line planarized drawing. Tokens: best | "
            "crossed-certified | uncertified")
    # D3 observability probe (S2-1, WorkBuddy task 2026-11-11): every
    # candidate main ring with the exact selection-key inputs, recorded on
    # the CERTIFICATE trace only (the layout meta trace stays byte-stable;
    # detection re-runs are deterministic and side-effect free).
    cand = _ring_candidates_block(graph)
    if cand is not None:
        tr = dict(out.get("mode_decision_trace") or {})
        tr["ring_candidates"] = cand
        out["mode_decision_trace"] = tr
    # T13: structured repair hints for every failing gate / report item —
    # emitted only when something failed (all-pass certificates keep their
    # bytes byte-for-byte). The detail rows live in `metrics`, not on the
    # scene top level (docs/adr/ADR-0020-repair-hint-edge-source.md).
    _rh = certificate_repair_hints(g, metrics)
    if _rh:
        out["repair_hints"] = _rh
    return out


def _ring_candidates_block(graph):
    """D3 observability probe (WorkBuddy task 2026-11-11, S2-1): re-run the
    deterministic ring detection and record EVERY candidate main ring with
    the exact selection-key inputs, plus which ring the alternative key
    (chord crossings first) would pick. Recording only: the selection key
    itself is frozen (S2-3 pending the owner's D3 ruling; docs/adr/ADR-0016)."""
    if graph is None:
        return None
    from .ringlayout import detect_ring
    why: dict = {}
    detect_ring(graph, why=why)
    rows = why.get("candidates")
    if not rows:
        return None
    sel = next((r for r in rows if r.get("selected")), None)
    alt = min(rows, key=lambda r: (r["chord_crossings"], -r["k"],
                                   r["ring"]))

    def _brief(r):
        return {"k": r["k"], "chord_crossings": r["chord_crossings"],
                "declared_loop": r["declared_loop"], "ring": r["ring"]}

    return {
        "note": ("observability probe only: all candidate main rings with "
                 "the selection-key inputs; the selection key is frozen "
                 "(D3 ring-selection ruling pending; docs/adr/ADR-0016)"),
        "selection_key": "(-k, chord_crossings, ring order)",
        "alternative_key": "(chord_crossings, -k, ring order)",
        "candidates": [{k: r[k] for k in
                        ("k", "chord_crossings", "declared_loop", "ring",
                         "selected")} for r in rows],
        "selected": _brief(sel) if sel else None,
        "alternative_winner": _brief(alt),
        "would_switch": bool(sel and sel["ring"] != alt["ring"]),
    }


_EXACT_SCOPE_NOTE = (
    "proven_optimal holds only relative to the model class defined in "
    "docs/crossing-exact.md sections 1-5: the good-drawing crossing-number "
    "caliber (adjacent edges do not cross, each pair at most once, no three "
    "edges through one point), the 2-edge-connected core family after safe "
    "reduction, and the planar-subgraph x full-embedding family covered by "
    "the B&B. No optimality claim is made over the full metric set or an "
    "arbitrary drawing space.")


def _exactness_block(exactness):
    """WS2 certificate exactness block: honestly marked computed=False when
    not computed."""
    if not exactness:
        return {"computed": False, "proven_optimal": None, "gap": None,
                "crossing_number": None, "lb": None, "coverage": None,
                "method": "crossing-number exactness not computed "
                          "(pass --exact to compute)", "scope": _EXACT_SCOPE_NOTE}
    return {
        "computed": True,
        "proven_optimal": bool(exactness.get("proven_optimal")),
        "gap": exactness.get("gap"),
        "crossing_number": exactness.get("crossing_number"),
        "lb": exactness.get("lb"),
        "coverage": exactness.get("coverage"),
        "method": exactness.get("method"),
        "witness_digest": len(json.dumps(exactness.get("witness") or [],
                                         ensure_ascii=False, sort_keys=True)),
        "scope": _EXACT_SCOPE_NOTE,
        "caliber_note": (
            "crossing_number is the crossing number cr(G) of the graph itself "
            "(a lower bound over arbitrary drawings); metrics.crossings is the "
            "crossing count of this layout (the value achieved). The two "
            "calibers differ: cr(G) = 0 only guarantees a 0-crossing drawing "
            "exists, not that this layout achieves it"),
    }


def _regularity_block(graph, nodes):
    """WS2 placement regularity block (structure-detection driven; definitions
    in stdraw/regularity.py and docs/crossing-exact.md section 6; all metrics
    computable and recomputable)."""
    if graph is None:
        return None
    try:
        from . import regularity
        positions = {v: (nodes[v]["x"], nodes[v]["y"]) for v in nodes}
        return regularity.regularity_report(graph, positions)
    except Exception:
        return None
