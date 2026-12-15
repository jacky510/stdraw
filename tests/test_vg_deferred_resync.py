"""vg route dual geometry: measured polyline must equal the rendered path_d.

A vg route carries ``points`` (the dense polyline the certificate metrics,
``edges[].anchors`` and geometry check 13 measure) AND ``vg_corners`` +
``vg_fillets`` (what ``path_d`` is rendered from).  The inline endpoint
relocation passes (midband / fan) move ``points[0]`` / ``points[-1]`` in
place without writing the corner back, and ``Router.anchor_snap`` is what
normally re-derives ``points`` from the corners.  When the snap probe is
DEFERRED (dense, E/N >= 1.6) or REVERTED the pre-snap routes are restored
and the two geometries used to ship inconsistent: check 13 then failed on
13 tier-A graphs (2.4-32 px, random-n10-i12 .. random-n20-*).

Fix (docs/routing-gates.md section 3 item 7): the restore paths re-derive
``points`` of every vg route from its own corners ("measure where you
draw").  This module pins (1) the helper mechanics, (2) the real corpus
trigger end to end through the CLI deliverables.
"""
import io
import json
import os
import re
import subprocess
import sys

import pytest

from stdraw.dsl import parse
from stdraw.layout_auto import _resync_vg_points
from stdraw.visibility import dense_geometry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I12 = os.path.join(ROOT, "benchmarks", "corpus", "random", "random-n10-i12.cld")


def _vg_route(shift=(0.0, 0.0), corner_shift=None):
    """A vg route as the candidate pool creates it (points ==
    dense_geometry(corners, fillets)), optionally with the first dense
    point displaced by ``shift`` (what midband does in place)."""
    corners = [(10.0, 10.0), (50.0, 10.0), (50.0, 40.0)]
    fillets = []           # sharp corners: dense == corners exactly
    if corner_shift is not None:
        corners = [tuple(c + d for c, d in zip(corners[0], corner_shift))] + corners[1:]
    pts = [[px, py] for px, py in dense_geometry(corners, fillets)]
    pts[0] = [pts[0][0] + shift[0], pts[0][1] + shift[1]]
    return {"kind": "vg", "points": pts,
            "vg_corners": [list(c) for c in corners], "vg_fillets": fillets}


def test_resync_rewrites_inconsistent_vg_route_to_rendered_corners():
    rt = _vg_route(shift=(2.4, 0.0))
    assert rt["points"][0] != rt["vg_corners"][0]
    assert _resync_vg_points({0: rt}) == 1
    assert rt["points"] == [[10.0, 10.0], [50.0, 10.0], [50.0, 40.0]]
    assert rt["points"][0] == rt["vg_corners"][0]


def test_resync_untouched_when_geometries_already_agree():
    rt = _vg_route()
    before = [list(p) for p in rt["points"]]
    assert _resync_vg_points({0: rt}) == 0
    assert rt["points"] == before


def test_resync_ignores_non_vg_routes_and_missing_corners():
    poly = {"kind": "poly", "points": [[0.0, 0.0], [9.0, 9.0]]}
    vg_no_corners = {"kind": "vg", "points": [[0.0, 0.0], [9.0, 9.0]],
                     "vg_corners": None, "vg_fillets": None}
    shifted = _vg_route(shift=(0.0, -3.0))
    assert _resync_vg_points({0: poly, 1: vg_no_corners, 2: shifted}) == 1
    assert poly["points"] == [[0.0, 0.0], [9.0, 9.0]]
    assert vg_no_corners["points"] == [[0.0, 0.0], [9.0, 9.0]]
    assert shifted["points"][0] == shifted["vg_corners"][0]


def _has_solver():
    try:
        import ortools  # noqa: F401
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _has_solver(),
                    reason="corpus trigger random-n10-i12 delivers through "
                           "the cp-sat-layered engine caliber (CI installs "
                           "the [solver] layer)")
