#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single-node zero-crossing neighborhood reposition (ring-cycle) regression.

Covers the ring-cycle reposition post-processing (layout_auto._ring_reposition):

  1. epidemic-feedback fixture (10 nodes / 14 edges / 5 loops, SIR +
     capacity-constraint structure): historically the selected 9-node main
     ring carried a chord crossing (uncertified, crossings=1 / visual=1)
     and the post-processing rescued it.  Under the repealed loop-side arc
     default the ring arrived at 0 crossings directly; since the loop-
     member straight default (owner ruling 2026-11-30) the chord crossing
     is back, the reposition fires again and must rescue the figure to
     grade best with BOTH crossing calibers at 0, every hard gate passing,
     and post_layout_reposition recorded on the trace.
  2. success-to-the-successful (the classic corpus fixture): still carries
     the chord crossing -- the post-processing must rescue it to grade=best
     with BOTH crossing calibers at 0 and record its decision on the
     certificate-facing mode_decision_trace (post_layout_reposition).
  3. A healthy ring figure (debt-spiral, delivered at 0 crossings with a
     chord-crossing-free main ring) must stay untouched: no
     post_layout_reposition key at all (a no-op never writes).
  4. Determinism: two renders of the same fixture are byte-identical.

Stdlib only (subprocess CLI, same invocation shape as the other test files).
"""
import json
import os
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EPIDEMIC = os.path.join(ROOT, "tests", "data", "epidemic-feedback.cld")
SUCCESS = os.path.join(ROOT, "benchmarks", "corpus", "classic",
                       "success-to-the-successful.cld")
DEBT = os.path.join(ROOT, "benchmarks", "corpus", "classic",
                    "debt-spiral.cld")


def run_layout(cld_path, outdir):
    """CLI render at the CI caliber (auto recipe self-tunes its pitch)."""
    return subprocess.run(
        [sys.executable, "-m", "stdraw", "layout", cld_path,
         "--outdir", outdir],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=ROOT)


def load(outdir, name):
    with open(os.path.join(outdir, name), encoding="utf-8") as f:
        return json.load(f)


def _render(tmpdir, tag, cld_path):
    out = os.path.join(str(tmpdir), tag)
    r = run_layout(cld_path, out)
    assert r.returncode == 0, r.stdout[-500:] + r.stderr[-500:]
    return out


def _cert(out):
    return load(out, "certificate.json")


def _trace(out):
    return (load(out, "layout.json")["meta"].get("mode_decision_trace") or {})


def test_epidemic_rescued_to_best(tmp_path):
    # Loop-reading layer: under the loop-member straight default (owner
    # ruling 2026-11-30) the 9-node main ring DOES carry a chord crossing
    # again, so the reposition rescue fires (post_layout_reposition in the
    # trace) and rescues the figure to a clean best -- same contract as the
    # success-to-the-successful case below.
    out = _render(tmp_path, "epidemic", EPIDEMIC)
    cert = _cert(out)
    assert cert["grade"] == "best", cert["grade"]
    # 12 ring-tier gates (closed-ring mutual pairs included) +
    # loop_labels_clear (loop-reading layer)
    assert cert["gates_passed"] == "13/13", cert["gates_passed"]
    assert cert["blocking_gates"] == [], cert["blocking_gates"]
    assert cert["placement"] == "ring-cycle", cert["placement"]
    m = cert["metrics"]
    assert m["crossings"] == 0 and m["visual_crossings"] == 0
    assert "post_layout_reposition" in _trace(out)


def test_success_rescued_to_best(tmp_path):
    out = _render(tmp_path, "success", SUCCESS)
    cert = _cert(out)
    assert cert["grade"] == "best", cert["grade"]
    m = cert["metrics"]
    assert m["crossings"] == 0 and m["visual_crossings"] == 0
    rec = _trace(out).get("post_layout_reposition")
    assert rec, "reposition decision trace missing"
    assert rec["crossings_after"] == 0 and rec["visual_crossings_after"] == 0
    assert rec["node"] in rec["moved_nodes"]
    # the demotion kept the ring gates green on the re-fit polygon
    assert cert["gates"].get("ring_spacing_cv_le_050") is True
    assert cert["gates"].get("ring_template_fit_le_070") is True


def test_healthy_ring_untouched(tmp_path):
    out = _render(tmp_path, "debt", DEBT)
    cert = _cert(out)
    assert cert["grade"] == "best", cert["grade"]
    assert cert["placement"] == "ring-cycle", cert["placement"]
    assert "post_layout_reposition" not in _trace(out)


def test_reposition_deterministic(tmp_path):
    a = _render(tmp_path, "d1", EPIDEMIC)
    b = _render(tmp_path, "d2", EPIDEMIC)
    for name in ("layout.json", "certificate.json", "demo-2d.html"):
        with open(os.path.join(a, name), "rb") as f:
            ba = f.read()
        with open(os.path.join(b, name), "rb") as f:
            bb = f.read()
        assert ba == bb, name
