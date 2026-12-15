#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fact-based line-kind caliber + the CLI --no-loop-labels flag.

Coverage:
  1. demo-2d.html H1 and the CLI summary print the DELIVERED line-kind
     counts (certificate metrics.line_kind_counts), never the --linestyle
     request echo (the loop-side arc default can deliver all-arc drawings
     while the request reads straight);
  2. --no-loop-labels is a retired no-op (accepted, changes nothing): the
     per-loop pill layer is gone from every run -- the corner legend
     replaced it -- and the @delay marks are always part of the face;
  3. the certificate records loop_labels_clear as an explicit "N/A" slot
     ("annotation layer replaced by legend") and grades the legend with its
     own live legend_clear gate;
  4. default runs keep today's bytes for every non-demo product.
"""
import json
import os
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw.render import line_kind_summary

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CLASSIC = os.path.join("examples", "classic-cld-growth-and-burden.cld")
DELAYED = os.path.join(HERE, "data", "limits-to-growth-4n-delay.cld")


def _run_cli(cld, outdir, *extra):
    return subprocess.run(
        [sys.executable, "-m", "stdraw", "layout", cld,
         "--outdir", outdir, *extra],
        capture_output=True, text=True, cwd=ROOT,
        encoding="utf-8", errors="replace")


@pytest.fixture(scope="module")
def legs(tmp_path_factory):
    """Two CLI legs on the loop+delay fixture: default and --no-loop-labels."""
    tmp = tmp_path_factory.mktemp("line-style-facts")
    out = {}
    for key, extra in (("default", ()), ("nolabels", ("--no-loop-labels",))):
        d = os.path.join(str(tmp), key)
        r = _run_cli(DELAYED, d, *extra)
        assert r.returncode == 0, r.stderr[-2000:]
        out[key] = d
    return out


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _cert(d):
    return json.loads(_read(os.path.join(d, "certificate.json")))


def test_h1_prints_delivered_line_kinds(tmp_path):
    """H1 states the delivered line-kind counts, matching the certificate."""
    d = os.path.join(str(tmp_path), "out")
    r = _run_cli(CLASSIC, d, "--name", "classic-cld")
    assert r.returncode == 0, r.stderr[-2000:]
    html = _read(os.path.join(d, "demo-2d.html"))
    counts = _cert(d)["metrics"]["line_kind_counts"]
    expected = " / ".join(f"{k} {n}" for k, n in
                          sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    assert f"line kinds {expected}" in html
    # the request echo must not pose as a delivered fact anywhere in the face
    assert "line style straight" not in html
    # Arcs have no guaranteed quota any more (2026-12-07 owner ruling: the
    # sub-readable nominal arcs are abolished -- classic-cld's mutual pair
    # arcs, sag 0.55px on a 122px chord on the pre-ruling engine, now
    # deliver as straight rails, so the figure can legitimately ship
    # line 13 / arc 0).  The lasting contract is the mutual-pair form
    # ledger: every mutual pair carries an explicit delivered_form and no
    # sub-readable arc ever ships.
    _assert_no_sub_readable_mutual_arc(d)


def test_cli_summary_prints_line_kinds(tmp_path):
    """The [3/5] CLI summary line prints delivered counts, not the request."""
    d = os.path.join(str(tmp_path), "out")
    r = _run_cli(CLASSIC, d, "--name", "classic-cld")
    assert r.returncode == 0, r.stderr[-2000:]
    # the summary line states the delivered counts (same caliber as the H1)
    counts = _cert(d)["metrics"]["line_kind_counts"]
    expected = " / ".join(f"{k} {n}" for k, n in
                          sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    assert f"line kinds {expected}" in r.stdout
    assert "line style=" not in r.stdout
    _assert_no_sub_readable_mutual_arc(d)


def _assert_no_sub_readable_mutual_arc(outdir):
    """The 2026-12-07 form ledger guard: every mutual pair delivers as
    straight-rail / lens-double-arc / forced-arc, and any delivered arc of
    a mutual pair reaches the readable floor (sag >= 6px, the same single
    source the delivery ladder enforces)."""
    import math
    layout = json.loads(_read(os.path.join(outdir, "layout.json")))
    cert = _cert(outdir)
    rows = (cert["metrics"].get("mutual_pairs_exempt")
            + cert["metrics"].get("mutual_pairs_open"))
    closed = cert["metrics"].get("mutual_pairs_closed_count", 0)
    saw_form = closed > 0 or rows
    assert saw_form or not _has_mutual_pairs(layout), \
        "mutual pairs present but the form ledger is empty"
    for row in rows:
        assert row.get("delivered_form") in ("straight-rail", "lens-double-arc",
                                             "forced-arc",
                                             "sub-readable-arc-kept"), row
    for e in layout["edges"]:
        key = tuple(sorted((e["a"], e["b"])))
        others = [o for o in layout["edges"]
                  if tuple(sorted((o["a"], o["b"]))) == key]
        if len(others) < 2 or e["route"].get("kind") != "arc":
            continue
        pts = e["route"]["points"]
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        chord = math.hypot(x2 - x1, y2 - y1)
        dx, dy = (x2 - x1) / chord, (y2 - y1) / chord
        sag = max(abs(-(y - y1) * dx + (x - x1) * dy)
                  for (x, y) in pts[1:-1]) if len(pts) > 2 else 0.0
        assert sag == 0.0 or sag >= 6.0 - 1e-6, \
            "sub-readable mutual arc shipped: sag=%.2f" % sag


def _has_mutual_pairs(layout):
    seen = {}
    for e in layout["edges"]:
        key = tuple(sorted((e["a"], e["b"])))
        seen[key] = seen.get(key, 0) + 1
    return any(v >= 2 for v in seen.values())


def test_no_loop_labels_flag_is_an_accepted_noop(legs):
    """The retired switch changes nothing: the pill layer is gone for every
    run (replaced by the corner legend) and the @delay marks are always part
    of the delivered face."""
    for name in ("demo-2d.html", "layout.json", "certificate.json",
                 "geometry_report.json", "loops_audit.json"):
        assert _read(os.path.join(legs["nolabels"], name)) == \
            _read(os.path.join(legs["default"], name)), name
    html = _read(os.path.join(legs["default"], "demo-2d.html"))
    assert 'id="stdraw-legend"' in html
    assert 'class="stdraw-looplabel"' not in html
    assert 'class="stdraw-delay"' in html
    cert = _cert(legs["default"])
    assert cert["gates"]["loop_labels_clear"] == "N/A"
    assert cert["gates"]["legend_clear"] is True
    assert cert["gates"]["delay_marks_clear"] is True
    assert "annotation layer replaced by legend" in " ".join(cert["honest_notes"])


def test_line_kind_summary_fallback_counts_routes():
    """Without a certificate the helper counts the delivered edge routes."""
    v4 = {"edges": [
        {"route": {"kind": "arc"}},
        {"route": {"kind": "line"}},
        {"route": {"kind": "arc"}},
        {"route": {}},
    ]}
    assert line_kind_summary(v4) == "arc 2 / line 2"


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
