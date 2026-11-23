# -*- coding: utf-8 -*-
"""Family-scoped scoring (stdraw20 V2 Phase 0 -> Phase 1 bridge).

jacky's design principle (2026-11-20 verbal spec, codified 2026-11-21 in
jacky's hand-layout aesthetic rules, knowledge handoff 2026-11-21, section 0): humans judge a layout by its
TOPOLOGY FAMILY first -- a chain should read as a chain, a star as a
star, a loop as a recognizable regular polygon -- and each family has
its own quality emphasis.  One global weight vector for every graph was
measured wrong (campaign §7: cross-family quick-scores are not
comparable; the sweep-hybrid winner-by-score regressed 56%->48% on
delivery).  This module gives each family its own ruler instead.

Family-conditional feature directions (§5 of the aesthetic rules): the
degree-centrality signal is POSITIVE for hub families (hub at center)
and NEGATIVE for loop families -- so hub_centrality_correlation is only
weighted in hub-ish families (star/mesh/chain) and never in loop-dominant
ones.  Loop families are judged by loop shape/cohesion instead.

SEMANTIC BOUNDARY (§8 / Klammler et al., GD 2018): absolute quality
metrics do not exist -- only same-graph PAIRWISE ranking is meaningful.
family_score returns an absolute number, but it is only used to rank
CANDIDATES OF THE SAME GRAPH; never compare scores across graphs.

Structure:

  QUALITY_NORM    per-feature affine normalization into [0, 1] quality
                  (fixed reference endpoints, documented constants).
  FAMILY_WEIGHTS  {family: {feature: weight}} -- which signals matter
                  for WHICH family.  "~" (directionless) features are
                  never scored.
  family_score()  normalized, weighted sum in [0, 1].  Deterministic.

v1 weights are hand-derived from jacky's stated principles and the
calibration corpus verdicts; they are NOT yet wired into the delivery
path.  The acceptance for v1 is discriminative power: on the 6-graph
manual-vs-auto calibration pairs, the hand layout must outscore the auto
layout under its own family's weights (w0/tools/validate_family_weights.py).
"""
from .layout_features import FEATURE_DIRECTIONS

# fixed normalization endpoints (worst_value, best_value) -> quality in
# [0,1] with linear interpolation and clipping.  "~" features absent =
# not scored (context only, no quality direction).
QUALITY_NORM = {
    "loop_polygon_self_cross": (2, 0),
    "loop_isoperimetric_mean": (0.2, 0.75),      # circle ~1.0 unattainable
    "loop_edge_length_cv_mean": (0.5, 0.0),
    "loop_foreign_nodes": (3, 0),
    "symmetry_residual_mean": (60, 0),
    "node_spacing_cv": (0.6, 0.2),
    "min_gap_diagonal_norm": (0.0, 0.12),
    "edge_length_cv": (0.8, 0.2),
    "max_min_edge_ratio": (6.0, 1.5),
    "centroid_offset_norm": (0.2, 0.0),
    "aspect_deviation": (0.5, 0.0),
    "bend_count_total": (30, 0),
    "anchor_conflict_endpoints": (4, 0),
    "min_crossing_angle": (15.0, 90.0),
    "crossing_count_geo": (6, 0),
    "hub_centrality_correlation": (0.5, -1.0),   # rho +0.5 = worst, -1 best
    "leaf_periphery_fraction": (0.0, 1.0),
    "loop_shape_regularity": (0.3, 1.0),
    # aesthetic-rules handoff §0/§5: hand hub sits 6~19px from its
    # neighbors' centroid (~0.01-0.02 of a 1000px canvas); auto layouts
    # measured 0.05-0.50 on the calibration pairs
    "hub_neighbor_centroid_norm": (0.40, 0.05),
}


