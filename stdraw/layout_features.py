# -*- coding: utf-8 -*-
"""Unified layout feature extraction (stdraw20 V2 Phase 0).

Extracts 21 quantitative features from a delivered layout for the V2
preference ranker, ε-Pareto normalization, and LOSO evaluation.  Each
feature has a clear computation definition, a direction (higher/lower is
better), and a scale — per the V2 plan's landing discipline (section 4, appendix A:
confirm each feature's definition/direction/scale/correlation first,
then select).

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


def _point_in_poly(pt, poly):
    """Ray-casting point-in-polygon (even-odd rule).  Deterministic."""
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xin:
                inside = not inside
    return inside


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

    # foreign nodes captured inside a loop's drawn polygon (ray casting
    # on the node-center polygon).  The earlier bounding-box test was the
    # wrong caliber: compact hand layouts park other loops' nodes inside
    # a loop's BBOX but outside its polygon (measured: manual
    # emergency-dept scored 10 "foreign" nodes by bbox, 0 by polygon --
    # the human ideal punished for being compact).  bbox kept as
    # prefilter only.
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
            if not (min_x < p[0] < max_x and min_y < p[1] < max_y):
                continue
            if _point_in_poly(p, pts):
                foreign_in_loop += 1
    out["loop_foreign_nodes"] = foreign_in_loop            # "-" lower better
    return out


def _symmetry_features(v4, graph, pos):
    """L1: geometric symmetry residual for structurally corresponding pairs.

    Simplified first pass: for each pair of nodes with equal degree and
    equal loop membership count, compute the distance to the best-fit
    reflection across the vertical canvas axis.  The residual is the mean
    distance after the best reflection.  Lower = more symmetric.

    Pair-FINDING window tightened to +-8px (jacky's hand layouts align
    within +-1px -- aesthetic rules §1.3: alignment tolerance is the
    +-1px scale, not +-5px): a 30px window paired non-mirrored nodes on
    dense layouts and diluted the signal.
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
            if abs(pw[0] - (2 * canvas_center_x - pu[0])) < 8 and \
                    abs(pw[1] - pu[1]) < 8 and \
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


def _spearman(xs, ys):
    """Spearman rank correlation with average-rank tie handling.

    Pure-Python, deterministic (no scipy dependency in the feature layer).
    Returns 0.0 when either side is constant (no ranking signal).
    """
    def _ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        ranks = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0          # average 1-based rank
            for k in range(i, j + 1):
                ranks[order[k]] = avg
            i = j + 1
        return ranks
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    rx, ry = _ranks(xs), _ranks(ys)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx < 1e-9 or dy < 1e-9:
        return 0.0
    return num / (dx * dy)


def _centrality_features(v4, graph, pos):
    """jacky's placement principle (2026-11-20): well-placed layouts map
    node DEGREE monotonically onto distance from the layout center --
    highly-connected boxes sit centrally (short departures for every
    incident line), weakly-connected boxes are pushed to the periphery
    (they yield routing space and stop shading other lines).

    Two features measure the same monotonicity from opposite ends:

    hub_centrality_correlation : Spearman(degree, normalized centroid
        distance) over ALL nodes.  Negative = high degree near center
        (correct); positive = hubs pushed out (wrong).  "-" lower better.
    leaf_periphery_fraction : among attached low-degree nodes (degree
        1..2, isolates excluded) the fraction sitting in the outer band
        (normalized distance >= 0.6).  "+" higher better.
    """
    if len(pos) < 3:
        return {"hub_centrality_correlation": 0.0,
                "leaf_periphery_fraction": 0.0}
    deg = defaultdict(int)
    for e in graph.edges:
        deg[e.a] += 1
        deg[e.b] += 1
    cx = sum(p[0] for p in pos.values()) / len(pos)
    cy = sum(p[1] for p in pos.values()) / len(pos)
    dists = {v: math.hypot(p[0] - cx, p[1] - cy) for v, p in pos.items()}
    dmax = max(dists.values()) or 1.0
    norm = {v: d / dmax for v, d in dists.items()}
    rho = _spearman([deg.get(v, 0) for v in pos], [norm[v] for v in pos])
    leaves = [v for v in pos if 1 <= deg.get(v, 0) <= 2]
    outer = sum(1 for v in leaves if norm[v] >= 0.6)
    return {"hub_centrality_correlation": round(rho, 4),   # "-" lower better
            "leaf_periphery_fraction": round(
                outer / len(leaves), 4) if leaves else 0.0}  # "+" higher


