# -*- coding: utf-8 -*-
"""Planarization candidate source (stdraw20 M1-A, roadmap v3 section 3).

Port of the upstream stdraw 0.9.0 candidate_planar construction chain --
deletion-set enumeration -> embedding x outer-face enumeration ->
face-constrained drawing -> dual-variant re-insertion -- with three
stdraw20 adaptations:

  D = 0 main line.  Upstream fires only on NON-planar cores ("core already
  planar" is a non-trigger).  stdraw20's dense gap is a GENERATOR gap:
  4 of the 7 dense uncertified corpus graphs have skeleton upper bound 0
  (planar cores -- Stage 1 verdict table).  A planar core is therefore the
  MAIN line here (no deletion, straight embedding drawing), and
  non-planar cores take the deletion chain exactly as upstream.

  Protected edges.  Edges carrying loop tags are protected from deletion
  by default (FAS semantics warning, roadmap section 9.4: feedback loops
  are core CLD semantics, never silently deleted).  relax_protected=True
  exists for graphs whose every deletion set needs a loop edge; it
  records the relaxation honestly in the metadata instead of silently
  widening the search.

  EmbeddingArtifact (roadmap M1-A): every candidate carries
  rotation_system / face_structure / outer_face / skeleton_edges /
  inserted_edges / crossing_points / edge_corridors / generator_id /
  embedding_hash.  The placement is delivered WITH its embedding, not as
  bare coordinates -- bare positions would let the router re-solve every
  edge and lose the insertion order (external review fix 2).

Construction caliber = evaluation caliber: card heights and widths are
INJECTED by the caller (the pipeline's own text metrics), not estimated
here -- the upstream v2 MAJOR-1 lesson (gap-gate elimination of every
construction that guessed the card metrics).

Zero scoring power: the source never reads downstream quality metrics.
Crossing counts of the re-insertion variants are a CONSTRUCTION parameter
prescribed by the chain (computed before any candidate exists in the
pipeline).  Resource rules are preregistered constants (never wall-clock,
never quality): PLANAR_MAX_DELETE / PLANAR_MAX_DELETION_SETS /
PLANAR_MAX_ST_PER_SET.

Determinism: every iteration over sorted structures; integer coordinates
on the 2px grid; no timestamps, no absolute paths.
"""
import hashlib
import json
from collections import defaultdict
from itertools import combinations

from .planar import LayoutConfig, NotPlanarError, PlanarLayout

PLANAR_MAX_DELETE = 2
PLANAR_MAX_DELETION_SETS = 4
PLANAR_MAX_ST_PER_SET = 12
LOOP_WEIGHT_PRIMARY = 2      # kept from upstream: declared-loop edge hits
LOOP_WEIGHT_OTHER = 1        # weigh more than non-loop hits in variant B


class PlanarProbeUnavailable(Exception):
    """Topological non-trigger of the planarization source (honest record,
    not a failure -- the orchestrator convention)."""


# ---- topology probes -------------------------------------------------------

def _core(edges):
    """(nodes, sorted edge tuples) of the core (degree >= 1)."""
    nodes = sorted({v for e in edges for v in e})
    return nodes, sorted(tuple(sorted(e)) for e in edges)


def _is_planar(nodes, edges):
    import networkx as nx
    g = nx.Graph()
    g.add_nodes_from(nodes)
    g.add_edges_from(edges)
    return nx.is_planar(g)


def loop_tagged_edge_set(graph) -> frozenset:
    """Edges (frozensets) carrying at least one declared-loop tag -- the
    default protected set.  graph.edges[i].loops lists the loop ids."""
    out = set()
    for e in graph.edges:
        if getattr(e, "loops", None):
            out.add(frozenset((e.a, e.b)))
    return frozenset(out)


def planar_deletion_sets(edges, protected=frozenset(),
                         max_delete=PLANAR_MAX_DELETE,
                         cap=PLANAR_MAX_DELETION_SETS):
    """All edge subsets (size 1..max_delete) whose removal makes the core
    planar, protected edges excluded, in deterministic (size, index-tuple)
    order, capped by a preregistered resource rule.  Returns
    (list_of_sorted_edge_tuples, capped_flag)."""
    nodes, core_edges = _core(edges)
    if not core_edges:
        return [], False
    deletable = [e for e in core_edges if frozenset(e) not in protected]
    found, capped = [], False
    for size in range(1, max_delete + 1):
        for combo in combinations(deletable, size):
            if len(found) >= cap:
                capped = True
                return found, capped
            kept = [e for e in core_edges if e not in combo]
            if _is_planar(nodes, kept):
                found.append(tuple(sorted(combo)))
    return found, capped


