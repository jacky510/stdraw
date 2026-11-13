# -*- coding: utf-8 -*-
"""Stage ④.5 probes (stdraw20 W6, dormant): preset-layer anchor decision
with one feedback round, judged at the INCUMBENT caliber.

assign_anchors_45 runs after the dormant ④ coordinates.  Its preset
verdict is computed by the same delivery machinery the incumbent auto
path uses (_plan_routes: candidate pool on preset endpoints, bounded
re-enumeration, graph-level legacy probe), so the dormant layer can be
flipped in at W9 without a judgment-caliber change.

Probes:
  * incumbent parity: on every real-corpus graph that ran the layered
    engine in the W2 measurement, the dormant ④.5 adoption verdict
    matches the incumbent's edge_rules exempt flag (measured fixtures);
  * feedback budget: a deliberately compressed coordinate set triggers
    at most ONE feedback round, and the round is recorded honestly
    (resolved / unresolved -> legacy);
  * legacy fallback never returns presets;
  * determinism (double run identical).
"""
import glob
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw import pipeline as pl
from stdraw.dsl import parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPUS = os.path.join(ROOT, "benchmarks", "corpus", "real")
# W2 measurement fixtures live OUTSIDE the repo tree (the stdraw20
# workspace scratch); skip the parity probe when they are absent.
W2 = os.path.abspath(os.path.join(ROOT, "..", "..", "w0", "w2-measure"))


def _graph(rel):
    g = parse(open(os.path.join(ROOT, rel), encoding="utf-8").read())
    return g, list(g.node_ids()), [(e.a, e.b) for e in g.edges]


def _dormant_verdict(g, nodes, edges, widths):
    r = pl.assign_x(nodes, edges, widths)
    y = {v: 40 + i * 80 for i, row in enumerate(r["rows"]) for v in row}
    x, presets, report = pl.assign_anchors_45(nodes, edges, r["x"], y,
                                              widths, 44, g)
    return presets is not None, report


class TestAnchors45(unittest.TestCase):

    def test_incumbent_parity_on_real_corpus(self):
        """MACHINERY parity: fed the incumbent's DELIVERED coordinates and
        widths (w2-measure fixtures), dormant ④.5 (feedback off -- pure
        judgment) must reproduce the incumbent's adoption verdict.  (The
        dormant ④ produces different coordinates BY DESIGN; verdict
        equality is only required at equal inputs.)"""
        checked = agree = 0
        for p in sorted(glob.glob(os.path.join(CORPUS, "*.cld"))):
            name = os.path.basename(p)[:-4]
            w2c_p = os.path.join(W2, name, "certificate.json")
            w2l_p = os.path.join(W2, name, "layout.json")
            if not (os.path.exists(w2c_p) and os.path.exists(w2l_p)):
                continue
            w2c = json.load(open(w2c_p, encoding="utf-8"))
            if w2c.get("placement") != "layered":
                continue
            w2l = json.load(open(w2l_p, encoding="utf-8"))
            incumbent_adopted = bool(w2c.get("edge_rules")) and \
                not w2c["edge_rules"].get("exempt")
            g, nodes, edges = _graph("benchmarks/corpus/real/%s.cld" % name)
            x = {v: w2l["nodes"][v]["x"] for v in nodes}
            y = {v: w2l["nodes"][v]["y"] for v in nodes}
            widths = {v: w2l["nodes"][v]["w"] for v in nodes}
            card_h = w2l["meta"]["cardH"]
            _x, presets, _rep = pl.assign_anchors_45(
                nodes, edges, x, y, widths, card_h, g,
                feedback_rounds=0)
            dormant_adopted = presets is not None
            checked += 1
            if dormant_adopted == incumbent_adopted:
                agree += 1
            else:
                print("VERDICT DIFF %s: incumbent=%s dormant=%s"
                      % (name, incumbent_adopted, dormant_adopted))
        self.assertGreaterEqual(checked, 20,
                                "parity fixture set shrank: %d" % checked)
        self.assertEqual(agree, checked,
                         "%d/%d verdict mismatches" % (checked - agree,
                                                       checked))

    def test_feedback_budget_at_most_one_round(self):
        g, nodes, edges = _graph("benchmarks/corpus/real/real-tech-debt.cld")
        widths = {v: 120 for v in nodes}
        r = pl.assign_x(nodes, edges, widths)
        y = {v: 40 + i * 80 for i, row in enumerate(r["rows"]) for v in row}
        # compress the coordinates toward the left margin: separations
        # shrink, breaches appear -> the feedback round must engage
        squeezed = {v: int(xv * 0.5) for v, xv in r["x"].items()}
        x, presets, report = pl.assign_anchors_45(nodes, edges, squeezed, y,
                                                  widths, 44, g)
        self.assertLessEqual(report.get("feedback_round", 0), 1)
        self.assertIn(report.get("feedback"),
                      (None, "resolved", "unresolved -> legacy pool"))

    def test_legacy_fallback_returns_no_presets(self):
        g, nodes, edges = _graph("benchmarks/corpus/real/real-tech-debt.cld")
        widths = {v: 120 for v in nodes}
        r = pl.assign_x(nodes, edges, widths)
        y = {v: 40 + i * 80 for i, row in enumerate(r["rows"]) for v in row}
        x, presets, report = pl.assign_anchors_45(nodes, edges, r["x"], y,
                                                  widths, 44, g)
        if report.get("feedback") == "unresolved -> legacy pool":
            self.assertIsNone(presets)
            self.assertTrue(report.get("exempt"))

    def test_deterministic_double_run(self):
        g, nodes, edges = _graph("benchmarks/corpus/real/real-credit-cycle.cld")
        widths = {v: 120 for v in nodes}
        v1 = _dormant_verdict(g, nodes, edges, widths)
        v2 = _dormant_verdict(g, nodes, edges, widths)
        self.assertEqual(v1[0], v2[0])
        self.assertEqual(v1[1], v2[1])


if __name__ == "__main__":
    unittest.main()
