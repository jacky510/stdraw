#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Manual-coordinate certificate gate caliber (P1-2, WorkBuddy ticket R5).

jacky's 2026-11-13 ruling: under ``--from-layout`` (manual coordinates) the
two automatic-pipeline structural checks -- ``pitch_uniform`` and
``column_snap24_ge_060`` -- read "N/A" in ``certificate.gates`` (same caliber
as the geometry self-check in check.py 6a/9, "manual: N/A"), instead of a
measured ``false`` that no manual layout can ever satisfy.  This is a
caliber alignment, NOT a threshold change: the measured values stay in
``metrics`` (honest accounting), no other gate is touched, and the AUTO
path keeps boolean gate values (a 0-crossing hand-drawn layout can now
reach grade=best; 10/10 applicable gates under that ruling, 11/11 since
the loop-reading layer added the loop-label clearance gate, 12/12 since
the closed-ring mutual-pair gate joined the applicable set -- the manual
path runs the same last repair and records user-frozen pairs as
exemptions).

Fixture: tests/data/epidemic-feedback-manual-layout.json (a hand-drawn
0-crossing layout of the tests/data/epidemic-feedback.cld graph; under the
pre-P1-2 caliber it graded uncertified 10/12 with both structural gates
false).

Stdlib only (subprocess CLI, same invocation shape as the other test files).
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLD = os.path.join(ROOT, "tests", "data", "epidemic-feedback.cld")
MANUAL = os.path.join(ROOT, "tests", "data",
                      "epidemic-feedback-manual-layout.json")
# 2026-12-16 chord-lane rule-table adoptions: i00 now adopts flow-grid
# (its mechanical-grid gates read the family N/A slots), so the AUTO
# boolean-gates fixture moved to i06 (still auto layered -> booleans)
AUTO_LAYERED = os.path.join(ROOT, "benchmarks", "corpus", "random",
                            "random-n10-i06.cld")


def run_cli(args):
    return subprocess.run(
        [sys.executable, "-m", "stdraw"] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=ROOT)


def _render(outdir, cld, extra):
    r = run_cli(["layout", cld, "--outdir", outdir] + extra)
    assert r.returncode == 0, r.stdout[-500:] + r.stderr[-500:]
    return outdir


def _cert(outdir):
    with open(os.path.join(outdir, "certificate.json"),
              encoding="utf-8") as f:
        return json.load(f)


def test_manual_structural_gates_na(tmp_path):
    out = _render(str(tmp_path / "m"), CLD, ["--from-layout", MANUAL])
    cert = _cert(out)
    g = cert["gates"]
    assert g["pitch_uniform"] == "N/A", g["pitch_uniform"]
    assert g["column_snap24_ge_060"] == "N/A", g["column_snap24_ge_060"]
    # a 0-crossing hand-drawn layout reaches best on the applicable gates.
    # 11 applicable gates: the P1-2 N/A slots stay N/A, and since the
    # 2026-11-27 manual ruling cv_le_035 is demoted to a report item too
    # (a hand-drawn layout is not a mechanical grid) -- the 2026-11-13
    # caliber's 12/12 became 11/11 exactly by that one slot.
    assert cert["grade"] == "best", cert["grade"]
    assert cert["gates_passed"] == "11/11", cert["gates_passed"]
    assert "cv_le_035" not in cert["gates"]
    assert isinstance(cert["reports"]["cv_le_035"], bool)
    # the loop-label layer is retired: its criterion is an explicit N/A slot
    # and the corner legend carries the (live) annotation gate now
    assert cert["gates"]["loop_labels_clear"] == "N/A"
    assert cert["gates"]["legend_clear"] is True
    assert cert["blocking_gates"] == [], cert["blocking_gates"]
    assert cert["metrics"]["crossings"] == 0
    assert cert["metrics"]["visual_crossings"] == 0
    # honest accounting: the measured structural values stay in metrics
    assert cert["metrics"]["column_snap24_rate"] == 0.0
    assert any("Manual coordinates" in n for n in cert["honest_notes"])
    assert cert.get("from_layout"), "manual provenance field missing"


def test_auto_path_keeps_boolean_gates(tmp_path):
    # caliber leakage guard: the auto certificate must keep measured
    # booleans (and its full gate count), never "N/A" -- the ONE documented
    # exception is a retired criterion, which must appear as an explicit
    # "N/A" slot plus the replaced-by note (never silently deleted).
    RETIRED = {"loop_labels_clear": "annotation layer replaced by legend"}
    out = _render(str(tmp_path / "a"), AUTO_LAYERED, [])
    cert = _cert(out)
    g = cert["gates"]
    notes = " ".join(cert["honest_notes"])
    for k, note in RETIRED.items():
        assert g[k] == "N/A", (k, g[k])
        assert note in notes, notes
    live = {k: v for k, v in g.items() if k not in RETIRED}
    assert isinstance(live["pitch_uniform"], bool), live["pitch_uniform"]
    assert isinstance(live["column_snap24_ge_060"], bool), live["column_snap24_ge_060"]
    assert "N/A" not in (str(v) for v in live.values())
    # honest grading on this random fixture: rc/grade not asserted here (a
    # random dense graph may legitimately grade uncertified); the guard is
    # about the gate VALUE caliber, not the grade.


def test_manual_deterministic(tmp_path):
    a = _render(str(tmp_path / "d1"), CLD, ["--from-layout", MANUAL])
    b = _render(str(tmp_path / "d2"), CLD, ["--from-layout", MANUAL])
    for name in ("layout.json", "certificate.json", "demo-2d.html"):
        with open(os.path.join(a, name), "rb") as f:
            ba = f.read()
        with open(os.path.join(b, name), "rb") as f:
            bb = f.read()
        assert ba == bb, name


if __name__ == "__main__":
    sys.exit(0)