def prune_bridges(edges):
    """Reduce a planar edge list to its cyclic core: iteratively remove
    bridge edges (never part of any cycle) and then degree<2 nodes, to a
    fixpoint.

    Why: the st/visibility machinery assumes biconnectivity-ish structure
    -- euler's face check degenerates on bridges (both half-edges fall in
    ONE face) and Even-Tarjan st-numbering needs cycles through every
    vertex.  Upstream never surfaced this (its probe families are
    3-connected); real corpora have dangling structures.  Removed edges
    come back as honest re-insertion segments (counted in the A/B keys);
    nodes left edgeless fall into the stage3 parking strip like deg0.

    KNOWN LIMITATION (honest boundary): articulation points (two cycles
    sharing one vertex, no bridge) still block st-numbering -- such
    deletion sets emit nothing and the source records fewer candidates.
    Block decomposition is future work, not a silent relaxation.
    """
    import networkx as nx
    alive = sorted({v for e in edges for v in e})
    g = nx.Graph()
    g.add_nodes_from(alive)
    g.add_edges_from(edges)
    changed = True
    while changed:
        changed = False
        for e in list(nx.bridges(g)):
            g.remove_edge(*e)
            changed = True
        deg = {v: g.degree(v) for v in list(g.nodes)}
        drop = [v for v, d in deg.items() if d < 2]
        if drop:
            g.remove_nodes_from(drop)
            changed = True
    kept = sorted(tuple(sorted(e)) for e in g.edges)
    core_nodes = set(g.nodes)
    pruned_edges = [e for e in edges
                    if not (e[0] in core_nodes and e[1] in core_nodes)]
    pruned_nodes = sorted({v for e in pruned_edges for v in e}
                          - core_nodes)
    return kept, pruned_edges, pruned_nodes


# ---- construction-stage re-insertion metrics -------------------------------

