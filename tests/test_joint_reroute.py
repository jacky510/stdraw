# -*- coding: utf-8 -*-
"""Regression: Router.joint_reroute must carry a crossing pair to the end.

The 2026-11-24 dense-frontier rework removed the shared-endpoint skip (and
with it the local ``ea, eb`` binding) but left three ``ea`` reads in the
pair body, so every crossing pair raised NameError.  The layout module's
broad repair handler swallowed the error, which silently skipped the whole
second move (joint reroute + reorder/repack).  The pass had no direct test,
which is how it stayed hidden.  These tests pin: no exception on an
independent crossing pair and on a fan (shared-endpoint) pair, a complete
route dict comes back, and the pass is deterministic.
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw.routing import Router  # noqa: E402


def _router(edges):
    """Four boxes in a square; returns (router, routes after route_all)."""
    nodes = {"a": (100, 100, 120, 44), "b": (300, 100, 120, 44),
             "c": (100, 260, 120, 44), "d": (300, 260, 120, 44)}
    r = Router(nodes, list(edges), 16.0, 80)
    return r, r.route_all()


def _assert_complete(test, res, out):
    test.assertEqual(sorted(res), sorted(out))
    for i in res:
        test.assertIn("points", res[i])
        test.assertGreaterEqual(len(res[i]["points"]), 2)


class TestJointRerouteCrossingPair(unittest.TestCase):
    def test_independent_crossing_pair_is_processed(self):
        r, out = _router([("a", "d"), ("b", "c")])        # the two diagonals
        # every pair reads as crossing -> the pair body must run to its end
        with mock.patch.object(Router, "_poly_cross", return_value=True):
            res = r.joint_reroute(dict(out))
        _assert_complete(self, res, out)

    def test_fan_pair_is_processed(self):
        r, out = _router([("a", "b"), ("a", "d"), ("c", "b")])  # shared ends
        with mock.patch.object(Router, "_poly_cross", return_value=True):
            res = r.joint_reroute(dict(out))
        _assert_complete(self, res, out)

    def test_unpatched_pass_is_deterministic_and_complete(self):
        r, out = _router([("a", "d"), ("b", "c"), ("a", "c"), ("b", "d")])
        r1 = r.joint_reroute(dict(out))
        r2 = r.joint_reroute(dict(out))
        self.assertEqual(r1, r2)
        _assert_complete(self, r1, out)


if __name__ == "__main__":
    unittest.main()
