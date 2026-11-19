# -*- coding: utf-8 -*-
"""Candidate layout generators for the stdraw20 portfolio (Phase 1).

Each generator returns a candidate dict compatible with the portfolio
evaluator in layout_auto._detect_mode:

    {"pos": {v: x_px}, "y": {v: y_px}, "rows": [[v], ...], "meta": {...}}

Generators:
  graphviz_dot    dot's layered positions (strong on DAG-ish graphs;
                  measured 24% B-or-best vs CP-SAT's 24% on DIFFERENT graphs)
  graphviz_neato  stress positions, y-quantized to pitch rows + row
                  compaction (raw neato output is Router-incompatible:
                  measured 0/22; quantization is the fix)
  topology        declared-loop skeleton (stdraw20 V2, see topology_layout)

All external candidates go through `_quantize_rows`: y snapped to pitch
multiples, nodes assigned to nearest row, in-row order preserved by x,
in-row spacing enforced at min_gap.  This is the Router-compatibility
contract every candidate must satisfy.
"""
import json
import math
import os
import subprocess
from collections import defaultdict

_GV_BIN = None


def _gv_bin():
    """Locate the Graphviz binaries (bundled with the original repo's
    benchmark env).  None when unavailable -> generators skip."""
    global _GV_BIN
    if _GV_BIN is not None:
        return _GV_BIN or None
    home = os.path.expanduser("~")
    for base in (
        os.path.join(home, "Projects", "stdraw", "benchmarks", "tools",
                     "env", "Graphviz-16.1.0-win64", "bin"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "benchmarks", "tools", "env",
                     "Graphviz-16.1.0-win64", "bin"),
    ):
        if os.path.isfile(os.path.join(base, "dot.exe")):
            _GV_BIN = base
            return base
    _GV_BIN = ""          # memoized "not found"
    return None


def _card_sizes(graph, cfg):
    from .textmetrics import card_size
    sizes = {}
    for n in graph.nodes:
        w, h = card_size(n.label, n.value, cfg.fs_title, cfg.fs_value,
                         min_w=cfg.card_min_w, value_pad=cfg.value_pad_extra)
        sizes[n.id] = (w, cfg.card_h)
    return sizes


def _build_gv(graph, sizes):
    DPI = 72.0
    lines = ["digraph G {",
             '  node [shape=box; fixedsize=true; penwidth=0;]']
    for n in graph.nodes:
        w, h = sizes[n.id]
        lines.append('  "%s" [width=%.4f; height=%.4f; label="";]'
                     % (n.id, w / DPI, h / DPI))
    for e in graph.edges:
        lines.append('  "%s" -> "%s";' % (e.a, e.b))
    lines.append("}")
    return "\n".join(lines) + "\n"