def _orient(o, a, b):
    v = (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    return (v > 0) - (v < 0)


def _segments_cross_point(p1, p2, p3, p4):
    """Strict proper crossing (integer-exact) -> intersection point or
    None.  Shared endpoints and collinear overlaps are not crossings."""
    d1, d2 = _orient(p3, p4, p1), _orient(p3, p4, p2)
    d3, d4 = _orient(p1, p2, p3), _orient(p1, p2, p4)
    if not (d1 * d2 < 0 and d3 * d4 < 0):
        return None
    # line-line intersection (denominators nonzero: proper crossing)
    ax, ay = p1
    bx, by = p2
    cx, cy = p3
    dx, dy = p4
    rx, ry = bx - ax, by - ay
    sx, sy = dx - cx, dy - cy
    denom = rx * sy - ry * sx
    t = ((cx - ax) * sy - (cy - ay) * sx) / denom
    return (ax + t * rx, ay + t * ry)


def reinsertion_crossings(positions, all_edges, deleted):
    """Crossings caused by the re-inserted (deleted) edges, drawn as
    straight segments between card centers.  Returns sorted crossing
    descriptors ((edge_a, edge_b, point) with edge_a < edge_b, at least
    one deleted edge per pair; shared-endpoint pairs exempt -- the same
    exemption as the certificate metric).  The point coordinates go into
    the EmbeddingArtifact's crossing_points."""
    deleted_set = {tuple(sorted(e)) for e in deleted}
    segs = {e: (positions[e[0]], positions[e[1]]) for e in all_edges}
    order = sorted(all_edges)
    hits = []
    for i in range(len(order)):
        for j in range(i + 1, len(order)):
            e1, e2 = order[i], order[j]
            if e1 not in deleted_set and e2 not in deleted_set:
                continue
            if set(e1) & set(e2):
                continue                      # shared endpoint exemption
            pt = _segments_cross_point(*segs[e1], *segs[e2])
            if pt is not None:
                hits.append((e1, e2, pt))
    return sorted(hits)


def variant_keys(hits, protected):
    """(A_key, B_cost): A = (count, sorted descriptor tuple) lexicographic;
    B = J_cross = sum of w(c), loop-tagged edges weighing more."""
    a_key = (len(hits), tuple((e1, e2) for e1, e2, _pt in hits))
    j = 0
    for e1, e2, _pt in hits:
        prot = (frozenset(e1) in protected or frozenset(e2) in protected)
        j += LOOP_WEIGHT_PRIMARY if prot else LOOP_WEIGHT_OTHER
    return a_key, j


# ---- artifact --------------------------------------------------------------

def _embedding_hash(rot, kept, deleted):
    payload = json.dumps(
        {"rot": {v: list(rot[v]) for v in sorted(rot)},
         "skeleton": sorted(sorted(e) for e in kept),
         "inserted": sorted(sorted(e) for e in deleted)},
        sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


# ---- source runner ---------------------------------------------------------

def run_planarized(graph, widths, card_h, cfg,
                   max_delete=PLANAR_MAX_DELETE,
                   cap_sets=PLANAR_MAX_DELETION_SETS,
                   st_cap=PLANAR_MAX_ST_PER_SET,
                   relax_protected=False):
    """Construction core.  Returns a list of candidate dicts of the
    portfolio shape {"pos", "y", "rows", "meta"} (may be empty).  Raises
    PlanarProbeUnavailable for topological non-triggers (honest record).

    widths/card_h/cfg come from the calling pipeline (layout_auto) so the
    construction measures cards exactly like the evaluation does.
    """
    edges = sorted(tuple(sorted((e.a, e.b))) for e in graph.edges)
    nodes, core_edges = _core(edges)
    if not core_edges:
        raise PlanarProbeUnavailable("no core edges")
    core_planar = _is_planar(nodes, core_edges)

    protected = loop_tagged_edge_set(graph)
    if core_planar:
        sets = [()]                            # D = 0: the main line
        capped_sets = False
    else:
        sets, capped_sets = planar_deletion_sets(core_edges, protected,
                                                 max_delete, cap_sets)
        relaxed = False
        if not sets and relax_protected and protected:
            sets, capped_sets = planar_deletion_sets(
                core_edges, frozenset(), max_delete, cap_sets)
            relaxed = bool(sets)
        if not sets:
            raise PlanarProbeUnavailable(
                "no deletion set of size <= %d restores planarity"
                % max_delete)

    min_gap = getattr(cfg, "min_gap", 16)
    lc = LayoutConfig(card_h=int(card_h),
                      pitch=int(card_h) + int(min_gap),
                      card_gap=int(min_gap),
                      gap_col=int(min_gap))
    pl = PlanarLayout(graph, lc, card_widths=dict(widths))

    emitted = []
    for di, deleted in enumerate(sets):
        deleted_set = set(deleted)
        kept = [e for e in core_edges if e not in deleted_set]
        # bridge pruning: the st/visibility machinery needs cyclic
        # structure; pruned edges re-insert honestly, pruned nodes park
        kc, pruned_edges, _pruned_nodes = prune_bridges(kept)
        reinsert = sorted(set(deleted) | {tuple(sorted(e))
                                          for e in pruned_edges})
        # the SUBGRAPH embedding is the construction: G-D is planar by
        # selection, G generally is not -- each deletion set probes its
        # own rotation system (a D = 0 set reuses the full graph)
        sub = _SubPl(pl, kc)
        try:
            rot_real = sub.build_rotation()    # artifact: G-D embedding
            rot, dummy = sub.augment(rot_real)
        except (NotPlanarError, AssertionError) as e:
            raise PlanarProbeUnavailable(
                "embedding failed for deletion set %d: %s: %s"
                % (di, type(e).__name__, e)) from e
        best_a = best_b = None                # (key, used, positions, ctx)
        used = 0
        for a, b in sub.edges:
            for s, t in ((a, b), (b, a)):
                if used >= st_cap:
                    break
                st1 = sub._stage1_candidate(rot, s, t)
                if not st1:
                    continue
                try:
                    r = sub._stage2_candidate(rot, dummy, s, t,
                                              st1[0], st1[1], st1[2])
                    v4 = sub.stage3(r[5], r[9], r[7])
                except AssertionError:
                    continue
                used += 1
                pos = {v: (int(n["x"]), int(n["y"]))
                       for v, n in sorted(v4["nodes"].items())}
                hits = reinsertion_crossings(pos, kc + reinsert, reinsert)
                a_key, j = variant_keys(hits, protected)
                if best_a is None or (a_key, used) < (best_a[0], best_a[1]):
                    best_a = (a_key, used, pos, (s, t))
                if best_b is None or (j, a_key, used) < \
                        (best_b[0], best_b[1], best_b[2]):
                    best_b = (j, a_key, used, pos, (s, t))
            if used >= st_cap:
                break
        if best_a is None:
            continue                          # no viable construction
        for variant, pick in (("A", best_a), ("B", best_b)):
            if variant == "A":
                a_key, used_i, pos, st_pair = pick
            else:
                j, a_key, used_i, pos, st_pair = pick
                if used_i == best_a[1]:
                    continue                  # same construction as A
            hits = reinsertion_crossings(pos, kc + reinsert, reinsert)
            a_key, j = variant_keys(hits, protected)
            rows_y = defaultdict(list)
            for v, (x, y) in pos.items():
                rows_y[y].append(v)
            row_list = [sorted(rows_y[yy], key=lambda v: pos[v][0])
                        for yy in sorted(rows_y)]
            meta = {
                "source": "planarized",
                "engine": "planarized-visibility",
                "variant": variant,
                "deleted_edges": [list(e) for e in deleted],
                # reciprocal CLD pairs fold to the same undirected tuple;
                # dedup the provenance list (multiplicity lives in the
                # router's directed pair handling, not here)
                "pruned_bridges": [list(e) for e in sorted(
                    {tuple(sorted(e)) for e in pruned_edges})],
                "deletion_set_index": di,
                "reinsert_crossings": a_key[0],
                "j_cross": j,
                "constructions_enumerated": used,
                "deletion_sets_capped": capped_sets,
                "st_per_set_capped": used >= st_cap,
                "core_planar": core_planar,
                "protected_loop_edges": len(protected),
                "relaxed_loop_protection": bool(
                    relax_protected and deleted_set and protected and
                    any(frozenset(e) in protected for e in deleted)),
                "outer_face_st": list(st_pair),
                # EmbeddingArtifact (roadmap M1-A)
                "embedding_artifact": {
                    "generator_id": "planarized-visibility:v1",
                    "rotation_system": {v: list(rot_real[v])
                                        for v in sorted(rot_real)},
                    "face_structure": [list(f) for f in
                                       _faces_of(rot_real)],
                    "skeleton_edges": sorted(sorted(e) for e in kc),
                    "inserted_edges": sorted(sorted(e) for e in reinsert),
                    "crossing_points": [
                        {"edges": sorted([sorted(e1), sorted(e2)]),
                         "at": [round(px, 1), round(py, 1)]}
                        for e1, e2, (px, py) in hits],
                    "embedding_hash": _embedding_hash(rot_real, kc,
                                                      reinsert),
                },
            }
            emitted.append({
                "pos": {v: pos[v][0] for v in pos},
                "y": {v: pos[v][1] for v in pos},
                "rows": row_list,
                "meta": meta,
            })
        if best_b is not None and best_b[2] == best_a[1]:
            for item in emitted:
                if item["meta"]["deletion_set_index"] == di \
                        and item["meta"]["variant"] == "A":
                    item["meta"]["variant_b_same_construction"] = True
    return emitted


def _faces_of(rot):
    """Face enumeration over a rotation system (planar.PlanarLayout.faces_of
    logic on a plain dict -- no instance needed)."""
    seen = set()
    faces = []
    for u in rot:
        for v in rot[u]:
            if (u, v) in seen:
                continue
            f = []
            cu, cv = u, v
            while (cu, cv) not in seen:
                seen.add((cu, cv))
                f.append(cu)
                nxt = rot[cv][(rot[cv].index(cu) + 1) % len(rot[cv])]
                cu, cv = cv, nxt
            faces.append(f)
    return faces


class _SubPl(PlanarLayout):
    """PlanarLayout over a kept-edge subgraph, reusing the caller's card
    metrics.  The (s,t)/st machinery only ever looks at self.edges, so a
    narrow subclass keeps the injected widths while probing G-D."""

    def __init__(self, base, sub_edges):
        self.cfg = base.cfg
        self.graph = base.graph
        self.id2n = base.id2n
        self.nodes = base.nodes
        self.edges = [tuple(e) for e in sub_edges]
        adj = defaultdict(set)
        for a, b in self.edges:
            adj[a].add(b)
            adj[b].add(a)
        self.deg0 = [n for n in base.nodes if not adj[n]]
        self.core = [n for n in base.nodes if adj[n]]
        self.core_set = set(self.core)
        self.real_adj = adj
        self.card_w = dict(base.card_w)
        self._g = None