def _quality(feature, value):
    """Normalized quality of one feature in [0, 1] (clipped).

    QUALITY_NORM stores (worst_value, best_value) in VALUE order; the
    direction sign is already baked into that order, so no swap here
    (an earlier swap inverted every "-" feature: zero crossings scored
    0.0 instead of 1.0 -- caught by the manual-vs-auto validation).
    """
    direction = FEATURE_DIRECTIONS.get(feature)
    span = QUALITY_NORM.get(feature)
    if direction not in ("+", "-") or span is None:
        return None
    worst, best = span
    if best == worst:
        return 1.0
    q = (value - worst) / (best - worst)
    return max(0.0, min(1.0, q))


# jacky's principles per family, 2026-11-20:
#   chain     : the spine reads as an aligned column/row; even spacing;
#               crossing-free by construction (degree<=2 anyway)
#   star      : THE hub centrality family -- hub central, leaves pushed
#               out, radial symmetry visible
#   single-loop: the loop reads as a regular polygon (triangle/square/
#               n-gon); cohesive and centered
#   multi-loop-coupled: shared nodes bind loops tightly; crossings hurt
#               double because they obscure BOTH loops
#   nested-loop: inner loop visible inside outer -- foreign nodes out of
#               the loop band; regular shapes
#   mesh      : crossings dominate (planarity floor is the whole game);
#               hub centrality keeps dense areas central
FAMILY_WEIGHTS = {
    "chain": {
        "crossing_count_geo": 3.0,
        "node_spacing_cv": 1.5,
        "edge_length_cv": 1.0,
        "aspect_deviation": 1.0,
        "hub_centrality_correlation": 1.0,
    },
    "star": {
        "hub_centrality_correlation": 3.0,
        "hub_neighbor_centroid_norm": 2.0,
        "leaf_periphery_fraction": 2.0,
        "crossing_count_geo": 2.0,
        "symmetry_residual_mean": 1.5,
        "node_spacing_cv": 0.5,
    },
    "single-loop": {
        "loop_shape_regularity": 3.0,
        "loop_isoperimetric_mean": 1.5,
        "crossing_count_geo": 2.0,
        "centroid_offset_norm": 1.0,
        "loop_edge_length_cv_mean": 1.0,
    },
    "multi-loop-coupled": {
        "crossing_count_geo": 3.0,
        # NO hub_centrality here: the degree-centrality signal is FAMILY-
        # CONDITIONAL (jacky's 18 hand layouts: positive for hub families,
        # NEGATIVE for loop families -- a loop-dominant graph has no center
        # hub to reward, and penalizing its natural geometry is wrong).
        "loop_edge_length_cv_mean": 1.0,
        "anchor_conflict_endpoints": 1.0,
        "loop_foreign_nodes": 1.0,
    },
    "nested-loop": {
        "loop_foreign_nodes": 2.5,
        "crossing_count_geo": 3.0,
        "loop_shape_regularity": 1.5,
        "loop_isoperimetric_mean": 1.0,
        "hub_neighbor_centroid_norm": 1.0,
    },
    "mesh": {
        "crossing_count_geo": 3.0,
        "hub_centrality_correlation": 2.0,
        "leaf_periphery_fraction": 1.5,
        "node_spacing_cv": 1.0,
        "bend_count_total": 0.5,
    },
    "isolated": {
        "node_spacing_cv": 1.5,
        "aspect_deviation": 1.0,
    },
}

_DEFAULT_FAMILY = "mesh"


def family_score(family, features):
    """Normalized, weighted quality score of one layout for one family.

    Returns (score, detail): score is a weighted mean of per-feature
    qualities in [0, 1] (unweighted over the family's weight mass);
    detail maps feature -> (raw value, quality, weight) for inspection.
    Unknown family falls back to mesh.  Deterministic.
    """
    weights = FAMILY_WEIGHTS.get(family, FAMILY_WEIGHTS[_DEFAULT_FAMILY])
    total = 0.0
    mass = 0.0
    detail = {}
    for feat, w in sorted(weights.items()):
        val = features.get(feat)
        if val is None:
            continue                 # feature absent: skip, do not crash
        q = _quality(feat, val)
        if q is None:
            continue
        total += q * w
        mass += w
        detail[feat] = (val, round(q, 4), w)
    if mass <= 0:
        return 0.0, detail
    return round(total / mass, 4), detail
