# ADR-0021: User bow override layer (`@bow` / `edges[].bow`) outranks engine arc inference

- **Status**: Accepted 2026-12-05

## Context

Arcs are the strongest readability lever on mutual-pair double arcs and
ring-edge arcs (measured during the burden-shift CLD calibration), but the
engine offered no per-edge curvature input: the curvature band
(`edgestyle.MIN/MAX_REL_SAG`, voluntary) is an internal decision-layer
constant, and the stdraw20 calibration lesson "the arc height is decided by
the anchor pair, not by tuning parameters" describes the **automatic mode's
inference strategy** — not a prohibition on explicit user intent.

Without an override the user can only accept the engine's arc or cycle the
whole edge to a different style; the shape of a delivered arc could not be
requested.

## Decision (rule in force)

- **Layering**: `@bow <ratio>` (DSL) and `edges[].bow` (manual layout JSON)
  form the **user explicit override layer**. It outranks the engine's
  anchor-pair/curvature inference (same authority family as section 21.4
  row 0.1 "user explicit input wins" and the section 20.1 user-anchor
  exemption). The calibration lesson governs only the automatic layer
  below it.
- **Semantics**: `ratio = sag / chord` (apex perpendicular offset off the
  chord / chord length; signed values flip the bow side). A bow request
  forces the arc style and delivers EXACTLY `ratio * chord` as sag on the
  facing-border chord (`layout_auto._bow_arc_route`). The voluntary band
  does NOT clamp it (forced semantics).
- **One caliper, two sides**: the certificate's `bow_delivered` gate
  re-measures the DELIVERED sampled polyline with the same perpendicular
  caliper as `gates.arc_bulge` and rejects the drawing when the delivered
  sag deviates from the request by more than 2px. The requested value is
  never trusted — it is echoed in `route.bow` for the export round trip
  and separately measured.
- **No silent clamp at the floor**: requests below the readable floor
  (`routing.MIN_READ_SAG` = 6px) still deliver the requested arc; the
  gate fails (`degenerate-arc`), the certificate attaches the measured
  sag and the suggestion "use a straight line". A false arc that reads as
  a straight line must not grade through. Bow edges are exempt from
  `anchor_snap` (a snap would move the endpoints, change the chord and
  break the requested ratio) — the user override layer outranks the
  default attachment caliber the same way `ua_ends` / waypoint edges do.
- **Fallback honesty**: bow requests that end up not delivered (hard-gate
  breach, planarized-L1 path, a manual layout pinning `style: straight`
  on the same edge) are recorded per-edge in `meta.bow_requests` →
  certificate `bow_requests` with a reason code; graphs without bow
  requests keep every artifact byte-for-byte unchanged (no new keys).
- **Round trip**: the export (`layout.json` `edges[].route.bow` and the
  interactive "Export layout" subset `edges[].bow`) carries the requested
  value verbatim; `--from-layout` replays it; export → replay → re-export
  is byte-stable.

## Consequences

- The engine's automatic arc inference is untouched: no-bow graphs
  produce identical bytes (golden corpus is the standing witness).
- Consumers that pin engine output (`STDRAW_PIN`) are unaffected unless
  they opt in via `@bow`.
- The voluntary curvature band keeps its role as the automatic layer's
  default source; it never applies to an explicit bow request.
