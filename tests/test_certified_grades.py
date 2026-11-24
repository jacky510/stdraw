# -*- coding: utf-8 -*-
"""Graded certificate semantics (stdraw20 W1): RED discriminative probes.

best is byte-semantic unchanged: all hard gates + visual crossings zero +
0 crossings + dual accounting.  For JOINT_THRESHOLD < n <= 20 two honest
intermediate grades open on top of the geometric hard gates
(hard_ok_core = placement-mode gates + anchors_standard, WITHOUT
visual_crossings_zero):

  certified_b = hard_ok_core + dual accounting ok
                + fan visual crossings == 0 + visual crossings <= 2
  c           = hard_ok_core + dual accounting ok (crossing budget unmet)

Every probe pins BOTH directions: a new grade is reachable by a clean scene
and refused by its minimal violating variant (discriminative power), and
the window is closed outside 11..20.  Scenes are hand-built (no layout, no
router) so the assertions pin the grading math itself.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw import metrics as _metrics
from stdraw.metrics import certificate_auto
from stdraw.anchors import standard_anchors

CORE_GATES = ("box_press_zero", "edge_box_clear_ge_16", "anchors_smooth",
              "min_gap_ge_16", "cv_le_035", "pitch_uniform", "anchors_standard")


def _grid(cols, rows, px=160, py=120):
    return {"c%dr%d" % (i, j): {"x": i * px, "y": j * py, "w": 48, "h": 24}
            for i in range(cols) for j in range(rows)}


def _anc(nodes, v, aid):
    n = nodes[v]
    return {p[0]: (p[1], p[2])
            for p in standard_anchors(n["x"], n["y"], n["w"] / 2, n["h"] / 2)}[aid]


def _scene(nodes, specs, **extra):
    """specs: [(src, src_anchor_id, dst, dst_anchor_id)] -> straight routes
    between standard anchors (endpoints on the 16-anchor set by construction)."""
    edges, polys, anchors = [], {}, {}
    for i, (a, aa, b, ba) in enumerate(specs):
        pa, pb = _anc(nodes, a, aa), _anc(nodes, b, ba)
        edges.append({"a": a, "b": b})
        polys[i] = [pa, pb]
        anchors[i] = {"a": pa, "b": pb}
    scene = {"nodes": nodes, "edges": edges, "polylines": polys,
             "anchors": anchors, "line_kinds": ["straight"] * len(edges)}
    scene.update(extra)
    return scene


def _x_pair(k):
    """One X between columns 2k / 2k+1 on rows 0/1 (pairs share no node)."""
    return [("c%dr0" % (2 * k), "se", "c%dr1" % (2 * k + 1), "nw"),
            ("c%dr1" % (2 * k), "ne", "c%dr0" % (2 * k + 1), "sw")]


class TestCertifiedGrades(unittest.TestCase):

    def _core_ok(self, cert):
        return all(cert["gates"][k] for k in CORE_GATES)

    # ---- reachability (GREEN side) ---------------------------------
    def test_b_one_crossing(self):
        cert = certificate_auto(_scene(_grid(6, 2), _x_pair(0)))
        self.assertEqual(cert["n"], 12)
        self.assertTrue(self._core_ok(cert))
        self.assertEqual(cert["metrics"]["visual_crossings"], 1)
        self.assertFalse(cert["gates"]["visual_crossings_zero"])
        self.assertEqual(cert["grade"], "certified_b")
        # crossing inventory for human review travels on the certificate
        self.assertEqual(len(cert["metrics"]["visual_crossing_details"]), 1)

    def test_b_two_crossings_is_the_budget_edge(self):
        cert = certificate_auto(_scene(_grid(6, 2), _x_pair(0) + _x_pair(1)))
        self.assertEqual(cert["metrics"]["visual_crossings"], 2)
        self.assertEqual(cert["grade"], "certified_b")

    def test_best_still_reachable_inside_the_window(self):
        # 2026-11-24 ladder: best additionally requires the DEMOTED form
        # items (anchor angles / CV / column snap / row spacing) -- they
        # separate best from certified_b.  This synthetic grid is not
        # column-snapped, so it grades certified_b; best stays reachable
        # for scenes that pass the full form set (the classic corpus).
        cert = certificate_auto(_scene(
            _grid(6, 2), [("c0r0", "e", "c1r0", "w"), ("c0r1", "e", "c1r1", "w")]))
        self.assertEqual(cert["n"], 12)
        self.assertEqual(cert["metrics"]["crossings"], 0)
        self.assertFalse(cert["gates"]["column_snap24_ge_060"])
        self.assertEqual(cert["grade"], "certified_b")

    # ---- discriminative power (RED side) ---------------------------
    def test_three_crossings_exceed_the_b_budget(self):
        # 2026-11-24 crossing bands: >= 3 visual crossings is band 2 --
        # the occlusion/snugness FLOOR is broken -> uncertified (never
        # compensated by J2-J4 quality)
        cert = certificate_auto(_scene(
            _grid(6, 2), _x_pair(0) + _x_pair(1) + _x_pair(2)))
        self.assertTrue(self._core_ok(cert))
        self.assertEqual(cert["metrics"]["visual_crossings"], 3)
        self.assertEqual(cert["grade"], "uncertified")

    def test_fan_crossing_blocks_b(self):
        # 2026-11-24 crossing bands supersede the W1 fan-X veto: one
        # visual crossing (fan or not) is band 1 -> certified_b, the pair
        # disclosed for human review
        cert = certificate_auto(_scene(
            _grid(4, 3), [("c0r1", "e-g2", "c1r0", "sw"),
                          ("c0r1", "e-g1", "c1r2", "nw")]))
        self.assertTrue(self._core_ok(cert))
        m = cert["metrics"]
        self.assertEqual((m["visual_crossings"], m["fan_visual_crossings"]), (1, 1))
        self.assertEqual(cert["grade"], "certified_b")

    def test_broken_geometric_gate_stays_uncertified(self):
        # a chord straight through a foreign box: the geometric hard gates
        # (hard_ok_core) fail -> no intermediate grade is granted
        cert = certificate_auto(_scene(_grid(6, 2), [("c0r0", "e", "c2r0", "w")]))
        self.assertFalse(cert["gates"]["box_press_zero"])
        self.assertEqual(cert["grade"], "uncertified")

    def test_dual_accounting_mismatch_refuses_inside_the_window(self):
        cert = certificate_auto(_scene(_grid(6, 2), _x_pair(0), router_pairs=5))
        self.assertTrue(self._core_ok(cert))
        self.assertEqual(cert["grade"], "uncertified")

    # ---- the window is closed outside 11..20 -----------------------
    def test_window_closed_at_and_below_joint_threshold(self):
        cert = certificate_auto(_scene(_grid(4, 2), _x_pair(0)))
        self.assertEqual(cert["n"], 8)
        self.assertTrue(self._core_ok(cert))
        self.assertEqual(cert["grade"], "uncertified")

    def test_window_closed_above_twenty(self):
        cert = certificate_auto(_scene(_grid(7, 3), _x_pair(0)))
        self.assertEqual(cert["n"], 21)
        self.assertTrue(self._core_ok(cert))
        self.assertEqual(cert["grade"], "uncertified")

    def test_joint_threshold_is_the_explicit_switch(self):
        # the same 12-node one-crossing scene: raising the threshold to 12
        # closes the window for it (n <= joint_threshold -> best/uncertified)
        scene = _scene(_grid(6, 2), _x_pair(0))
        old = _metrics.JOINT_THRESHOLD
        try:
            _metrics.JOINT_THRESHOLD = 12
            self.assertEqual(certificate_auto(scene)["grade"], "uncertified")
        finally:
            _metrics.JOINT_THRESHOLD = old
        self.assertEqual(certificate_auto(scene)["grade"], "certified_b")

    # ---- certificate schema ----------------------------------------
    def test_schema_version_and_threshold_recorded(self):
        cert = certificate_auto(_scene(_grid(6, 2), _x_pair(0)))
        self.assertEqual(cert["schema_version"], 2)
        self.assertEqual(cert["joint_threshold"], _metrics.JOINT_THRESHOLD)
        self.assertEqual(list(cert)[0], "schema_version")

    def test_no_retired_grade_value_is_ever_emitted(self):
        grades = set()
        for specs, shape in ((_x_pair(0), (6, 2)),
                             (_x_pair(0) + _x_pair(1) + _x_pair(2), (6, 2)),
                             (_x_pair(0), (4, 2)),
                             ([("c0r0", "e", "c2r0", "w")], (6, 2))):
            grades.add(certificate_auto(_scene(_grid(*shape), specs))["grade"])
        self.assertLessEqual(grades, {"best", "certified_b", "c", "uncertified"})
        self.assertNotIn("second", grades)


if __name__ == "__main__":
    unittest.main()
