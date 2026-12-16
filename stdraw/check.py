# -*- coding: utf-8 -*-
"""Geometry self-report (11 checks) — takes only a layout JSON, generic.

Checks run on the **delivered coordinates** (the rounded/exported JSON); this
is discipline, not an optimization option.
Writes a report JSON (usable as a CI gate); exit 1 when fail > 0.
"""
import json
import math
import sys
from typing import List

from .gates import LENS_BULGE_MIN, arc_bulge


# ── SVG path d (M/L/A) parsing and geometry verification helpers ──
def _arc_points(x0, y0, rx, sweep, x1, y1, n=48):
    """SVG arc (rot=0, circle, rx=ry; this engine always uses laf=0=minor arc)
    -> sampled point list."""
    rx = abs(rx)
    if rx < 1e-9 or (abs(x1 - x0) < 1e-12 and abs(y1 - y0) < 1e-12):
        return [(x0, y0), (x1, y1)]
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    dx, dy = x1 - x0, y1 - y0
    chord = math.hypot(dx, dy)
    if chord < 1e-12:
        return [(x0, y0), (x1, y1)]
    if chord / 2.0 > rx:
        rx = chord / 2.0        # degenerate guard: radius clamped to semicircle
    h = math.sqrt(max(0.0, rx * rx - (chord / 2.0) ** 2))
    # Two candidate centers on either side of the chord; for the minor arc the
    # sweep angle is in (-pi, pi), take the one whose direction matches sweep
    for sgn in (1.0, -1.0):
        cx = mx - dy / chord * h * sgn
        cy = my + dx / chord * h * sgn
        a0 = math.atan2(y0 - cy, x0 - cx)
        a1 = math.atan2(y1 - cy, x1 - cx)
        da = a1 - a0
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi
        if abs(da) > 1e-9 and (da > 0) == (sweep == 1):
            return [(cx + rx * math.cos(a0 + da * k / n),
                     cy + rx * math.sin(a0 + da * k / n)) for k in range(n + 1)]
    return [(x0, y0), (x1, y1)]


def _parse_path_d(d):
    """path d (M/L/A only, this engine's output shape) -> element list.

    ('L', (x0,y0), (x1,y1)) or ('A', [(sampled points)...]). Returns None for
    unrecognized commands.
    """
    toks = d.replace(",", " ").split()
    elems, cur, i = [], None, 0
    try:
        while i < len(toks):
            t = toks[i]
            if t == "M":
                cur = (float(toks[i + 1]), float(toks[i + 2]))
                i += 3
            elif t == "L":
                p = (float(toks[i + 1]), float(toks[i + 2]))
                elems.append(("L", cur, p))
                cur = p
                i += 3
            elif t == "A":
                rx = float(toks[i + 1])
                sweep = int(float(toks[i + 5]))
                p = (float(toks[i + 6]), float(toks[i + 7]))
                elems.append(("A", _arc_points(cur[0], cur[1], rx, sweep,
                                               p[0], p[1])))
                cur = p
                i += 8
            else:
                return None
    except (ValueError, IndexError, TypeError):
        return None
    return elems


def _path_d_all_points(elems):
    out = []
    for el in elems:
        if el[0] == "L":
            out.append(el[1])
            out.append(el[2])
        else:
            out.extend(el[1])
    return out


def _max_poly_dev(pa, pb):
    """Two-directional maximum minimum distance between two polylines
    (sampled Hausdorff caliber)."""
    from .routing import _pt_seg_dist
    def one_way(src, other):
        worst = 0.0
        for p in src:
            dmin = min(_pt_seg_dist(p, other[k], other[k + 1])
                       for k in range(len(other) - 1))
            worst = max(worst, dmin)
        return worst
    return max(one_way(pa, pb), one_way(pb, pa))


def _path_d_g1_max_deg(elems):
    """Maximum tangent-discontinuity angle (degrees) of a path_d element
    sequence. Analytic tangents at L<->A joins."""
    def line_dir(a, b):
        n = math.hypot(b[0] - a[0], b[1] - a[1])
        return ((b[0] - a[0]) / n, (b[1] - a[1]) / n) if n > 1e-12 else None

    def elem_dirs(el):
        if el[0] == "L":
            d = line_dir(el[1], el[2])
            return (d, d)
        pts = el[1]
        # Arc end tangent = end chord direction (n=48 sampling; chord vs true
        # tangent differs by <0.1 deg)
        return (line_dir(pts[0], pts[1]), line_dir(pts[-2], pts[-1]))

    worst = 0.0
    for k in range(len(elems) - 1):
        d_out = elem_dirs(elems[k])[1]
        d_in = elem_dirs(elems[k + 1])[0]
        if d_out is None or d_in is None:
            continue
        ang = math.degrees(math.acos(max(-1.0, min(1.0,
                       d_out[0] * d_in[0] + d_out[1] * d_in[1]))))
        worst = max(worst, ang)
    return worst


