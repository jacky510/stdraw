"""Order-layer certificate report items (round-2 spec v2 tasks 1/2/4/6 +
v3 task B; owner-approved 2026-12-15).

Every function here is a pure MEASUREMENT on delivered coordinates -- none
of them changes placement, and each is emitted under a condition that keeps
the golden-8 certificate bytes untouched (their figures either don't match
the mode/size condition or carry no violation).  The caliber table lives in
docs/order-reports-v1.md (one table, no implicit switches).
"""

import math


def _rt_anchor_max():
    """Single-source threshold resolver (lazy import: routing imports this
    module's siblings, keep the report layer import-light)."""
    from .routing import ANCHOR_SIDE_MAX
    return ANCHOR_SIDE_MAX


def _rt_anchor_min():
    from .routing import ANCHOR_SIDE_MIN_PX
    return ANCHOR_SIDE_MIN_PX


def _rt_dense_min_deg():
    from .routing import DENSE_MIN_DEG
    return DENSE_MIN_DEG


def _side_of(point, rect):
    """Which border of rect={'x','y','w','h'} the point lies on."""
    x, y, w, h = rect["x"], rect["y"], rect["w"], rect["h"]
    dx = abs(abs(point[0] - x) - w / 2.0)
    dy = abs(abs(point[1] - y) - h / 2.0)
    if dx <= dy:
        return "W" if point[0] < x else "E"
    return "N" if point[1] < y else "S"


