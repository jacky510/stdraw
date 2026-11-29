#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Corner legend: wording, language, geometry, gate and CLI face.

Coverage:
  1. wording: exactly two entries, naming the two edge polarities (+ / -),
     Chinese wording for a CJK drawing, English otherwise; the CJK class is
     pinned to the repo language gate's class (one definition, no parallel
     mechanism);
  2. size: frozen-table widths only (a fontless checkout must deliver the
     same bytes as a machine with the font);
  3. placement: corners are tried in the fixed order TL, TR, BL, BR and the
     first corner that clears every card / line / annotation wins; a drawing
     with no free corner keeps the largest-clearance corner and records the
     measured clearance;
  4. gate: legend_clear is a live boolean -- the shipped rect passes, a rect
     pushed into a dense area fails, and the failure blocks the certificate;
     the segment/rect distance under it is exact: a line crossing the rect
     measures 0 (not the gap to the nearest corner), checked against a dense
     walk of the segment;
  5. CLI face: a Chinese figure carries the Chinese names and no English
     ones (and vice versa); no per-loop pill is drawn any more.
"""
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw import legend as lg
from stdraw.dsl import parse
from stdraw.layout_auto import layout
from stdraw.metrics import certificate_auto, scene_from_auto

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ZH_CLD = os.path.join(HERE, "golden", "escalation.cld")
EN_CLD = os.path.join(ROOT, "demos", "debt-spiral-en.cld")


# ── 1. wording + language ────────────────────────────────────────────

def test_two_entries_only():
    assert lg.LEGEND_KINDS == ("R", "B")
    zh = lg.legend_texts("zh")
    en = lg.legend_texts("en")
    assert len(zh) == len(en) == 2
    assert zh == ("\u6b63\u5411\u56e0\u679c\uff08+\uff09",
                  "\u8d1f\u5411\u56e0\u679c\uff08\u2212\uff09")
    assert en == ("Positive link (+)", "Negative link (−)")


def test_language_follows_the_figure():
    assert lg.figure_lang(["\u91c7\u7eb3\u7387", "adoption"]) == "zh"
    assert lg.figure_lang(["adoption", "word of mouth"]) == "en"
    assert lg.figure_lang([]) == "en"


def test_cjk_class_matches_the_language_gate():
    """One CJK definition: the engine's class == the repo language gate's."""
    import importlib.util
    path = os.path.join(HERE, "check_language_policy.py")
    spec = importlib.util.spec_from_file_location("clp", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    samples = ["\u589e\u5f3a\u56de\u8def", "Positive link (+)", "\uff0c", "a\u3000b",
               "\u4e00", "", "caf\u00e9"]
    for s in samples:
        assert lg.has_cjk(s) == bool(mod.CJK.search(s)), s


# ── 2. size ──────────────────────────────────────────────────────────

def test_legend_size_is_font_independent(monkeypatch):
    import stdraw.textmetrics as tm
    want = (lg.legend_size("zh"), lg.legend_size("en"),
            lg.entry_layout("zh"), lg.entry_layout("en"))
    monkeypatch.setattr(tm, "_load_font", lambda px: None)
    tm._cache.clear()
    try:
        got = (lg.legend_size("zh"), lg.legend_size("en"),
               lg.entry_layout("zh"), lg.entry_layout("en"))
    finally:
        monkeypatch.undo()
        tm._cache.clear()
    assert got == want
    # the rect always encloses every entry it draws
    for lang in ("zh", "en"):
        w, h = lg.legend_size(lang)
        assert w >= 2 * lg.SWATCH_LEN and h == lg.LEGEND_H


# ── 3. placement ─────────────────────────────────────────────────────

def _canvas():
    return 400, 300


def test_placement_takes_the_first_clear_corner():
    W, H = _canvas()
    w, h = lg.legend_size("zh")
    # a box sitting exactly on the top-left legend slot: TL must be rejected
    nodes = {"a": {"x": 30, "y": 20, "w": 40}}
    rec = lg.place_legend(nodes, [], 44, W, H, "zh")
    assert rec["corner"] == "tr"
    assert (rec["x"], rec["y"]) == (W - lg.EDGE_INSET - w, lg.EDGE_INSET)
    assert rec["min_gap"] >= lg.CLEAR_GAP
    # an empty drawing keeps the owner-approved top-left corner
    free = lg.place_legend({"a": {"x": 200, "y": 200, "w": 100}}, [], 44, W, H, "zh")
    assert free["corner"] == "tl"
    assert (free["x"], free["y"]) == (lg.EDGE_INSET, lg.EDGE_INSET)


def test_placement_is_deterministic():
    W, H = _canvas()
    nodes = {"a": {"x": 60, "y": 60, "w": 80}, "b": {"x": 340, "y": 260, "w": 80}}
    polys = [[(100.0, 60.0), (340.0, 60.0)]]
    r1 = lg.place_legend(nodes, polys, 44, W, H, "en")
    r2 = lg.place_legend(nodes, polys, 44, W, H, "en")
    assert r1 == r2


def test_fallback_keeps_the_largest_clearance_corner():
    W, H = 300, 200
    # boxes parked on all four corner slots: no corner can clear 8px
    nodes = {
        "tl": {"x": 40, "y": 20, "w": 60},
        "tr": {"x": W - 40, "y": 20, "w": 60},
        "bl": {"x": 40, "y": H - 20, "w": 60},
        "br": {"x": W - 40, "y": H - 20, "w": 60},
        "mid": {"x": W / 2, "y": H / 2, "w": 60},
    }
    rec = lg.place_legend(nodes, [], 44, W, H, "en")
    ok, problems, min_gap = lg.legend_clear(nodes, [], rec, 44, W, H)
    assert not ok
    assert rec["min_gap"] is not None and rec["min_gap"] == min_gap
    assert any("clearance" in p or "outside" in p for p in problems)


# ── 4. gate ──────────────────────────────────────────────────────────

def test_gate_positive_and_negative():
    W, H = 400, 300
    nodes = {"a": {"x": 200, "y": 200, "w": 120}}
    rec = lg.place_legend(nodes, [], 44, W, H, "zh")
    ok, problems, gap = lg.legend_clear(nodes, [], rec, 44, W, H)
    assert ok and problems == [] and gap >= lg.CLEAR_GAP
    # push the same rect onto the card -> the gate must refuse it
    bad = dict(rec, x=200, y=200)
    ok2, problems2, gap2 = lg.legend_clear(nodes, [], bad, 44, W, H)
    assert not ok2 and gap2 == 0.0 and problems2
    # and a rect that leaves the canvas inset is refused as well
    out = dict(rec, x=0, y=0)
    ok3, problems3, _ = lg.legend_clear(nodes, [], out, 44, W, H)
    assert not ok3 and any("inset" in p for p in problems3)


def test_certificate_gate_blocks_a_tampered_legend():
    with io.open(ZH_CLD, encoding="utf-8") as fh:
        v4 = layout(parse(fh.read()))
    good = certificate_auto(scene_from_auto(v4), graph_name="g")
    assert good["gates"]["legend_clear"] is True
    assert good["gates"]["loop_labels_clear"] == "N/A"
    assert "annotation layer replaced by legend" in " ".join(good["honest_notes"])
    # move the shipped rect onto a card: the certificate must refuse to grade
    v4_bad = json.loads(json.dumps(v4))
    node = next(iter(v4_bad["nodes"].values()))
    lgr = v4_bad["annotations"]["legend"]
    lgr["x"], lgr["y"] = int(node["x"]), int(node["y"])
    bad = certificate_auto(scene_from_auto(v4_bad), graph_name="g")
    assert bad["gates"]["legend_clear"] is False
    assert "legend_clear" in bad["blocking_gates"]
    assert bad["grade"] != "best"


# ── 4b. segment/rect distance (the clearance gate's own math) ──

def test_seg_rect_dist_catches_a_crossing_segment():
    """A segment through the rect reads 0, not the distance to its nearest corner.

    The endpoint/corner minima alone report 5.0 for a 10x10 rect and 9.0 for a
    162x18 chip when a line runs straight through it -- 9.0 clears CLEAR_GAP, so
    the gate would pass a legend that a delivered line crosses.  The disjoint
    negative controls keep the exact distance, so a blanket "return 0" cannot
    satisfy this test.
    """
    r10 = (0.0, 0.0, 10.0, 10.0)
    chip = (0.0, 0.0, 162.0, 18.0)
    # was 5.0: a horizontal line through the middle of the 10x10 rect
    assert lg._seg_rect_dist(-5.0, 5.0, 15.0, 5.0, r10) == 0.0
    # was 9.0 (> CLEAR_GAP): a line along the legend chip's centre line
    assert lg._seg_rect_dist(-10.0, 9.0, 172.0, 9.0, chip) == 0.0
    # vertical and diagonal crossings, and a segment ending exactly on the edge
    assert lg._seg_rect_dist(5.0, -20.0, 5.0, 20.0, r10) == 0.0
    assert lg._seg_rect_dist(-5.0, -5.0, 15.0, 15.0, r10) == 0.0
    assert lg._seg_rect_dist(-5.0, 5.0, 0.0, 5.0, r10) == 0.0
    # an endpoint inside the rect keeps the legacy 0.0
    assert lg._seg_rect_dist(5.0, 5.0, 50.0, 50.0, r10) == 0.0
    # disjoint segments keep the exact distance (no blanket zero)
    assert lg._seg_rect_dist(-5.0, -20.0, 15.0, -20.0, r10) == 20.0
    assert lg._seg_rect_dist(-50.0, -5.0, 230.0, -5.0, chip) == 5.0
    assert lg._seg_rect_dist(-50.0, 25.0, 230.0, 25.0, chip) == 7.0
    assert lg._seg_rect_dist(-50.0, 9.0, -10.0, 9.0, chip) == 10.0


def test_seg_rect_dist_matches_dense_sampling():
    """Brute-force cross-check: the exact value bounds a dense walk of the segment.

    Distance to a convex set is convex along the segment, so the sampled minimum
    is an upper bound whose error is bounded by one sample step.  A crossing has
    to come out at 0 because the walk hits the inside; a near miss has to keep
    its true gap.
    """
    import random

    rnd = random.Random(20261128)
    rect = (0.0, 0.0, 120.0, 40.0)
    n = 400
    for _ in range(200):
        x1, y1 = rnd.uniform(-200.0, 320.0), rnd.uniform(-200.0, 240.0)
        x2, y2 = rnd.uniform(-200.0, 320.0), rnd.uniform(-200.0, 240.0)
        dist = lg._seg_rect_dist(x1, y1, x2, y2, rect)
        step = math.hypot(x2 - x1, y2 - y1) / n
        sampled = min(lg._point_rect_dist(x1 + (x2 - x1) * i / n,
                                          y1 + (y2 - y1) * i / n, rect)
                      for i in range(n + 1))
        assert dist <= sampled + 1e-9
        assert sampled - dist <= step + 1e-9
        # a walk that touches or enters the rect forces 0; a disjoint one keeps a gap
        if sampled == 0.0:
            assert dist == 0.0
        if not lg._seg_hits_rect(x1, y1, x2, y2, rect):
            assert dist > 0.0


def test_js_mirror_seg_rect_dist_matches_python():
    """The interactive page re-places the chip with its own JS port of this math.

    That port used to carry the same endpoint/corner-only logic, so a drag could
    park the chip on a line the engine would have refused.  Both sides must
    return the same number -- the crossing cases included, which is what makes
    this a parity check and not a smoke test.
    """
    node = shutil.which("node")
    if not node:
        pytest.skip("node unavailable (interactive-layer mirror check)")
    src = io.open(os.path.join(ROOT, "stdraw", "_interactive_js.py"),
                  encoding="utf-8").read()
    m = re.search(r"function lgPtSeg\(.*?\nfunction legendMinGap\(", src, re.S)
    assert m, "lgPtSeg / lgPtRect / lgSegRect mirror not found in the interactive layer"
    chunk = m.group(0)
    chunk = chunk[:chunk.rfind("\nfunction legendMinGap(")] + "\n"
    cases = [(-5.0, 5.0, 15.0, 5.0, (0.0, 0.0, 10.0, 10.0)),
             (-10.0, 9.0, 172.0, 9.0, (0.0, 0.0, 162.0, 18.0)),
             (-5.0, -20.0, 15.0, -20.0, (0.0, 0.0, 10.0, 10.0)),
             (5.0, 5.0, 15.0, 5.0, (0.0, 0.0, 10.0, 10.0)),
             (-50.0, 25.0, 230.0, 25.0, (0.0, 0.0, 162.0, 18.0)),
             (7.0, -30.0, 3.0, 40.0, (0.0, 0.0, 10.0, 10.0))]
    js = chunk + ("\nvar cases=%s;\n"
                  "console.log(JSON.stringify(cases.map(function(c){"
                  "return lgSegRect(c[0], c[1], c[2], c[3], c[4]);})));\n"
                  % json.dumps([[c[0], c[1], c[2], c[3], list(c[4])] for c in cases]))
    p = subprocess.run([node, "-e", js], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr
    got = json.loads(p.stdout)
    want = [lg._seg_rect_dist(c[0], c[1], c[2], c[3], c[4]) for c in cases]
    assert got == pytest.approx(want, abs=1e-9), (got, want)
    # the two crossings must be the zero the fix introduced, on both faces
    assert got[0] == 0.0 and got[1] == 0.0


def test_gate_refuses_a_line_crossing_the_legend():
    """End to end: a delivered line through the chip fails legend_clear.

    The shipped rect is clear on its own; the crossing line is what must flip
    the gate.  Both the gap and the problem string are pinned -- the gate has to
    name the clearance, not silently pass.
    """
    W, H = 400, 300
    nodes = {"a": {"x": 200, "y": 200, "w": 120}}
    rec = lg.place_legend(nodes, [], 44, W, H, "zh")
    y = rec["y"] + rec["h"] / 2.0
    polys = [[(rec["x"] - 40.0, y), (rec["x"] + rec["w"] + 40.0, y)]]
    ok, problems, gap = lg.legend_clear(nodes, polys, rec, 44, W, H)
    assert not ok and gap == 0.0
    assert any("clearance" in p for p in problems)


# ── 5. CLI face ──────────────────────────────────────────────────────

def _cli(cld, outdir, *extra):
    return subprocess.run([sys.executable, "-m", "stdraw", "layout", cld,
                           "--outdir", outdir, *extra],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _html(d):
    with io.open(os.path.join(d, "demo-2d.html"), encoding="utf-8") as fh:
        return fh.read()


def test_cli_language_face_and_no_pills():
    zh = lg.legend_texts("zh")
    en = lg.legend_texts("en")
    with tempfile.TemporaryDirectory() as tmp:
        for cld, want, other in ((ZH_CLD, zh, en), (EN_CLD, en, zh)):
            d = os.path.join(tmp, os.path.basename(cld))
            r = _cli(cld, d)
            assert r.returncode == 0, r.stderr[-800:]
            html = _html(d)
            assert 'id="stdraw-legend"' in html
            for t in want:
                assert t in html, (cld, t)
            for t in other:
                assert t not in html, (cld, t)
            # the retired pill layer never reaches the delivered face
            assert 'class="stdraw-looplabel"' not in html
            assert '"loops":[' not in html
            with io.open(os.path.join(d, "layout.json"), encoding="utf-8") as fh:
                lay = json.load(fh)
            lgr = lay["annotations"]["legend"]
            assert lgr["corner"] == "tl"
            assert lgr["lang"] == ("zh" if cld == ZH_CLD else "en")
            assert {"corner", "x", "y", "w", "h", "lang"} <= set(lgr)


def test_no_loop_labels_flag_is_an_accepted_noop():
    """The retired switch is accepted (exit 0) and changes nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        a = os.path.join(tmp, "a")
        b = os.path.join(tmp, "b")
        r1 = _cli(ZH_CLD, a)
        r2 = _cli(ZH_CLD, b, "--no-loop-labels")
        assert r1.returncode == 0 and r2.returncode == 0, (r1.stderr, r2.stderr)
        for name in ("layout.json", "certificate.json", "geometry_report.json",
                     "demo-2d.html", "loops_audit.json"):
            with io.open(os.path.join(a, name), "rb") as f1, \
                    io.open(os.path.join(b, name), "rb") as f2:
                assert f1.read() == f2.read(), name


def test_help_text_marks_the_switch_deprecated():
    r = subprocess.run([sys.executable, "-m", "stdraw", "layout", "--help"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    text = " ".join(r.stdout.split())
    assert "--no-loop-labels" in text
    assert "DEPRECATED" in text and "0.11.0" in text
