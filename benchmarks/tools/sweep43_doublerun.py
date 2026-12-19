# -*- coding: utf-8 -*-
"""43-figure deterministic double-run gate (in-repo CI variant).

Workspace twin lives at <stdraw20>/w0/tools/sweep43_doublerun.py (talks to
the Hermes handover fixture copy); this copy reads the vendored sources in
tests/fixtures/sweep43 and is what CI runs.  Keep the comparison logic in
sync between the two.

  - leg run: deliver each fixture figure with the CURRENT engine (default
    auto pipeline, no env flags), record per-figure sha256 of the 6-piece
    artifact set + raw quality features into manifest-legN.json (no priced
    scores -- raw features only, so weight changes can be re-derived
    offline without re-running the engine).
  - determinism: --legs 2 runs the same tree twice and asserts byte
    identity per artifact (AGENTS.md caliber).
  - baseline: --baseline <dir> diffs a leg against a stored leg (same
    tree = must be byte-identical; different tree = per-figure drift
    table for ledger registration, owner red-line: no silent re-bless).

usage:
  python -I benchmarks/tools/sweep43_doublerun.py --out DIR [--legs 2]
                [--only f1,f2] [--baseline BASEDIR] [--sources DIR]
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

# repo root resolved from this file: <repo>/benchmarks/tools/<script>
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_SOURCES = os.path.join(REPO, "tests", "fixtures", "sweep43")
ARTIFACTS = ["certificate.json", "layout.json", "geometry_report.json",
             "demo-2d.html", "graph.json", "loops_audit.json"]
PY = sys.executable


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_head():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                              cwd=REPO, capture_output=True,
                              text=True).stdout.strip()
    except Exception:
        return "unknown"


def grade_rank(g):
    return {"best": 3, "certified_b": 2, "certified_c": 1}.get(g, 0)


def run_figure(src, outdir):
    # absolute paths only: the subprocess runs with cwd=REPO, so a relative
    # --outdir would land inside the repo tree (replan_pitch_sweep lesson)
    outdir = os.path.abspath(outdir)
    src = os.path.abspath(src)
    os.makedirs(outdir, exist_ok=True)
    r = subprocess.run(
        [PY, "-m", "stdraw", "layout", src, "--outdir", outdir],
        cwd=REPO, capture_output=True, text=True)
    return r.returncode


def features(figdir, rc):
    """Raw quality features from the certificate (no priced scores)."""
    cert_p = os.path.join(figdir, "certificate.json")
    if not os.path.exists(cert_p):
        return {"certificate_present": False, "rc": rc}
    c = json.load(open(cert_p, encoding="utf-8"))
    m = c.get("metrics", {})
    g = c.get("gates", {})
    gate_fail = [k for k, v in g.items()
                 if v is False or (isinstance(v, dict) and v.get("ok") is False)]
    return {
        "rc": rc,
        "certificate_present": True,
        "grade": c.get("grade"),
        "grade_note": (c.get("grade_note") or "")[:160],
        "n": c.get("n"), "m": c.get("m"),
        "placement": c.get("placement"),
        "crossings": m.get("crossings"),
        "visual_crossings": m.get("visual_crossings"),
        "fan_visual_crossings": m.get("fan_visual_crossings"),
        "min_clear": m.get("min_clear"),
        "gates_failed": gate_fail,
        "gates_passed": c.get("gates_passed"),
    }


def deliver_all(legdir, sources, only=None):
    manifest = []
    figs = sorted(os.listdir(sources))
    for i, fig in enumerate(figs, 1):
        stem, ext = os.path.splitext(fig)
        if ext != ".cld":
            continue
        src = os.path.join(sources, fig)
        if only and stem not in only:
            continue
        outdir = os.path.join(legdir, stem)
        t0 = time.time()
        rc = run_figure(src, outdir)
        rec = {"figure": stem, "sha": {}, **features(outdir, rc)}
        for art in ARTIFACTS:
            p = os.path.join(outdir, art)
            rec["sha"][art] = sha(p) if os.path.exists(p) else None
        rec["seconds"] = round(time.time() - t0, 1)
        manifest.append(rec)
        print(f"[{i:2d}] {stem:34s} grade={rec.get('grade')} "
              f"rc={rc} {rec['seconds']}s", flush=True)
    return manifest


def compare(manifest, basedir, base_manifest):
    """Per-figure byte drift vs a stored leg + quality non-regression."""
    base = {r["figure"]: r for r in base_manifest}
    drifts = []
    for rec in manifest:
        b = base.get(rec["figure"])
        if b is None:
            drifts.append((rec["figure"], "NEW", "", ""))
            continue
        byte_drift = [a for a in ARTIFACTS
                      if rec["sha"].get(a) != b["sha"].get(a)]
        g0, g1 = grade_rank(b.get("grade")), grade_rank(rec.get("grade"))
        qdrop = g1 < g0
        c0 = b.get("crossings"); c1 = rec.get("crossings")
        xup = (c1 or 0) > (c0 or 0)
        if byte_drift or qdrop or xup:
            drifts.append((rec["figure"],
                           ",".join(byte_drift) or "bytes-equal",
                           f"grade {b.get('grade')}->{rec.get('grade')}",
                           f"cross {c0}->{c1}" + (" UP" if xup else "")))
    return drifts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--legs", type=int, default=2)
    ap.add_argument("--only")
    ap.add_argument("--baseline")
    ap.add_argument("--sources", default=DEFAULT_SOURCES)
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    head = git_head()
    print(f"sweep43 doublerun | engine HEAD={head} | sources={a.sources}",
          flush=True)

    manifests = []
    for leg in range(1, a.legs + 1):
        legdir = os.path.join(a.out, f"leg{leg}")
        print(f"=== leg{leg} ===", flush=True)
        m = deliver_all(legdir, a.sources, only)
        json.dump({"head": head, "records": m},
                  open(os.path.join(a.out, f"manifest-leg{leg}.json"), "w",
                       encoding="utf-8"), ensure_ascii=False, indent=1)
        manifests.append(m)

    rc = 0
    if a.legs >= 2:
        det_bad = []
        for r1, r2 in zip(manifests[0], manifests[1]):
            diff = [art for art in ARTIFACTS
                    if r1["sha"].get(art) != r2["sha"].get(art)]
            if diff:
                det_bad.append((r1["figure"], diff))
        if det_bad:
            print(f"DETERMINISM VIOLATIONS: {len(det_bad)}", flush=True)
            for f, d in det_bad:
                print(f"  {f}: {d}", flush=True)
            rc = 1
        else:
            print(f"DETERMINISM OK: {len(manifests[0])} figures byte-identical "
                  f"across 2 legs", flush=True)

    if a.baseline:
        bp = os.path.join(a.baseline, "manifest-leg1.json")
        base = json.load(open(bp, encoding="utf-8"))["records"]
        drifts = compare(manifests[0], a.baseline, base)
        print(f"DRIFT vs baseline ({a.baseline}): {len(drifts)} figures",
              flush=True)
        for f, arts, g, x in drifts:
            print(f"  {f}: artifacts[{arts}] {g} {x}", flush=True)
        json.dump([{"figure": f, "artifacts": arts, "grade": g, "cross": x}
                   for f, arts, g, x in drifts],
                  open(os.path.join(a.out, "drift-vs-baseline.json"), "w",
                       encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.exit(rc)


if __name__ == "__main__":
    main()