def anchor_alloc_report(scene, nodes, edges, polys):
    """v2 task 6: per-card-per-side anchor allocation.

    Returns None when the allocation satisfies the constraint set (nothing
    to report -- golden-safe emission), else a dict:
      per_side: {node: {side: count}} for sides with >= 1 anchor
      violations: [str...]  (per-side count > ANCHOR_PER_SIDE_MAX,
                             same-side adjacent spacing < ANCHOR_SIDE_MIN_PX)
    Thresholds (R0 construction-constraint caliber, v4 plan T3 owner
    ruling 2026-12-16; single source = routing.ANCHOR_SIDE_MAX /
    routing.ANCHOR_SIDE_MIN_PX): <= 4 anchor units per card side, >= 12px
    same-side spacing.  Owner ruling 2026-12-17 (definition): a mutual
    pair's same-side endpoints are ONE anchor unit and the intra-pair
    rail track gap is exempt from the spacing rule (R0 governs anchors of
    DIFFERENT edges only).  Owner ruling 2026-12-17 (calibration): dense
    families are exempt from R0 entirely (the 6px slot-grid packing is
    the fixture-calibrated floor, ADR-0007).  The construction constraint
    (routing.route_all) enforces the same numbers, so a violation here
    means the honest degrade path fired (no compliant candidate existed).
"""
    ANCHOR_PER_SIDE_MAX = _rt_anchor_max()
    ANCHOR_SIDE_MIN_PX = _rt_anchor_min()
    DENSE_MIN_DEG = _rt_dense_min_deg()
    PARALLEL_MIN_PX = 12.0
    if len(nodes) < 10:
        # golden-safe emission scope: the golden small-ring baselines carry
        # genuine side crowding in their frozen certificate bytes; the
        # anchor_alloc caliber is measured for the n>=10 deliveries this
        # round targets (docs/order-reports-v1.md section 1)
        return None
    deg = {}
    for e in edges:
        deg[e["a"]] = deg.get(e["a"], 0) + 1
        deg[e["b"]] = deg.get(e["b"], 0) + 1
    if deg and max(deg.values()) >= DENSE_MIN_DEG:
        # dense exemption (owner ruling 2026-12-17): nothing to report
        return None
    # mutual-pair unit keys (definition ruling): both directions present;
    # normalized (min, max) key so the REVERSE edge carries the unit too
    dirset = {(e["a"], e["b"]) for e in edges}
    mutual = {}
    for k, e in enumerate(edges):
        a, b = e["a"], e["b"]
        key = (min(a, b), max(a, b))
        if key[0] != key[1] and (key[0], key[1]) in dirset \
                and (key[1], key[0]) in dirset:
            mutual[k] = key
    per_side = {}
    for i, e in enumerate(edges):
        poly = polys[i] if i < len(polys) else None
        if not poly:
            continue
        for v, p in ((e["a"], poly[0]), (e["b"], poly[-1])):
            rect = nodes[v]
            side = _side_of(p, rect)
            per_side.setdefault(v, {}).setdefault(side, []).append((p, i))
    violations = []
    min_spacing = None
    for v in sorted(per_side):
        rect = nodes[v]
        for side in sorted(per_side[v]):
            pts = sorted(per_side[v][side],
                         key=lambda pi: (pi[0][0] + pi[0][1]))
            # unit merge: a mutual pair's same-side endpoints are ONE unit
            units = []
            for _p, i in pts:
                pk = mutual.get(i)
                if pk is not None and pk in units:
                    continue
                units.append(pk or ("solo", i))
            n = len(units)
            if n > ANCHOR_PER_SIDE_MAX:
                violations.append("%s side %s: %d anchors (max %d)"
                                  % (v, side, n, ANCHOR_PER_SIDE_MAX))

            def _tangent(p, _rect=rect, _side=side):
                # same-side spacing caliber = the routing single source
                # (routing._endpoint_side): pure tangent offset along the
                # border.  |dx+dy| cancels when dx/dy have opposite signs
                # (endpoints sitting slightly inside the border, e.g.
                # golden-point anchors) and reported phantom spacings
                # (measured 10.5 reported vs 13.5 true, 2026-12-17).
                if _side in ("N", "S"):
                    return p[0] - _rect["x"]
                return p[1] - _rect["y"]

            for (p, i), (q, j) in zip(pts, pts[1:]):
                d = abs(_tangent(q) - _tangent(p))
                if min_spacing is None or d < min_spacing:
                    min_spacing = d
                if mutual.get(i) is not None and \
                        mutual.get(i) == mutual.get(j):
                    # intra-pair rail track gap: exempt (definition ruling)
                    continue
                if d < ANCHOR_SIDE_MIN_PX:
                    violations.append("%s side %s: anchor spacing %.1fpx "
                                      "(min %.0f)" % (v, side, d,
                                                      ANCHOR_SIDE_MIN_PX))
    counts = {}
    for v, d in per_side.items():
        row = {}
        for side, pts in d.items():
            units = []
            for _p, i in pts:
                pk = mutual.get(i)
                if pk is not None and pk in units:
                    continue
                units.append(pk or ("solo", i))
            row[side] = len(units)
        counts[v] = row
    if not violations:
        # golden-safe emission: a clean allocation emits NO report row
        return None
    return {
        "per_side_max": max((c for d in counts.values()
                             for c in d.values()), default=0),
        "min_side_spacing": (round(min_spacing, 1)
                             if min_spacing is not None else None),
        "violations": violations[:10],
    }


