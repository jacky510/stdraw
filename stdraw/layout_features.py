# -*- coding: utf-8 -*-
"""Unified layout feature extraction (stdraw20 V2 Phase 0).

Extracts 21 quantitative features from a delivered layout for the V2
preference ranker, ε-Pareto normalization, and LOSO evaluation.  Each
feature has a clear computation definition, a direction (higher/lower is
better), and a scale — per the V2 plan's landing discipline (§4 附录 A:
先逐特征确认计算定义/方向/尺度/相关性，再筛选).

Features operate on the DELIVERED layout (v4 dict + graph model) —
the same coordinates the certificate measures.  Deterministic.

Usage:
    from stdraw.layout_features import extract_all
    features = extract_all(v4, graph)
"""
import math
from collections import defaultdict

# direction conventions: "+" = higher is better, "-" = lower is better


def _poly_area(points):
    """Shoelace area of a closed polygon."""
    n = len(points)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def _poly_perimeter(points):
    n = len(points)
    return sum(math.hypot(points[(i + 1) % n][0] - points[i][0],
                          points[(i + 1) % n][1] - points[i][1])
               for i in range(n))


def _seg_intersect(p1, p2, p3, p4):
    """Proper segment intersection (endpoints excluded), returns True/False."""
    d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0])
    if abs(d) < 1e-9:
        return False
    t = ((p3[0] - p1[0]) * (p4[1] - p3[1]) -
         (p3[1] - p1[1]) * (p4[0] - p3[0])) / d
    u = ((p3[0] - p1[0]) * (p2[1] - p1[1]) -
         (p3[1] - p1[1]) * (p2[0] - p1[0])) / d
    return 0.01 < t < 0.99 and 0.01 < u < 0.99


def _seg_cross_point(p1, p2, p3, p4):
    """Intersection point of two segments (or None)."""
    d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0])
    if abs(d) < 1e-9:
        return None
    t = ((p3[0] - p1[0]) * (p4[1] - p3[1]) -
         (p3[1] - p1[1]) * (p4[0] - p3[0])) / d
    if not (0.0 <= t <= 1.0):
        return None
    u = ((p3[0] - p1[0]) * (p2[1] - p1[1]) -
         (p3[1] - p1[1]) * (p2[0] - p1[0])) / d
    if not (0.0 <= u <= 1.0):
        return None
    return [p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])]


def _cv(values):
    """Coefficient of variation: σ/μ.  0.0 for empty/constant."""
    if not values:
        return 0.0
    mu = sum(values) / len(values)
    if mu < 1e-9:
        return 0.0
    var = sum((v - mu) ** 2 for v in values) / len(values)
    return math.sqrt(var) / mu


# ── feature computations ───────────────────────────────────────────────────

def _loop_features(v4, graph, pos, loops_geo):
    """L1 structural: loop polygon quality features."""
    out = {}
    self_cross = 0
    foreign_in_loop = 0
    isoperimetrics = []
    loop_edge_cvs = []
    for lp in loops_geo:
        pts = lp["points"]
        if len(pts) < 3:
            continue
        # self-intersection: non-adjacent segment pairs crossing
        n_seg = len(pts)
        for i in range(n_seg):
            s1a, s1b = pts[i], pts[(i + 1) % n_seg]
            for j in range(i + 1, n_seg):
                if j == i or (j + 1) % n_seg == i:
                    continue
                s2a, s2b = pts[j], pts[(j + 1) % n_seg]
                if _seg_intersect(s1a, s1b, s2a, s2b):
                    self_cross += 1
        # isoperimetric compactness: 4πA/P² (1.0 = perfect circle)
        area = _poly_area(pts)
        perim = _poly_perimeter(pts)
        if perim > 1e-9:
            isoperimetrics.append(4 * math.pi * area / (perim ** 2))
        # loop edge length CV
        lens = []
        for i in range(len(pts)):
            lens.append(math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0],
                                   pts[(i + 1) % len(pts)][1] - pts[i][1]))
        if lens:
            loop_edge_cvs.append(_cv(lens))
    out["loop_polygon_self_cross"] = self_cross          # "-" lower better
    out["loop_isoperimetric_mean"] = (
        round(sum(isoperimetrics) / len(isoperimetrics), 4)
        if isoperimetrics else 0.0)                       # "+" higher better
    out["loop_edge_length_cv_mean"] = (
        round(sum(loop_edge_cvs) / len(loop_edge_cvs), 4)
        if loop_edge_cvs else 0.0)                        # "-" lower better

    # foreign nodes inside loop bounding boxes (non-loop nodes contained)
    loop_node_set = set()
    for lp in loops_geo:
        loop_node_set.update(lp["nodes"])
    for lp in loops_geo:
        pts = lp["points"]
        if len(pts) < 3:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        for v, p in pos.items():
            if v in loop_node_set:
                continue
            if min_x < p[0] < max_x and min_y < p[1] < max_y:
                foreign_in_loop += 1
    out["loop_foreign_nodes"] = foreign_in_loop            # "-" lower better
    return out


