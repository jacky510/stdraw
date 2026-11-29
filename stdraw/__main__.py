# -*- coding: utf-8 -*-
"""CLI: python -m stdraw layout <input.cld|input.json> [options]

Outputs (--outdir, default ./stdraw-out):
  graph.json          graph model (DSL->JSON normalization)
  layout.json         2D layout (delivered coordinates, all integers)
  geometry_report.json  11-check geometry self-report (CI gate form)
  certificate.json    five-metric + placement metrics + honest grading certificate
  loops_audit.json    loop semantics audit (lint)
  demo-2d.html        standalone rendering page (certificate embedded)
"""
import argparse
import json
import os
import sys
import traceback

from . import __version__
from .model import Graph
from .dsl import parse, dumps, DSLParseError
from .recipes import run as recipes_run
from .check import geometry_report_to_file
from .loops import loops_audit
from .limits import MAX_LAYOUT_NODES, HARD_CEILING_NODES, size_refusal
from .hints import apply_hints, has_hints
from .render import render_html, line_kind_summary
from .themes import DEFAULT_STATIC_THEME, THEMES
from .delivery import stamp_cli_deliverable


def load_graph(path: str) -> Graph:
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            return Graph.from_dict(json.load(f))
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return parse(text)


def load_manual_layout(path: str) -> dict:
    """Manual layout JSON -> the manual argument of layout().

    Accepts a full layout.json or the demo-2d.html "Export layout" subset
    ({nodes: {id: {x,y}|[x,y]}, viewBox}). source records the file name for
    meta provenance.
    Optionally edges: [{a, b, waypoints: [[x,y],...], anchors: {src, dst}}] —
    waypoints manually anchored by the user on demo-2d bend handles and
    explicitly designated standard anchors (endpoint drag / anchor click,
    viewer userAnchored semantics); --from-layout recomputes them under the
    same caliber (anchors land exactly on anchors.py coordinates and join
    the frozen set; the certificate records the anchor source honestly).
    """
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    if "nodes" not in raw:
        raise ValueError(f"{path}: manual layout is missing nodes (node id -> x,y)")
    return {"nodes": raw["nodes"], "viewBox": raw.get("viewBox"),
            "edges": raw.get("edges"),
            "source": os.path.basename(path)}


