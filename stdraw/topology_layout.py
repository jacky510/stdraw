# -*- coding: utf-8 -*-
"""Topology-driven layout for CLD diagrams (stdraw20 V2 port).

Uses the DECLARED feedback loops from the DSL as the structural skeleton:
- Each declared loop's nodes are placed on a circle/ellipse
- Shared nodes (in multiple loops) gravitate to cluster intersections
- Hubs (high-degree / multi-loop nodes) gravitate toward the canvas center
- Nodes not in any loop are placed near their connected loop nodes
- Y coordinates are quantized to row pitch (Router compatibility)
- Layout maximizes canvas utilization (owner calibration: area spread)

Family-scoring note (kept as a design invariant from the stdraw20
campaign): hub_centrality is NEVER rewarded inside the loop family, and
generator scores are only ever compared WITHIN one graph's candidate pool
-- never across families or graphs.
"""
import math
from collections import defaultdict


def topology_positions(graph, widths, card_h, cfg):
    """Compute node positions from declared loop topology.
    Returns ({v: (x, y)}, meta) or None if no loops declared."""
    loops = [lp for lp in getattr(graph, "loops", [])
             if hasattr(lp, "nodes") and lp.nodes]
    if not loops:
        return None

    nodes = list(graph.node_ids())
    edges = [(e.a, e.b) for e in graph.edges]
    node_set = set(nodes)

    # --- membership ---
    node_loops = defaultdict(list)
    for i, lp in enumerate(loops):
        for v in lp.nodes:
            if v in node_set:
                node_loops[v].append(i)

    # --- degree (for hub detection) ---
    deg = defaultdict(int)
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1

    # --- loop centers: force-directed separation ---
    n_loops = len(loops)
    loop_shared = defaultdict(int)  # (i,j) -> shared node count
    for v, lps in node_loops.items():
        for x in range(len(lps)):
            for y in range(x + 1, len(lps)):
                key = (min(lps[x], lps[y]), max(lps[x], lps[y]))
                loop_shared[key] += 1

    # initial: spread on a large circle
    init_r = max(250, 80 * n_loops)
    centers = {i: (init_r * math.cos(2 * math.pi * i / n_loops),
                   init_r * math.sin(2 * math.pi * i / n_loops))
               for i in range(n_loops)}

    for _ in range(60):
        new_c = {}
        for i in range(n_loops):
            fx, fy = 0.0, 0.0
            for j in range(n_loops):
                if i == j:
                    continue
                dx = centers[j][0] - centers[i][0]
                dy = centers[j][1] - centers[i][1]
                d = math.hypot(dx, dy) or 1.0
                shared = loop_shared.get((min(i, j), max(i, j)), 0)
                if shared > 0:
                    f = shared * 3.0          # attraction per shared node
                else:
                    f = -8000.0 / (d * d)     # repulsion
                fx += f * dx / d
                fy += f * dy / d
            new_c[i] = (centers[i][0] + fx * 0.05,
                        centers[i][1] + fy * 0.05)
        centers = new_c

    # --- loop radii (enough circumference for card widths) ---
    radii = {}
    for i, lp in enumerate(loops):
        ln = [v for v in lp.nodes if v in node_set]
        circ = sum(widths.get(v, 120) for v in ln) + cfg.min_gap * max(len(ln), 1)
        radii[i] = max(circ / (2 * math.pi), 120)

    # --- place nodes ---
    pos = {}
    # single-loop nodes on their circle
    for i, lp in enumerate(loops):
        cx, cy = centers[i]
        r = radii[i]
        members = [v for v in lp.nodes
                   if v in node_set and len(node_loops.get(v, [])) == 1
                   and v not in pos]
        if not members:
            continue
        base = math.atan2(cy, cx) if (cx or cy) else 0
        for k, v in enumerate(members):
            ang = base + 2 * math.pi * k / len(members)
            pos[v] = [cx + r * math.cos(ang), cy + r * math.sin(ang)]

    # shared nodes: weighted average of their loops' circle positions
    for v, lps in node_loops.items():
        if len(lps) <= 1 or v in pos:
            if v not in pos and len(lps) == 1:
                continue  # already handled above
        if v in pos and len(lps) <= 1:
            continue
        # compute target from each loop
        tx, ty = 0.0, 0.0
        for i in lps:
            cx, cy = centers[i]
            r = radii[i]
            # find this node's assigned angle on the circle (use degree position)
            members = [u for u in loops[i].nodes if u in node_set]
            if v in members:
                k = members.index(v)
                ang = 2 * math.pi * k / max(len(members), 1)
            else:
                ang = 0
            tx += cx + r * math.cos(ang)
            ty += cy + r * math.sin(ang)
        pos[v] = [tx / len(lps), ty / len(lps)]

    # non-loop nodes near connected loop nodes
    for v in nodes:
        if v in pos:
            continue
        neighbors = []
        for a, b in edges:
            if a == v and b in pos:
                neighbors.append(pos[b])
            elif b == v and a in pos:
                neighbors.append(pos[a])
        if neighbors:
            ax = sum(p[0] for p in neighbors) / len(neighbors)
            ay = sum(p[1] for p in neighbors) / len(neighbors)
            # offset outward from canvas center
            all_x = [p[0] for p in pos.values()]
            all_y = [p[1] for p in pos.values()]
            mx = sum(all_x) / len(all_x)
            my = sum(all_y) / len(all_y)
            dx, dy = ax - mx, ay - my
            d = math.hypot(dx, dy) or 1.0
            pos[v] = [ax + dx / d * 180, ay + dy / d * 180]
        else:
            pos[v] = [0, -300]

    # --- enforce spacing (simple pairwise relaxation) ---
    min_gap = cfg.min_gap
    for _ in range(30):
        moved = False
        sorted_v = sorted(nodes, key=lambda v: (pos[v][1], pos[v][0]))
        for i in range(len(sorted_v)):
            for j in range(i + 1, len(sorted_v)):
                u, w = sorted_v[i], sorted_v[j]
                if pos[w][1] - pos[u][1] > card_h * 2:
                    break
                wu = widths.get(u, 120)
                ww = widths.get(w, 120)
                dx = pos[w][0] - pos[u][0]
                dy = pos[w][1] - pos[u][1]
                need_x = (wu + ww) / 2 + min_gap
                need_y = card_h + min_gap
                if abs(dx) < need_x and abs(dy) < need_y:
                    if abs(dy) >= card_h * 0.8:
                        # separate vertically
                        sign = 1 if dy >= 0 else -1
                        push = (need_y - abs(dy)) / 2
                        pos[u][1] -= sign * push
                        pos[w][1] += sign * push
                    else:
                        # separate horizontally
                        sign = 1 if dx >= 0 else -1
                        push = (need_x - abs(dx)) / 2
                        pos[u][0] -= sign * push
                        pos[w][0] += sign * push
                    moved = True
        if not moved:
            break

    # --- quantize y to row pitch (Router compatibility) ---
    pitch = cfg.pitch
    for v in nodes:
        pos[v][1] = int(round(pos[v][1] / pitch)) * pitch

    # --- within each row, enforce x-ordering and spacing ---
    rows = defaultdict(list)
    for v in nodes:
        rows[pos[v][1]].append(v)
    for y in sorted(rows):
        row = sorted(rows[y], key=lambda v: pos[v][0])
        for i in range(len(row) - 1):
            u, w = row[i], row[i + 1]
            need = (widths.get(u, 120) + widths.get(w, 120)) / 2 + min_gap
            if pos[w][0] - pos[u][0] < need:
                pos[w][0] = pos[u][0] + need

    # --- shift to positive coordinates, snap to grid ---
    all_x = [pos[v][0] for v in nodes]
    all_y = [pos[v][1] for v in nodes]
    ox = cfg.margin - min(all_x)
    oy = cfg.top - min(all_y)

    result = {}
    for v in nodes:
        x = int(round((pos[v][0] + ox) / cfg.grid)) * cfg.grid
        y = int(round((pos[v][1] + oy) / cfg.grid)) * cfg.grid
        result[v] = (x, y)

    meta = {
        "topology_loops": len(loops),
        "topology_shared_nodes": sum(1 for v, lps in node_loops.items()
                                     if len(lps) > 1),
        "topology_hubs": [v for v in nodes if deg[v] >= 5],
    }
    return result, meta
