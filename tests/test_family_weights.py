# -*- coding: utf-8 -*-
"""family_weights v1 pins.

Two caliber bugs were caught by the manual-vs-auto validation and are
pinned here so they cannot silently return:

  1. _quality must NOT swap endpoints for "-" features (an earlier swap
     scored zero crossings 0.0 instead of 1.0 -- inverted every "-"
     feature).
  2. loop_foreign_nodes counts polygon containment (ray casting), not
     bounding-box containment (bbox punished the compact human ideal:
     manual emergency-dept scored 10 "foreign" nodes by bbox, 0 by
     polygon).

Plus the scoring contract: bounded [0,1], deterministic, unknown family
falls back to mesh.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw.dsl import parse
from stdraw.layout_features import _point_in_poly, extract_all
from stdraw.family_weights import _quality, family_score


class TestQualityNormalization(unittest.TestCase):

    def test_crossing_zero_is_perfect(self):
        # "-" direction: 0 crossings = quality 1.0, worst endpoint = 0.0
        self.assertAlmostEqual(_quality("crossing_count_geo", 0), 1.0)
        self.assertAlmostEqual(_quality("crossing_count_geo", 6), 0.0)
        self.assertAlmostEqual(_quality("crossing_count_geo", 3), 0.5)

    def test_hub_centrality_endpoints(self):
        self.assertAlmostEqual(_quality("hub_centrality_correlation", -1.0),
                               1.0)
        self.assertAlmostEqual(_quality("hub_centrality_correlation", 0.5),
                               0.0)

    def test_plus_direction_endpoints(self):
        self.assertAlmostEqual(_quality("leaf_periphery_fraction", 0.0), 0.0)
        self.assertAlmostEqual(_quality("leaf_periphery_fraction", 1.0), 1.0)

    def test_clipping_and_unscored(self):
        # worse than the "-" worst endpoint clips to 0 (99 crossings is
        # beyond the (6,0) reference band), better than best clips to 1
        self.assertEqual(_quality("crossing_count_geo", 99), 0.0)
        self.assertEqual(_quality("crossing_count_geo", -3), 1.0)
        self.assertIsNone(_quality("canvas_fill_ratio", 0.2))   # "~" unscored
        self.assertIsNone(_quality("nonexistent_feature", 1.0))

    def test_missing_features_skipped_not_crash(self):
        # partial feature dicts must score without TypeError
        s, _ = family_score("mesh", {"crossing_count_geo": 0})
        self.assertIsInstance(s, float)


class TestPolygonForeignNodes(unittest.TestCase):

    def _scene(self, foreign_at):
        # triangle loop a(400,300) b(600,300) c(500,500): its BBOX
        # [400,600]x[300,500] strictly CONTAINS the polygon, which is
        # what lets a point sit inside the bbox but outside the polygon
        dsl = """graph "tri-plus-far-node"
var a "alpha"
var b "beta"
var c "gamma"
var f "far"
loop L1 "ring" "R" [a, b, c]
a -> + b @loops L1
b -> + c @loops L1
c -> + a @loops L1
a -> + f
f -> + a
"""
        g = parse(dsl)
        pos = {"a": (400, 300), "b": (600, 300), "c": (500, 500),
               "f": foreign_at}
        v4 = {"nodes": {v: {"x": float(x), "y": float(y), "w": 96}
                        for v, (x, y) in pos.items()},
              "meta": {"cardH": 44},
              "edges": []}
        return extract_all(v4, g)["loop_foreign_nodes"]

    def test_node_inside_polygon_counts(self):
        # (460, 350) is inside the triangle polygon AND its bbox -> foreign
        self.assertEqual(self._scene((460, 350)), 1)

    def test_node_in_bbox_only_not_counted(self):
        # (420, 480) is inside the BBOX but outside the polygon (below
        # the c->a edge) -- the bbox caliber wrongly counted such nodes
        # and punished compact hand layouts
        self.assertEqual(self._scene((420, 480)), 0)

    def test_node_outside_both_not_counted(self):
        self.assertEqual(self._scene((900, 700)), 0)


class TestScoringContract(unittest.TestCase):

    def test_score_bounded_and_deterministic(self):
        feats = {"crossing_count_geo": 1, "loop_foreign_nodes": 2,
                 "loop_isoperimetric_mean": 0.4, "loop_shape_regularity": 0.5}
        s1, _ = family_score("nested-loop", feats)
        s2, _ = family_score("nested-loop", feats)
        self.assertEqual(s1, s2)
        self.assertGreaterEqual(s1, 0.0)
        self.assertLessEqual(s1, 1.0)

    def test_unknown_family_falls_back(self):
        s_known, _ = family_score("mesh", {"crossing_count_geo": 0})
        s_unknown, _ = family_score("no-such-family", {"crossing_count_geo": 0})
        self.assertEqual(s_known, s_unknown)

    def test_perfect_features_score_one(self):
        perfect = {"crossing_count_geo": 0, "loop_foreign_nodes": 0,
                   "loop_isoperimetric_mean": 0.75,
                   "loop_shape_regularity": 1.0}
        s, _ = family_score("nested-loop", perfect)
        self.assertAlmostEqual(s, 1.0, delta=0.01)


if __name__ == "__main__":
    unittest.main()
