# -*- coding: utf-8 -*-
"""Certificate caliber-contract tests (WorkBuddy task 2026-11-11, S0-2;
stdraw20 adaptation: the v1/ortho caliber is RETIRED, the auto caliber is
v2-jladder+graded; 2026-11-24 ladder rework: floor/best + crossing bands).

Assertions describe the CURRENT contract only -- no product-code change:
  * the auto certificate emits grade tokens from the documented token
    space; interactive / drag_layer exist; the gates_passed tally matches
    the gates table; schema_version / joint_threshold travel on the cert.
  * the graded window is self-describing (caliber / grade_semantics /
    blocking_gates / deliverable present; deliverable only via the CLI
    flag).
  * Additive certificate fields must not leak into the rendered demo page
    (E8 regression guard: render consumes only specific cert keys).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw.dsl import parse
from stdraw.layout_auto import AutoConfig, layout
from stdraw.loops import loops_audit
from stdraw import metrics as _metrics
from stdraw.metrics import certificate_auto, scene_from_auto
from stdraw.render import render_html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPUS = os.path.join(ROOT, "benchmarks", "corpus", "classic")

# stdraw20 graded token space (K4): best | certified_b | c | uncertified,
# the two intermediate grades window-bound to 11..20.
GRADE_TOKENS = {"best", "certified_b", "uncertified"}  # 2026-11-24: the "c" grade retired by the crossing bands


def load(name):
    with open(os.path.join(CORPUS, name + ".cld"), encoding="utf-8") as f:
        return parse(f.read())


def _gate_tally(cert):
    gates = cert["gates"]
    passed, total = (int(x) for x in cert["gates_passed"].split("/"))
    return passed, total, gates


class TestCertificateContract(unittest.TestCase):

    def test_v2_contract_fields(self):
        g = load("limits-to-growth")
        v4 = layout(g, AutoConfig())
        cert = certificate_auto(scene_from_auto(v4), graph_name="contract",
                                layer="2D", graph=g,
                                interactive="yes", drag_layer="yes",
                                deliverable=True)
        self.assertIn(cert["grade"], GRADE_TOKENS)
        self.assertIn("interactive", cert)
        self.assertIn("drag_layer", cert)
        self.assertIn("placement", cert)
        self.assertEqual(cert["recipe"], "auto-v2")
        self.assertEqual(cert["caliber"], "v2-jladder+graded")
        self.assertIs(cert["deliverable"], True)
        self.assertTrue(cert["grade_semantics"])
        self.assertEqual(cert["schema_version"], 2)
        self.assertEqual(cert["joint_threshold"], _metrics.JOINT_THRESHOLD)
        self.assertIsInstance(cert["blocking_gates"], list)
        passed, total, gates = _gate_tally(cert)
        self.assertEqual(total, len(gates))
        self.assertEqual(passed, sum(1 for v in gates.values() if v))
        self.assertEqual(cert["blocking_gates"],
                         [k for k, v in gates.items() if v is False])

    def test_library_default_is_not_a_deliverable(self):
        # the deliverable flag is a CLI-face statement; library callers
        # grading bare coordinates must not claim deliverability
        g = load("limits-to-growth")
        v4 = layout(g, AutoConfig())
        cert = certificate_auto(scene_from_auto(v4), graph_name="contract",
                                layer="2D", graph=g)
        self.assertIs(cert["deliverable"], False)

    def test_v1_caliber_is_retired(self):
        # stdraw20: the ortho recipe and its v1 certificate were removed
        # outright (stronger than the upstream D0 delivery ban)
        self.assertFalse(hasattr(_metrics, "certificate"))
        self.assertFalse(hasattr(_metrics, "scene_from_planar"))

    def test_additive_fields_do_not_change_demo_bytes(self):
        # E8 regression guard: the renderer consumes grade / gates /
        # gates_passed / grade_note / metrics (plus placement / reports).
        # Additive certificate fields -- today's caliber confession or any
        # future field -- must not alter demo bytes.
        g = load("limits-to-growth")
        v4 = layout(g, AutoConfig())
        cert = certificate_auto(scene_from_auto(v4), graph_name="contract",
                                layer="2D", graph=g,
                                interactive="yes", drag_layer="yes",
                                deliverable=True)
        lr = loops_audit(g)
        labels = {n.id: n.label for n in g.nodes}
        values = {n.id: n.value for n in g.nodes if n.value}
        base = render_html(v4, "contract", cert, lr, labels, values, "dark")
        fat = dict(cert)
        fat["caliber"] = "v2-jladder+graded"
        fat["grade_semantics"] = "x"
        fat["deliverable"] = True
        fat["future_field"] = {"nested": [1, 2, 3]}
        same = render_html(v4, "contract", fat, lr, labels, values, "dark")
        self.assertEqual(base, same)


if __name__ == "__main__":
    unittest.main()
