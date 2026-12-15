# -*- coding: utf-8 -*-
"""Candidate placement generators for the n>10 portfolio (stdraw20 P0 port).

Each generator returns a candidate dict:

    {"pos": {v: x_px}, "y": {v: y_px}, "rows": [[v], ...], "meta": {...}}

Generators:
  graphviz dot    dot's layered positions (strong on DAG-ish graphs)
  graphviz neato  stress positions, y-quantized to pitch rows + row
                  compaction (raw neato output is Router-incompatible;
                  quantization is the fix)
  stress          Gansner-Koren-North stress majorization, y-quantized
  topology        declared-loop skeleton (see topology_layout)

All external candidates go through ``_quantize_rows``: y snapped to pitch
multiples, nodes assigned to the nearest row, in-row order preserved by x,
in-row spacing enforced at min_gap.  This is the Router-compatibility
contract every candidate must satisfy.

Adaptations vs the stdraw20 originals (this repo's card-metrics contract
differs): generators take ``sizes = {v: (w, h)}`` / ``widths`` supplied by
the caller (the candidate pipeline's uniform card metrics) instead of
recomputing them from labels; the dead ``card_h`` parameter of the original
``_quantize_rows`` is dropped; the graphviz binary lookup globs
``benchmarks/tools/env/Graphviz-*/bin`` (any bundled version) and memoizes
"not found" so missing binaries make every graphviz candidate skip cleanly.

PORTFOLIO RULE (measured on the stdraw20 corpus, kept as a design invariant
here): the cheap quick-score is a FINALIST FILTER ONLY.  It must never
decide adoption across candidate families -- sweep-hybrid once won the
cheap score on 4 graphs and delivered WORSE final grades (groundwater
best->uncertified, healthcare cb->c) because each family's routes interact
differently with the downstream repair chain.  Adoption is decided by the
full delivery pipeline's certificate guard tuple only.
"""
import json
import math
import os
import subprocess
from collections import defaultdict

_GV_BIN = None


def _gv_bin():
    """Locate a bundled Graphviz binary directory
    (benchmarks/tools/env/Graphviz-*/bin).  None when unavailable ->
    graphviz generators skip."""
    global _GV_BIN
    if _GV_BIN is not None:
        return _GV_BIN or None
    base_root = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..", "benchmarks", "tools", "env")
    found = ""
    try:
        entries = sorted(os.listdir(base_root))
    except OSError:
        entries = []
    for name in entries:
        base = os.path.join(base_root, name, "bin")
        if name.startswith("Graphviz-") and \
                os.path.isfile(os.path.join(base, "dot.exe")):
            found = base
            break
    _GV_BIN = found          # memoized "not found" is the empty string
    return found or None


def _build_gv(nodes, edges, sizes):
    DPI = 72.0
    lines = ["digraph G {",
             '  node [shape=box; fixedsize=true; penwidth=0;]']
    for v in nodes:
        w, h = sizes[v]
        lines.append('  "%s" [width=%.4f; height=%.4f; label="";]'
                     % (v, w / DPI, h / DPI))
    for a, b in edges:
        lines.append('  "%s" -> "%s";' % (a, b))
    lines.append("}")
    return "\n".join(lines) + "\n"


