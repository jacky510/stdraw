# -*- coding: utf-8 -*-
"""Drawing annotations that ride on the delivered geometry.

Single source for the @delay marks: two short perpendicular ticks at the
arc-length midpoint of a delivered route, gated on delivered coordinates
(>= 16px from every box, its own endpoints included, crossing no other line
and no other mark).

The per-loop label pills this module used to place are retired: their
identity information moved into the corner legend (single source
stdraw/legend.py), whose rect the layout ships in layout.json under
``annotations.legend``.  The certificate keeps the retired criterion as an
explicit ``N/A`` slot (``annotation layer replaced by legend``) instead of
deleting it.
"""
import math

# ── delay marks ──
DELAY_TICK_HALF = 5.0     # each tick spans +/- 5px perpendicular to the line
DELAY_TICK_GAP = 2.0      # the two ticks sit +/- 2px from the arc-length midpoint

def midpoint_tangent(pts):
    """Arc-length midpoint of a polyline + the unit tangent there.
    Returns (mx, my, tx, ty), or None for a degenerate polyline."""
    segs = []
    total = 0.0
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        d = math.hypot(x2 - x1, y2 - y1)
        if d > 1e-9:
            segs.append(((x1, y1), (x2, y2), d))
            total += d
    if not segs:
        return None
    half = total / 2.0
    acc = 0.0
    for (x1, y1), (x2, y2), d in segs:
        if acc + d >= half - 1e-12:
            t = (half - acc) / d
            return (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                    (x2 - x1) / d, (y2 - y1) / d)
        acc += d
    (x1, y1), (x2, y2), d = segs[-1]
    return (x2, y2, (x2 - x1) / d, (y2 - y1) / d)


def edge_arrow_pose(pts, ctrl=None):
    """Arrowhead pose on the delivered route: the PATH MIDPOINT (owner rule
    2026-12-06 -- the arrow tip can no longer be buried in / dragged over by
    the card body, which the old arrival-end tip suffered; direction is
    carried by the heading alone).

    Single source for the static export and the interactive layer (the JS
    port mirrors this function).  Arcs are quadratic Beziers (route points
    [p0, p1] + ctrl): the t=0.5 point is (p0 + 2c + p1) / 4 and the tangent
    there is (p1 - p0).  Everything else is the polyline arc-length midpoint
    (``midpoint_tangent``).  Returns (mx, my, angle_deg) or None when the
    route is degenerate.
    """
    pts = [(float(p[0]), float(p[1])) for p in pts]
    if ctrl is not None and len(pts) >= 2:
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        cx, cy = float(ctrl[0]), float(ctrl[1])
        mx = 0.25 * x0 + 0.5 * cx + 0.25 * x1
        my = 0.25 * y0 + 0.5 * cy + 0.25 * y1
        dx, dy = x1 - x0, y1 - y0
        if abs(dx) < 1e-9 and abs(dy) < 1e-9:
            return None
        return (mx, my, math.degrees(math.atan2(dy, dx)))
    mt = midpoint_tangent(pts)
    if mt is None:
        return None
    mx, my, tx, ty = mt
    return (mx, my, math.degrees(math.atan2(ty, tx)))


def delay_mark(points):
    """The two tick segments of a delay mark on a delivered polyline:
    [(x1, y1, x2, y2), (x1, y1, x2, y2)], or None when the route is degenerate."""
    mt = midpoint_tangent([(float(x), float(y)) for x, y in points])
    if mt is None:
        return None
    mx, my, tx, ty = mt
    nx, ny = -ty, tx
    out = []
    for s in (-DELAY_TICK_GAP, DELAY_TICK_GAP):
        cx, cy = mx + tx * s, my + ty * s
        out.append((cx - nx * DELAY_TICK_HALF, cy - ny * DELAY_TICK_HALF,
                    cx + nx * DELAY_TICK_HALF, cy + ny * DELAY_TICK_HALF))
    return out


def delay_mark_d(points):
    """SVG path data (M/L, 0.1px) of a delay mark -- one caliber shared by the
    static export and the interactive layer's JS port."""
    mk = delay_mark(points)
    if mk is None:
        return ""
    return " ".join("M %.1f %.1f L %.1f %.1f" % seg for seg in mk)


def _dense(seg, step=1.0):
    (x1, y1), (x2, y2) = seg
    d = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(math.ceil(d / step)))
    return [(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n) for k in range(n + 1)]


def delays_clear(nodes, polys, delayed, names, card_h):
    """Independent re-verification of delay marks on delivered coordinates:
    every tick is >= CLEARANCE (16px) from every box (its own endpoints
    included), crosses no other line and no other mark.
    ``polys`` = per-edge delivered point lists (index-aligned with
    ``names``); ``delayed`` = the indices that carry a delay; ``names[i]`` =
    the edge's display name.  Returns (ok, problems, min tick->box distance);
    (True, [], None) when no edge carries a delay."""
    from .routing import CLEARANCE, dist_point_rect, seg_cross
    if not delayed:
        return True, [], None
    polys = [[(float(x), float(y)) for x, y in polys[i]] for i in range(len(names))]
    marks = {}
    problems = []
    min_box = None
    for i in delayed:
        mk = delay_mark(polys[i])
        if mk is None:
            problems.append(f"{names[i]}: degenerate route")
            continue
        marks[i] = [[(s[0], s[1]), (s[2], s[3])] for s in mk]
    for i, ticks in marks.items():
        eid = names[i]
        for t in ticks:
            for v, p in nodes.items():
                d = min(dist_point_rect(x, y, p["x"], p["y"], p["w"] / 2, card_h / 2)
                        for x, y in _dense(t))
                min_box = d if min_box is None else min(min_box, d)
                if d < CLEARANCE - 1e-6:
                    problems.append(f"{eid}: tick {d:.1f}px from box {v}")
            for j, poly in enumerate(polys):
                if j == i:
                    continue
                if any(seg_cross(t[0], t[1], q1, q2)
                       for q1, q2 in zip(poly[:-1], poly[1:])):
                    problems.append(f"{eid}: tick crosses {names[j]}")
            for i2, t2 in marks.items():
                if i2 <= i:
                    continue
                for s in t2:
                    if seg_cross(t[0], t[1], s[0], s[1]):
                        problems.append(f"{eid}: tick crosses the mark of {names[i2]}")
    return (not problems), problems, (None if min_box is None else round(min_box, 1))


def mark_svg(mk, color):
    """Static-export SVG for a delay mark (one stroked path, two ticks)."""
    d = " ".join("M %.1f %.1f L %.1f %.1f" % tuple(s) for s in mk)
    return (f'<path class="stdraw-delay" d="{d}" fill="none" stroke="{color}" '
            f'stroke-width="1.3"/>')