def _anchor_rule_features(v4, graph, pos):
    """Aesthetic-rules handoff (2026-11-21, jacky's hand-layout rules)
    §0/§1/§5 anchors, quantified from jacky's 18 hand layouts:

    hub_neighbor_centroid_norm : the unifying law "nodes follow their
        NEIGHBORS' centroid" -- distance from the max-degree node to its
        neighbors' centroid, normalized by the layout diagonal.  Hand
        hub sits tight (6~19px); lower is better.  "-" lower better.
    alignment_coverage : fraction of nodes sharing an x or y coordinate
        with at least one other node within +-1px (the hand alignment
        precision).  Non-ring hand layouts reach 80-100%; pure rings are
        naturally low (33%) and must NOT be penalized -- weight this
        only in non-loop families.  "+" higher better.
    star_azimuth_spread : circular spread of the spokes around the
        max-degree node (1 - resultant length).  Hand radial layouts are
        ROUGHLY uniform WITH deliberate openings (target ~0.486 CV in the
        rules doc, NOT 0 = mathematical equal division) -- direction "~",
        a banded context feature.
    """
    if len(pos) < 3:
        return {"hub_neighbor_centroid_norm": 0.0,
                "alignment_coverage": 0.0,
                "star_azimuth_spread": 0.0}
    deg = defaultdict(int)
    nbrs = defaultdict(list)
    for e in graph.edges:
        deg[e.a] += 1
        deg[e.b] += 1
        nbrs[e.a].append(e.b)
        nbrs[e.b].append(e.a)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    diag = math.hypot(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    hub = max(sorted(pos), key=lambda v: deg.get(v, 0))
    hnbrs = nbrs.get(hub) or []
    if hnbrs:
        hcx = sum(pos[v][0] for v in hnbrs if v in pos) / len(
            [v for v in hnbrs if v in pos])
        hcy = sum(pos[v][1] for v in hnbrs if v in pos) / len(
            [v for v in hnbrs if v in pos])
        hub_norm = math.hypot(pos[hub][0] - hcx,
                              pos[hub][1] - hcy) / diag
    else:
        hub_norm = 0.0
    # alignment coverage: +-1px coordinate sharing (rule §1.3 precision)
    aligned = 0
    items = sorted(pos.items())
    for i, (u, pu) in enumerate(items):
        hit = False
        for j, (w, pw) in enumerate(items):
            if j == i:
                continue
            if abs(pu[0] - pw[0]) <= 1.0 or abs(pu[1] - pw[1]) <= 1.0:
                hit = True
                break
        aligned += hit
    # radial spread around the hub (rule §1.5: rough uniformity WITH
    # openings).  Circular statistic: naive atan2 CV breaks on the +-pi
    # wrap (measured: CV 3.08 on a full-circle star -- mathematically
    # meaningless), so use the resultant length: 1 - R̄ in [0, 1], 0 =
    # all spokes one direction, ~1 = full spread.
    vec = [complex(math.cos(math.atan2(pos[v][1] - pos[hub][1],
                                       pos[v][0] - pos[hub][0])),
                   math.sin(math.atan2(pos[v][1] - pos[hub][1],
                                       pos[v][0] - pos[hub][0])))
           for v in hnbrs if v in pos]
    az_spread = 1.0 - abs(sum(vec)) / len(vec) if len(vec) >= 3 else 0.0
    return {"hub_neighbor_centroid_norm": round(hub_norm, 4),  # "-"
            "alignment_coverage": round(aligned / len(pos), 4),  # context
            "star_azimuth_spread": round(az_spread, 4)}       # "~" target


def _shape_features(v4, graph, loops_geo):
    """jacky's shape canon (2026-11-20): a loop drawn by hand reads as a
    REGULAR polygon -- n=3 an equilateral triangle, n=4 a square, n>=5 a
    regular n-gon.  loop_shape_regularity scores each declared loop
    polygon by (equal edges) x (equal interior angles), 1.0 = perfectly
    regular.  Complements loop_isoperimetric_mean (which rewards
    circularity and cannot tell a square from a rhombus).
    """
    scores = []
    for lp in loops_geo:
        pts = lp["points"]
        n = len(pts)
        if n < 3:
            continue
        lens = [math.hypot(pts[(i + 1) % n][0] - pts[i][0],
                           pts[(i + 1) % n][1] - pts[i][1])
                for i in range(n)]
        if min(lens) < 1e-9:
            continue
        edge_score = min(lens) / max(lens)
        # interior angles; degenerate vertex chains collapse to skip
        ideal = (n - 2) * 180.0 / n
        angs = []
        ok = True
        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            v1 = (b[0] - a[0], b[1] - a[1])
            v2 = (c[0] - b[0], c[1] - b[1])
            l1 = math.hypot(*v1)
            l2 = math.hypot(*v2)
            if l1 < 1e-9 or l2 < 1e-9:
                ok = False
                break
            cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) /
                                  (l1 * l2)))
            angs.append(math.degrees(math.acos(cos_a)))
        if not ok or not angs:
            continue
        dev = max(abs(a - ideal) for a in angs)
        angle_score = max(0.0, 1.0 - dev / 180.0)
        scores.append(edge_score * angle_score)
    return {"loop_shape_regularity": round(
        sum(scores) / len(scores), 4) if scores else 0.0}    # "+" higher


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
    features.update(_centrality_features(v4, graph, pos))
    features.update(_anchor_rule_features(v4, graph, pos))
    features.update(_shape_features(v4, graph, loops_geo))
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
    "hub_centrality_correlation": "-",   # jacky 2026-11-20: hubs central
    "leaf_periphery_fraction": "+",      # jacky 2026-11-20: leaves outer
    "loop_shape_regularity": "+",        # jacky 2026-11-20: regular shapes
    # aesthetic-rules handoff 2026-11-21 (jacky's hand-layout rules):
    "hub_neighbor_centroid_norm": "-",   # §0: nodes follow neighbors' centroid
    "alignment_coverage": "+",           # §1.3: +-1px row/column alignment
    "star_azimuth_spread": "~",          # §1.5: rough uniformity WITH openings
}
