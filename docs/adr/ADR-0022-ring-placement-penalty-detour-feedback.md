# ADR-0022: Ring-family placement-layer penalty — global regularity counts, routed detour feeds back into placement

- **Status**: Accepted 2026-12-05

## Context

Two defects on the burden-shift repro figure (5-node ring graph, `@main R1`,
`@pair symptom,quick`, `@delay`):

1. **Ring mode waved a globally irregular delivery through on its on-ring
   CV.** The figure passed with on-ring equal-spacing CV 0.0023 while its
   GLOBAL nearest-center CV read 0.382 (the retired 0.35 gate caliber) and
   one ring vertex ("副作用累积") sat 291px from its nearest neighbor
   (the other boxes ~134px apart). The ring gates are rotation- and
   template-local by design; nothing in the placement layer ever looked at
   the global picture.
2. **Detour had no path back into placement.** symptom→quick delivered as a
   three-segment polyline 587px vs 398px direct (1.46x), hugging the canvas
   border. The stdraw20 calibration lesson ("detour is the compensation of
   a placement failure; feed routing back into placement") was recorded but
   never landed on main. The x,y layer cannot predict anchor selection, so
   the detour is only measurable AFTER routing.

## Decision (rule in force)

Three mechanisms, in feedback order:

1. **Corridor-aware residual scan** (`ringlayout.place_ring`): a residual
   candidate that parks a card inside the 16px clearance corridor of an
   already-placed chord scores a `blocked` penalty (second key after
   proxy crossings; the in-ring early-exit requires zero crossings AND
   zero blocked corridors). Placement-side prevention: residuals stop
   being placed where they would force other edges to detour.
2. **Trial penalty + ranking ladder** (`layout_auto._ring_trial`): after
   the trial gate passes, the routed detour ratio (polyline length /
   direct endpoint distance, worst over edges) and the global NN-center
   CV (`metrics.nn_center_cv` — the certificate `spacing_cv` caliber,
   single source) are measured. Above the triggers
   (`RING_DETOUR_TRIGGER` = 1.1, `RING_CV_PENALTY_TRIGGER` = 0.35) a
   deterministic rotation ladder (step 5 deg, ascending) ranks gate-clean
   alternatives; the top 4 rotations are recorded on the plan. The trial
   itself does NOT adopt — trial-proxy geometry cannot see delivery-layer
   artifacts (anchor presets / snap / rails / delay marks).
3. **Ring-vs-layered comparison + delivery-faithful selection**
   (`layout_auto._layout_candidates` / `_layout_pipeline`): when the ring
   plan still carries a severe penalty, the layered candidate is
   constructed and both are scored with the same calibers
   (`_placement_penalty_score`: hard-gate proxy fails, worst detour,
   global CV); the penalty decides and the decision trace records the
   numbers. Independently, the top-K ranked rotations are each pushed
   through the FULL pipeline and a candidate wins only if strictly better
   than the rot-0 incumbent on (certificate guard tuple, worst detour) —
   the guard tuple leads with the geometry-report fail count, so feedback
   can never trade a delivered gate for a shorter line. The adopted
   rotation is recorded honestly in `meta.placement_penalty_feedback`
   (written only when the feedback fired; no-trigger figures stay
   byte-for-byte unchanged).

## Consequences

- Repro figure after the change: worst detour 1.464x -> 1.013x
  (symptom->quick 1.000x), global NN CV 0.382 -> 0.243, grade `best`,
  geometry fail 0 (adopted rotation 125 deg, evaluated top-4).
- Golden corpus: 8/8 baseline-identical (zero drift; figures whose
  residual candidates were already corridor-clean keep their bytes, and
  none of the corpus figures trip the detour trigger).
- Cost: figures that trigger pay one ranking pass (~71 trial routings,
  small graphs) plus at most 4 extra full pipeline runs. Non-triggering
  figures pay only two cheap metric computations.
- `metrics.nn_center_cv` is now the single source for the global CV
  caliber; the certificate and the layout layer cannot disagree.
- The stdraw20 lesson "routing feeds back into placement" is landed;
  the arc-topology-driven and remaining lessons stay open.

## Caliber guardrails

- Hard-gate thresholds and grade semantics unchanged; the penalties live
  in the PLACEMENT layer (candidate comparison), not in the certificate
  gate registry.
- The mutual-pair lens / rail contract is untouched; the detour trigger
  measured the pair fallback polyline like any other edge.
