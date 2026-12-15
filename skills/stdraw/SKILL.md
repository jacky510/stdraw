---
name: stdraw
description: Draw causal-loop (CLD) diagrams from .cld DSL with honest quality certificates via the stdraw CLI.
license: MIT
---

# stdraw — system-thinking diagram engine

Text DSL in → diagram with a quality certificate out. Use this skill whenever a
task involves drawing, auditing, or certifying causal-loop / system-thinking
diagrams (CLD). Full reference: the repo's `AGENTS.md`; DSL grammar:
`docs/dsl-spec-v0.1.md`.

## When to Use

- User asks to draw a causal-loop diagram / system map / feedback structure and
  wants a verifiable result (quality certificate), not just a picture.
- User asks to audit declared feedback loops (unclosed loops, wrong R/B polarity).
- User asks "can this diagram be zero-crossing?" — stdraw answers with an honest
  grade instead of a guess.
- Don't use for: generic graph prettification with no CLD semantics; hand-drawn
  mockups where honesty grading is not wanted.

## Prerequisites

```bash
pip install stdraw        # or inside the repo: pip install -e .
```

## How to Run

```bash
# Layout + certificate + loops audit + demo HTML (auto-v2 recipe, straight/arc lines; 2D only)
stdraw layout model.cld --outdir out --pitch 62
# Arc-prefixed lines (auto recipe)
stdraw layout model.cld --outdir out --linestyle arc
# Deprecated no-op (accepted for compatibility, removed in 0.11.0): the
# per-loop label layer was replaced by the corner legend
stdraw layout model.cld --outdir out --no-loop-labels
# Exact crossing-number layer (proven-optimal cr(G), needs stdraw[solver])
stdraw layout model.cld --outdir out --exact
# Optional positioning refinement (better uniformity on dense graphs)
pip install "stdraw[solver]"
```

## Quick Reference

- Input: `.cld` DSL — `var id "label"` / `a -> + b @loops R1` /
  `loop R1 "label" "R" [a, b, c]` / `a -> + b @delay` (delay mark) /
  `a -> + b @bow 0.35` (arc curvature request, sag/chord — user override,
  docs/adr/ADR-0021). JSON graph model also accepted.
- Outputs in `--outdir`: `certificate.json` (grade + metrics),
  `geometry_report.json` (checks; CLI exits 1 on fail),
  `loops_audit.json` (semantic lint), `demo-2d.html`,
  `layout.json`.
- Default recipe `auto-v2` enforces hard gates: box-over-line = 0 (any angle,
  1px margin), edge-to-box clearance >= 16px, smooth border anchors, and
  mode-aware arrangement regularity (bowtie-vertex / spine-wing / vertical-column /
  ring / mirror-symmetric / lens-chain / layered auto-selected by structure with trial gates; crossings and row
  alignment are reported soft targets since v0.6.0).
- Loop-reading aids (default on): the edge polarities are named by a **corner
  legend** - two entries only, each a 22px line sample in the theme's polarity
  ink (`loop_r` / `loop_b`, historical aliases carrying the same hex as
  `edge_pos` / `edge_neg`) plus its name; the wording follows the drawing's
  language (Chinese wording for a CJK drawing, `Positive link (+)` /
  `Negative link (−)` otherwise). The colour states each edge's own sign
  (ADR-0005), not a loop type: the drawing carries no per-loop numbering, so
  a loop's type is read from its loop arcs and the number of negative edges
  it contains. The legend is placed in the first canvas
  corner that fits (TL, TR, BL, BR) keeping >= 8px from every card, line and
  annotation and >= 12px inside the viewBox, recorded in `layout.json`
  `annotations.legend` (corner/x/y/w/h/lang) so `--from-layout` and the
  demo's drag replay reproduce it; it is hard-gated as `legend_clear`
  (the retired `loop_labels_clear` slot stays in the certificate as an
  explicit `N/A` with the note `annotation layer replaced by legend`).
  Loop-member edges (loops of >= 3 nodes) — and every interior edge —
  default to a STRAIGHT line (owner rulings 2026-11-30 / 2026-12-06);
  arcs survive only on the perimeter / main-ring outline, on a mutual
  pair's readable double arc, or when a straight line is unreachable,
  each with a measured reason in `certificate.json` ->
  `loop_arcs.fallbacks` and the mutual-pair form ledger
  (`metrics.mutual_pairs_*`: straight-rail / lens-double-arc /
  forced-arc); `@delay` edges
  carry a double-tick delay mark, hard-gated as `delay_marks_clear` (always
  measured). That default is the LOWEST row of the joint anchor+style table
  (docs/edge-placement-rules-v1.md section 21): a hard gate, an axis edge, a
  dense hub spoke, a same-box group (I2) or a mutual pair all outrank it, so
  "loop member" alone never forces a shape. `--no-loop-labels` is a deprecated
  no-op (kept for CLI compatibility, removed in 0.11.0). Note: the certificate
  field `line_style` (and the CLI `--linestyle` argument) is the REQUEST, not
  the delivered drawing - the delivered line-kind facts are
  `metrics.line_kind_counts` (also printed as "line kinds ..." in the demo
  headline and the CLI summary).

  Two things bite when testing line shapes: (1) the gates measure the
  DELIVERED point list, so an arc fixture must carry the sampled polyline
  (`routing.quad_points`), never just `ctrl` - a ctrl-only fixture looks clean
  and proves nothing; (2) `Router.N` holds box centres + half sizes
  `(cx, cy, hw, hh)`, and the axis rule compares an endpoint against the axis
  x within 0.5px, so a wrap-around arm that merely joins two column boxes is
  NOT an axis edge.