def test_dense_deferral_delivers_measured_equals_rendered(tmp_path):
    """random-n10-i12 pins the DEFER restore contract end to end.

    Since the presentation-gates branch (uniform card widths + lens
    restore) the graph HEALED: the dense probe snaps all 32 endpoints with
    zero gate regressions, so the deferral no longer triggers naturally
    (stderr premise of the original pin).  Two legs now:

    1. CLI deliverables: the healed delivery still ships measured ==
       rendered (path_d M == anchors.a == points[0], check 13 pass);
    2. forced deferral (deterministic probe inflation -- the same
       documented technique as the revert test below): the DEFER restore
       path keeps pre-snap routes, records meta.anchor_snap_deferred and
       still delivers measured == rendered on every vg route.  The
       ``vg polyline(s) resynced`` message premise is gone WITH the
       midband shift (no pre-snap vg polyline is displaced anymore); the
       resync helper mechanics stay pinned by the module-top tests."""
    out = tmp_path / "i12"
    r = subprocess.run([sys.executable, "-m", "stdraw", "layout", I12,
                        "--outdir", str(out)],
                       capture_output=True, text=True, cwd=ROOT, timeout=600)
    assert "anchor_snap" in r.stderr, r.stderr[-800:]

    with open(out / "layout.json", encoding="utf-8") as f:
        layout = json.load(f)
    # the healed graph delivers NO vg routes anymore (all edges line/arc
    # since the presentation-gates geometry); the measured == rendered
    # invariant stays pinned for whatever vg routes exist (vacuous today)
    vg_edges = [e for e in layout["edges"] if e["route"].get("kind") == "vg"]
    for e in vg_edges:
        m = re.match(r"M (-?[\d.]+) (-?[\d.]+)", e["route"]["path_d"])
        assert m, e["route"]["path_d"][:40]
        assert e["anchors"]["a"] == [float(m.group(1)), float(m.group(2))]
        assert e["route"]["points"][0] == e["anchors"]["a"]

    with open(out / "geometry_report.json", encoding="utf-8") as f:
        rep = json.load(f)
    check13 = [c for c in rep["checks"] if c["check"].startswith("13.")]
    assert len(check13) == 1
    assert check13[0]["pass"] in (True, "True"), check13[0]["detail"]

    # forced-deferral leg: the DEFER restore contract, in-process
    import stdraw.layout_auto as la
    R = la.Router
    real_snap = R.anchor_snap
    real_fcp = R.final_crossing_pairs
    probe = {"armed": 0}

    def arming_snap(self, routes, max_sweeps=4, skip=()):
        rp = real_snap(self, routes, max_sweeps)
        probe["armed"] = 2          # inflate the dense branch's post-snap
        return rp                   # crossings account only

    def inflated_fcp(self, out_):
        v = real_fcp(self, out_)
        if probe["armed"]:
            probe["armed"] -= 1
            v += 1000000
        return v

    monkey = pytest.MonkeyPatch()
    monkey.setattr(R, "anchor_snap", arming_snap)
    monkey.setattr(R, "final_crossing_pairs", inflated_fcp)
    err = io.StringIO()
    old = sys.stderr
    sys.stderr = err
    try:
        v4 = la.layout(parse(open(I12, encoding="utf-8").read()),
                       la.AutoConfig(), "straight")
    finally:
        sys.stderr = old
        monkey.undo()
    text = err.getvalue()
    assert "anchor_snap DEFERRED" in text, text[-600:]
    deferred = v4["meta"]["anchor_snap_deferred"]
    assert deferred is not None and deferred.get("density_en") == 1.6
    for e in (q for q in v4["edges"] if q["route"].get("kind") == "vg"):
        assert e["route"]["points"][0] == e["anchors"]["a"]