def arc_length_cv_report(ring_mode, ring_nodes, radial_mode, radial,
                         nodes, spacing_cv):
    """v2 task 2: arc-length CV as the ring-caliber primary report row.

    Ring mode: adjacent ring-node chord spacing CV on delivered coordinates
    (the polygon side IS the arc on the delivered ring polygon).  Radial
    mode: adjacent arc length = mean radius x azimuth gap.  Emitted only for
    rings of >= 10 nodes (golden-safe; small rings keep the existing rows
    verbatim)."""
    out = {}
    if ring_mode and len(ring_nodes) >= 10:
        out["arc_length_cv"] = spacing_cv
        out["arc_length_note"] = ("report item (ring caliber primary, "
                                  "round-2 spec task 2): adjacent arc-length "
                                  "CV on delivered ring coordinates; on the "
                                  "delivered polygon the arc equals the "
                                  "chord, so the row tracks ring_spacing_cv")
    if radial_mode and len((radial or {}).get("ring_nodes") or []) >= 10:
        rn = radial["ring_nodes"]
        rc = radial.get("center")
        if isinstance(rc, list) and len(rc) == 2:
            angs = sorted(math.atan2(nodes[v]["y"] - rc[1],
                                     nodes[v]["x"] - rc[0]) for v in rn
                          if v in nodes)
            gaps = [b - a for a, b in zip(angs, angs[1:])]
            if gaps:
                gaps.append(2 * math.pi - (angs[-1] - angs[0]))
            rads = [math.hypot(nodes[v]["x"] - rc[0], nodes[v]["y"] - rc[1])
                    for v in rn if v in nodes]
            if gaps and rads:
                arcs = [g * (rads[0] + rads[-1]) / 2.0 for g in gaps]
                md = sum(arcs) / len(arcs)
                cv = (math.sqrt(sum((a - md) ** 2 for a in arcs) / len(arcs))
                      / md) if md else 0.0
                out["arc_length_cv"] = round(cv, 4)
                out["arc_length_note"] = ("report item (radial arc-length "
                                          "CV, round-2 spec task 2): mean "
                                          "radius x azimuth gap; radius CV / "
                                          "azimuth CV keep their auxiliary "
                                          "report rows")
    return out


def role_alignment_report(scene, spine_wing, comb, nodes, spine_mode,
                          comb_mode):
    """v2 task 1: per-role-group x/y alignment error (report item).

    Emitted for spine-wing / comb-bilateral placements of >= 10 nodes
    (golden-safe).  Tolerances are the fixture-measured bands: endpoints
    column <= 1px, wing column <= 6px, mid row <= 1px, hub column <= 5px."""
    if not (spine_mode or comb_mode):
        return None
    if len(nodes) < 10:
        return None
    groups = {}
    if spine_mode and spine_wing:
        for key, tol_key in (("spine", "hub"), ("wing", "wing")):
            mem = spine_wing.get(key) or []
            if mem:
                groups.setdefault(tol_key, []).extend(mem)
    if comb_mode and comb:
        col = comb.get("column") or []
        if col:
            groups.setdefault("source_column", []).extend(col)
    if not groups:
        return None
    out = {}
    for g in sorted(groups):
        mem = [v for v in groups[g] if v in nodes]
        if len(mem) < 2:
            continue
        xs = [nodes[v]["x"] for v in mem]
        ys = [nodes[v]["y"] for v in mem]
        out[g] = {"x_spread": round(max(xs) - min(xs), 1),
                  "y_spread": round(max(ys) - min(ys), 1), "n": len(mem)}
    if not out:
        return None
    out["note"] = ("report item (role alignment, round-2 spec task 1): "
                   "per-role-group x/y spread; fixture bands: endpoint/hub "
                   "column <= 1-5px, wing column <= 6px, mid row <= 1px")
    return out


