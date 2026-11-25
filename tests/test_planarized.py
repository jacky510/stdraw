# -*- coding: utf-8 -*-
"""M1-A planarization candidate source: construction-chain properties.

Covers the stdraw20 adaptations over the upstream candidate_planar chain:
  D = 0 main line (planar cores emit the straight embedding drawing),
  loop-tag edge protection (+ honest relaxation record),
  EmbeddingArtifact completeness and hash stability,
  deterministic emission (same graph -> identical candidates),
  portfolio-shape output (pos/y/rows).
"""
import os

import pytest

from stdraw.dsl import parse
from stdraw.layout_auto import (AutoConfig, SPREAD_MIN_GAP, SPREAD_PITCH,
                                _card_metrics)
from stdraw.model import Edge, Graph, Node
from stdraw.planarized import (PlanarProbeUnavailable, loop_tagged_edge_set,
                               planar_deletion_sets, run_planarized)

CORPUS = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "..", "w0", "w2-corpus", "out")


def _cfg_for(nodes_n):
    cfg = AutoConfig()
    if nodes_n > 10:
        cfg.min_gap = SPREAD_MIN_GAP
        cfg.pitch = SPREAD_PITCH
    return cfg


def _corpus_graph(name):
    p = os.path.join(CORPUS, name + ".cld")
    if not os.path.exists(p):
        pytest.skip("corpus file unavailable")
    return parse(open(p, encoding="utf-8").read())


# ── D = 0 main line: planar corpus skeletons ────────────────────────────

@pytest.mark.parametrize("name", ["real-world-mini", "real-climate-policy"])
def test_planar_core_emits_single_d0_candidate(name):
    g = _corpus_graph(name)
    nodes = g.node_ids()
    cfg = _cfg_for(len(nodes))
    widths, card_h = _card_metrics(g, nodes, cfg)
    cands = run_planarized(g, widths, card_h, cfg, relax_protected=True)
    assert len(cands) == 1                 # D = 0: one construction line
    m = cands[0]["meta"]
    assert m["deleted_edges"] == []
    assert m["core_planar"] is True
    # reinsert_crossings counts the construction's straight-segment
    # re-insertion of bridge-pruned edges (honest construction parameter;
    # world-mini's skeleton has none, climate-policy's has two whose
    # straight center-to-center segments cross kept wires -- the Router
    # re-routes them freely, this number is not the delivered verdict)
    art = m["embedding_artifact"]
    assert m["reinsert_crossings"] == len(art["crossing_points"])
    if name == "real-world-mini":
        assert m["reinsert_crossings"] == 0
    assert m["variant_b_same_construction"] is True
    # portfolio shape
    assert set(cands[0]["pos"]) == set(nodes)
    assert set(cands[0]["y"]) == set(nodes)
    flat = [v for row in cands[0]["rows"] for v in row]
    assert sorted(flat) == sorted(nodes)
    # 2px integer grid coordinates
    for v in nodes:
        assert isinstance(cands[0]["pos"][v], int)
        assert cands[0]["pos"][v] % 2 == 0
        assert isinstance(cands[0]["y"][v], int)


@pytest.mark.parametrize("name", ["real-world-mini", "real-climate-policy"])
def test_embedding_artifact_complete_and_stable(name):
    g = _corpus_graph(name)
    nodes = g.node_ids()
    cfg = _cfg_for(len(nodes))
    widths, card_h = _card_metrics(g, nodes, cfg)
    cands1 = run_planarized(g, widths, card_h, cfg, relax_protected=True)
    cands2 = run_planarized(g, widths, card_h, cfg, relax_protected=True)
    art = cands1[0]["meta"]["embedding_artifact"]
    # completeness (roadmap M1-A contract): the rotation system covers the
    # cyclic skeleton; bridge-pruned pendant nodes park and sit outside it
    assert art["generator_id"] == "planarized-visibility:v1"
    assert set(art["rotation_system"]) <= set(nodes)
    skel_nodes = {v for e in art["skeleton_edges"] for v in e}
    assert set(art["rotation_system"]) == skel_nodes
    assert art["face_structure"]
    assert art["skeleton_edges"]
    # D = 0: nothing deleted; inserted = the bridge-pruned edges only
    # (world-mini has none, climate-policy two -- honest re-insertion)
    m0 = cands1[0]["meta"]
    assert m0["deleted_edges"] == []
    assert art["inserted_edges"] == [list(e) for e in sorted(
        {tuple(sorted(e)) for e in m0["pruned_bridges"]})]
    assert len(art["crossing_points"]) == m0["reinsert_crossings"]
    assert len(art["embedding_hash"]) == 16
    # determinism: two runs -> identical candidates
    assert cands1[0]["meta"]["embedding_artifact"]["embedding_hash"] == \
        cands2[0]["meta"]["embedding_artifact"]["embedding_hash"]
    assert cands1[0]["pos"] == cands2[0]["pos"]
    assert cands1[0]["y"] == cands2[0]["y"]


