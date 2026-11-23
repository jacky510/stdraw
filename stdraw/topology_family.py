# -*- coding: utf-8 -*-
"""Topology family classifier (stdraw20 V2 Phase 0, P6 evaluation discipline).

Classifies a CLD graph into one of six topology families for benchmark
reporting and LOSO evaluation splits (V2 plan section 14 P6: reports must carry a topology-family
coverage table; LOSO/acceptance reports are summarized per family).

Families (V2 plan §14 P6):
  chain            dominated by a degree-<=2 spine, few/no loops
  star             one hub (degree >= max(5, 0.4*n)) with mostly leaf nodes
  single-loop      exactly one declared loop dominates, rest are leaves
  multi-loop-coupled  >= 2 declared loops sharing nodes (coupled by shared
                   nodes or bridge edges)
  nested-loop      >= 2 declared loops where one loop's nodes are a subset
                   of another's (containment)
  mesh             everything else (dense interconnection, no dominant pattern)

Pure graph analysis: uses only the graph model (nodes/edges/declared loops),
not positions.  Deterministic.
"""
import os
from collections import defaultdict


def classify(graph):
    """Classify a CLD graph into a topology family string.

    Uses declared loops (the DSL's semantic loop declarations) and degree
    structure.  Deterministic; no RNG.
    """
    nodes = list(graph.node_ids())
    n = len(nodes)
    edges = [(e.a, e.b) for e in graph.edges]
    loops = [lp for lp in getattr(graph, "loops", []) if lp.nodes]
    m = len(edges)

    # degree
    deg = defaultdict(int)
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1
    if not deg:
        return "isolated"

    max_deg = max(deg.values())
    hub_candidates = [v for v in deg if deg[v] >= max(5, int(0.35 * n))]

    # leaf fraction (degree-1 nodes)
    leaves = sum(1 for v in deg.values() if v == 1)
    leaf_frac = leaves / max(len(deg), 1)

    # loop structure
    n_loops = len(loops)
    loop_nodes = set()
    for lp in loops:
        loop_nodes.update(lp.nodes)
    loop_node_frac = len(loop_nodes) / max(n, 1)

    # nested loops: one loop CONTAINS another with meaningful overlap
    # (inner >= 3 nodes and >= 60% of inner's nodes are in the outer) --
    # a 2-node B-loop inside a 5-node R-loop is sharing, not nesting
    loop_sets = [set(lp.nodes) for lp in loops if len(lp.nodes) >= 2]
    nested = False
    for i, s_inner in enumerate(loop_sets):
        if len(s_inner) < 3:
            continue
        for j, s_outer in enumerate(loop_sets):
            if i == j or len(s_outer) <= len(s_inner):
                continue
            if len(s_inner & s_outer) / len(s_inner) >= 0.6:
                nested = True
                break
        if nested:
            break

    # coupled loops: >= 2 loops sharing at least one node
    shared_any = False
    for i in range(len(loop_sets)):
        for j in range(i + 1, len(loop_sets)):
            if loop_sets[i] & loop_sets[j]:
                shared_any = True
                break
        if shared_any:
            break

    # --- classification (priority order) ---
    if hub_candidates and leaf_frac >= 0.5:
        return "star"
    if n_loops == 0:
        if max_deg <= 2 and leaf_frac >= 0.3:
            return "chain"
        return "mesh"
    if n_loops == 1 and loop_node_frac <= 0.7:
        return "single-loop"
    if nested:
        return "nested-loop"
    if n_loops >= 2 and shared_any:
        return "multi-loop-coupled"
    if n_loops >= 2:
        return "multi-loop-coupled"   # multiple loops, disjoint = still coupled family
    if max_deg <= 2 and m <= n:
        return "chain"
    return "mesh"


def family_label(graph):
    """Human-readable family label with loop count for reports."""
    fam = classify(graph)
    n_loops = len([lp for lp in getattr(graph, "loops", []) if lp.nodes])
    return f"{fam}({n_loops}L)"


def corpus_families(corpus_dir):
    """Classify all .cld files in a directory.  Returns {name: family}."""
    from stdraw.dsl import parse
    out = {}
    for fn in sorted(os.listdir(corpus_dir)):
        if not fn.endswith(".cld"):
            continue
        g = parse(open(os.path.join(corpus_dir, fn), encoding="utf-8").read())
        out[fn[:-4]] = classify(g)
    return out