## Certificate Reading Rules (honest grading — pass through verbatim)

| `grade` | Meaning | What you may tell the user |
|---|---|---|
| `best` | hard gates all pass + 0 crossings | "hard gates pass, zero crossings" (auto-v2: crossings are minimized, not theorem-guaranteed) |
| `uncertified` | everything else — honestly ungraded | **never** dress this up as success |

Iron rule: stdraw never claims arbitrary graphs are 0-crossing. Relay grades as-is.

Caliber rule: read `certificate.json.caliber` before interpreting `grade` —
auto-v2 (`v2-hardgates`) emits only `best` / `uncertified`; `second` existed only in the
v1-legacy caliber, which was retired outright together with the ortho recipe's external
entry (owner ruling, 2026-11-24; D0 still bans vertical-orthogonal pages as
deliverables). Single source:
[docs/grading-contract.md](docs/grading-contract.md).

## Integrating Into an Existing Web App

**Do**

- Deliver `demo-2d.html` — it *is* the deliverable (embedded certificate;
  add `--interactive` to ship the drag touch-up layer). Embed it, e.g.
  `<iframe src="demo-2d.html">`.
- Persist manual touch-ups: render with `--interactive`, "Export layout"
  in `demo-2d.html` writes a
  layout JSON; re-run `stdraw layout model.cld --from-layout <that.json>`
  to re-route and re-grade on the same coordinates.
- Gate embedded deliverables on the certificate's delivery face: when the
  page must carry the touch-up layer (rendered with `--interactive`),
  `certificate.json` must carry `"interactive": "yes"` and
  `"drag_layer": "yes"` (the default static page stamps `"no"`).

**Don't**

- Don't bake a static SVG from `layout.json` coordinates: you lose live
  drag re-routing, waypoint handles, the export->recompute loop and the
  certificate. `layout.json` self-declares `"delivery":
  "coordinates-only"`, `"interactive": false` plus a warning — treat
  that as a stop sign, not noise to strip.
- Don't pass `suppress_delivery_warning=True` merely to silence the
  warning; use it only when you truly consume raw coordinates.

## Pitfalls

- Small graphs: pass `--pitch 62` to clear the min-gap gate.
- `loops_audit.json` `problems` must be 0 before trusting declared loops.
- Edge color is keyed to **each edge's own sign**, never to loop membership
  (light theme: `+` vermilion `#c2410c` / `-` drafting blue `#1e6fae`; dark
  theme `#ffb454` / `#6ec6ff`; single source `stdraw/themes.py`). Since 0.10.1
  the per-loop id pills are gone: a drawing with loops carries one corner
  legend naming the two inks (`Positive link (+)` / `Negative link (−)`;
  Chinese figures get the same two entries from `stdraw/legend.py`)
  and nothing else — do **not** read a warm line as "reinforcing loop":
  measured over the corpus, 43.8% of warm edges sit inside balancing loops.
  Manual touch-up loop: render with `--interactive`, drag nodes in
  `demo-2d.html`, export layout, re-run with `--from-layout` (waypoints
  included) - see AGENTS.md.
- All outputs are deterministic — safe to commit; re-runs diff clean.

## Release Procedure (version closure)

A version bump is **five places plus one gate** — miss one and CI goes red in
both `checks-units` and `checks-pytest` (`scripts/check_docs_consistency.py`
compares them all):

1. `pyproject.toml` `version`
2. `stdraw/__init__.py` `__version__`
3. `README.md` badge **and** the "current engine (vX.Y.Z)" sentence
4. `README_zh-CN.md` badge **and** the same sentence
5. `AGENTS.md` → `## Version` → `Current **X.Y.Z**` (protected file: owner
   approval required) + a bullet for the release

Then, because the certificate stamps `stdraw.__version__`:
`python -m stdraw layout examples/classic-cld-growth-and-burden.cld --name
classic-cld` and copy `certificate.json` over `demos/classic-certificate.json`
(the demo freshness gate pins it byte-for-byte; the two `debt-spiral` pages and
`classic-loops-audit.json` carry no version).

Run these three locally before pushing:
`python scripts/check_docs_consistency.py`,
`python tests/check_language_policy.py`,
`STDRAW_CI_PHASES=I python tests/ci_checks.py`.
Note the language gate treats `AGENTS.md` as an **English face**: describe
Chinese wording in English there, never paste literal CJK.
