# -*- coding: utf-8 -*-
"""Regression tests: small-fix batch (planarized L1 fallback / sweep A-tier list).

(a) planarized_layout._l1_deterministic: the pinned-worker failure fallback
    used to call _planarized_l1 without the required ``cores`` argument, so
    the exact path that exists to survive a worker crash died on TypeError.
(b) benchmarks/tools/sweep_tiers.py graph_list("A") returned duplicate
    entries: the 2 docs-quickstart example stems (limits-to-growth,
    classic-cld-growth-and-burden) also live in corpus/classic as
    byte-identical copies, so the leg built 62 entries / 60 unique keys.
(c) rc=0 renders without a layout.json are engine-annotated and WARN-ed
    (exercised by the dual-leg sweep gate, not unit-tested here).
"""
import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _graph_from_edges(nodes, edges):
    from stdraw.model import Graph, Node, Edge
    return Graph(name="t",
                 nodes=[Node(id=v, label=v) for v in nodes],
                 edges=[Edge(a=a, b=b, polarity="+") for a, b in edges])


def _load_sweep_tool():
    path = os.path.join(ROOT, "benchmarks", "tools", "sweep_tiers.py")
    spec = importlib.util.spec_from_file_location("sweep_tiers_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestL1WorkerFailureFallback(unittest.TestCase):
    def test_worker_rc1_fallback_returns_tuple(self):
        """Worker failure (rc != 0) must degrade in-process -- not die on a
        missing positional argument."""
        from stdraw import planarized_layout as pl
        from stdraw.layout_auto import AutoConfig
        g = _graph_from_edges(
            ["A", "B", "C", "D", "E"],
            [("A", "B"), ("A", "C"), ("A", "D"), ("A", "E"),
             ("B", "C"), ("B", "D"), ("B", "E"),
             ("C", "D"), ("C", "E"), ("D", "E")])  # K5: non-planar core

        class _FakeFailed:
            returncode = 1
            stdout = ""
            stderr = "simulated pinned-worker crash"

        import subprocess as _subprocess
        orig_run = _subprocess.run
        _subprocess.run = lambda *a, **k: _FakeFailed()
        try:
            mode, payload = pl._l1_deterministic(g, AutoConfig(), "straight")
        finally:
            _subprocess.run = orig_run
        # honest ladder outcome: L1 drawing or an honest L2 record
        self.assertIn(mode, ("L1", "L2"))

    def test_worker_exception_fallback_returns_tuple(self):
        """subprocess.run raising must also degrade in-process."""
        from stdraw import planarized_layout as pl
        from stdraw.layout_auto import AutoConfig
        g = _graph_from_edges(
            ["A", "B", "C", "D", "E"],
            [("A", "B"), ("A", "C"), ("A", "D"), ("A", "E"),
             ("B", "C"), ("B", "D"), ("B", "E"),
             ("C", "D"), ("C", "E"), ("D", "E")])

        def _boom(*a, **k):
            raise RuntimeError("simulated spawn failure")

        import subprocess as _subprocess
        orig_run = _subprocess.run
        _subprocess.run = _boom
        try:
            mode, payload = pl._l1_deterministic(g, AutoConfig(), "straight")
        finally:
            _subprocess.run = orig_run
        self.assertIn(mode, ("L1", "L2"))


class TestATierGraphListDedup(unittest.TestCase):
    EXAMPLE_STEMS = ("limits-to-growth", "classic-cld-growth-and-burden")

    def test_a_tier_has_no_duplicate_keys(self):
        st = _load_sweep_tool()
        graphs = st.graph_list("A")
        keys = [st._graph_key(fam, p) for fam, p in graphs]
        self.assertEqual(len(keys), len(set(keys)),
                         "duplicate family-qualified keys in tier A: %s"
                         % sorted({k for k in keys if keys.count(k) > 1}))

    def test_example_stems_appear_exactly_once(self):
        st = _load_sweep_tool()
        keys = [st._graph_key(fam, p) for fam, p in st.graph_list("A")]
        for stem in self.EXAMPLE_STEMS:
            self.assertEqual(keys.count("classic/" + stem), 1)

    def test_b_tier_untouched(self):
        st = _load_sweep_tool()
        self.assertEqual(len(st.graph_list("B")), 5)


if __name__ == "__main__":
    unittest.main()