def _symmetry_features(v4, graph, pos):
    """L1: geometric symmetry residual for structurally corresponding pairs.

    Simplified first pass: for each pair of nodes with equal degree and
    equal loop membership count, compute the distance to the best-fit
    reflection across the vertical canvas axis.  The residual is the mean
    distance after the best reflection.  Lower = more symmetric.
    """
    xs = [p[0] for p in pos.values()]
    canvas_center_x = (max(xs) + min(xs)) / 2.0
    deg = defaultdict(int)
    for e in graph.edges:
        deg[e.a] = deg.get(e.a, 0) + 1
        deg[e.b] = deg.get(e.b, 0) + 1
    # find pairs at mirrored positions
    residuals = []
    used = set()
    by_x = sorted(pos.items(), key=lambda t: t[1][0])
    for i in range(len(by_x)):
        u, pu = by_x[i]
        if u in used:
            continue
        for j in range(i + 1, len(by_x)):
            w, pw = by_x[j]
            if w in used:
                continue
            # mirrored across canvas center: x_w ≈ 2*cx - x_u, y_w ≈ y_u
            if abs(pw[0] - (2 * canvas_center_x - pu[0])) < 30 and \
                    abs(pw[1] - pu[1]) < 30 and \
                    deg.get(u, 0) == deg.get(w, 0):
                used.add(u)
                used.add(w)
                residuals.append(abs(pw[0] - (2 * canvas_center_x - pu[0])) +
                                 abs(pw[1] - pu[1]))
                break
    if residuals:
        return {"symmetry_residual_mean": round(sum(residuals) / len(residuals), 1),
                "symmetry_pairs": len(residuals)}
    return {"symmetry_residual_mean": -1, "symmetry_pairs": 0}


