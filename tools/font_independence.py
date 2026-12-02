#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Font-independence shutter: with-font vs forced-fontless renders must be
byte-identical.

Why this exists
    The delivered bytes of a layout must not depend on which font files the
    generating machine happens to have.  The engine's contract is that every
    drawn container whose bytes could vary is sized from analytic or frozen
    calibrations (textmetrics.analytic_width / the frozen advance table), so
    a render on a machine with the measuring font installed produces exactly
    the same bytes as a fontless checkout.  Twice this contract was nearly
    broken by a live font read (loop-label pill width, 2026-11-25; card
    widths for wide Latin tickers on the two known font-dependent examples),
    and the check that caught it each time was a throwaway probe in a card
    workspace.  This tool is that probe, solidified: same caliber, permanent
    home, CI phase.

Caliber (matches the acceptance probes that used it)
    Corpus: the golden archetype set (tests/golden/*.cld, same per-graph CLI
    args as tests/golden_gate.py via PER_GRAPH_CLI_ARGS), or an explicit
    --corpus list (used by the negative control, which renders the two known
    font-dependent examples and must go RED).
    Leg A (with font): the plain CLI pipeline, exactly as golden_gate runs it.
    Leg B (fontless): the same CLI pipeline in a child process whose
    stdraw.textmetrics._load_font is replaced by "always None" BEFORE stdraw
    is used, so every width falls to the analytic / frozen-table path no
    matter what fonts exist on the machine.
    Comparison: LF-folded sha256 (autocrlf check-outs differ by EOL only;
    same folding as golden_gate.sha256_file_lf) of each delivered product:
    layout.json, certificate.json, geometry_report.json, loops_audit.json,
    demo-2d.html.
    Verdict: any leg exit != 0, any missing product, or any byte drift is a
    FAIL (exit 1).  --report-only downgrades the verdict to a recorded FAIL
    with exit 0 -- that switch IS the "criterion off" lever of the negative
    control (red with the teeth engaged, green with them removed proves the
    red came from the byte comparison and not from a crash).

Usage:
    python tools/font_independence.py [--outdir DIR] [--report-only]
                                      [--corpus CLD CLD ...]

Exit codes: 0 = green, 1 = red (or infra failure), 2 = usage error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

PRODUCTS = ("layout.json", "certificate.json", "geometry_report.json",
            "loops_audit.json", "demo-2d.html")


def sha256_file_lf(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def golden_corpus():
    """The golden archetype set, same source of truth as the golden gate."""
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    try:
        import golden_gate  # noqa: WPS433
    finally:
        sys.path.pop(0)
    return golden_gate.golden_clds(), golden_gate.PER_GRAPH_CLI_ARGS


def run_with_font(cld, outdir, extra):
    """Leg A: the plain CLI pipeline (golden_gate.run_graph, same caliber)."""
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    try:
        import golden_gate  # noqa: WPS433
    finally:
        sys.path.pop(0)
    return golden_gate.run_graph(cld, outdir)


def run_fontless(cld, outdir, extra):
    """Leg B: self-invocation with the fontless child switch."""
    cmd = [sys.executable, os.path.abspath(__file__), "--child-no-font",
           cld, outdir] + list(extra)
    t0 = __import__("time").time()
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p, __import__("time").time() - t0


def child_no_font(cld, outdir, extra):
    """The fontless leg's real body: neutralize the font layer, run the CLI.

    Same-tree pin first (the worktree/editable layout must not silently
    resolve to a different stdraw), then the patch, then the pipeline.
    """
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    import stdraw.textmetrics as tm  # noqa: WPS433

    tm._load_font = lambda px: None  # noqa: SLF001 - the shutter's whole point
    tm._cache.clear()
    from stdraw.__main__ import main  # noqa: WPS433
    sys.exit(main(["layout", cld, "--outdir", outdir] + list(extra)))


def measure(cld, outdir, extra):
    """Render both legs for one graph and diff the products."""
    name = os.path.splitext(os.path.basename(cld))[0]
    od_a = os.path.join(outdir, "with-font", name)
    od_b = os.path.join(outdir, "fontless", name)
    ra, _ = run_with_font(cld, od_a, extra)
    rb, _ = run_fontless(cld, od_b, extra)
    rec = {"graph": name, "cld": os.path.relpath(cld, ROOT),
           "rc_with_font": ra.returncode, "rc_fontless": rb.returncode,
           "products": {}, "drift": []}
    if ra.returncode != 0:
        rec["drift"].append("with-font leg exited %d" % ra.returncode)
    if rb.returncode != 0:
        rec["drift"].append("fontless leg exited %d :: %s"
                            % (rb.returncode, (rb.stderr or "")[-300:]))
    for fn in PRODUCTS:
        pa, pb = os.path.join(od_a, fn), os.path.join(od_b, fn)
        if not os.path.exists(pa):
            rec["drift"].append("missing product on with-font leg: " + fn)
            continue
        if not os.path.exists(pb):
            rec["drift"].append("missing product on fontless leg: " + fn)
            continue
        sa, sb = sha256_file_lf(pa), sha256_file_lf(pb)
        rec["products"][fn] = {"with_font": sa, "fontless": sb,
                               "match": sa == sb}
        if sa != sb:
            rec["drift"].append("byte drift: %s (%s vs %s)" % (fn, sa, sb))
    rec["ok"] = not rec["drift"]
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--outdir", default=os.path.join(
        os.environ.get("TMPDIR") or os.path.expanduser("~/AppData/Local/Temp"),
        "font-independence"))
    ap.add_argument("--report-only", action="store_true",
                    help="record FAILs in the report but exit 0 (the "
                         "negative control's criterion-off lever)")
    ap.add_argument("--corpus", nargs="+", metavar="CLD", default=None,
                    help="explicit .cld list (default: the golden set)")
    ap.add_argument("--child-no-font", nargs=argparse.REMAINDER, default=None,
                    help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    if args.child_no_font is not None:
        cld, outdir = args.child_no_font[0], args.child_no_font[1]
        child_no_font(cld, outdir, args.child_no_font[2:])

    os.makedirs(args.outdir, exist_ok=True)
    if args.corpus:
        clds = [os.path.abspath(p) for p in args.corpus]
        extra_by_name = {}
    else:
        clds, per_graph = golden_corpus()
        extra_by_name = {os.path.splitext(os.path.basename(p))[0]: per_graph.get(
            os.path.splitext(os.path.basename(p))[0], []) for p in clds}

    records = []
    for cld in clds:
        name = os.path.splitext(os.path.basename(cld))[0]
        rec = measure(cld, args.outdir, extra_by_name.get(name, []))
        records.append(rec)
        print("%-44s %s%s" % (
            name, "OK" if rec["ok"] else "DRIFT",
            "" if rec["ok"] else " :: " + "; ".join(rec["drift"])[:400]))

    bad = [r for r in records if not r["ok"]]
    report = {
        "mode": "report-only" if args.report_only else "gate",
        "caliber": "with-font vs forced-fontless renders, LF-folded sha256 "
                   "of %s" % ", ".join(PRODUCTS),
        "graphs": len(records),
        "fail_graphs": len(bad),
        "failures": [r["graph"] for r in bad],
        "records": records,
    }
    jpath = os.path.join(args.outdir, "font_independence.json")
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote", jpath)
    verdict = "FAIL" if bad else "PASS"
    print("FONT-INDEPENDENCE %s: %d/%d graphs clean%s"
          % (verdict, len(records) - len(bad), len(records),
             " (report-only: not failing the process)" if bad and args.report_only else ""))
    if bad and not args.report_only:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