def _run_gv(prog, gv_text):
    bin_dir = _gv_bin()
    if not bin_dir:
        return None
    exe = os.path.join(bin_dir, "%s.exe" % prog)
    if not os.path.isfile(exe):
        return None
    # Determinism hardening: an external-binary call can fail transiently
    # (AV scan / handle inheritance edge cases measured once in validation)
    # -- one retry keeps within-machine run-to-run output identical; a
    # persistent failure still skips the candidate cleanly.
    for _attempt in (0, 1):
        try:
            p = subprocess.run([exe, "-Tplain"],
                               input=gv_text.encode("utf-8"),
                               capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            p = None
        if p is not None and p.returncode == 0:
            break
        p = None
    if p is None:
        return None
    nodes = {}
    DPI = 72.0
    for line in p.stdout.decode("utf-8", "replace").splitlines():
        t = line.split()
        if len(t) >= 4 and t[0] == "node":
            vid = t[1].strip('"')
            nodes[vid] = (float(t[2]) * DPI, float(t[3]) * DPI)
    return nodes


def _quantize_rows(nodes, widths, xy, cfg):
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


def graphviz_candidate(graph, nodes, sizes, cfg, prog):
    """dot/neato/twopi positions -> quantized candidate.  None when the
    Graphviz binaries are unavailable or the output is incomplete."""
    gv = _build_gv(nodes, [(e.a, e.b) for e in graph.edges], sizes)
    xy = _run_gv(prog, gv)
    if not xy or not all(v in xy for v in nodes):
        return None
    widths = {v: sizes[v][0] for v in nodes}
    pos, yv, rows = _quantize_rows(nodes, widths, xy, cfg)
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


STRESS_IDEAL_L = 180.0          # px, calibrated from the 6 hand-pulled
                                # stdraw20 layouts (median hop-1 euclidean
                                # distance 146-232px).  Distance ~ hops * L
                                # is the measured design pattern
                                # (r = +0.35..+0.72).
STRESS_ITERS = 40               # GKN iterations (converges in ~20-30)
STRESS_SEED_SPREAD = 2.0        # initial spread in units of L


def stress_candidate(graph, nodes, widths, cfg, ideal_l=STRESS_IDEAL_L):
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
    out_pos, out_y, rows = _quantize_rows(nodes, widths, pos_f, cfg)
    return {"pos": out_pos, "y": out_y, "rows": rows,
            "meta": {"source": "stress", "ideal_L": ideal_l}}
# ---- maneuver arm: planar face realization (visibility repr.) ----
# docs/maneuver-grammar.md: the signature-triggered move grammar.  The
# planarity signature (the core embeds without crossings) triggers the
# face-realization move: every face of the planar embedding becomes a
# visible geometric region, wires run strictly vertical, zero crossings by
# construction (Rosenstiehl-Tarjan visibility representation -- the same
# construction core the planarized deletion source reuses after edge
# deletion; here with NO deletion because the signature already holds).
# Signature miss (non-planar core / construction failure) returns None and
# is recorded by the portfolio's candidate_errors -- honest, never silent.
MANEUVER_SOURCE = "maneuver"
MANEUVER_MAX_ST = 64            # outer-face enumeration cap (resource rule)


def maneuver_candidate(graph, nodes, widths, cfg, card_h):
    """Planar face-realization candidate for the n>10 portfolio maneuver
    arm.  None when the core is non-planar (signature miss) or the
    construction fails; the portfolio records both outcomes in
    candidate_errors."""
    import networkx as nx
    from .model import Edge as _Edge, Graph as _Graph, Node as _Node
    from .planar import LayoutConfig, PlanarLayout
    from .routing import Router as _Router
    edge_list = sorted(graph.edges, key=lambda e: (e.a, e.b))
    core_edges = [tuple(sorted((e.a, e.b))) for e in edge_list]
    if not core_edges:
        return None
    probe = nx.Graph()
    probe.add_nodes_from(sorted({v for e in core_edges for v in e}))
    probe.add_edges_from(core_edges)
    if not nx.is_planar(probe):
        return None                      # signature miss: non-planar core
    id2n = graph.id2node()
    sub = _Graph(
        name="maneuver-planar",
        nodes=[_Node(id=id2n[v].id, label=id2n[v].label, value=id2n[v].value,
                     group=id2n[v].group, extra_w=id2n[v].extra_w)
               for v in nodes],
        edges=[_Edge(a=e.a, b=e.b, polarity="+") for e in edge_list])
    min_gap = getattr(cfg, "min_gap", 16)
    lc = LayoutConfig(card_h=card_h, pitch=cfg.pitch, top=cfg.top,
                      card_gap=min_gap, gap_col=min_gap,
                      fs_title=cfg.fs_title, fs_value=cfg.fs_value)
    try:
        pl = PlanarLayout(sub, lc)
    except Exception:
        return None
    # the portfolio's card-metrics contract: packing must use the caller's
    # uniform widths (the geometry the delivery guard measures), not the
    # module's analytic re-estimate from raw label text
    pl.card_w = {v: int(widths[v]) for v in nodes}
    # outer-face enumeration over the fixed rotation system: the visibility
    # construction is 0-crossing in the wire model for EVERY outer face,
    # but the delivered straight-anchor routes differ per construction, so
    # the arm enumerates them and emits the one with the fewest
    # construction-layer Router crossing pairs (planarized-source precedent:
    # a prescribed CONSTRUCTION parameter computed before any candidate
    # exists in the pipeline -- not a downstream-quality filter).  The
    # module's own aspect score breaks ties, discovery order last.
    try:
        rot, dummy = pl.augment(pl.build_rotation())
    except Exception:
        return None
    edges_t = [(e.a, e.b) for e in edge_list]
    seen_y = set()
    best = None                     # (pairs, score, idx, pos, yv, s, t)
    used = 0
    for a, b in edges_t:
        for s, t in ((a, b), (b, a)):
            if used >= MANEUVER_MAX_ST:
                break
            st1 = pl._stage1_candidate(rot, s, t)
            if not st1:
                continue
            key = tuple(sorted(st1[0].items()))
            if key in seen_y:
                continue
            seen_y.add(key)
            try:
                r = pl._stage2_candidate(rot, dummy, s, t, st1[0], st1[1],
                                         st1[2])
                v4 = pl.stage3(r[5], r[9], r[7])
            except AssertionError:
                continue
            used += 1
            out = v4.get("nodes") or {}
            if not all(v in out for v in nodes):
                continue
            pos = {v: int(out[v]["x"]) for v in nodes}
            yv = {v: int(out[v]["y"]) for v in nodes}
            try:
                router = _Router({v: (pos[v], yv[v], widths[v], card_h)
                                  for v in nodes},
                                 edges_t, cfg.clearance, cfg.pitch)
                pairs = int(router.final_crossing_pairs(router.route_all()))
            except Exception:
                pairs = None
            if pairs is None:
                continue
            entry = (pairs, r[0], used, pos, yv, s, t)
            if best is None or entry[:3] < best[:3]:
                best = entry
        if used >= MANEUVER_MAX_ST:
            break
    if best is None:
        # no viable construction: fall back to the module's own best
        try:
            v4 = pl.run()
        except Exception:
            return None
        out = v4.get("nodes") or {}
        if not all(v in out for v in nodes):
            return None
        pos = {v: int(out[v]["x"]) for v in nodes}
        yv = {v: int(out[v]["y"]) for v in nodes}
        meta_pairs = None
        st_used = None
    else:
        pairs, _score, _used, pos, yv, s, t = best
        meta_pairs = pairs
        st_used = [s, t]
    rows = defaultdict(list)
    for v in nodes:
        rows[yv[v]].append(v)
    row_list = [sorted(rows[ry], key=lambda v: pos[v]) for ry in sorted(rows)]
    meta = {"source": MANEUVER_SOURCE,
            "engine": "planar-visibility",
            "planarity": "core-planar",
            "constructions_enumerated": used,
            "st_capped": used >= MANEUVER_MAX_ST}
    if meta_pairs is not None:
        meta["construction_router_pairs"] = meta_pairs
    if st_used is not None:
        meta["outer_face"] = list(st_used)
    return {"pos": pos, "y": yv, "rows": row_list, "meta": meta}

