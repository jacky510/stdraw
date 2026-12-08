# -*- coding: utf-8 -*-
"""stdraw systems-thinking diagram engine.

Three-layer architecture:
    Layout layer (layout_auto, replaceable implementations)
    Quality layer (metrics five-metric certificate + check geometry self-inspection + loops loop semantic audit) -- this project's moat
    Viewer layer (viewer/)

Honest tiering promise: if a certificate cannot be obtained we say so; we never claim 0 crossings for arbitrary graphs.
"""

# Independent version line (jacky ruling 2026-12-09: this fork does NOT
# follow upstream stdraw's numbering).  1.0.0 = the 30-graph reference
# corpus fully delivered through the manual interaction protocol
# (BEST 23 + certified_b 7, zero uncertified) with the grading contract,
# manual pipeline and docs unfrozen.  Historical 0.8.0-era archives are
# a separate era: certificates produced before this bump carry 0.8.0.
__version__ = "1.0.0"

from .model import Graph, Node, Edge, Loop, Group
from .dsl import parse, dumps
from . import recipes
from .metrics import certificate_auto
from .check import geometry_report
from .loops import loops_audit
from . import crossing_exact          # WS2: exact crossing-number layer (optional ortools)
from . import regularity              # WS2: structure detection + computable definitions of regularity
from . import placement               # WS2: slot-discretized placement (optional ortools)
from . import ringlayout              # ref-scrubbed: loop-driven ring placement (trigger decision + slots)

__all__ = [
    "Graph", "Node", "Edge", "Loop", "Group",
    "parse", "dumps",
    "certificate_auto", "geometry_report",
    "loops_audit", "recipes",
    "crossing_exact", "regularity", "placement",
]
