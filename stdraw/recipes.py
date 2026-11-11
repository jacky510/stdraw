# -*- coding: utf-8 -*-
"""Recipe registry — the versioned interface to the engine's outward behavior.

Callers **must specify the recipe explicitly** (the stdraw CLI defaults to auto-v2):
  - auto-v2: layered + crossing count in the objective + straight/arc
    first-class routing + new hard gates
    (box press=0, edge-box clearance>=16px, anchor smoothing, simple-graph
    regularity). Default recipe.

History: the ortho-v1 recipe (visibility-representation construction, all
wires strictly vertical) was retired 2026-11: its design caliber allowed
unrelated wires to be occluded under opaque cards — unfixable without
breaking the frozen behavior pin (see docs/stdraw20-w0-verification.md).

Usage (import form):
    import stdraw
    v4 = stdraw.recipes.run("auto-v2", graph, linestyle="arc")

Delivery contract (stdraw/delivery.py): coordinate dicts returned by the
recipe carry "delivery": "coordinates-only", "interactive": false,
"engine_version" and a one-line "delivery_warning" (coordinates are not the
stdraw deliverable; the deliverable is demo-2d.html). Pass
suppress_delivery_warning=True only when you truly consume raw coordinates.
The CLI re-stamps interactive=true (no warning) when the full deliverable
was produced.
"""
from . import __version__

RECIPE_VERSIONS = {
    "auto-v2": "2 (2026-11-05: hard gates + straight/arc routing; "
               "2026-11-05 WS3: visibility-graph Dijkstra detour + arc fillet "
               "smoothing + crossing dual-caliber + R/B markers)",
}


def auto_v2(graph, config=None, linestyle: str = "straight",
            suppress_delivery_warning: bool = False) -> dict:
    from .layout_auto import layout as _layout, AutoConfig
    cfg = config or AutoConfig()
    v4 = _layout(graph, cfg, linestyle)
    if suppress_delivery_warning:
        v4.pop("delivery_warning", None)
    return v4


def run(recipe: str, graph, config=None, linestyle: str = "straight",
        suppress_delivery_warning: bool = False) -> dict:
    if recipe == "auto-v2":
        return auto_v2(graph, config, linestyle, suppress_delivery_warning)
    raise ValueError(f"unknown recipe {recipe!r}; available {sorted(RECIPE_VERSIONS)}")