# ── deletion chain on a synthetic non-planar graph ───────────────────────

def _k33_like():
    """K3,3 plus two dangling nodes -- non-planar core, deletion sets of
    size 1 restore planarity."""
    left = ["l1", "l2", "l3"]
    right = ["r1", "r2", "r3"]
    edges = [Edge(a=a, b=b, polarity="+")
             for a in left for b in right]
    nodes = [Node(id=v, label=v) for v in left + right + ["d1", "d2"]]
    edges.append(Edge(a="l1", b="d1", polarity="+"))
    edges.append(Edge(a="r3", b="d2", polarity="+"))
    return Graph(nodes=nodes, edges=edges, name="k33-like")


def test_nonplanar_core_finds_deletion_sets():
    g = _k33_like()
    nodes = g.node_ids()
    cfg = _cfg_for(len(nodes))
    widths, card_h = _card_metrics(g, nodes, cfg)
    cands = run_planarized(g, widths, card_h, cfg)
    assert cands, "deletion chain should emit candidates"
    m = cands[0]["meta"]
    assert m["core_planar"] is False
    assert 1 <= len(m["deleted_edges"]) <= 2
    art = m["embedding_artifact"]
    # inserted = deletion set + bridge-pruned edges (dangling d1/d2 edges)
    expected = sorted({tuple(sorted(e))
                       for e in m["deleted_edges"] + m["pruned_bridges"]})
    assert art["inserted_edges"] == [list(e) for e in expected]
    # every candidate covers all nodes with grid coordinates
    for c in cands:
        assert set(c["pos"]) == set(nodes)
        for v in nodes:
            assert c["pos"][v] % 2 == 0


def test_planar_deletion_sets_order_and_cap():
    g = _k33_like()
    edges = sorted(tuple(sorted((e.a, e.b))) for e in g.edges)
    sets, capped = planar_deletion_sets(edges, frozenset(),
                                        max_delete=2, cap=1000)
    assert sets, "K3,3-like has size-1 deletion sets"
    assert not capped
    # deterministic (size, index) order: size-1 sets before size-2
    sizes = [len(s) for s in sets]
    assert sizes == sorted(sizes)
    # cap is a resource rule, never a quality filter
    sets_capped, capped2 = planar_deletion_sets(edges, frozenset(),
                                                max_delete=2, cap=2)
    assert capped2 and len(sets_capped) == 2
    assert sets_capped == sets[:2]


# ── loop-tag protection ──────────────────────────────────────────────────

def test_loop_tagged_edges_protected_by_default():
    """A graph whose EVERY planarity-restoring deletion is a loop-tagged
    edge (K3,3 is minimal non-planar: every single-edge deletion restores
    planarity; tag them all): default protection -> non-trigger; relaxed
    -> fires and records the relaxation honestly."""
    left = ["l1", "l2", "l3"]
    right = ["r1", "r2", "r3"]
    edges = [Edge(a=a, b=b, polarity="+", loops=["L1"])
             for a in left for b in right]
    g = Graph(nodes=[Node(id=v, label=v) for v in left + right],
              edges=edges, loops=[], name="k33-loops")
    prot = loop_tagged_edge_set(g)
    assert len(prot) == 9
    nodes = g.node_ids()
    cfg = _cfg_for(len(nodes))
    widths, card_h = _card_metrics(g, nodes, cfg)
    with pytest.raises(PlanarProbeUnavailable):
        run_planarized(g, widths, card_h, cfg)   # protected: non-trigger
    cands = run_planarized(g, widths, card_h, cfg, relax_protected=True)
    assert cands
    m = cands[0]["meta"]
    assert m["relaxed_loop_protection"] is True
    assert m["deleted_edges"] == [["l1", "r1"]]   # first (size, index) set
