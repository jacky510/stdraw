# -*- coding: utf-8 -*-
"""Instrumented probe: dump straighten_degenerate_arcs reports per call site."""
import json
import sys

import stdraw.routing as R
import stdraw.layout_auto as LA

_calls = []
_orig = R.Router.straighten_degenerate_arcs

def patched(self, routes, frozen=(), loop_members=()):
    before = {i: (routes[i].get("kind"), len(routes[i]["points"])) for i in sorted(routes)}
    rep = _orig(self, routes, frozen=frozen, loop_members=loop_members)
    changed = {}
    for i in sorted(routes):
        bk = before[i]
        nk = (routes[i].get("kind"), len(routes[i]["points"]))
        if bk != nk:
            a, b = self.edges[i]
            changed["%s->%s" % (a, b)] = (bk, nk)
    _calls.append({"members_n": len(loop_members or ()),
                   "by_index": {k: v for k, v in (rep.get("by_index") or {}).items()},
                   "changed": changed})
    return rep

R.Router.straighten_degenerate_arcs = patched

from stdraw.dsl import parse
from stdraw.layout_auto import AutoConfig, layout

graph = parse(open(sys.argv[1], encoding="utf-8").read())
cfg = AutoConfig()
layout(graph, cfg, "straight")
print(json.dumps(_calls, ensure_ascii=False, indent=1, default=str))