def _write_parse_error(a, err: DSLParseError):
    """Input-surface failure -> structured artifact instead of a stack trace.

    Presentation layer only: the library still raises (Python callers need the
    exception); the CLI turns it into ``parse_error.json`` + exit 2.
    Exit 3 stays the size refusal (`refusal.json`), 1 a layout that ran but
    failed its geometry gate.  ``STDRAW_DEBUG=1`` re-adds the traceback.
    """
    os.makedirs(a.outdir, exist_ok=True)
    payload = err.to_dict()
    payload["input"] = os.path.basename(a.input)
    payload["exit_code"] = 2
    p = os.path.join(a.outdir, "parse_error.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    where = "" if payload["line"] is None else f" line {payload['line']}"
    summary = str(err).splitlines()[0].rstrip(": ")
    if err.detail and err.detail not in summary:
        summary += f" ({err.detail})"
    print(f"[input rejected] {err.kind}{where}: {summary} -> {p} "
          "(structured error; docs/agent-interface.md)", file=sys.stderr)
    if os.environ.get("STDRAW_DEBUG") == "1":
        traceback.print_exc()
    sys.exit(2)


def _load_graph_or_report(a) -> Graph:
    """load_graph() + the CLI error-presentation contract (no stack by default)."""
    try:
        return load_graph(a.input)
    except DSLParseError as e:
        _write_parse_error(a, e)
    except FileNotFoundError as e:
        _write_parse_error(a, DSLParseError(
            f"input file not found: {os.path.basename(str(e.filename or a.input))}",
            kind="io", detail="check the input path"))
    except OSError as e:
        _write_parse_error(a, DSLParseError(
            f"input cannot be read: {e}", kind="io",
            detail="check the path and its permissions"))
    except (ValueError, KeyError, TypeError) as e:
        # .json input that is not a graph model (json.JSONDecodeError is a ValueError)
        _write_parse_error(a, DSLParseError(
            f"input is not a usable graph model: {e}", kind="input",
            detail="expected a stdraw graph.json model or a .cld DSL file"))


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="stdraw",
        description="stdraw — planarity-aware systems-thinking diagram engine "
                    "(text DSL in, certified diagram out)",
        epilog=(
            "Examples:\n"
            "  stdraw layout examples/limits-to-growth.cld --outdir out\n"
            "  python -m stdraw layout examples/limits-to-growth.cld --outdir out --pitch 62\n"
            "Outputs (--outdir, default ./stdraw-out): graph.json / layout.json /\n"
            "geometry_report.json / certificate.json / loops_audit.json /\n"
            "demo-2d.html"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["layout"],
                    help="subcommand: layout = full layout pipeline")
    ap.add_argument("input", help="input .cld (DSL) or .json (graph model)")
    ap.add_argument("--outdir", default="stdraw-out")
    ap.add_argument("--recipe", default="auto",
                    choices=["auto", "candidate-v1"],
                    help="layout recipe: auto = auto-v2 (default, straight/arc lines + new hard gates); "
                         "candidate-v1 = candidate pool (M1: structure analyzer + template sources + orchestrator "
                         "+ three-tier selection, not-worse-than-auto guard). "
                         "(The retired ortho-v1 recipe entry was removed by owner ruling, 2026-11-24.)")
    ap.add_argument("--linestyle", default="straight", choices=["straight", "arc"],
                    help="auto recipe line style (default straight; arc = all-arc preference). "
                         "This is the REQUEST; the delivered line-kind facts are printed "
                         "as 'line kinds ...' and live in certificate metrics.line_kind_counts")
    ap.add_argument("--no-loop-labels", dest="loop_labels", action="store_false",
                    help="DEPRECATED, accepted as a no-op: the per-loop label layer "
                         "was replaced by the corner legend (layout.json "
                         "annotations.legend), so there is nothing left to suppress. "
                         "Kept only for command-line compatibility; the switch will be "
                         "removed in 0.11.0.")
    ap.set_defaults(loop_labels=True)
    ap.add_argument("--pitch", type=int, default=None,
                    help="DEPRECATED pixel parameter (removal planned): row pitch px "
                         "(default 56; raise it for small graphs to pass the clearance gate, "
                         "parameter is transparent). Prefer the DSL semantic hints "
                         "@main / @order / @pair — see docs/agent-interface.md")
    ap.add_argument("--allow-oversize", action="store_true",
                    help="VALIDATION-SWEEP ESCAPE ONLY (benchmarks/tools/sweep_tiers.py): "
                         "extend the CLI size limit from %d to the engine capability "
                         "ceiling %d nodes. Nothing beyond %d nodes is ever laid out "
                         "(n<=20 scope ruling); agent callers should keep the default "
                         "structured refusal" % (MAX_LAYOUT_NODES, HARD_CEILING_NODES,
                                                 HARD_CEILING_NODES))
    ap.add_argument("--value-pad", type=float, default=None, metavar="PX",
                    help="extra per-side padding px for the value (second) text line "
                         "(default: historical baseline; raise it when long ticker/price "
                         "value strings overflow the planned card width)")
    ap.add_argument("--column-order", default=None, metavar="V1,V2,...",
                    help="DEPRECATED pixel parameter (removal planned; prefer @order): "
                         "v0.7.11 deterministic constraint (comb layouts): explicit "
                         "source-column internal order, top->bottom, as a hard "
                         "constraint (components keep their internal DFS order)")
    ap.add_argument("--hub-side", default=None, metavar="NODE=left|right,...",
                    help="DEPRECATED pixel parameter (removal planned): "
                         "v0.7.11 deterministic constraint (comb layouts): explicit "
                         "hub side assignment, e.g. wdc=left,stx=right")
    ap.add_argument("--name", default="", help="graph name (default: the DSL graph name)")
    ap.add_argument("--theme", default=DEFAULT_STATIC_THEME, choices=sorted(THEMES),
                    help="2D demo HTML theme (default: light = the current production face)")
    ap.add_argument("--exact", action="store_true",
                    help="WS2 exact crossing-number layer: B&B squeeze computes cr(G) and writes the "
                         "certificate exactness block (proven_optimal/gap; requires the optional "
                         "ortools dependency; honestly degraded when not installed)")
    ap.add_argument("--no-exact", dest="no_exact", action="store_true",
                    help="D4 fallback (owner scope ruling, engine range n<=20; docs/adr/ADR-0013): opt OUT "
                         "of the L1-default exact layer.  L1 planarized drawings then keep the "
                         "witness-marked drawing but stay honestly 'uncertified' "
                         "(three_account_consistent cannot pass without the oracle cr UB).")
    ap.add_argument("--mirror-symmetry", action="store_true",
                    help="anchors-as-prior S2: deterministic mirror-symmetry post-pass at the end "
                         "of stage 2 (left-right mirror edge pairs rewritten as exact geometric "
                         "mirrors x'=2c-x, hard-gate re-run with fail-loud exceptions). DEFAULT "
                         "OFF -- the flag off output is byte-identical to history")
    ap.add_argument("--axis-rail", action="store_true",
                    help="table 1.2 rail: draw a mutual pair that sits on the "
                         "figure's axis as two parallel straight lines instead "
                         "of a lens ring (off by default: visible style change "
                         "on the archetype figures)")
    ap.add_argument("--from-layout", default=None, metavar="MANUAL_JSON",
                    help="manual layout JSON (the demo-2d.html \"Export layout\" product or a "
                         "layout.json subset: node id->x,y + viewBox). Runs the same routing + "
                         "certificate pipeline on manual coordinates; hard-gate caliber unchanged, "
                         "graded honestly")
    ap.add_argument("--interactive", action="store_true",
                    help="opt-in: ship demo-2d.html with the drag touch-up layer "
                         "(toolbar + live re-routing + waypoint handles + export). "
                         "Default output is the static page (SVG + certificate only); "
                         "layout.json / certificate.json honestly declare the delivery "
                         "face either way")
    return ap


def _prepare_graph(a):
    """Load + validate + hints + size refusal + deprecation warnings.

    Returns (g, name, deprecated_used). Exits the process on a malformed input
    (2, structured parse_error.json) or a structured size refusal (3).
    """
    g = _load_graph_or_report(a)
    os.makedirs(a.outdir, exist_ok=True)
    name = a.name or g.name or os.path.splitext(os.path.basename(a.input))[0]
    problems = g.validate()
    if problems:
        _write_parse_error(a, DSLParseError(
            "graph model structural validation failed:\n  " + "\n  ".join(problems),
            kind="structure", detail=problems[0],
            problems=[{"line": None, "reason": p} for p in problems]))

    # T14: apply the semantic hints (@order reading order) — BEFORE the loop
    # audit and the graph.json write, so every delivered artifact follows the
    # declared reading sequence. Idempotent; hints-free graphs unchanged.
    if has_hints(g):
        g, _hint_applied = apply_hints(g)

    # T15: explicit size limit — refuse BEFORE any layout attempt (a
    # structured refusal instead of a costly run that ends in an honest but
    # late "uncertified"). --allow-oversize extends the service limit to the
    # engine capability ceiling for the validation sweeps; nothing beyond
    # the ceiling is ever laid out.
    limit = HARD_CEILING_NODES if a.allow_oversize else MAX_LAYOUT_NODES
    if len(g.nodes) > limit:
        refusal = size_refusal(g, limit=limit)
        rp = os.path.join(a.outdir, "refusal.json")
        with open(rp, "w", encoding="utf-8") as f:
            json.dump(refusal, f, ensure_ascii=False, indent=1)
        print(json.dumps(refusal, ensure_ascii=False, indent=1))
        print(f"[refused] {len(g.nodes)} nodes exceed the "
              f"{'capability ceiling' if a.allow_oversize else 'size limit'} "
              f"({limit}): structured refusal -> {rp} (split the graph by "
              "loops; see docs/agent-interface.md)", file=sys.stderr)
        sys.exit(3)

    # T14: deprecation warnings for the pixel-level parameters (kept working
    # this card; physical removal is the P3 subtraction card)
    _deprecated_used = []
    if a.pitch:
        _deprecated_used.append("--pitch")
    if a.column_order:
        _deprecated_used.append("--column-order")
    if a.hub_side:
        _deprecated_used.append("--hub-side")
    if _deprecated_used:
        print("[deprecated] " + ", ".join(_deprecated_used)
              + ": pixel-level parameter(s), kept working but scheduled for "
              "removal — prefer the DSL semantic hints @main / @order / @pair "
              "(docs/agent-interface.md)", file=sys.stderr)
    return g, name, _deprecated_used


def _build_config(a):
    """CLI flags -> AutoConfig (verbatim flag surface)."""
    from .layout_auto import AutoConfig
    cfg = AutoConfig()
    if a.pitch:
        cfg.pitch = a.pitch
    if a.value_pad is not None:
        cfg.value_pad_extra = a.value_pad
    if a.column_order:
        cfg.column_order = [v.strip() for v in a.column_order.split(",") if v.strip()]
    if a.hub_side:
        cfg.hub_side = {}
        for _part in a.hub_side.split(","):
            if "=" in _part:
                _k, _v = _part.split("=", 1)
                _v = _v.strip().lower()
                if _v in ("left", "right"):
                    cfg.hub_side[_k.strip()] = _v
    if getattr(a, "mirror_symmetry", False):
        cfg.mirror_symmetry = True
    if getattr(a, "axis_rail", False):
        cfg.axis_rail = True
    return cfg


def _run_layout_request(a, g, cfg):
    """Dispatch the layout request: manual replay / candidate-v1 / auto-v2."""
    if a.from_layout:
        # Manual layout: same routing + certificate pipeline; hard-gate
        # caliber unchanged, graded honestly
        from .layout_auto import layout as _auto_layout_fn
        try:
            _manual = load_manual_layout(a.from_layout)
            v4 = _auto_layout_fn(g, cfg, a.linestyle, manual=_manual)
        except ValueError as e:
            print(f"manual layout unusable: {e}", file=sys.stderr)
            sys.exit(2)
    elif a.recipe == "candidate-v1":
        v4 = recipes_run("candidate-v1", g, cfg, a.linestyle)
    else:
        v4 = recipes_run("auto-v2", g, cfg, a.linestyle)
    return v4


def _resolve_exactness(a, v4, g):
    """Exact-layer resolution (D4: L1 defaults to --exact, --no-exact opts
    out) + the exact/planarized progress prints. Returns the exactness block
    or None."""
    exactness = None
    # D4 (docs/adr/ADR-0012): L1 planarized drawings default to
    # --exact (oracle cr UB participates in the three-account
    # check).  D4 fallback (owner scope ruling, docs/adr/ADR-0013, engine
    # range n<=20): --no-exact opts out; the certificate then stays
    # honestly 'uncertified' (three_account_consistent cannot pass
    # without the oracle cr UB).  Solve times over budget ->
    # report, never self-downgrade.
    _plz_meta = v4["meta"].get("planarization") or {}
    if (a.exact or _plz_meta.get("mode") == "L1") and not a.no_exact:
        # reuse the pipeline's oracle run (same computation; avoids a
        # duplicate B&B solve; falls back to a fresh run for direct
        # --exact on L0 drawings)
        exactness = _plz_meta.get("exactness")
        if exactness is None:
            from .crossing_exact import crossing_exact
            exactness = crossing_exact(g)
        print(f"      [exact] cr={exactness['crossing_number']} "
              f"proven_optimal={exactness['proven_optimal']} "
              f"lb={exactness['lb']} gap={exactness['gap']} "
              f"coverage={exactness['coverage']}")
    if _plz_meta.get("mode") == "L1":
        print(f"      [planarized] mode=L1 CAP={_plz_meta.get('cap')} "
              f"witnesses={_plz_meta.get('witness_count')} "
              f"(crossed-certified caliber, "
              "docs/planarization-degrade-contract.md)")
    return exactness


def _report_internal(exc):
    """Last-resort presentation: an unexpected failure, still no stack by default."""
    print(json.dumps({"error": True, "kind": "internal",
                      "reason": f"{type(exc).__name__}: {exc}",
                      "hint": "internal failure, not an input problem — "
                              "re-run with STDRAW_DEBUG=1 for the traceback"},
                     ensure_ascii=False, indent=1), file=sys.stderr)
    if os.environ.get("STDRAW_DEBUG") == "1":
        traceback.print_exc()


def _measure_hint_status(a, delivered, cfg, delivered_loop_ids=None):
    """Per-hint delivered status: ablation on the DELIVERED artifacts.

    The pristine graph (hints as declared, loops in their declared order)
    comes from a fresh parse of the input — @order has already reordered the
    pipeline graph, and ablating against that state would make the "without
    @order" run a no-op. Each ablated delivery is a full run of the same
    recipe: one extra layout run per declared hint, paid only by hinted
    graphs. Progress lines printed by the ablated runs are swallowed so the
    CLI transcript still describes the single delivered run.

    delivered_loop_ids: the ``loops[].id`` sequence of the loops_audit.json
    this run shipped — @order's delivered observable. The ablated side is
    re-derived with the same apply_hints -> loops_audit recipe
    (``hints.delivered_loop_order``).
    """
    import contextlib
    import io
    from .hints import delivered_loop_order, measure_status

    pristine = load_graph(a.input)

    def run(g2):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            return _run_layout_request(a, g2, cfg)

    return measure_status(pristine, delivered, run,
                          delivered_loop_ids=delivered_loop_ids,
                          loop_order_of=delivered_loop_order)


def _hint_status_line(status: dict) -> str:
    """One-line CLI transcript of the measured per-hint statuses."""

    def st(rec):
        reason = rec.get("reason")
        return rec["status"] + (" (%s)" % reason if reason else "")

    parts = ["@main %s %s" % (rec["loop"], st(rec))
             for rec in (status.get("main") or [])]
    if status.get("order"):
        rec = status["order"]
        parts.append("@order %s %s" % (",".join(rec.get("ids") or []), st(rec)))
    for rec in (status.get("pairs") or []):
        parts.append("@pair %s %s" % (",".join(rec["pair"]), st(rec)))
    runs = (status.get("measurement") or {}).get("ablation_runs", 0)
    return ("; ".join(parts)
            + " — measured by ablation on the delivered artifacts "
              "(%d extra run(s))" % runs)


def main(argv=None):
    a = _build_arg_parser().parse_args(argv)
    try:
        return _run_pipeline(a)
    except SystemExit:
        raise
    except Exception as e:      # the CLI owns the last-resort presentation
        _report_internal(e)
        return 1


def _run_pipeline(a):
    g, name, _deprecated_used = _prepare_graph(a)

    def w(fn, obj):
        p = os.path.join(a.outdir, fn)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        return p

    # Graph model + normalized DSL text
    p = w("graph.json", g.to_dict())
    with open(os.path.join(a.outdir, "graph.cld"), "w", encoding="utf-8") as f:
        f.write(dumps(g))
    print(f"[1/5] graph model OK: {len(g.nodes)} nodes / {len(g.edges)} edges / "
          f"{len(g.loops)} declared loops -> {p}")

    # Loop semantics audit (lint)
    lr = loops_audit(g)
    p = w("loops_audit.json", lr)
    print(f"[2/5] loop audit: declared {lr['summary']['declared']}, closed "
          f"{lr['summary']['closed']}, independently enumerated {lr['summary']['enumerated']}, "
          f"problems {lr['summary']['problems']} -> {p}")
    for pr in lr["problems"]:
        print("   lint:", pr)
    for _rh in lr.get("repair_hints") or []:
        print("   hint:", _rh["problem"], "->", _rh["fix"])

    # 2D layout
    from .metrics import certificate_auto, scene_from_auto
    cfg = _build_config(a)
    v4 = _run_layout_request(a, g, cfg)
    labels = {n.id: n.label for n in g.nodes}
    values = {n.id: n.value for n in g.nodes if n.value}
    # Full CLI deliverable (demo-2d.html + certificate.json) is produced
    # below: the layout.json that ships with it is re-stamped as the CLI
    # deliverable (delivery="stdraw-cli", no warning) per the delivery
    # contract; `interactive` is true only when --interactive opted in.
    v4 = stamp_cli_deliverable(v4, interactive=a.interactive)
    # T14 delivered-status measurement: one ablation run per declared hint,
    # diffed against the delivered artifacts -- node centers + route points,
    # and for @order the loops_audit.json loops[].id sequence (hinted graphs
    # only).  The certificate carries the result; a hints-free graph pays
    # nothing and keeps its bytes.
    hint_status = (_measure_hint_status(
                       a, v4, cfg,
                       delivered_loop_ids=[lp["id"] for lp in lr["loops"]])
                   if has_hints(g) else None)
    p = w("layout.json", v4)
    meta = v4["meta"]
    print(f"[3/5] 2D layout (auto-v2, engine={meta['position_engine']}, "
          f"line kinds {line_kind_summary(v4)}): {v4['viewBox'][2]}x{v4['viewBox'][3]}, "
          f"{meta['rows']} rows -> {p}")
    if hint_status:
        print("      [hints] " + _hint_status_line(hint_status))
    rc = geometry_report_to_file(
        v4, os.path.join(a.outdir, "geometry_report.json"))
    exactness = _resolve_exactness(a, v4, g)
    cert = certificate_auto(scene_from_auto(v4), graph_name=name, layer="2D",
                            graph=g, exactness=exactness,
                            interactive="yes" if a.interactive else "no",
                            drag_layer="yes" if a.interactive else "no",
                            deliverable=True,
                            hint_status=hint_status,
                            notes=(["deprecated pixel parameter(s) used: "
                                    + ", ".join(_deprecated_used)
                                    + " — prefer the DSL semantic hints "
                                      "@main / @order / @pair (removal planned)"]
                                   if _deprecated_used else None))
    p = w("certificate.json", cert)
    m = cert["metrics"]
    print(f"[4/5] certificate: crossings {m['crossings']} / box press {m['box_press_1px']} / "
          f"edge-box clearance {m['edge_box_min_clear']} / anchor violations {m['anchor_violations']} / "
          f"gap {m['min_card_gap']} / CV {m['spacing_cv']} -> "
          f"grade [{cert['grade']}] -> {p}")
    hp = os.path.join(a.outdir, "demo-2d.html")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(render_html(v4, name, cert, lr, labels, values, a.theme,
                            interactive=a.interactive))
    print(f"      demo -> {hp} (theme {a.theme}"
          + ("" if a.interactive else ", static (opt in with --interactive)") + ")")
    if rc:
        sys.exit(1)

    print("[5/5] done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