# --- REVERTED path (low-density branch): same restore path, same resync -------
# The corpus never degrades naturally at low density (that is why the revert
# stayed silent), so the probe's own criterion is forced deterministically:
# the first crossing account Router.final_crossing_pairs returns after an
# anchor_snap call is reported far above any pre-snap count, so the
# low-density branch measures ``post > pre`` right after the real snap and
# MUST take the revert branch on every platform.  (Injecting a geometric
# regression into the snapped routes and re-measuring it with the engine
# counter is platform fragile: the wall-time budgeted cp-sat incumbent
# yields a different layout in CI, where the probe did not see the injected
# worsening.)  Only that one account is inflated; every later measurement
# (certificate, gates) sees the real routes.  The real snap still runs, so
# the restored pre-snap routes are the genuine chain output, including the
# vg route whose polyline midband had shifted away from its rendered
# corners.  The dense trigger graph is pushed into the low-density branch
# by raising the density threshold for the test only.

@pytest.mark.skipif(not _has_solver(),
                    reason="random-n10-i12 delivers a shifted vg route only "
                           "under the cp-sat-layered engine caliber")
def test_low_density_revert_resyncs_vg_route(monkeypatch):
    import inspect
    import stdraw.layout_auto as la
    # Patch the class the chain actually uses, never this module's
    # import-time reference: the suite's font-env test re-imports the
    # stdraw package (same-tree self-check), so module-level class
    # references held by later test files point at a stale class object
    # and a monkeypatch on them never reaches the delivery chain.
    R = la.Router
    assert (R.__module__, R.__name__) == ("stdraw.routing", "Router")
    real_snap = R.anchor_snap
    real_fcp = R.final_crossing_pairs
    probe = {"armed": 0}
    trace = []                     # (kind, caller line) of every patched call

    def inflated_fcp(self, out):
        v = real_fcp(self, out)
        if probe["armed"]:
            probe["armed"] -= 1
            v += 1000000
        return v

    def arming_snap(self, routes, max_sweeps=4, skip=()):
        trace.append(("snap", inspect.stack()[1].lineno, len(routes)))
        rep = real_snap(self, routes, max_sweeps)
        probe["armed"] = 1
        return rep

    monkeypatch.setattr(R, "anchor_snap", arming_snap)
    monkeypatch.setattr(R, "final_crossing_pairs", inflated_fcp)
    monkeypatch.setattr(la, "ANCHOR_SNAP_DENSE_E_OVER_N", 99.0)
    err = io.StringIO()
    old = sys.stderr
    sys.stderr = err
    try:
        v4 = la.layout(parse(open(I12, encoding="utf-8").read()), la.AutoConfig(), "straight")
    finally:
        sys.stderr = old
    text = err.getvalue()
    m = re.search(r"anchor_snap REVERTED \(E/N=[\d.]+\): crossings (\d+)->(\d+)", text)
    assert m, (text[-600:], trace, probe)
    assert int(m.group(2)) > int(m.group(1))
    # The ``vg polyline(s) resynced`` premise is gone since the
    # presentation-gates branch: no pre-snap vg polyline is displaced on
    # this graph anymore (verified also at dceea8a -- the restore path has
    # no resync work to do here), so the REVERT contract pins the honest
    # pre-snap restore + dual-geometry consistency instead; the resync
    # helper mechanics stay pinned by the module-top tests.
    assert "vg polyline(s) resynced" not in text, text[-600:]
    assert v4["meta"].get("anchor_snap_deferred") is None
    # the healed graph ships no vg routes anymore; the measured ==
    # rendered invariant stays pinned for whatever exists (vacuous today)
    vg = [e for e in v4["edges"] if e["route"].get("path_d")]
    for e in vg:
        mm = re.match(r"M (-?[\d.]+) (-?[\d.]+)", e["route"]["path_d"])
        assert mm, e["route"]["path_d"][:40]
        assert e["route"]["points"][0] == [float(mm.group(1)), float(mm.group(2))]
        assert e["anchors"]["a"] == e["route"]["points"][0]
