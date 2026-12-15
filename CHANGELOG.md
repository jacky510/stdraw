# Changelog

Notable user-visible changes to **stdraw**. Entries before 0.8.0 are not
reproduced here; the engineering version history lives in
[AGENTS.md](AGENTS.md) ("Version" section) — pointer, not a copy.

## 0.11.0 (2026-12-14)

The line-type caliber closes end to end: an arc is delivered only when the
reader can see the reason for it on the figure. Drift registries #16-#27.

- **loop members and loop chords deliver straight** — the loop-direction
  default retires from the scoring layer: loop members rank straight (0
  penalty) ahead of arcs, and the opposite-side arc falls behind a clean
  straight line (`ARC_NEAR_PENALTY` 25 -> 35, registry #16). A terminal
  recheck at the routing exit converts a member arc whose final chord is
  gate-clean (`straightened_from="loop-member-recheck"`, registries
  #17/#19). The two owner rulings of 2026-12-02 land in the section 21
  table: the loop chord is a straight line (the old `sag/chord >= 10%` band
  was never a real gate — the ruling figure measured 8.7%) and mutual-pair
  parallel lines are a qualified form. The section 21 conformance meter
  (delivered form vs `edgestyle.decide()`) rises 87/93 (93.55%) -> 93/93,
  the last step with zero delivery change (registries #18-#20).

- **the mutual-pair rail fallback is the default delivered form, no switch**
  — two parallel straight lines at least 12px apart (`lens_form =
  "offset-pair"`), degraded to only when the ring was refused or breaks a
  hard gate (gates > rail > ring). The candidate version's flag/env are
  deleted, arrow tips follow the rail's own end, and a canonical own-press
  recheck keeps the drawn rail out of its own boxes (registry #21).

- **presentation quality: gate blind spots, uniform card widths,
  final-delivery repair** — the corner-hit meter shares the delivery caliper
  and every exemption is accounted (`metrics.anchor_exemptions`); the lens
  construction is restored with a deterministic claim steal-back; a corridor
  nudge + post-selection repair pass keeps the certificate honest
  (`meta.final_delivery_repair`); a claim-steal holder gets a terminal chord
  recheck; card widths are unified and the viewBox centers. The residual
  refine pass stays opt-in (`STDRAW_REFINE=1`) (registry #22). User bow
  authority lands with it: `@bow` / `edges[].bow` delivers the requested sag
  exactly — the `bow_delivered` gate re-measures the delivered polyline, and
  below the readable floor it reports degenerate-arc and costs the best
  grade, no silent clamp — and dragging an arc adjusts its bow (ADR-0021).

- **placement balances up** — ring families get a joint residual-balance
  pass: CV/isolation and the routed detour feed back into placement
  (ADR-0022); arrows sit at the segment midpoint everywhere, from one
  source; inner (loop-member) lines deliver straight via a 16-anchor chord
  search (registry #23). Mutual wedges get a joint parallel-chord re-anchor
  with certificate-caliber claim steal; comb hub-fans get corner-safe joint
  slot allocation; the wedge band (<= 1 degree) becomes hard gate 14
  (registry #24).

- **sub-readable nominal arcs are abolished (the unified form caliber,
  ADR-0023)** — a mutual pair delivers straight first (rail / offset pair);
  a lens double-arc or a forced arc is allowed only when no gate-clean
  straight exists, and its sag must clear the readable floor
  `max(6px, 10% of the chord)`. Near-aligned rows/columns snap to shared
  coordinates with a delivery-safe revert. Section 21 rows 1.1/1.2 carry
  the caliber in both languages (registry #25).

- **n<=10 aligns with the stdraw20 line (the generic-ring plain-key rescue
  ladder)** — generic ring residual candidates sort by the stdraw20 plain
  key and a zero-crossing inner candidate is adopted directly: 37/39 graphs
  stay byte-identical, the only two drifts are the rescued targets (i03:
  `lines_no_coincidence` fixed; i05: the ring adopted), zero grade
  regressions, and the classic 20 corpus stays byte-identical (registry
  #26).

- **the interactive layer grows** — the anchor vocabulary mirrors the full
  ADR-0018 g1..g7 ladder, 16 -> 36 ids per box (click-to-assign resolves
  nearest-within-tolerance, drag-release snaps on the same ladder, fan
  endpoints legalized; the golden set was re-blessed byte-identical). The
  style toggle becomes two-state: dblclick toggles straight <-> a real
  quadratic arc (the 4-state cycle retires), a bow drag registers a user
  curvature request (`bowReq`) that later re-routes translate, and an
  explicit user arc that fails a hard gate stays drawn exactly as requested
  with its measured defects surfaced live at an apex badge and the metrics
  bar.

- **tooling and gates** — the `--from-layout` manual-fallback report moves
  to stderr and echoes `user_anchors` (geometry byte-zero); the replay
  fidelity gauge is formalized (`tests/replay_fidelity.py`: `src/dst` keys,
  rc=2 on a bad key, translation-neutral node fidelity); the registry
  language gate is rewritten zh-first; the conformance floor and the
  font-independence shutter join CI as phase N (registry #27).

- **n>10 placement portfolio (stdraw20 P0 port)** — graphs above the
  10-node sweet spot get a candidate pool with a two-stage certificate:
  generation arms (incl. M1-A dense-breach) are scored by quick-score,
  finalists are re-routed and adopted only with strictly fewer visual
  crossings (the P2 hard constraint — a certificate-tuple win never
  trades a crossing rise for geometric gates); static/no-crash coverage
  covers n>20 without rendering, per the placement hard limit
  (validation tiers unchanged).

## 0.10.2 (2026-11-29)

- **an arc too flat to read is no longer delivered as a wobble** — the
  loop-direction default (0.10.0) makes a loop-member line prefer a
  loop-side arc, and on a short chord (two boxes one card-gap apart) the
  anchor-angle ladder flattened the bulge until the delivered sag was
  ~2.5px: neither a straight line nor a legible curve. The line-type ladder
  now treats that as an infeasible arc and, in order: delivers the **straight
  chord** when it clears the hard gates (press zero, edge-box clearance,
  anchor departure angle, no new crossings / coincidence / own-box
  intrusion); **raises the bulge** to the readable floor
  (`DEGENERATE_ARC_SAG` = 6px) on the same anchors when the chord does not
  clear; and keeps the compressed arc — recording
  `degenerate-arc blocked (sag=… < 6px)` in `certificate.json.loop_arcs` —
  when neither branch is gate-clean. A straightened route carries
  `straightened_from` + `straightened_sag`, a raised one `arc_raised_from` +
  `arc_raised_sag`. Mutual pairs (the lens contract) and user-authority
  edges are exempt. Measured: 3 edges in one golden figure change from
  `arc (sag 3.65)` to `line` with zero drift anywhere else (nodes, the
  other 5 edges, `loops_audit.json` and `geometry_report.json` are
  byte-identical); the golden baseline is re-blessed under the approved
  procedure (registry #13). Docs: `docs/edge-placement-rules-v1.md`
  section 20.1 (the three-branch criterion, the 2-D semantics × geometry
  table, and the owner's four criteria mapped to mechanical tests) and its
  English summary.

- **the line type and the anchor pair are now one decision, in one table** —
  an arc needs a golden-point slot so its bulge has room, a straight line
  wants the face midpoint, so deciding them apart is what produced "same box,
  same condition, one arc one line". `docs/edge-placement-rules-v1.md`
  section 21 is that table (premises, hard gates H1-H9 + the post-check H10,
  rows P0 / 1.1-1.6 / I1-I3 / 3.1 / 3.3 / 3.4 / F / T, and the yield codes),
  and `stdraw/edgestyle.py` is its pure decision layer. Four post-routing
  passes enforce it: `straighten_degenerate_arcs` (1.4), the new
  `apply_group_consistency` (I2: edges leaving the same box by the same face
  over a similar reference chord share one line type), the new
  `apply_axis_straight` (1.3: an edge on the figure's spine is never an arc;
  axis membership comes from the layout, and an endpoint must sit within
  0.5px of the axis line, so a wrap-around arm is not an axis edge) and the
  new `apply_axis_rail` (1.2). The English edition carries the same table.
- **a mutual pair on the spine is a rail, and the rail is a safety net** —
  the owner's ruling: two parallel straight lines at least 6px apart,
  `lens_form = "offset-pair"` in the route record (a legal shape, not a
  degrade; `check.py` keeps the bulge contract for real lenses only). It is
  OFF by default -- the lens ring keeps the pair -- and degrades to the rail
  when the ring was refused (`blocked` / `claimed` / `tilt`) or when it
  presses a box, crosses an edge or crowds an annotation: the precedence is
  hard gates > rail > ring. There is no switch -- the rail is a fallback
  shape, never a style choice. Measured on the
  archetype figure: grade best, 14/14 gates, both pairs still closed,
  `arc 5 / line 3` -> `line 5 / arc 3`; golden set stays byte-identical with
  the switch off.

## 0.10.1 (2026-11-29)

- **the per-loop id pills are gone; a corner legend names the two line
  inks** — drawings with loops used to stamp a capsule at every loop
  (`R1`, `B1`, …). Those capsules are retired and replaced by one legend
  rectangle in a canvas corner: a 22px arrowed line sample plus its name,
  twice, in the theme's own inks — `正向因果（+）` / `负向因果（−）` on a
  Chinese figure, `Positive link (+)` / `Negative link (−)` on an English
  one, chosen from the figure's own text (no new DSL field; the language
  gate's CJK class is the single test). The wording states what the inks
  actually encode: since ADR-0005 a line's ink follows **each edge's own
  sign**, never its loop membership, and measured over the shipped corpus
  56 of 128 warm edges (43.8%) sit inside balancing loops, in 22 of 28
  graphs — so naming the warm ink "reinforcing loop" would have been wrong
  on four graphs in five. Placement is computed rather than declared: the
  four corners are tried in order and the first one that clears every card,
  every route polyline and every other annotation by >= 8px and stays
  >= 12px inside the viewBox wins; if none fits, the largest measured gap
  is taken and recorded honestly. The rectangle lands in
  `layout.json.annotations.legend` (`corner` / `x` / `y` / `w` / `h` /
  `lang` / `min_gap`) and is replayed verbatim by `--from-layout` and by the
  interactive page. Gates: `legend_clear` is new and hard; the retired
  `loop_labels_clear` keeps its row as an explicit `"N/A"` with the note
  `annotation layer replaced by legend` instead of vanishing from the
  certificate, and `gates_passed` keeps its denominator semantics (an `N/A`
  string is neither a pass nor a fail). The geometry report's check 14
  becomes `(N/A: annotation layer replaced by legend)` and a new `14b`
  grades the legend rectangle. `--no-loop-labels` survives as a deprecated
  no-op (accepted, changes nothing, removed in 0.11.0). Byte impact:
  `layout.json` annotations and the certificate change; nodes, routes,
  `loops_audit.json` and every other check are byte-identical (golden set
  re-blessed once, registry entry #12; measured at 8 golden + 59 corpus
  graphs: zero non-legend drift, A-tier n30/n50 not run — project hard
  limit).
- **`repair_hints` finally carries the offending edge** — the `edge` field
  was dead code: the builder was handed the scene instead of the metrics
  and read `a`/`b` where the detail rows are `edges`/`pair`, so it never
  produced a value. Both faults are fixed at the source (the call site
  passes `metrics`, the builder reads the detail shape) and the label
  `u<->v` is attached for the two gates that actually carry an edge
  (`visual_crossings_zero`, `lines_no_coincidence`). Hints only ever appear
  on failing gates, so passing figures keep their bytes.
- **`@order`'s delivered status is measured on the loop order it actually
  ships** — the T14 status block diffed `@order` on the per-loop label
  capsules in `layout.json.annotations.loop_labels`, and those capsules were
  retired in favour of the corner legend, so the observable vanished and
  every `@order` declaration honestly measured `unapplied` /
  `no-effect-measured` even though the delivered loop order did change.
  The carrier is now the `loops[].id` sequence of `loops_audit.json` (still
  shipped, still byte-pinned by the golden gate): the ablation re-runs the
  same delivery with the one declaration removed and compares that sequence,
  so `@order R3,B1,B2` on `shifting-the-burden` measures `applied` (order
  `['R3','B1','B2']` vs `['B1','B2','R3']` without it) while still paying
  the same one extra run and still never inferring a status from "the engine
  read the field". Semantics unchanged, judgment no longer false-negative;
  the drawing is untouched (measured: the delivered `layout.json` of a graph
  with and without `@order` is byte-identical, because the legend rework left
  no per-loop identity on the drawing), and hints-free graphs keep their
  bytes (the golden set stays 8/8 baseline identical). `tests/test_hint_status.py`
  pins the carrier's discrimination in both directions: a differing `@order`
  measures `applied`, an `@order` equal to the declared sequence measures
  `unapplied` / `no-effect-measured`. Docs: `docs/dsl-spec-v0.1.md`
  appendix B (zh/en), `docs/agent-interface.md` T14.

- **a rejected `@anchors` designation is now named on the certificate** —
  a DSL anchor designation is a request, not a guarantee: hard gates outrank
  it, so a designation whose delivery would press a box falls back to the
  engine's own route and the delivered edge simply carries no
  `anchor_ids`. That left the caller unable to tell "rejected by a gate (and
  why)" from "the engine never consumed the hint". When the graph declares
  `@anchors`, the certificate now carries an `anchor_designations` block:
  one record per declared edge with `edge`, `requested` (`src`/`dst` slots),
  `status` (`applied` / `fallback` / `unrecorded`) and, on fallbacks, a
  `reason` code (`box-press` / `clearance` / `pair-merged` /
  `manual-override` / `planarized-l1` / `not-consumed` /
  `delivered-mismatch`) plus the
  engine's own `detail` text. The status is the layout stage's verdict, not
  a guess, and the certificate re-checks every `applied` claim against the
  delivered artifact (endpoint within 0.75px of the designated anchor and
  the id present in `edges[].anchor_ids`), downgrading any claim the
  delivery does not back — the block may under-claim, never over-claim.
  `layout.json` semantics are untouched (`anchor_ids` still appears only on
  edges that really delivered the designation); unknown/invalid ids stay an
  input error (`parse_error.json`, exit 2) and are never reported here.
  Graphs without `@anchors` get no block: certificate and `layout.json`
  bytes are unchanged. Contract: `docs/agent-interface.md`
  (「`@anchors` 指定与交付状态」).

- **malformed input has a structured error face**: a DSL syntax or
  structural-validation failure used to surface as a bare `ValueError` plus a
  Python traceback (exit 1), while the size limit already answered with
  `refusal.json` + exit 3. The CLI now writes `parse_error.json` (fields
  `error` / `kind` / `line` / `column` / `reason` / `snippet` / `detail` /
  `input` / `exit_code`) and exits 2 — 3 stays the size refusal, 1 a layout
  that ran but failed its geometry gate. `kind` separates `syntax` (unknown
  anchor id, unknown/duplicate tag, unrecognized line), `structure`
  (undeclared endpoint/loop/group, self-loop, duplicate edge, bad polarity,
  dangling `@main`/`@order`/`@pair`), `io` and `input`. `line`/`column` point
  at the offending declaration (`Graph.validate_details()` supplies the
  provenance; `Graph.validate()` keeps its exact string list). The Python
  library contract is unchanged: `stdraw.dsl.parse()` still raises —
  `DSLParseError` subclasses `ValueError` and every message is
  byte-identical, so existing `except ValueError` callers are unaffected.
  Tracebacks are printed only under `STDRAW_DEBUG=1`. Contract and the exit
  code table: `docs/agent-interface.md` ("错误面契约"). Success-path artifacts
  are unchanged (golden set 8/8 `baseline identical`).

- **certificate `grade_semantics`: the retired `3d` token is now described as
  what it is** — a historical read-back token. The field used to say "the 3d
  tier in the docs describes the 3D delivery path", which reads as if a 3D
  path still existed after its 0.10.0 removal; it now says the `3d` token is
  kept only so pre-0.10.0 certificates still validate, and that the 3D
  delivery path it described was removed in 0.10.0 (wording aligned with
  `docs/grading-contract.md` §1). Text-only: `grade` / gates / metrics /
  `layout.json` / `loops_audit.json` are byte-identical, and a per-field diff
  of the eight golden certificates plus the demo certificate shows exactly one
  changed leaf (`.grade_semantics`). The certificate file grows by 89 bytes, so
  `tests/golden/baseline.json` was re-blessed (8/8 `sha256.certificate`, no
  other key) and `demos/classic-certificate.json` re-rendered; the proof and
  the new pinned hashes are recorded in `docs/a-tier-drift-registry.md` #10.
  Byte-pinned consumers re-fetch once.

- **semantic hints: the certificate now carries a MEASURED delivered status
  per declaration** (the docs promised "reported unapplied" while nothing was
  implemented): `certificate.json` `hints.status` lists every `@main` id, the
  `@order` line and every `@pair` with `status` = `applied` / `unapplied` and,
  when unapplied, a reason code — `cross-row` (the two variables are
  delivered on different rows, so they cannot be adjacent),
  `mode-not-eligible` (the delivered template placement does not consume the
  hint) or `no-effect-measured` (the engine consumed it and the delivery
  still did not move). The status is measured by ABLATION on the delivered
  artifacts: the same delivery is re-run with exactly one declaration removed
  and the delivered node centers + route points are diffed; `@order` is
  diffed on the delivered loop-label sequence, because the reading order
  itself is its effect and it never moves a coordinate. Nothing is inferred
  from "the engine reads this field" — that would be self-certification.
  Cost: one extra layout run per declaration, paid only by hinted graphs (a
  hints-free graph keeps its certificate bytes byte-for-byte, and the golden
  set stays 8/8 baseline identical). A certificate built outside the CLI
  delivery path reports `unmeasured` / `measurement-not-run` instead of a
  fabricated status. Docs: `docs/dsl-spec-v0.1.md` appendix B,
  `docs/agent-interface.md` T14 section.

## 0.10.0 (2026-11-28)

- **loops: a cycle's R/B polarity parity is now direction-aware**
  (commit `50971c8`): `cycle_kind` used to collect the polarities of every edge
  whose endpoints matched `(a, b)` **in either direction**, so a cycle walking a
  mutual pair in both directions folded the two opposite-direction edges into
  one hop and counted the negative one twice -- `neg_edges` came out too high
  and, where only one direction was negative, the R/B `kind` was wrong.
  `neg_edges` now counts the traversed direction only (measured 2 -> 1 on
  `classic-cld-growth-and-burden`), declared-loop matching compares the
  normalised directed closure walk instead of the node set (two
  opposite-direction cycles over the same nodes can no longer hide behind one
  declaration), and the enumerated-cycle order is a deterministic total order.
  Clean audits keep `problems: 0`; `loops_audit.json` bytes do change where such
  a cycle exists, so byte-pinned consumers must re-generate.

- **closed-ring lenses for mutual pairs, rounded-corner arrow tips**
  (commit `3b8e21d`): a delivery repair pass (`Router.mutual_lens_construct`,
  runs last on every non-lens engine) rebuilds each `a<->b` pair as the
  lens-chain double arc, trying anchor variants in order and gate-checking each
  edge against `LENS_CONSTRUCT` and the >=12px pair separation; a pair the
  arrow-normal channel already closed as a slim lens is left untouched, and a
  refused pair keeps its lines byte-for-byte with per-variant reasons. A new
  hard gate **`mutual_pairs_closed`** re-reads the delivered geometry (fat or
  slim lens closed; tilt exemption reproducible from the node centres and every
  anchor variant's chord; blocked / claimed / frozen / designated accounted as
  exemptions) and joins only the non-lens gate sets (lens-chain keeps
  `lens_pairs_closed`); grade semantics unchanged. Arrow tips on corner anchors
  are projected onto the r=14 rounded outline (the `arrow` field only -- anchors
  and path points untouched; the interactive JS mirrors it with `cardRadius` in
  the payload). `column-chain` members with a spine neighbour take the anchor
  row first. Docs: `docs/layout-modes.md` (zh/en) closed-ring contract,
  `docs/routing-gates.md` section 9, `tests/test_mutual_lens_rebuild.py`.
  **This is the one 0.10.0 change that moves 2D bytes beyond the deliberate
  items listed in the consumer note below** -- gate counts shift (e.g. 11/12 ->
  12/13) and certificates of figures that now fail a gate gain `repair_hints`.

- **Consumer note: 0.10.0 is not a byte-identical drop-in for 0.9.0.** The 3D
  removal itself changes no 2D artifact, but six other changes in this range
  do: `edges[].arrow` (rounded-corner projection), `interactive` / `drag_layer`
  (opt-in drag layer, so the default delivery face declares `false` / `"no"`),
  the new `mutual_pairs_closed` gate (gate counts move), the resulting
  `metrics` / `mode_decision_trace` / `gates_passed` shift,
  `loops_audit.extra_cycles[].neg_edges` (direction-aware R/B parity, fix
  `50971c8`; `kind` can flip), and `layout.annotations.loop_labels`
  (loop-reading layer). Measured across three example graphs at both tags:
  `layout.json` differs every time (up to 444 leaves), `certificate.json` in
  35-48, `loops_audit.json` in 6 leaves on one of the three, while `graph.json`
  and `graph.cld` are unchanged. Re-generate pinned artifacts before pinning
  again.

- **manual (`--from-layout`) caliber: `cv_le_035` demotes to a report item**
  (jacky's ruling of 2026-11-27, extending the 2026-11-26 automatic-tier
  ruling): a hand-drawn layout is not a mechanical grid, so the spacing-CV
  gate never gates a manual replay. `cv_le_035` leaves `gates`, its measured
  boolean lands in `reports` (same key name) with a `regularity_demoted_note`
  that names the manual caliber and the 2026-11-27 ruling, is excluded from
  `gates_passed` / `blocking_gates`, and cannot block the grade. Implemented
  as registry `when` policies with the two calibers stated **separately**
  (`stdraw/cert_gates.py`: `_auto_regularity_applies` / `_manual_cv_never_gates`
  / `_manual_pitch_family_keeps_slot`), so neither caliber can silently move
  the other. Scope is one gate and one caliber: `pitch_uniform` /
  `column_snap24_ge_060` keep their P1-2 `N/A` slot, and the whole automatic
  pipeline (n ≤ 10 three hard gates; n > 10 the 2026-11-26 demotion) is
  byte-for-byte unchanged. Raw metrics stay measured; grade semantics and every
  gate threshold untouched. Docs: `docs/grading-contract.md` §3.4 and
  `docs/adr/ADR-0019-manual-cv-gate-demotion.md`.

- **metrics.py: the spliced duplicate copy of the module is gone (code
  hygiene, no behavior change)**: the T17 split left `stdraw/metrics.py`
  carrying the module twice — the refactored body (metrics helpers plus the
  nine per-concern `_cert_*` helpers that `certificate_auto` calls) followed by
  the full text of the same module. Python's last-definition-wins made the live
  namespace a mix of both copies (the nine helpers from the first, 13
  redefinitions plus `certificate_auto` from the second), so the file stated one
  definition twice and deleting the wrong run of lines would have removed the
  only definitions of the helpers. The file now carries exactly one definition
  per top-level name, spliced by AST node ranges (no source text retyped): 259
  duplicate lines removed, module namespace, every function's compiled code and
  the module docstring unchanged, and certificates/layouts byte-identical on
  the A-tier dual-leg sweep.


- **refactor: the last two giant functions are split into stage helpers
  (T17 continuation), outputs byte-identical**:
  `layout_auto._layout_optimize_routes` (639 lines on the merge base;
  619 before the anchor-vocabulary card grew it) becomes a 45-line
  orchestrator over six stage helpers (edgerules presets / primary
  routing / manual injection / repair chain / anchor snap / post-snap
  lens channel) with `router`/`routes` threaded in call order;
  `planarized_layout._planarized_l1` (538 lines) becomes a 16-line
  orchestrator over five stage helpers (exactness aggregation / core
  bands / attachment trees / normalization / output assembly), with the
  former nested `_defer` and `_build_polys` lifted to module functions.
  A test-first commit pins the L1 output surface (four corpus L1
  fixtures: witness-on-both-routes, attachment escapes, parking lane,
  viewBox and meta-block invariants -- structural, platform
  independent), then one `refactor(split):` commit per function. No
  public API, CLI flag, output schema or delivered byte changed (golden
  8/8 identical; dual-tree compare identical on 41 inputs including two
  manual `--from-layout` legs; full A-tier and ci_checks green).
  Old-name -> new-location table:
  [docs/refactor-move-map.md](docs/refactor-move-map.md).
- **anchors: multi-slot anchor vocabulary + anchors_standard criterion change
  (owner approval 2026-11-26; grounded in the stdraw20 manual-calibration
  lessons §4)**: (1) the anchor vocabulary opens from the fixed 16-point set
  to numbered side slots `n/s/e/w-g1..g7` (+ corners / midpoints; g1/g2 keep
  the legacy golden coordinates, slot usage is adaptive, the id -> coordinate
  mapping is context-free) synced end-to-end — DSL `@anchors src=..,dst=..`
  (`parse(dumps(g)) == g` preserved, canonical order `@loops -> @anchors ->
  @delay`), `layout.json` `edges[].anchor_ids` (present only on edges
  actually delivered on their designation), interactive manual-layout export,
  `--from-layout` replay (old formats replay unchanged, no warnings); designations
  travel the `--from-layout` user channel including the hard-gate fallback.
  (2) `anchors_standard` = endpoint ON the box border + angle >= floor — the
  16-set membership requirement and the dense slot-grid exemption are retired
  (W9: membership blocked ~80% of manually calibrated figures); no threshold
  loosened. (3) fan slot competition settled by swap with the departure-
  azimuth φ key (`Router.fan_slot_reorder`, repair-chain tail; near-segment
  crossing detected pairwise, candidates = φ order + per-pair swaps,
  acceptance = strictly fewer near crossings + route crossings not increased
  + FAN_SPREAD gates vs baseline; crossing-free groups byte-identical).
  CI J-phase criterion re-anchored to on-border + angle.  Baseline drift
  (golden / demos) is the change's declared effect; re-blessing awaits
  separate approval.

- **certificate caliber: the mechanical-grid regularity gates demote to
  report items on n > 10 figures (owner ruling 2026-11-26, from the
  stdraw20 manual-calibration evidence)**: `cv_le_035` /
  `pitch_uniform` (+ the `spine_pitch_uniform` / `column_pitch_uniform`
  mode aliases) / `column_snap24_ge_060` now apply as hard gates only on
  n ≤ 10 figures — the recommended, human-parity domain; on n > 10 their
  measured booleans move to `reports` (with an additive
  `regularity_demoted_note`) and no longer count in `gates_passed` or
  block the grade. Implemented as registry `when` policies
  (`stdraw/cert_gates.py`), not new branches. n ≤ 10 certificates and the
  manual (`--from-layout`) caliber are unchanged byte-for-byte; layout
  bytes never change (placement does not consume certificate gates).
  Caliber: [docs/grading-contract.md](docs/grading-contract.md) §3.3.

- **code hygiene: personal-ruling annotations migrated to `docs/adr/`
  (T18)**: the 68 "owner + date" ruling annotations across `stdraw/*.py`
  are replaced by the rule text plus a `docs/adr/ADR-XXXX` pointer; each
  ruling's original annotation (with attribution, verbatim) is preserved in
  a dedicated ADR under [docs/adr/](docs/adr/README.md) (18 rulings +
  index, each with the ruling date, the decision in force and the affected
  source sites). Three certificate output strings changed accordingly — the
  ring-observability note (`ring_candidates.note`) and the two n>10
  regularity-demotion strings (`reports.regularity_demoted_note` and the
  matching `notes` entry) now cite the ADR / the owning role instead of a
  personal name; every other delivered byte is identical. New reference doc
  [docs/env-vars.md](docs/env-vars.md): all five `STDRAW_*` engine
  variables (`STDRAW_TIMING` / `STDRAW_SNAP_DEBUG` / `STDRAW_L1_PINNED` /
  `STDRAW_PKG_PARENT` / `STDRAW_PIN`) plus the harness-only variables,
  each with read sites and effect scope, verified against the source.

- **refactor: the giant functions are split behind registries (T17), outputs
  byte-identical**: the certificate gate assembly becomes a data registry
  (`stdraw/cert_gates.py`: `MODE_GATE_SETS` in the historical elif order,
  one check function per gate, ordered overlays, a per-entry `when=` effect
  slot — first version replicates every historical branch, so a future
  applicability change such as "regularity gates become report items for
  n>10" is a one-line data change); the layout mode priority chain becomes a
  registry too (`stdraw/mode_registry.py`: `MODE_CHAIN` detect/trial/guard +
  `PLACE_CHAIN` placement dispatch, the coupled column/comb/ring tier kept
  verbatim); `__main__.main`, `check.auto_geometry_report` (per-check
  helpers), `metrics.certificate_auto` (per-concern scan helpers) and
  `_layout_candidates` (chain + placement moved out) are split with pure
  moves. Every move/split is an independent `refactor(move|split):` commit;
  old-fully-qualified-name -> new-location table in
  [docs/refactor-move-map.md](docs/refactor-move-map.md). No public API,
  CLI flag, output schema or delivered byte changed (golden 8-figure set +
  A-tier frozen baselines + targeted suites green).

- **perf: exact-equivalence hot-path acceleration in the routing engine**
  (auto layout wall clock; outputs byte-identical, 40/40 random-corpus
  graphs cross-checked against the pre-change tree): the coincidence span
  now runs over a content-keyed sampled-geometry cache with seg-grid spans
  and a bbox prefilter; `final_crossing_pairs` walks the cached seg grid;
  the box-press loops (`_edge_stats`, `_own_press`, the cached evaluate
  path, the reposition gate's clearance accounting) use a bbox-vs-box gap
  lower bound with the distance math inlined; the reposition gate skips
  bbox-disjoint pairs for visual crossings; the snap gate reuses the
  already-computed edge stats; the vg candidate blocked test gets a bbox
  prefilter. Random-corpus A-tier legs (n10 x20 + n20 x20, cp-sat-layered):
  n10 median 23.7s -> 21.4s, n10 total wall clock 2.40x, the six slowest
  ring-construct graphs 2.5-3.0x, n20 total 1.22x.
- **BREAKING: the interactive drag layer is now an opt-in (`--interactive`)**:
  the default CLI deliverable page (`demo-2d.html`) is the STATIC diagram +
  certificate (no toolbar / payload / drag script); pass `--interactive` to
  ship the touch-up layer (drag re-routing, waypoint handles, style cycling,
  Export layout). `layout.json` / `certificate.json` honestly declare the
  delivery face either way (`interactive` true/false, `drag_layer` yes/no);
  the layout geometry itself is byte-identical in both modes, and a
  `--interactive` run reproduces the previous default output byte-for-byte
  (golden 8-figure set + a manual-layout replay cross-checked).
  The library API (`render_html`) keeps its previous behavior by default;
  only the CLI default changed.
- **BREAKING: `layout-diff` / `--compare-auto` moved out of the CLI into
  repo tools** (development gauges, not shipped in the wheel or the sdist):
  `stdraw layout-diff a.json b.json --cld x.cld --diff-out d.json` becomes
  `python tools/layoutdiff.py a.json b.json --cld x.cld --out d.json`, and
  the `--compare-auto` flag becomes
  `python tools/compare_auto.py input.cld --from-layout manual.json
  --outdir out` (same dual-certificate comparison JSON). `--from-layout`
  stays a core CLI flag (the manual-calibration loop is a first-class
  feature). Both tools keep in-repo regression tests.

- **BREAKING: ortho-v1 external entry removed** (owner ruling 2026-11-24, A-item:
  the freeze is lifted): the CLI `--recipe ortho` option, `recipes.ortho_v1()`
  and the `run("ortho-v1")` branch, the CLI freeze-compat code (the
  delivery-contract strip and the `[BANNED / D0]` notice), the ortho
  byte-level CI baselines (`tests/baselines/`) and the v1-legacy
  certificate caliber (`metrics.certificate()` / `scene_from_planar`,
  `stdraw.certificate` / `stdraw.PlanarLayout` package exports) are gone;
  `--recipe ortho` now fails as an unknown recipe. The underlying planar
  module survives as an INTERNAL implementation detail (candidate-v1
  still calls it) with no freeze/pin promise. The auto-v2 default path is
  byte-identical. Ruling D0 (vertical-orthogonal pages banned as
  deliverables) remains in force — `scripts/check_no_ortho_delivery.py`
  stays wired into CI with a synthetic-fixture flag test.
- **3D layer removed** (owner ruling 2026-11-24: the 3D deliverable was
  judged low-value and dropped): `layout3d` / `render3d`, the `--solids`,
  `--theme-3d` and `--skip-3d` flags, `positions3d.json`, `demo-3d.html`,
  the bundled three.js assets and the standalone 3D viewer are gone.
  The CLI is 2D-only. **The 2D artifacts produced by that one commit
  (`81901db`) were byte-identical to the pre-removal 2D output**
  (26-figure three-way hash sweep: pre-removal `--skip-3d`, pre-removal
  default, post-removal default) — an equality scoped to `81901db`, **not**
  to the 0.10.0 tag: six later changes in the same release do move 2D bytes
  (see the consumer note below).
- **Loop-reading layer (default on)**: every declared loop carries a
  loop-center label (id + name + direction glyph; polarity stays
  color-only), loop-member edges of loops with >= 3 nodes default to an
  arc bending along their loop — straight / detour fallbacks are recorded
  with measured reasons in `certificate.json` (`loop_arcs.fallbacks`) —
  and the new `@delay` edge marker draws a double tick at the edge
  midpoint (the DSL round-trips through `graph.cld`). New hard gates:
  `loop_labels_clear`, `delay_marks_clear`. The demo page gains a
  `Loops: on/off` toggle.
- **lens-chain placement mode**: pure two-loop figures (two mutual pairs
  sharing a node) place as a lens chain — the 4-node Limits to Growth
  archetype moved from `uncertified` to `best` (15/15 gates) with both
  loops closing as lens-shaped double arcs; hard gates `lens_pairs_closed`
  and `lens_pair_min_sep_ge_12`.
- **Speed**: routing candidate pruning (exact lower bounds, memoized
  mutual-pair spacing, bbox gap pre-checks) with byte-identical output —
  golden archetype set wall time mean 1.63 s -> 0.99 s and max 4.79 s ->
  2.11 s measured on one Windows machine.
- **Fact-based line-kind summaries**: the `demo-2d.html` headline and the
  CLI `[3/5]` summary now print the **delivered** line-kind counts
  (`metrics.line_kind_counts`, e.g. "line kinds arc 9 / line 1") instead
  of the `--linestyle` request echo — with the loop-side arc default the
  request value could contradict the delivered drawing. The certificate
  `line_style` field keeps its meaning (request); the request-vs-delivery
  semantics are documented in `docs/grading-contract.md` Appendix B.
- **`--no-loop-labels` CLI flag**: suppresses the whole annotation layer
  in the demo page (loop-center labels AND `@delay` marks, one switch —
  previously only the API parameter `render_html(loop_labels=False)` and
  the demo toolbar toggle could). The certificate then records
  `loop_labels_clear` / `delay_marks_clear` as `N/A` (excluded from the
  pass count, never blocking; grade semantics unchanged). Non-demo
  products (layout / certificate / audit) of default runs are
  byte-identical.
- Consumer note: render output bytes change (label layer, loop-side arcs,
  the new certificate gate rows). Byte-pinned consumers (STDRAW_PIN) must
  regenerate their artifacts and advance the pin per their own release
  discipline; the live pin is not moved here.

## 0.9.0 — 2026-11-23

- **anchors-as-prior candidate generation (opt-in)**: hand-drawn anchor
  layouts can seed candidate generation — family-gated anchor
  retrieval with feature-distance ranking, a deterministic
  mirror-symmetry post-pass (`--mirror-symmetry`, default OFF), and
  M0-gate ordering — delivered through the existing `--from-layout`
  replay channel. The default auto-v2 path is byte-unchanged (flag off
  = the post-pass branch never runs).
- **candidate-v1 recipe (opt-in)**: structure analyzer + template
  candidate sources + orchestrator + three-tier selection +
  routing-in-the-loop, delivered through the incumbent pipeline with a
  not-worse-than-v0.8.2 guard (`stdraw.recipes.run("candidate-v1",
  ...)`); auto-v2 untouched.
- **Preference research line (research toolchain + experiment
  report)**: pairwise annotation toolchain (adaptive question
  selection across three rounds, byte-faithful rendering), final
  preference comparisons on 25 pairs and a three-round merge of 62
  pairs, with the Bradley-Terry fit converged (diagonal-Hessian Newton
  + duplicate-column merge; earlier M2/M2s readings corrected as
  unconverged-solver artifacts), out-of-fold anchor-preference control
  and a both-bad warning list.
- **Performance**: `layout()` split into verbatim-equivalent stages
  and polish incremental scoring (the top hotspot, ~97% of stage time;
  n=10 median first cut ≤ 30 s).
- **Fixes & hygiene**: `dc.load_corpus` manual-layout filter
  (kind/filename) — pairwise annotation session JSONs no longer break
  corpus loading; CI render-baseline sha re-anchor (CRLF-safe
  .gitattributes byte-pinning); demos freshness repair.
- No visual-face change: the UI-A theme baseline is untouched and the
  default render path is byte-identical to 0.8.2 (frozen-baseline byte
  gate + demo freshness gate re-verified at this closure). Consumer
  note: byte-pinned consumers (STDRAW_PIN) re-verify their artifacts
  against this release per their own release discipline.

## 0.8.2 — 2026-11-17

- **Ring form battery manual-calibrated + reverse-form gate widened to
  spine-wing / ring-cycle**: ring regularity gate thresholds re-derived
  from hand-pulled ring truth fixtures (a certified good ring measured
  chord spacing CV 0.0802 / template fit 0.1197 — the old 0.05 gate
  rejected it; the free-hand upper bound measured CV 0.4626 / fit 0.6922),
  landing at RING_SPACING_CV_MAX = 0.50 / RING_TEMPLATE_FIT_MAX = 0.70
  with a single source in `stdraw/ringlayout.py` (metrics / check /
  ci_checks / tests all consume it). Certificate gate rows renamed
  le_005 -> le_050 / le_070.
- **Trial-gate fallback is no longer silent for radial / spine-wing /
  ring-cycle**: layout meta records `form_fallback` (mode + reason) and
  the certificate gains a `topology_form_fallback` gate row with an
  honest grade downgrade — form misfit precedes every hygiene metric.
  The 42-graph A-tier stock certificate records were regenerated at this
  closure: 23 graphs byte-drifted (11 ring gate-row renames with grades
  unchanged; 11 `form_fallback` meta faces with grades unchanged), with
  exactly one grade flip — random-n10-i11 ring-cycle best -> uncertified
  (spine-wing detected but its trial discarded; approved 2026-11-17).
- Also since 0.8.1: exact content-keyed memoization across polish
  candidate worlds (byte-identical outputs, faster sweeps), and the
  interactive L1 tooltip overlay now emits after the `</svg>` element so
  cross markers keep their node cards inside the svg.
- Consumer note: `certificate.json` `version` and `layout.json`
  `engine_version` advance to 0.8.2 on every render — byte-pinned
  consumers (STDRAW_PIN) must regenerate their artifacts and advance the
  pin per their own release discipline.

## 0.8.1 — 2026-11-13

- **Interactive toolbar hint condensed and overridable**: the English
  chrome hint (340+ chars) is condensed and exposed as a new keyword
  parameter `hint` on `render_html` / `render_auto_html` (default `None`
  = built-in English chrome, per the repo language policy: the engine
  EN face stays CJK-free). Byte-pinned consumers pass their own face
  copy (the Chinese-domain consumer passes Chinese). No geometry or
  interaction-contract change; default output changes only in the hint
  string itself.
- **Dark-tier hint contrast fix (ui-design D1)**: `hint_text` #64748b →
  #94a3b8 on the #0f172a toolbar (WCAG 3.75:1 → 6.96:1, AA-passing).
  viewer/themes.js regenerated from themes.py via write_viewer_js
  (generated-artifact channel, byte-pinned by tests).
- Consumer note: render output bytes change → the byte-pinned consumer
  (investment-advisor HDD chain, STDRAW_PIN 0.8.0/d04a872) must
  regenerate its three artifacts from this release and advance the pin
  (deterministic double-run + CDP regression before the lock moves).
  Note: hash repointed for chain consistency only — the live 8777 STDRAW_PIN
  migration is aligned by advisorbot's next release, not moved here.

## 0.8.0 — 2026-11-11

UI-A theme baseline (drawing-office style, spec:
[docs/ui-theme-spec-a.md](docs/ui-theme-spec-a.md)) — a declared
major-version visual baseline. Engine behavior (parsing, placement,
routing, certificates, gates) is unchanged by this release; what changes
is the delivered look, in both tiers:

### 2D

- **Light tier redefined — "tracing paper"**: parchment page ground with a
  dotted canvas grid and ink-line cards, replacing the amber-carded look;
  the amber / sky-blue polarity inks remain the only two chromatic accents
  on the canvas.
- **Dark tier redefined — "midnight ink"**: faint blue-black ground with
  neutral steel-gray containers and grid, replacing the slate look; the
  polarity inks stay the sole color carriers.
- **Card corner radius 14** (large step of the three-step corner scale).
- **Canvas grid backdrop**: dotted grid rendered under the diagram
  (render-layer only; the edge hit layer remains un-occluded).
- **Certificate as engineering title block**: the quality-certificate
  panel is styled as a drawing title block and deliberately keeps square
  corners (it does not follow the card radius).

### 3D

- **Light stage added**: first light theme for the 3D layer — structure
  and placement unchanged, colors derived from the A light tokens.
- **Dark tier frozen**: the existing dark 3D values are frozen
  byte-for-byte — zero changes.

No routing, placement, certificate-gate or API changes are included in
this entry.