def _spacing_features(v4, graph, pos, widths):
    """L2: node spacing CV + min gap / diagonal."""
    pts = list(pos.values())
    if len(pts) < 2:
        return {"node_spacing_cv": 0.0, "min_gap_diagonal_norm": 0.0}
    dists = []
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            dists.append(math.hypot(pts[i][0] - pts[j][0],
                                    pts[i][1] - pts[j][1]))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    diag = math.hypot(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    min_d = min(dists) if dists else 0.0
    return {"node_spacing_cv": round(_cv(dists), 4),       # "-" lower better
            "min_gap_diagonal_norm": round(min_d / diag, 4)}  # "+" higher better


def _edge_features(v4, graph, pos):
    """L2: edge length CV, max/min ratio."""
    lens = []
    for e in graph.edges:
        if e.a in pos and e.b in pos:
            lens.append(math.hypot(pos[e.a][0] - pos[e.b][0],
                                   pos[e.a][1] - pos[e.b][1]))
    if not lens:
        return {"edge_length_cv": 0.0, "max_min_edge_ratio": 0.0}
    return {"edge_length_cv": round(_cv(lens), 4),          # "-" lower better
            "max_min_edge_ratio": round(max(lens) / max(min(lens), 1), 2)}  # "-"


def _centroid_features(v4, graph, pos, widths):
    """L1: area-weighted centroid offset from canvas center."""
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    canvas_cx = (max(xs) + min(xs)) / 2.0
    canvas_cy = (max(ys) + min(ys)) / 2.0
    total_w = sum(widths.get(v, 120) for v in pos)
    if total_w < 1:
        return {"centroid_offset_norm": 0.0}
    wcx = sum(pos[v][0] * widths.get(v, 120) for v in pos) / total_w
    wcy = sum(pos[v][1] for v in pos) / len(pos)
    xs_span = max(xs) - min(xs) or 1
    ys_span = max(ys) - min(ys) or 1
    diag = math.hypot(xs_span, ys_span) or 1.0
    offset = math.hypot(wcx - canvas_cx, wcy - canvas_cy)
    return {"centroid_offset_norm": round(offset / diag, 4)}  # "-" lower better


def _fill_features(v4, graph, pos, widths, card_h):
    """L1: canvas fill ratio + aspect deviation."""
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    w = max(xs) - min(xs) + 120         # + avg card width
    h = max(ys) - min(ys) + card_h
    node_area = sum(widths.get(v, 120) * card_h for v in pos)
    canvas_area = w * h or 1
    fill = node_area / canvas_area
    aspect = w / h if h > 0 else 1.0
    aspect_dev = abs(aspect - 1.4) / 1.4   # 1.4 ≈ comfortable reading aspect
    return {"canvas_fill_ratio": round(fill, 4),           # ~0.15-0.30 ideal
            "aspect_deviation": round(aspect_dev, 4)}       # "-" lower better


def _routing_features(v4, graph):
    """L3: bends, total route length, anchor conflicts."""
    total_bends = 0
    total_len = 0.0
    anchor_usage = defaultdict(int)
    for e in v4["edges"]:
        pts = e.get("route", {}).get("points", [])
        total_bends += max(0, len(pts) - 2)
        for k in range(len(pts) - 1):
            total_len += math.hypot(pts[k + 1][0] - pts[k][0],
                                    pts[k + 1][1] - pts[k][1])
        for end in ("a", "b"):
            ep = e.get("anchors", {}).get(end)
            if ep:
                anchor_usage[(round(ep[0]), round(ep[1]))] += 1
    conflicts = sum(1 for cnt in anchor_usage.values() if cnt > 1)
    n_edges = max(len(v4["edges"]), 1)
    return {"bend_count_total": total_bends,               # "-" lower better
            "route_length_mean": round(
                total_len / n_edges, 1),                    # context only
            "anchor_conflict_endpoints": conflicts}         # "-" lower better


def _crossing_angle_features(v4, graph):
    """L2: minimum angle at crossing points (higher = sharper = better)."""
    min_ang = 180.0
    crossings = []
    edges_data = []
    for e in v4["edges"]:
        pts = e.get("route", {}).get("points", [])
        edges_data.append((e, pts))
    for i in range(len(edges_data)):
        for j in range(i + 1, len(edges_data)):
            ei, pi = edges_data[i]
            ej, pj = edges_data[j]
            if ei["a"] in (ej["a"], ej["b"]) or ei["b"] in (ej["a"], ej["b"]):
                continue
            for si in range(len(pi) - 1):
                for sj in range(len(pj) - 1):
                    cp = _seg_cross_point(pi[si], pi[si + 1],
                                          pj[sj], pj[sj + 1])
                    if cp is not None:
                        # angle between the two crossing segments
                        v1 = (pi[si + 1][0] - pi[si][0],
                              pi[si + 1][1] - pi[si][1])
                        v2 = (pj[sj + 1][0] - pj[sj][0],
                              pj[sj + 1][1] - pj[sj][1])
                        d1 = math.hypot(*v1) or 1.0
                        d2 = math.hypot(*v2) or 1.0
                        cos_a = abs((v1[0] * v2[0] + v1[1] * v2[1]) /
                                    (d1 * d2))
                        min_ang = min(min_ang,
                                      math.degrees(math.acos(
                                          max(0.0, min(1.0, cos_a)))))
                        crossings.append(cp)
    result = {"min_crossing_angle": round(min_ang, 1) if crossings else 90.0,
              "crossing_count_geo": len(crossings)}
    return result                                          # "+" higher better


def extract_all(v4, graph):
    """Extract all features from a delivered layout.

    Returns a flat dict {feature_name: value}.  Direction conventions in
    the key comments.  All values are deterministic.
    """
    pos = {v: (p["x"], p["y"]) for v, p in v4["nodes"].items()}
    widths = {v: p.get("w", 120) for v, p in v4["nodes"].items()}
    card_h = v4.get("meta", {}).get("cardH", 44)

    # loop geometry from declared loops
    row_y = sorted(v4["meta"].get("rowY", []))
    loops_geo = []
    for lp in getattr(graph, "loops", []):
        pts = []
        for v in lp.nodes:
            if v in pos:
                pts.append((pos[v][0], pos[v][1]))
        if len(pts) >= 3:
            loops_geo.append({"nodes": list(lp.nodes), "points": pts})

    features = {}
    features.update(_loop_features(v4, graph, pos, loops_geo))
    features.update(_symmetry_features(v4, graph, pos))
    features.update(_spacing_features(v4, graph, pos, widths))
    features.update(_edge_features(v4, graph, pos))
    features.update(_centroid_features(v4, graph, pos, widths))
    features.update(_fill_features(v4, graph, pos, widths, card_h))
    features.update(_routing_features(v4, graph))
    features.update(_crossing_angle_features(v4, graph))
    return features


FEATURE_DIRECTIONS = {
    # feature: direction ("-" = lower is better, "+" = higher is better)
    "loop_polygon_self_cross": "-",
    "loop_isoperimetric_mean": "+",
    "loop_edge_length_cv_mean": "-",
    "loop_foreign_nodes": "-",
    "symmetry_residual_mean": "-",
    "node_spacing_cv": "-",
    "min_gap_diagonal_norm": "+",
    "edge_length_cv": "-",
    "max_min_edge_ratio": "-",
    "centroid_offset_norm": "-",
    "canvas_fill_ratio": "~",        # target range ~0.15-0.30
    "aspect_deviation": "-",
    "bend_count_total": "-",
    "route_length_mean": "~",        # context, not a quality signal alone
    "anchor_conflict_endpoints": "-",
    "min_crossing_angle": "+",
    "crossing_count_geo": "-",
}
