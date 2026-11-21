# -*- coding: utf-8 -*-
"""Phase-0 feature additions (jacky 2026-11-20 design principles):
hub_centrality_correlation / leaf_periphery_fraction measure the
degree-to-center monotonicity (hubs central, leaves peripheral);
loop_shape_regularity measures the regular-polygon shape canon
(triangle / square / regular n-gon).

Synthetic scenes, no pipeline involvement: v4 dicts are constructed by
hand so each probe isolates one geometric property.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw.dsl import parse
from stdraw.layout_features import extract_all

HUB_LEAF_DSL = """graph "hub-and-leaves"
var h "hub"
var l1 "leaf one"
var l2 "leaf two"
var l3 "leaf three"
var l4 "leaf four"
h -> + l1
h -> + l2
h -> + l3
h -> + l4
"""

SQUARE_LOOP_DSL = """graph "quad-loop"
var a "alpha"
var b "beta"
var c "gamma"
var d "delta"
a -> + b @loops L1
b -> + c @loops L1
c -> + d @loops L1
d -> + a @loops L1
loop L1 "ring" "R" [a, b, c, d]
"""

CARD_H = 44


def _v4(positions):
    return {
        "nodes": {v: {"x": float(x), "y": float(y), "w": 96}
                  for v, (x, y) in positions.items()},
        "meta": {"cardH": CARD_H},
        "edges": [],
    }


class TestHubCentrality(unittest.TestCase):

    def test_hubs_central_leaves_outward_negative(self):
        g = parse(HUB_LEAF_DSL)
        # hub at center, leaves at the four far corners
        v4 = _v4({"h": (500, 400), "l1": (100, 100), "l2": (900, 100),
                  "l3": (100, 700), "l4": (900, 700)})
        f = extract_all(v4, g)
        self.assertLess(f["hub_centrality_correlation"], -0.5)
        self.assertGreaterEqual(f["leaf_periphery_fraction"], 0.75)

    def test_hubs_outward_inverts_correlation(self):
        g = parse(HUB_LEAF_DSL)
        # hub pushed to a corner, leaves clustered at center: the wrong
        # arrangement must score the opposite sign
        v4 = _v4({"h": (900, 700), "l1": (450, 380), "l2": (520, 380),
                  "l3": (450, 430), "l4": (520, 430)})
        f = extract_all(v4, g)
        self.assertGreater(f["hub_centrality_correlation"], 0.0)
        self.assertLessEqual(f["leaf_periphery_fraction"], 0.25)


class TestLoopShapeRegularity(unittest.TestCase):

    def test_perfect_square_scores_one(self):
        g = parse(SQUARE_LOOP_DSL)
        v4 = _v4({"a": (400, 300), "b": (600, 300),
                  "c": (600, 500), "d": (400, 500)})
        f = extract_all(v4, g)
        self.assertAlmostEqual(f["loop_shape_regularity"], 1.0, delta=0.01)

    def test_skewed_quad_scores_lower(self):
        g = parse(SQUARE_LOOP_DSL)
        # same nodes as a lopsided quadrilateral: equal-edge score drops
        # and interior angles deviate from the 90 deg canon
        v4 = _v4({"a": (350, 300), "b": (650, 320),
                  "c": (620, 520), "d": (380, 480)})
        f = extract_all(v4, g)
        self.assertLess(f["loop_shape_regularity"], 0.9)
        self.assertGreater(f["loop_shape_regularity"], 0.0)


class TestAnchorRuleFeatures(unittest.TestCase):
    """Aesthetic-rules handoff §0/§1: nodes follow their NEIGHBORS'
    centroid (hand hub sits 6~19px away); radial layouts spread with
    deliberate openings."""

    def test_hub_hugging_neighbors_scores_low(self):
        g = parse(HUB_LEAF_DSL)
        # hub dead-center surrounded by neighbors at moderate radius
        v4 = _v4({"h": (500, 400), "l1": (420, 340), "l2": (580, 340),
                  "l3": (420, 460), "l4": (580, 460)})
        f = extract_all(v4, g)
        self.assertLess(f["hub_neighbor_centroid_norm"], 0.05)

    def test_hub_stranded_far_scores_high(self):
        g = parse(HUB_LEAF_DSL)
        # hub pushed into a corner while its leaves cluster far away
        v4 = _v4({"h": (100, 100), "l1": (800, 600), "l2": (880, 620),
                  "l3": (820, 680), "l4": (900, 700)})
        f = extract_all(v4, g)
        self.assertGreater(f["hub_neighbor_centroid_norm"], 0.3)

    def test_azimuth_spread_wrap_safe(self):
        # spokes wrapping the +-pi discontinuity must NOT produce a
        # broken huge spread value (the atan2-CV bug measured 3.08)
        g = parse(HUB_LEAF_DSL)
        v4 = _v4({"h": (500, 400), "l1": (300, 400), "l2": (700, 400),
                  "l3": (500, 250), "l4": (500, 550)})
        f = extract_all(v4, g)
        self.assertGreaterEqual(f["star_azimuth_spread"], 0.0)
        self.assertLessEqual(f["star_azimuth_spread"], 1.0)
        self.assertGreater(f["star_azimuth_spread"], 0.5)

    def test_grid_alignment_coverage_high(self):
        g = parse(HUB_LEAF_DSL)
        # every node on a shared x or y with another -> coverage 1.0
        v4 = _v4({"h": (500, 400), "l1": (400, 400), "l2": (600, 400),
                  "l3": (400, 500), "l4": (600, 500)})
        f = extract_all(v4, g)
        self.assertAlmostEqual(f["alignment_coverage"], 1.0)


if __name__ == "__main__":
    unittest.main()