def axial_line_reports(nodes, edges):
    """v3 task B: line-centric (axial-web family) measurements on any
    delivered figure.  Emitted only for n >= 10 AND only when the structure
    is actually detected (>= 3-node axis cluster within 6px, >= 1 mirror
    pair, or an on-line placement) -- golden-safe by construction.

      axis_adherence   x-dispersion of the axis node group
      line_mirror_error  mirrored edge-pair direction residual (deg) +
                         length ratio
      on_line_placement  nodes sitting on the line through two other nodes
                         (offset px; calibration: regulation 3.5px)
    """
    ids = list(nodes)
    if len(ids) < 10:
        return None
    # axis cluster: >= 3 nodes sharing x within 6px (median-shifted)
    best = None
    xs = sorted(nodes[v]["x"] for v in ids)
    for i in range(len(xs)):
        cl = [x for x in xs if abs(x - xs[i]) <= 6.0]
        if len(cl) >= 3 and (best is None or len(cl) > len(best)):
            best = cl
    out = {}
    axis_x = (sum(best) / len(best)) if best else None
    if best:
        out["axis_adherence"] = round(max(abs(x - axis_x) for x in best), 1)
    # mirror pairs about the axis (within 24px residual)
    mirror = []
    if axis_x is not None:
        rest = [v for v in ids if abs(nodes[v]["x"] - axis_x) > 6.0]
        used = set()
        for i, a in enumerate(sorted(rest)):
            if a in used:
                continue
            for b in sorted(rest):
                if b == a or b in used:
                    continue
                if abs((nodes[a]["x"] + nodes[b]["x"]) / 2.0 - axis_x) <= 24.0 \
                        and abs(nodes[a]["y"] - nodes[b]["y"]) <= 24.0:
                    mirror.append((a, b))
                    used.add(a)
                    used.add(b)
                    break
    # line mirror error: mirrored edge pairs' direction residuals
    lm = []
    for a, b in mirror[:6]:
        for (p, q) in edges:
            pa = p if p == a else (q if q == a else None)
            if pa is None:
                continue
            pb = q if pa == p else p
            for (r, s) in edges:
                if (r, s) == (p, q):
                    continue
                ra = r if r == b else (s if s == b else None)
                if ra is None:
                    continue
                rb = s if ra == r else r
                v1 = (nodes[pb]["x"] - nodes[pa]["x"],
                      nodes[pb]["y"] - nodes[pa]["y"])
                v2 = (nodes[rb]["x"] - nodes[ra]["x"],
                      nodes[rb]["y"] - nodes[ra]["y"])
                if abs(v2[0]) < 1e-9 and abs(v1[0]) < 1e-9:
                    continue
                # mirror v2 about the vertical axis and compare angles
                m2 = (-v2[0], v2[1])
                a1 = math.atan2(v1[1], v1[0])
                a2 = math.atan2(m2[1], m2[0])
                d = abs((a1 - a2 + math.pi) % (2 * math.pi) - math.pi)
                l1 = math.hypot(*v1)
                l2 = math.hypot(*v2)
                lm.append({"pair": [a, b], "deg": round(
                    math.degrees(d), 1),
                    "len_ratio": round(min(l1, l2) / max(l1, l2), 3)
                    if max(l1, l2) else None})
                break
    if lm:
        out["line_mirror_error"] = lm[:4]
    # on-line placement: node m strictly inside the segment a-b within 5px
    onl = []
    for m in ids:
        for i in range(len(ids)):
            a = ids[i]
            if a == m:
                continue
            for j in range(i + 1, len(ids)):
                b = ids[j]
                if b == m or b == a:
                    continue
                ax, ay = nodes[a]["x"], nodes[a]["y"]
                bx, by = nodes[b]["x"], nodes[b]["y"]
                mx, my = nodes[m]["x"], nodes[m]["y"]
                dx, dy = bx - ax, by - ay
                L2 = dx * dx + dy * dy
                if L2 < 1e-9:
                    continue
                t = ((mx - ax) * dx + (my - ay) * dy) / L2
                if not (0.12 < t < 0.88):
                    continue
                px, py = ax + t * dx, ay + t * dy
                d = math.hypot(mx - px, my - py)
                if d <= 5.0:
                    onl.append({"node": m, "on": "%s-%s" % (a, b),
                                "offset_px": round(d, 1)})
                    break
            if onl and onl[-1]["node"] == m:
                break
    if onl:
        out["on_line_placement"] = onl[:4]
    if not out:
        return None
    out["note"] = ("report items (line-centric axial-web family, round-2 "
                   "spec v3 task B; report-only, do not gate; founder "
                   "fixture benchmarks/manual/tragedycloud: axis <= 4px, "
                   "mirror 0.4-2.6deg, on-line 3.5px)")
    return out