def _run_gv(prog, gv_text):
    bin_dir = _gv_bin()
    if not bin_dir:
        return None
    exe = os.path.join(bin_dir, "%s.exe" % prog)
    if not os.path.isfile(exe):
        return None
    try:
        p = subprocess.run([exe, "-Tplain"], input=gv_text.encode("utf-8"),
                           capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    nodes = {}
    DPI = 72.0
    for line in p.stdout.decode("utf-8", "replace").splitlines():
        t = line.split()
        if len(t) >= 4 and t[0] == "node":
            vid = t[1].strip('"')
            nodes[vid] = (float(t[2]) * DPI, float(t[3]) * DPI)
    return nodes


def _quantize_rows(nodes, widths, xy, cfg, card_h):
    """Snap y to pitch multiples, assign each node to its nearest row,
    preserve in-row x order, enforce in-row min_gap spacing.  Returns
    (pos, y, rows)."""
    pitch = cfg.pitch
    gap = cfg.min_gap
    margin = cfg.margin

    # cluster nodes by y (within pitch/2 of the cluster representative)
    by_y = sorted(nodes, key=lambda v: xy[v][1])
    clusters = []                    # [rep_y, [nodes]]
    for v in by_y:
        yv = xy[v][1]
        if clusters and abs(yv - clusters[-1][0]) <= pitch / 2.0:
            clusters[-1][1].append(v)
        else:
            clusters.append([yv, [v]])

    # snap each cluster to a pitch multiple; compact gaps; keep clusters
    # distinct after snapping (two raw clusters that snap together shift apart)
    snapped = []
    prev = None
    for rep, _members in clusters:
        s = int(round(rep / pitch)) * pitch
        if prev is not None:
            if s <= prev:
                s = prev + pitch
            elif s - prev > pitch:
                s = prev + pitch
        snapped.append(s)
        prev = s

    rows = defaultdict(list)
    yv = {}
    for (_rep, members), ry in zip(clusters, snapped):
        rows[ry].extend(members)
        for v in members:
            yv[v] = ry

    # in-row: sort by x, enforce min_gap, left-align at margin
    pos = {}
    for ry in sorted(rows):
        row = sorted(rows[ry], key=lambda v: xy[v][0])
        cursor = margin
        for v in row:
            w = widths.get(v, 120)
            pos[v] = int(round((cursor + w / 2.0) / cfg.grid)) * cfg.grid
            cursor += w + gap
    return pos, yv, [rows[ry] for ry in sorted(rows)]


def graphviz_candidate(graph, nodes, widths, cfg, card_h, prog):
    """dot/neato/twopi positions -> quantized candidate.  None when the
    Graphviz binaries are unavailable or the output is incomplete."""
    sizes = _card_sizes(graph, cfg)
    gv = _build_gv(graph, sizes)
    xy = _run_gv(prog, gv)
    if not xy or not all(v in xy for v in nodes):
        return None
    pos, yv, rows = _quantize_rows(nodes, widths, xy, cfg, card_h)
    return {"pos": pos, "y": yv, "rows": rows,
            "meta": {"source": "graphviz-%s" % prog}}


def topology_candidate(graph, nodes, widths, cfg, card_h):
    """Declared-loop skeleton candidate (delegates to topology_layout)."""
    try:
        from .topology_layout import topology_positions
        res = topology_positions(graph, widths, card_h, cfg)
        if res is None:
            return None
        posmap, meta = res
        pos = {v: posmap[v][0] for v in nodes if v in posmap}
        yv = {v: posmap[v][1] for v in nodes if v in posmap}
        if len(pos) < len(nodes):
            return None
        rows = defaultdict(list)
        for v in nodes:
            rows[yv[v]].append(v)
        row_list = [sorted(rows[ry], key=lambda v: pos[v])
                    for ry in sorted(rows)]
        return {"pos": pos, "y": yv, "rows": row_list,
                "meta": dict(meta, source="topology")}
    except Exception:
        return None


STRESS_IDEAL_L = 180.0          # px, calibrated from jacky's 6 hand-pulled
                                # layouts (median hop-1 euclidean distance
                                # 146-232px; reverse-engineering measurement
                                # 2026-11-15).  Distance ~ hops * L is the
                                # measured design pattern (r = +0.35..+0.72).
STRESS_ITERS = 40               # GKN iterations (converges in ~20-30)
STRESS_SEED_SPREAD = 2.0        # initial spread in units of L


def stress_candidate(graph, nodes, widths, cfg, card_h, ideal_l=STRESS_IDEAL_L):
    """Stress-majorization candidate (Gansner-Koren-North iteration):
    connected nodes settle at graph-distance * ideal_L; the canvas spreads
    automatically.  Seeded from a deterministic circle; y quantized to
    pitch rows by _quantize_rows (Router compatibility)."""
    # all-pairs shortest paths (BFS per node on the tiny graph)
    adj = defaultdict(set)
    for e in graph.edges:
        adj[e.a].add(e.b)
        adj[e.b].add(e.a)
    hops = {}
    for src in nodes:
        seen = {src: 0}
        frontier = [src]
        d = 0
        while frontier:
            d += 1
            nxt = []
            for x in frontier:
                for y_ in adj.get(x, ()):
                    if y_ not in seen:
                        seen[y_] = d
                        nxt.append(y_)
            frontier = nxt
        for w, d in seen.items():
            hops[(src, w)] = d
            hops[(w, src)] = d

    # deterministic seed: circle sorted by node id
    order = sorted(nodes)
    pos = {}
    for i, v in enumerate(order):
        ang = 2 * math.pi * i / len(order)
        pos[v] = [ideal_l * STRESS_SEED_SPREAD * math.cos(ang),
                  ideal_l * STRESS_SEED_SPREAD * math.sin(ang)]

    # GKN iteration: per-node weighted moving average with distance targets
    for _it in range(STRESS_ITERS):
        new_pos = {}
        for v in nodes:
            sx = sy = sw = 0.0
            for u in nodes:
                if u == v:
                    continue
                d = hops.get((v, u))
                if d is None:
                    # disconnected: weak uniform repulsion at 3L
                    w = 1.0 / (3 * ideal_l) ** 2
                    du = 3 * ideal_l
                else:
                    w = 1.0 / max(d * ideal_l, 1.0) ** 2
                    du = d * ideal_l
                du = max(du, 40.0)      # floor: no zero-distance collapse
                dx = pos[u][0] - pos[v][0]
                dy = pos[u][1] - pos[v][1]
                dist = math.hypot(dx, dy) or 1.0
                sx += w * (dx - du * dx / dist)
                sy += w * (dy - du * dy / dist)
                sw += w
            if sw > 0:
                new_pos[v] = [pos[v][0] + sx / sw, pos[v][1] + sy / sw]
            else:
                new_pos[v] = list(pos[v])
        pos = new_pos

    pos_f = {v: (p[0], p[1]) for v, p in pos.items()}
    out_pos, out_y, rows = _quantize_rows(nodes, widths, pos_f, cfg, card_h)
    return {"pos": out_pos, "y": out_y, "rows": rows,
            "meta": {"source": "stress", "ideal_L": ideal_l}}


def sweep_hybrid_candidate(graph, nodes, widths, cfg, card_h):
    """stage_123 sweep ordering + the incumbent's crossing-weighted
    CP-SAT x-placement.  The sweep proved -67% adjacent-layer crossings
    (W4 measurement); the incumbent x-optimizer adds the 6000:1-weighted
    crossing objective.  Quantized to pitch rows (Router compatibility).
    """
    from .pipeline import stage_123
    from .layout_auto import _solve_positions

    edges = [(e.a, e.b) for e in graph.edges]
    res = stage_123(nodes, edges)
    core = [v for v in nodes if v in {u for row in res["rows"] for u in row}]
    if not core:
        return None
    rows = res["rows"]
    pos, engine, meta = _solve_positions(core, rows, widths, cfg,
                                         "straight", edges)
    # collect isolated nodes onto the parking row (y above all rows)
    row_set = {v for row in rows for v in row}
    deg0 = [v for v in nodes if v not in row_set]
    y = {v: cfg.top + r * cfg.pitch for r, row in enumerate(rows)
         for v in row}
    if deg0:
        park_y = cfg.park_y
        total = sum(widths[v] for v in deg0) + cfg.min_gap * (len(deg0) + 1)
        cw = max((sum(widths[v] for v in row) + cfg.min_gap * (len(row) + 1))
                 for row in rows)
        cur = max(cfg.margin, (cw - total) / 2)
        snap = cfg.snap_regular if len(nodes) <= 10 else cfg.grid
        for v in deg0:
            pos[v] = int(round((cur + widths[v] / 2) / snap)) * snap
            y[v] = park_y
            cur += widths[v] + cfg.min_gap
    pos = dict(pos)
    for v in deg0:
        if v not in pos:
            pos[v] = cfg.margin
    rows_all = rows + [[v] for v in deg0]
    out_pos = {v: pos.get(v, cfg.margin) for v in nodes}
    out_y = {v: y.get(v, cfg.park_y) for v in nodes}
    return {"pos": out_pos, "y": out_y,
            "rows": [list(r) for r in rows if r],
            "meta": {"source": "sweep-hybrid"}}