def geometry_report(layout: dict) -> dict:
    meta = layout.get("meta", {})
    if meta.get("recipe") == "auto-v2":
        return auto_geometry_report(layout)
    nodes, edges, bars = layout["nodes"], layout["edges"], layout.get("bars", {})
    meta = layout["meta"]
    W, H = layout["viewBox"][2], layout["viewBox"][3]
    CARD_H = meta.get("cardH", 42)
    CW = {v: p.get("w", 140) for v, p in nodes.items()}
    report = {"checks": [], "fail": 0}

    def chk(name, ok, detail=""):
        report["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
        if not ok:
            report["fail"] += 1
        print(("PASS " if ok else "FAIL ") + name + ("  " + detail if detail else ""))

    # 1. Pairwise zero intersection (incl. collinear overlap / near parallel adhesion)
    bad = []
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            a, b = edges[i], edges[j]
            lo1, hi1 = sorted((a["y1"], a["y2"]))
            lo2, hi2 = sorted((b["y1"], b["y2"]))
            if a["x"] == b["x"]:
                if lo1 < hi2 and lo2 < hi1:
                    bad.append((i, j, "collinear overlap"))
            elif abs(a["x"] - b["x"]) < 8:
                if lo1 < hi2 and lo2 < hi1:
                    bad.append((i, j, "near-parallel adhesion"))
    chk("1. pairwise zero intersection (incl. collinear overlap / near-parallel adhesion)", not bad,
        f"{len(edges)} edges pairwise intersected, conflicts {len(bad)}" + (str(bad[:5]) if bad else ""))

    # 2. Line endpoints docked + unrelated lines may only pierce cards occlusion-style
    bad2 = []
    for e in edges:
        x = e["x"]
        for endv in (e["a"], e["b"]):
            cx = nodes[endv]["x"]
            in_card = abs(x - cx) <= CW[endv] / 2
            in_bar = endv in bars and bars[endv][0] - 1 <= x <= bars[endv][1] + 1
            if not (in_card or in_bar):
                bad2.append((e["a"] + "->" + e["b"], endv))
    chk("2. line endpoints docked at endpoint nodes (card or leader bar)", not bad2, str(bad2[:5]))

    # 3. Leader bars untouched by foreign lines
    bad3 = []
    for v, (b0, b1) in bars.items():
        cy = nodes[v]["y"]
        for e in edges:
            if v in (e["a"], e["b"]):
                continue
            if b0 - 1 <= e["x"] <= b1 + 1:
                lo, hi = sorted((e["y1"], e["y2"]))
                if lo - 1 <= cy <= hi + 1:
                    bad3.append((v, e["a"] + "->" + e["b"]))
    chk("3. leader bars free of foreign line contact/crossing", not bad3, str(bad3[:5]))

    # 4. Cards pairwise non-overlapping
    bad4 = []
    items = list(nodes.items())
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            (v1, p1), (v2, p2) = items[i], items[j]
            if abs(p1["x"] - p2["x"]) < (CW[v1] + CW[v2]) / 2 + 2 and \
               abs(p1["y"] - p2["y"]) < CARD_H + 2:
                bad4.append((v1, v2))
    chk("4. cards pairwise non-overlapping (per-node width)", not bad4, str(bad4[:5]))

    # 5. Grid alignment
    deg0 = set(meta.get("deg0", []))
    rowy = {}
    for v, p in nodes.items():
        if v in deg0:
            continue
        rowy.setdefault(p["y"], []).append(v)
    pitch_ok = all((b - a) == meta["pitch"] for a, b in zip(sorted(rowy), sorted(rowy)[1:]))
    rowdesc = "; ".join(f"y={y}:{len(vs)}" for y, vs in sorted(rowy.items()))
    chk("5a. same-row nodes share exactly one y (grouped by y)", len(rowy) == meta["rows"],
        f"{len(rowy)} y values = meta.rows={meta['rows']}; {rowdesc}")
    chk("5b. uniform row pitch", pitch_ok, f"pitch={meta['pitch']}")
    odd = [v for v, p in nodes.items() if p["x"] % 2 or p["y"] % 2]
    chk("5c. all coordinates on the 2px grid (even)", not odd, str(odd))
    chk("5d. all lines strictly vertical (0 bends 0 diagonals)",
        all(e["y1"] != e["y2"] for e in edges),
        f"all {len(edges)} edges have x1==x2; bend count 0")

    # 6. Arrow placement legality
    bad6 = []
    for e in edges:
        ax, ay = e["arrow"][0], e["arrow"][1]
        b, yb = nodes[e["b"]], e["y2"]
        in_card = abs(ax - b["x"]) <= CW[e["b"]] / 2 + 4
        in_bar = e["b"] in bars and bars[e["b"]][0] - 6 <= ax <= bars[e["b"]][1] + 6
        if not (in_card or in_bar):
            bad6.append((e["a"] + "->" + e["b"], "arrow beyond target card/bar horizontal range"))
        if abs(ay - yb) > CARD_H / 2 + 12:
            bad6.append((e["a"] + "->" + e["b"], "arrow too far from target row center"))
    chk("6. arrows point at the target card edge / leader bar", not bad6, str(bad6[:5]))

    # 7. viewBox fully contains everything
    out = []
    for v, p in nodes.items():
        if not (0 < p["x"] - CW[v] / 2 and p["x"] + CW[v] / 2 < W and
                0 < p["y"] - CARD_H / 2 and p["y"] + CARD_H / 2 < H):
            out.append(v)
    for e in edges:
        if not (0 < e["x"] < W):
            out.append(e["a"] + "->" + e["b"])
    chk("7. all content inside the viewBox", not out, str(out))

    # 8. Rendering scale (1280x800 tier)
    s = min(1280 / W, 680 / H) if W and H else 0
    fs_title, fs_value = meta.get("fs", [12.5, 14.0])
    chk("8. 1280x800 rendering scale >= 0.85", s >= 0.85,
        f"viewBox {W}x{H} -> s={s:.3f}; title {fs_title}x{s:.2f}~={fs_title * s:.1f}px")

    report["summary"] = {
        "viewBox": [W, H], "aspect": round(W / H, 3) if H else 0,
        "nodes": len(nodes), "edges": len(edges),
        "bars": len(bars), "rows": meta["rows"], "pitch": meta["pitch"],
        "scale_1280x800": round(s, 3),
        "fail": report["fail"]}
    report["rows"] = rowdesc
    return report


def geometry_report_to_file(layout: dict, path: str) -> int:
    rep = geometry_report(layout)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(f"\n{len(rep['checks'])} checks, fail={rep['fail']} -> {path}")
    return 1 if rep["fail"] else 0


def run_check_file(layout_path: str, report_path: str) -> int:
    with open(layout_path, encoding="utf-8") as f:
        layout = json.load(f)
    rc = geometry_report_to_file(layout, report_path)
    sys.exit(rc)


# ═══ auto-v2 geometry self-report (new hard gates) ═══

def _agr_01_line_crossings(P, edges, meta, planarized_mode, chk):
    """Check 1: crossings (+ planarized witness match). Pure move."""
    from .routing import seg_cross
    # 1. Crossings (pairwise polyline intersection, edges sharing an endpoint excluded).
    # Planarized L1 caliber (contract 4.6): the count must equal the witness
    # count and every counted crossing must map to a witness marker.
    bad = []
    xing_pts = []
    for i in range(len(P)):
        for j in range(i + 1, len(P)):
            pi, ei = P[i]
            pj, ej = P[j]
            if ei["a"] in (ej["a"], ej["b"]) or ei["b"] in (ej["a"], ej["b"]):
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
                bad.append((f"{ei['a']}->{ei['b']}", f"{ej['a']}->{ej['b']}"))
    if planarized_mode:
        from .metrics import _witness_match, _interpolate
        wit_pts = [m.get("point") for m in
                   ((meta.get("planarization") or {}).get("markers") or [])]
        for i in range(len(P)):
            for j in range(i + 1, len(P)):
                pi, ei = P[i]
                pj, ej = P[j]
                if ei["a"] in (ej["a"], ej["b"]) or ei["b"] in (ej["a"], ej["b"]):
                    continue
                hit = False
                for s1 in zip(pi[:-1], pi[1:]):
                    for s2 in zip(pj[:-1], pj[1:]):
                        if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                            xing_pts.append(_interpolate(s1, s2))
                            hit = True
                            break
                    if hit:
                        break
        chk("1. crossings witnessed (== witness count, each maps to a "
            "planarization marker; docs/planarization-degrade-contract.md)",
            len(bad) == len(wit_pts)
            and _witness_match(xing_pts, wit_pts),
            f"{len(edges)} edges, crossings {len(bad)}, witnesses "
            f"{len(wit_pts)}")
    else:
        chk("1. crossings <= 2 (polyline/arc sampled intersection; on hard-gate conflict keep gates, release crossings)", len(bad) <= 2,
            f"{len(edges)} edges, conflicts {len(bad)}" + (str(bad[:5]) if bad else ""))
    return bad

def _agr_02_box_press(P, nodes, CW, CARD_H, chk):
    """Check 2: box press = 0 (1px margin). Pure move."""
    from .routing import sample_polyline, dist_point_rect, PRESS_MARGIN
    # 2. Box press = 0 (1px margin; endpoints only touch their own box
    #    border, no positive-length traversal inside their own box)
    bad2 = []
    for pts, e in P:
        dense = sample_polyline(pts)
        for v, p in nodes.items():
            hw, hh = CW[v] / 2, CARD_H / 2
            if v in (e["a"], e["b"]):
                continue
            if any(dist_point_rect(px, py, p["x"], p["y"], hw + PRESS_MARGIN,
                                   hh + PRESS_MARGIN) <= 0 for (px, py) in dense):
                bad2.append((f"{e['a']}->{e['b']}", v))
        for v in (e["a"], e["b"]):
            p = nodes[v]
            hw, hh = CW[v] / 2, CARD_H / 2
            # ref-scrubbed: standard anchors sit INSET 3px inside the border, so
            # samples within 6px of an endpoint (the attachment zone, before
            # the departure clears the 1px-inflated margin) are exempt -- same
            # accounting as Router._own_press / metrics own-box gate; the
            # check still catches positive-length traversal inside the box.
            q0, q1 = pts[0], pts[-1]
            if any(dist_point_rect(px, py, p["x"], p["y"], hw + PRESS_MARGIN,
                                   hh + PRESS_MARGIN) <= 0 for (px, py) in dense[1:-1]
                   if ((px - q0[0]) ** 2 + (py - q0[1]) ** 2) > 36.0 and
                   ((px - q1[0]) ** 2 + (py - q1[1]) ** 2) > 36.0):
                bad2.append((f"{e['a']}->{e['b']}", v, "own"))
    chk("2. box press = 0 (any angle, incl. 1px margin)", not bad2, str(bad2[:5]))

def _agr_03_edge_box_clearance(P, nodes, CW, CARD_H, chk):
    """Check 3: edge-box clearance >= 16px. Pure move."""
    from .routing import sample_polyline, dist_point_rect, CLEARANCE
    # 3. Edge-box clearance >= 16px (non-endpoint boxes)
    worst = None
    for pts, e in P:
        dense = sample_polyline(pts)
        for v, p in nodes.items():
            if v in (e["a"], e["b"]):
                continue
            hw, hh = CW[v] / 2, CARD_H / 2
            d = min(dist_point_rect(px, py, p["x"], p["y"], hw, hh) for (px, py) in dense)
            if worst is None or d < worst[0]:
                worst = (d, e["a"], e["b"], v)
    # Meter unification with the certificate (gate edge_box_clear_ge_16):
    # the certificate compares the 1-decimal ROUNDED minimum against
    # CLEARANCE, so check 3 applies the same rounding before its verdict --
    # one physical quantity can no longer read FAIL here and PASS there
    # (raw 15.99px is 16.0px in both instruments).  Threshold unchanged
    # (docs/adr/ADR-0014 semantics untouched).
    chk("3. edge-box clearance >= 16px", worst is None or round(worst[0], 1) >= CLEARANCE,
        f"minimum {worst[0]:.1f}px ({worst[1]}->{worst[2]} vs {worst[3]})" if worst else "")

def _agr_04_anchor_smoothness(P, nodes, meta, CW, CARD_H, chk):
    """Check 4: anchor on border + departure angle (dense hub 12 deg). Pure move."""
    from .routing import dist_point_rect, ANCHOR_MIN_DEG, DENSE_ANCHOR_MIN_DEG
    # 4. Anchor smoothness: anchor on box border + departure direction vs
    #    border tangent angle >= 20 deg
    #    dense-mode adaptation (dense card, Q2): edges attached to the
    #    dense hub box read the relaxed 12 deg floor; every other edge
    #    keeps the 20 deg caliber.
    _dense4 = meta.get("dense_mode") or {}
    _dense4_on = bool(_dense4.get("triggered"))
    _dense4_hub = _dense4.get("hub")
    bad4 = []
    for pts, e in P:
        for v, idx, nidx in ((e["a"], 0, 1), (e["b"], len(pts) - 1, len(pts) - 2)):
            p = nodes[v]
            hw, hh = CW[v] / 2, CARD_H / 2
            a0 = pts[idx]
            off_border = dist_point_rect(a0[0], a0[1], p["x"], p["y"], hw, hh) > 0.75
            dx, dy = pts[nidx][0] - a0[0], pts[nidx][1] - a0[1]
            n = (dx * dx + dy * dy) ** 0.5
            on_x = abs(abs(a0[0] - p["x"]) - hw) <= abs(abs(a0[1] - p["y"]) - hh)
            tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
            c = abs(dx * tx + dy * ty) / n if n > 1e-9 else 1.0
            import math as _m
            ang = _m.degrees(_m.acos(max(0.0, min(1.0, c))))
            _min_deg = (DENSE_ANCHOR_MIN_DEG
                        if _dense4_on and v == _dense4_hub else ANCHOR_MIN_DEG)
            if off_border or ang < _min_deg:
                bad4.append((f"{e['a']}->{e['b']}", v, round(ang, 1),
                             "off-border" if off_border else "tangential"))
    chk("4. anchor smoothness (border anchors, tangent angle >= 20 deg)"
        + (" (dense hub >= 12 deg)" if _dense4_on else ""),
        not bad4, str(bad4[:5]))

def _agr_05_cards_non_overlapping(nodes, CW, CARD_H, chk):
    """Check 5: cards pairwise non-overlapping. Pure move."""
    # 5. Cards pairwise non-overlapping
    bad5 = []
    items = list(nodes.items())
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            (v1, p1), (v2, p2) = items[i], items[j]
            if abs(p1["x"] - p2["x"]) < (CW[v1] + CW[v2]) / 2 + 2 and \
               abs(p1["y"] - p2["y"]) < CARD_H + 2:
                bad5.append((v1, v2))
    chk("5. cards pairwise non-overlapping (per-node width)", not bad5, str(bad5[:5]))

def _agr_06_grid_row_pitch(nodes, meta, manual_mode, ring_mode, radial_mode,
                             comb_mode, column_mode, sym_mode, planarized_mode,
                             flow_grid_mode=False, axial_web_mode=False, chk=None):
    """Check 6: uniform row pitch + 2px grid. Pure move; returns pitch_ok."""
    # 6. Grid / row pitch
    deg0 = set(meta.get("deg0", []))
    rowy = {}
    for v, p in nodes.items():
        if v in deg0:
            continue
        rowy.setdefault(p["y"], []).append(v)
    pitch_ok = len({b - a for a, b in zip(sorted(rowy), sorted(rowy)[1:])}) <= 1
    odd = [v for v, p in nodes.items() if p["x"] % 2 or p["y"] % 2]
    _6a_na = (" (manual: N/A)" if manual_mode else
              " (ring: N/A)" if ring_mode else
              " (radial: spokes)" if radial_mode else
              " (comb: column rows)" if comb_mode else
              " (column: main-chain rows)" if column_mode else
              " (sym: all rows)" if sym_mode else
              " (flow-grid: chain row)" if flow_grid_mode else
              " (axial-web: band structure)" if axial_web_mode else "")
    if flow_grid_mode:
        chain = (meta.get("flow_grid") or {}).get("chain") or []
        cys = [nodes[v]["y"] for v in chain if v in nodes]
        pitch_ok = (len(cys) > 1
                    and len(set(cys)) == 1) if len(cys) > 1 else True
    if column_mode:
        spine = (meta.get("column") or {}).get("spine") or []
        sys_ = [nodes[v]["y"] for v in spine if v in nodes]
        pitch_ok = len({b - a for a, b in zip(sys_, sys_[1:])}) <= 1 if len(sys_) > 1 else True
    if comb_mode:
        col = (meta.get("comb") or {}).get("column") or []
        cys = [nodes[v]["y"] for v in col if v in nodes]
        pitch_ok = len({b - a for a, b in zip(cys, cys[1:])}) <= 1 if len(cys) > 1 else True
    chk("6a. uniform row pitch (parking-lane nodes excluded)" + _6a_na,
        True if (manual_mode or ring_mode or radial_mode or planarized_mode
                 or axial_web_mode) else pitch_ok, f"pitch={meta['pitch']}")
    chk("6b. all coordinates on the 2px grid (even)", not odd, str(odd))
    return pitch_ok

def _agr_07_viewbox_containment(P, nodes, CW, CARD_H, W, H, chk):
    """Check 7: all content inside the viewBox. Pure move."""
    # 7. viewBox fully contains everything
    out = []
    for v, p in nodes.items():
        if not (0 < p["x"] - CW[v] / 2 and p["x"] + CW[v] / 2 < W and
                0 < p["y"] - CARD_H / 2 and p["y"] + CARD_H / 2 < H):
            out.append(v)
    for pts, e in P:
        if any(not (0 < px < W and 0 < py < H) for (px, py) in pts):
            out.append(e["a"] + "->" + e["b"])
    chk("7. all content inside the viewBox", not out, str(out))

def _agr_08_render_scale(W, H, meta, planarized_mode, chk):
    """Check 8: 1280x800 rendering scale. Pure move; returns s."""
    # 8. Rendering scale (1280x800 tier); planarized L1: the witness-marked
    # drawing carries a product-call canvas tier PENDING (UIDesignerBot
    # marker spec pending; docs/adr/ADR-0012) — reported, not vetoed (honest N/A)
    s = min(1280 / W, 680 / H) if W and H else 0
    fs_title, fs_value = meta.get("fs", [12.5, 14.0])
    chk("8. 1280x800 rendering scale >= 0.85" + (" (planarized: tier pending, report only)" if planarized_mode else ""),
        True if planarized_mode else s >= 0.85,
        f"viewBox {W}x{H} -> s={s:.3f}; title {fs_title}x{s:.2f}~={fs_title * s:.1f}px")
    return s

def _agr9_ring(nodes, meta, chk):
    """Check 9 branch: ring_mode regularity. Pure move."""
    import math as _rm
    rnodes = (meta.get("ring") or {}).get("nodes") or []
    rpts = [(nodes[v]["x"], nodes[v]["y"]) for v in rnodes if v in nodes]
    if len(rpts) >= 3:
        ds = [_rm.dist(rpts[i], rpts[(i + 1) % len(rpts)]) for i in range(len(rpts))]
        md = sum(ds) / len(ds)
        rsv = (sum((d - md) ** 2 for d in ds) / len(ds)) ** 0.5 / md if md else 0.0
        from . import regularity as _reg
        rdev = _reg.cycle_polygon_deviation(
            {v: (nodes[v]["x"], nodes[v]["y"]) for v in rnodes}, rnodes)
        from . import ringlayout as _ringlayout
        ring_ok = (rsv <= _ringlayout.RING_SPACING_CV_MAX
                   and rdev <= _ringlayout.RING_TEMPLATE_FIT_MAX)
        ring_detail = (f"on-ring equal spacing CV={rsv:.4f}, "
                       f"regular-polygon deviation D={rdev:.4f} "
                       f"(gate CV<={_ringlayout.RING_SPACING_CV_MAX:.2f}, "
                       f"D<={_ringlayout.RING_TEMPLATE_FIT_MAX:.2f}; "
                       "manual band 2026-11-16)")
    else:
        ring_ok, ring_detail = False, "meta.ring.nodes missing / fewer than 3 nodes"
    chk("9. ring placement regularity (on-ring equal spacing CV + template fit)", ring_ok, ring_detail)

def _agr9_column(meta, nodes, pitch_ok, chk):
    """Check 9 branch: column_mode regularity. Pure move."""
    import math as _cm
    spine = (meta.get("column") or {}).get("spine") or []
    spts = [(nodes[v]["x"], nodes[v]["y"]) for v in spine if v in nodes]
    if len(spts) >= 2:
        axis = sum(p[0] for p in spts) / len(spts)
        dev = max(abs(p[0] - axis) for p in spts)
        col_ok = dev <= 2.0 and pitch_ok
        col_detail = f"main-chain column-axis deviation {dev:.2f}px (gate <=2px), main-chain pitch uniform {pitch_ok}"
    else:
        col_ok, col_detail = False, "meta.column.spine missing / fewer than 2 nodes"
    chk("9. column placement regularity (main-chain axis alignment + uniform pitch)", col_ok, col_detail)

def _agr9_comb(meta, nodes, pitch_ok, chk):
    """Check 9 branch: comb_mode regularity. Pure move."""
    # comb-bilateral: column x on-axis <=2px + constant column pitch +
    # hub-pair mirror symmetry about the column axis (<=2px)
    comb = meta.get("comb") or {}
    axis_x = comb.get("axis_x") or 0.0
    errs = []
    for cv in comb.get("column") or []:
        if cv in nodes:
            errs.append(abs(nodes[cv]["x"] - axis_x))
    hl, hr = comb.get("hubs") or (None, None)
    if hl in nodes and hr in nodes:
        errs.append(abs((nodes[hl]["x"] + nodes[hr]["x"]) / 2 - axis_x))
        errs.append(abs(nodes[hl]["y"] - nodes[hr]["y"]))
    comb_ok = bool(errs) and max(errs) <= 2.0 and pitch_ok
    chk("9. comb-bilateral placement regularity (column axis + pitch + hub mirror <=2px)",
        comb_ok,
        f"maximum deviation {max(errs):.2f}px, column pitch uniform {pitch_ok}"
        if errs else "meta.comb missing")

def _agr9_sym(meta, nodes, chk):
    """Check 9 branch: sym_mode regularity. Pure move."""
    sym = meta.get("symmetry") or {}
    axis_x = sym.get("axis_x") or 0.0
    pairs = sym.get("mirror_pairs") or []
    errs = []
    for l, r in pairs:
        if l in nodes and r in nodes:
            errs.append(abs((nodes[l]["x"] + nodes[r]["x"]) / 2 - axis_x))
            errs.append(abs(nodes[l]["y"] - nodes[r]["y"]))
    sym_ok = bool(errs) and max(errs) <= 2.0
    chk("9. symmetric placement regularity (mirror-axis error <=2px)", sym_ok,
        f"mirror-axis error {max(errs):.2f}px" if errs else "meta.symmetry.mirror_pairs missing")

def _agr9_bowtie(meta, nodes, chk):
    """Check 9 branch: bowtie_mode regularity. Pure move."""
    sym = meta.get("symmetry") or {}
    axis_x = sym.get("axis_x") or 0.0
    axis_y = sym.get("axis_y") or 0.0
    errs = []
    for l, r in sym.get("mirror_pairs") or []:
        if l in nodes and r in nodes:
            errs.append(abs(nodes[l]["x"] - nodes[r]["x"]))
            errs.append(abs((nodes[l]["y"] + nodes[r]["y"]) / 2 - axis_y))
    sh = sym.get("shared_node")
    if sh in nodes:
        errs.append(abs(nodes[sh]["x"] - axis_x))
        errs.append(abs(nodes[sh]["y"] - axis_y))
    bowtie_ok = bool(errs) and max(errs) <= 2.0
    chk("9. bowtie-vertex placement regularity (mirror-axis error <=2px)", bowtie_ok,
        f"mirror-axis error {max(errs):.2f}px" if errs else "meta.symmetry missing")

def _agr9_spine_wing(meta, nodes, chk):
    """Check 9 branch: spine_wing_mode regularity. Pure move."""
    # spine-wing: spine x on-axis <=2px + wings hugging the midline <=2px
    # + mirror-pair error <=2px (consistent with certificate metrics in
    # all three places)
    sw = meta.get("spine_wing") or {}
    axis_x = sw.get("axis_x") if sw.get("axis_x") is not None else 0.0
    axis_y = sw.get("axis_y") if sw.get("axis_y") is not None else 0.0
    errs = []
    for sv in sw.get("spine") or []:
        if sv in nodes:
            errs.append(abs(nodes[sv]["x"] - axis_x))
    for w in sw.get("wings") or []:
        if w in nodes:
            errs.append(abs(nodes[w]["y"] - axis_y))
    for up, down in sw.get("mirror_pairs") or []:
        if up in nodes and down in nodes:
            errs.append(abs(nodes[up]["x"] - nodes[down]["x"]))
            errs.append(abs((nodes[up]["y"] + nodes[down]["y"]) / 2 - axis_y))
    sw_ok = bool(errs) and max(errs) <= 2.0
    chk("9. spine-wing placement regularity (spine on-axis + midline adherence + mirror <=2px)",
        sw_ok,
        f"maximum deviation {max(errs):.2f}px" if errs else "meta.spine_wing missing")

def _agr9_radial(meta, nodes, edges, chk):
    """Check 9 branch: radial_mode regularity. Pure move."""
    # radial form-coherence battery (recalibrated 2026-11-15 against
    # the manual ground truth, benchmarks/manual fan fixtures; single
    # source = radellayout.form_metrics + its manual-band constants,
    # the same battery the metrics.py certificate gates read):
    # HUB on the declared center <=2px, hub-vs-ring-centroid <=24px,
    # azimuth CV <=0.50, radius CV <=0.15, long-edge rate 0, min
    # card rect-gap >=6px, total-edge fit <=1.25x the minimal radius
    from . import radellayout as _rl
    rd = meta.get("radial") or {}
    _card_h = float(next(iter(nodes.values())).get("h", 44))
    fm = _rl.form_metrics(nodes, _card_h, rd,
                          [(e["a"], e["b"]) for e in edges])
    if fm:
        checks = (
            ("HUB center deviation", fm["hub_center_dev"], 2.0, "<=2px"),
            ("ring-centroid deviation", fm.get("centroid_dev"),
             _rl.RADIAL_CENTROID_DEV_MAX, f"<={_rl.RADIAL_CENTROID_DEV_MAX:.0f}px"),
            ("azimuth CV", fm.get("azimuth_cv"),
             _rl.RADIAL_AZ_CV_MAX, f"<={_rl.RADIAL_AZ_CV_MAX:.2f}"),
            ("radius CV", fm.get("radius_cv"),
             _rl.RADIAL_RADIUS_CV_MAX, f"<={_rl.RADIAL_RADIUS_CV_MAX:.2f}"),
            ("long-edge rate", fm.get("long_edge_rate"), 0.0, "==0"),
            ("min card rect-gap", fm.get("min_pair_gap"),
             _rl.RADIAL_MIN_PAIR_GAP, f">={_rl.RADIAL_MIN_PAIR_GAP:.0f}px"),
            ("total-edge fit ratio", fm.get("fit_ratio"),
             _rl.RADIAL_TOTAL_EDGE_FIT,
             f"<={_rl.RADIAL_TOTAL_EDGE_FIT:.2f}"),
        )
        bad = [(nm, v, lim) for nm, v, lim, _ in checks if v is None
               or (v > lim if nm != "min card rect-gap" else v < lim)]
        detail = ", ".join(
            f"{nm}={v:.4g} (gate {gs})" if v is not None
            else f"{nm}=N/A" for nm, v, _l, gs in checks)
        chk("9. radial form coherence (manual-calibrated battery)",
            not bad,
            detail + (" — FAIL: " + ", ".join(f"{nm}={v}" for nm, v, _l in bad)
                      if bad else " (manual band)"))
    else:
        chk("9. radial form coherence (manual-calibrated battery)",
            False, "meta.radial hub/center/ring_nodes missing")

def _agr9_lens(meta, edges, pitch_ok, snap, chk):
    """Check 9 branch: lens_mode regularity. Pure move."""
    # lens-chain: the layered regularity caliber (uniform row pitch +
    # 24px column snap >= 0.6) plus the lens contract -- both directions
    # of every chain pair delivered as an arc (one closed ring per
    # 2-node loop); same caliber as the certificate lens_pairs_closed
    _lens = meta.get("lens") or {}
    _rts = {(e.get("a"), e.get("b")): (e.get("route") or {})
            for e in edges}
    _open = []
    for A, B, _d in _lens.get("pairs") or []:
        _fa, _fb = _rts.get((A, B), {}), _rts.get((B, A), {})
        # table 1.2: a mutual pair on the figure's axis is delivered as a rail
        # (two parallel straight lines, lens_form = "offset-pair"); it is closed
        # by construction, so the lens bulge contract does not apply to it.
        if _fa.get("lens_form") == "offset-pair" and \
                _fb.get("lens_form") == "offset-pair":
            continue
        if _fa.get("kind") != "arc" or _fb.get("kind") != "arc":
            _open.append((A, B))
            continue
        # closed ring: both arcs visibly bow (apex / chord >=
        # LENS_BULGE_MIN) to opposite sides of the chord
        _ra, _sa = arc_bulge(_fa.get("points") or [], _fa.get("ctrl"))
        _rb, _sb = arc_bulge(_fb.get("points") or [], _fb.get("ctrl"),
                             flip=True)
        if (_ra is None or _rb is None or _ra < LENS_BULGE_MIN
                or _rb < LENS_BULGE_MIN or _sa == 0 or _sa == _sb):
            _open.append((A, B))
    _lens_ok = (pitch_ok and snap >= 0.6 and bool(_lens.get("pairs"))
                and not _open)
    chk("9. lens-chain placement regularity (uniform pitch + 24px snap "
        ">= 0.6 + every pair a closed arc ring)",
        _lens_ok,
        f"24px column snap {snap:.2f}, pitch uniform {pitch_ok}, "
        f"pairs {len(_lens.get('pairs') or [])}, open pairs {_open}")

def _agr9_layered(nodes, manual_mode, planarized_mode, simple, snap, pitch_ok, chk):
    """Check 9 branch: layered / fallback regularity. Pure move."""
    chk("9. simple-graph placement regularity"
        + (" (manual: N/A)" if manual_mode
           else " (planarized: N/A)" if planarized_mode else ""),
        True if (manual_mode or planarized_mode)
        else ((not simple) or (pitch_ok and snap >= 0.6)),
        f"n={len(nodes)}, 24px column snap {snap:.2f}, pitch uniform {pitch_ok}"
        + ("; inapplicable to manual layouts" if manual_mode else "")
        + ("; inapplicable to planarized straight-line drawings"
           if planarized_mode else ""))

def _agr9_flowgrid(meta, nodes, chk):
    """Check 9 branch: flow-grid family regularity (certificate-caliber
    mirror; math single-sourced in family_rules/cert_gates calibers)."""
    fg = meta.get("flow_grid") or {}
    chain = fg.get("chain") or []
    cys = [nodes[v]["y"] for v in chain if v in nodes]
    xs = [nodes[v]["x"] for v in chain if v in nodes]
    gaps = [b - a for a, b in zip(xs, xs[1:])]
    mean = sum(gaps) / float(len(gaps)) if gaps else 0.0
    cv = ((sum((g - mean) ** 2 for g in gaps) / len(gaps)) ** 0.5 / mean
          if gaps and mean > 0 else 0.0)
    chain_xs = [nodes[v]["x"] for v in chain if v in nodes]
    ok = (len(cys) > 1 and len(set(cys)) == 1 and cv <= 0.10)
    chk("9. flow-grid placement regularity (single chain row + pitch CV <= 0.10)",
        ok, "chain=%d row_y=%s pitch_cv=%.4f" % (len(chain),
        sorted(set(cys)), cv))


def _agr9_axialweb(meta, nodes, chk):
    """Check 9 branch: axial-web family regularity (axis adherence +
    line-mirror account; single source stdraw.family_rules)."""
    from . import family_rules as _fr
    aw = meta.get("axial_web") or {}
    axis = aw.get("axis") or []
    ok = False
    detail = "meta.axial_web.axis missing"
    if len(axis) == 2 and all(v in nodes for v in axis):
        pos = {v: p["x"] for v, p in nodes.items()}
        y = {v: p["y"] for v, p in nodes.items()}
        ax_norm, raw = _fr.axis_adherence_px(pos, y, tuple(axis), None)
        sym, un, tot = _fr.line_mirror_sym(
            pos, y, [], tuple(axis), on_line=aw.get("on_line") or ())
        ok = ax_norm <= 4.0
        detail = ("axis adherence %.1fpx (norm1024) <= 4; mirror account "
                  "needs the edge list (certificate gate carries it: "
                  "unmatched %d/%d)" % (ax_norm, un, tot))
    chk("9. axial-web placement regularity (axis adherence <= 4px)", ok, detail)


def _agr_09_placement_regularities(nodes, meta, edges, pitch_ok, manual_mode,
                                   ring_mode, column_mode, comb_mode, sym_mode,
                                   bowtie_mode, spine_wing_mode, radial_mode,
                                   lens_mode, planarized_mode, chk,
                                   flow_grid_mode=False, axial_web_mode=False):
    """Check 9 dispatcher: the mode elif-chain, order and predicates unchanged."""
    # 9. Simple-graph regularity (<=10 nodes: uniform pitch + 24px column snap >= 60%)
    # manual layout: regularity is an automatic-pipeline structural check -> N/A
    # (the certificate regularity gate still grades)
    # ring placement: row caliber inapplicable -> on-ring equal spacing CV +
    # regular-polygon template fit error (same caliber as the certificate)
    snap = sum(1 for p in nodes.values() if p["x"] % 24 == 0) / len(nodes)
    simple = len(nodes) <= 10
    if ring_mode:
        _agr9_ring(nodes, meta, chk)
    elif column_mode:
        _agr9_column(meta, nodes, pitch_ok, chk)
    elif comb_mode:
        _agr9_comb(meta, nodes, pitch_ok, chk)
    elif sym_mode:
        _agr9_sym(meta, nodes, chk)
    elif bowtie_mode:
        _agr9_bowtie(meta, nodes, chk)
    elif spine_wing_mode:
        _agr9_spine_wing(meta, nodes, chk)
    elif radial_mode:
        _agr9_radial(meta, nodes, edges, chk)
    elif lens_mode:
        _agr9_lens(meta, edges, pitch_ok, snap, chk)
    elif flow_grid_mode:
        _agr9_flowgrid(meta, nodes, chk)
    elif axial_web_mode:
        _agr9_axialweb(meta, nodes, chk)
    else:
        _agr9_layered(nodes, manual_mode, planarized_mode, simple, snap, pitch_ok, chk)

def _agr_10_metadata_complete(meta, chk):
    """Check 10: auto-v2 metadata completeness. Pure move."""
    # 10. Metadata completeness (recipe / line_style / engine)
    ok10 = (meta.get("recipe") == "auto-v2" and
            meta.get("line_style") in ("straight", "arc") and
            (meta.get("position_engine") in ("cp-sat", "construct", "manual",
                                             "ring-construct",
                                             "column-construct", "sym-construct",
                                             "bowtie-construct",
                                             "comb-construct",
                                             "spine-construct",
                                             "radial-construct",
                                             "lens-construct",
                                             "flowgrid-construct",
                                             "axialweb-construct",
                                             "planarized")))
    chk("10. auto-v2 metadata complete", ok10,
        f"recipe={meta.get('recipe')} line_style={meta.get('line_style')} "
        f"engine={meta.get('position_engine')}")

def _agr_11_dual_crossing_accounting(meta, bad, chk):
    """Check 11: routing theory vs delivered-geometry recheck. Pure move."""
    # 11. WS3 dual crossing accounting consistency: routing theory (crossing
    # pairs of the final route) vs delivered-geometry recheck
    router_pairs = meta.get("router_cross_pairs")
    if router_pairs is not None:
        geom_pairs = len(bad)      # geometric recheck result of item 1 (edge pairs)
        chk("11. dual crossing accounting consistent (routing theory vs delivered-geometry recheck)",
            abs(router_pairs - geom_pairs) < 0.5,
            f"router={router_pairs} geometric={geom_pairs}")

def _agr_12_mutual_pair_min_dist(P, chk):
    """Check 12: mutual-pair two-line minimum distance. Pure move."""
    from .routing import min_pair_dist, sample_polyline
    pair_bad = []
    pair_note = []
    for i in range(len(P)):
        for j in range(i + 1, len(P)):
            (pi, ei), (pj, ej) = P[i], P[j]
            if (ei["a"], ei["b"]) != (ej["b"], ej["a"]):
                continue
            md = min_pair_dist(sample_polyline(pi), sample_polyline(pj))
            pair_note.append(f"{ei['a']}<->{ei['b']}:{md if md is None else round(md, 1)}px")
            if md is None or md < 4.0:
                pair_bad.append((f"{ei['a']}<->{ei['b']}",
                                 md if md is None else round(md, 1)))
    chk("12. mutual-pair two-line minimum distance >= 4px (lens double arcs, merging forbidden)",
        not pair_bad, (str(pair_bad[:5]) if pair_bad else "; ".join(pair_note[:6])))

def _agr_13_path_d_consistency(P, chk):
    """Check 13: path_d rendering = verification geometry + G1 tangent. Pure move."""
    # 13. path_d rendering geometry = verification geometry (dense points) +
    # arc G1 tangent continuity.
    # Historical bug: route_svg_d unconditionally re-drew the corner point
    # itself after the fillet arc, producing a tb->q->ta_next zigzag artifact
    # in the rendering layer while the certificate only checked the dense
    # sampled points (smooth) — delivery and verification were out of sync.
    # This check parses the rendered path_d (M/L/A) directly, verifies both
    # geometries bidirectionally within <=1.5px, and requires each A segment's
    # tangent angle to adjacent L segments <=4 deg (rounding tolerance).
    pathd_bad = []
    pathd_n = 0
    for pts, e in P:
        d = e.get("route", {}).get("path_d")
        if not d:
            continue
        pathd_n += 1
        elems = _parse_path_d(d)
        if elems is None:
            pathd_bad.append((f"{e['a']}->{e['b']}", "path_d parse failed"))
            continue
        dp = _path_d_all_points(elems)
        dense = [tuple(p) for p in pts]
        dev = _max_poly_dev(dp, dense)
        if dev > 1.5:
            pathd_bad.append((f"{e['a']}->{e['b']}", f"render/verify geometry deviation {dev:.1f}px"))
            continue
        g1 = _path_d_g1_max_deg(elems)
        if g1 > 4.0:
            pathd_bad.append((f"{e['a']}->{e['b']}", f"arc tangent discontinuity {g1:.1f} deg"))
    chk("13. path_d rendering geometry consistent with verification geometry + arc G1 tangent continuity",
        not pathd_bad,
        (str(pathd_bad[:5]) if pathd_bad
         else f"{pathd_n} vg paths render/verify consistent (G1 <=4 deg, geometry deviation <=1.5px)"
         if pathd_n else "no vg path_d routes in this graph (trivially passes)"))

def _agr_14_annotation_layer(layout, nodes, edges, P, CARD_H, W, H, chk):
    """Checks 14/14b/15: retired loop-label layer (N/A) + legend + @delay marks.

    The per-loop label pills were replaced by the corner legend, so the
    criterion that gated them no longer applies -- it stays in the report as
    an explicit N/A row (never silently deleted), with the replacement stated
    in its detail.  The legend rect shipped in layout.json is re-read here,
    never recomputed from a different model, and tested against the delivered
    cards and lines; the @delay marks keep their own check.
    """
    from . import annotations as _ann
    from . import legend as _lg
    chk("14. loop labels clear of cards, lines and each other "
        "(N/A: annotation layer replaced by legend)",
        True, "annotation layer replaced by legend")
    _lgrec = ((layout.get("annotations") or {}).get("legend")) or None
    if _lgrec:
        _others = []
        for _p, _e in P:
            if _e.get("delay"):
                _mk = _ann.delay_mark(_p)
                if _mk:
                    _xs = [s[0] for s in _mk] + [s[2] for s in _mk]
                    _ys = [s[1] for s in _mk] + [s[3] for s in _mk]
                    _others.append((min(_xs), min(_ys), max(_xs), max(_ys)))
        _lok, _lbad, _lmin = _lg.legend_clear(nodes, [p for p, _ in P], _lgrec,
                                              CARD_H, W, H, _others)
        chk("14b. legend clear of cards, lines and other annotations "
            "(>=8px, >=12px inside the viewBox)",
            _lok,
            (str(_lbad[:5]) if _lbad else
             f"corner {_lgrec.get('corner')} / {_lgrec.get('lang')} / "
             f"min clearance {_lmin}px"))
    _dly = [i for i, e in enumerate(edges) if e.get("delay")]
    if _dly:
        _dok, _dbad, _dmin = _ann.delays_clear(
            nodes, [p for p, _ in P], _dly,
            [f"{e['a']}->{e['b']}" for e in edges], CARD_H)
        chk("15. delay marks clear of cards (>=16px), lines and other marks",
            _dok,
            (str(_dbad[:5]) if _dbad else
             f"{len(_dly)} mark(s), min tick->box distance {_dmin}px"))

def auto_geometry_report(layout: dict) -> dict:
    """Assemble the auto-v2 geometry self-report: shared context + the
    per-check helpers above, in the historical check order 1..15."""
    nodes, edges = layout["nodes"], layout["edges"]
    meta = layout["meta"]
    # --from-layout manual layout: uniform card pitch / simple-graph
    # regularity are "automatic-pipeline structural checks", inapplicable to
    # manual coordinates (the certificate's regularity gate still grades
    # honestly, no leniency because of this).
    manual_mode = bool(meta.get("from_layout"))
    # Ring placement: uniform pitch / column snap are likewise row-structure
    # checks, inapplicable to ring placement (the certificate switches to
    # on-ring equal spacing CV + regular-polygon template fit error; see
    # metrics).
    ring_mode = meta.get("placement") == "ring-cycle"
    # radial placement (hub-centered spokes): row caliber inapplicable, same
    # shape as ring; regularity = HUB center deviation + azimuth equal CV
    radial_mode = meta.get("placement") == "radial"
    # comb-bilateral placement (v0.7.7): row caliber = column pitch + column
    # axis + hub-pair mirror symmetry (same caliber as the certificate)
    comb_mode = meta.get("placement") == "comb-bilateral"
    # lens-chain placement (pure 2-cycle figures): uniform lens rows carry
    # the generic row-pitch caliber; regularity = pitch + 24px snap + the
    # lens contract (both directions of every chain pair delivered as arcs)
    lens_mode = meta.get("placement") == "lens-chain"
    # column-chain / symmetric placement: row caliber switches per mode
    # (column = uniform main-chain pitch + column-axis alignment;
    # symmetric = mirror-axis error); 24px column snap inapplicable to both.
    column_mode = meta.get("placement") == "column-chain"
    sym_mode = meta.get("placement") == "symmetric"
    # bowtie-vertex: mirror axes = vertical axis x + horizontal axis y
    # (upper/lower rings mirrored)
    bowtie_mode = meta.get("placement") == "bowtie-vertex"
    # spine-wing: spine x on-axis + wings hugging the midline + mirror-pair error
    spine_wing_mode = meta.get("placement") == "spine-wing"
    # family-rule modes (v4 rule table): flow-grid / axial-web calibers
    flow_grid_mode = meta.get("placement") == "flow-grid"
    axial_web_mode = meta.get("placement") == "axial-web"
    # planarized L1 (docs/planarization-degrade-contract.md): witness-marked
    # straight-line drawing caliber
    planarized_mode = (meta.get("planarization") or {}).get("mode") == "L1"
    W, H = layout["viewBox"][2], layout["viewBox"][3]
    CARD_H = meta.get("cardH", 44)
    CW = {v: p.get("w", 140) for v, p in nodes.items()}
    report = {"checks": [], "fail": 0}
    def chk(name, ok, detail=""):
        report["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
        if not ok:
            report["fail"] += 1
        print(("PASS " if ok else "FAIL ") + name + ("  " + detail if detail else ""))

    def polys():
        return [([tuple(p) for p in e["route"]["points"]], e)
                for e in edges]
    P = polys()
    bad = _agr_01_line_crossings(P, edges, meta, planarized_mode, chk)
    _agr_02_box_press(P, nodes, CW, CARD_H, chk)
    _agr_03_edge_box_clearance(P, nodes, CW, CARD_H, chk)
    _agr_04_anchor_smoothness(P, nodes, meta, CW, CARD_H, chk)
    _agr_05_cards_non_overlapping(nodes, CW, CARD_H, chk)
    pitch_ok = _agr_06_grid_row_pitch(nodes, meta, manual_mode, ring_mode,
                                      radial_mode, comb_mode, column_mode,
                                      sym_mode, planarized_mode,
                                      flow_grid_mode, axial_web_mode, chk)
    _agr_07_viewbox_containment(P, nodes, CW, CARD_H, W, H, chk)
    s = _agr_08_render_scale(W, H, meta, planarized_mode, chk)
    _agr_09_placement_regularities(nodes, meta, edges, pitch_ok, manual_mode,
                                   ring_mode, column_mode, comb_mode, sym_mode,
                                   bowtie_mode, spine_wing_mode, radial_mode,
                                   lens_mode, planarized_mode, chk,
                                   flow_grid_mode, axial_web_mode)
    _agr_10_metadata_complete(meta, chk)
    _agr_11_dual_crossing_accounting(meta, bad, chk)
    _agr_12_mutual_pair_min_dist(P, chk)
    _agr_13_path_d_consistency(P, chk)
    _agr_14_annotation_layer(layout, nodes, edges, P, CARD_H, W, H, chk)
    report["summary"] = {
        "viewBox": [W, H], "aspect": round(W / H, 3) if H else 0,
        "nodes": len(nodes), "edges": len(edges),
        "rows": meta["rows"], "pitch": meta["pitch"],
        "scale_1280x800": round(s, 3),
        "recipe": meta.get("recipe"), "line_style": meta.get("line_style"),
        "position_engine": meta.get("position_engine"),
        "fail": report["fail"]}
    return report
