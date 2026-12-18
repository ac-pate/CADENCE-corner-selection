"""Export the data behind the two animated figures on the Assignment 2 page.

Figure 1: the toy observation of the report's explainer figure, scored with the
          real functions in main_algo/corner_selection.py.
Figure 2: every decision of one ray_frontier run (dungeon_12, seed 0).

    python export_data.py <path to assignment_2_598>

Writes ../assets/data.js
"""
import json
import sys
from pathlib import Path

import numpy as np

SRC = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(SRC / "analysis"))
from common.visibility import map_files, prepare_map  # noqa: E402
from main_algo import CADENCE, corner_selection as cs  # noqa: E402
import make_explainer_fig as ex  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "assets" / "data.js"


def fig1():
    obs, cands, agents = ex.parse(ex.TOY)
    g = cs._Grid(obs)
    W = g.W
    fr = cs._frontier(g)
    key = cs.ray_frontier_key(obs)
    out = {"rows": ex.TOY.strip().splitlines(), "agents": agents, "cands": {}}
    for k, c in cands.items():
        w = ex.cell_weights(c, g)
        ray = cs._ray_gain(c, g, cs.RF_P)
        seen = fr[cs._sees(c, g, fr)] if fr.size else []
        cells = [[int(u % W), int(u // W), round(float(w[u]), 5)]
                 for u in np.flatnonzero(g.unk[:g.S]) if w[u] > 0]
        out["cands"][k] = {
            "pos": list(c), "ray": round(float(ray), 2), "frontier": int(len(seen)),
            "score": round(float(key(c)[0]), 2), "cells": cells,
            "seen": [[int(i % W), int(i // W)] for i in seen],
        }
    out["best"] = max(cands, key=lambda k: key(cands[k]))
    # the blocked ray drawn in the report figure (candidate B)
    c = cands["B"]
    w = ex.cell_weights(c, g)
    blocked = [int(u) for u in np.flatnonzero(g.unk[:g.S]) if w[u] == 0.0]
    tgt = min(blocked, key=lambda u: abs(u % W - 7) + abs(u // W - 4))
    wall = ex.first_wall(c, tgt, g)
    out["blocked"] = {"wall": [wall % W, wall // W], "target": [tgt % W, tgt // W]}
    return out


def grid(obs):
    rows = [["?"] * obs.width for _ in range(obs.height)]
    for x, y in obs.observed_free:
        rows[y][x] = "."
    for x, y in obs.observed_walls:
        rows[y][x] = "#"
    return "".join("".join(r) for r in rows)


def fig2(name="dungeon_12", seed=0):
    map_path = {m.stem: m for m in map_files()}[name]
    prepare_map(map_path)
    cs.ACTIVE_HEURISTIC = "ray_frontier"
    log = []
    original = CADENCE.choose_corner

    def recording(candidates, observation, rng):
        key = cs.ray_frontier_key(observation)
        chosen = original(candidates, observation, rng)
        log.append((observation, {c: key(c)[0] for c in candidates}, chosen))
        return chosen

    CADENCE.choose_corner = recording
    try:
        res = CADENCE.run_cadence(map_path, seed=seed, policy="student",
                                  deployment_seed=seed, quiet=True)
    finally:
        CADENCE.choose_corner = original
    total = res["total_free_cells"]
    steps = []
    for (obs, scores, chosen), t in zip(log, res["trace"]):
        steps.append({
            "grid": grid(obs), "agents": [list(p) for p in obs.agent_positions],
            "cands": [[c[0], c[1], round(float(s), 1)] for c, s in scores.items()],
            "chosen": list(chosen), "score": round(float(scores[chosen]), 1),
            "cov": round(len(obs.observed_free) / total, 3), "new": t["new_cells"],
        })
    # final state: replay the visibility of the last deployment
    last = log[-1][0]
    sensor = CADENCE.Sensor(map_path)
    final, _ = CADENCE.make_observation(sensor, res["agent_positions"], len(steps))
    return {"map": name, "seed": seed, "w": last.width, "h": last.height,
            "depot": list(last.deployment_point), "steps": steps,
            "final": {"grid": grid(final), "agents": [list(p) for p in final.agent_positions]},
            "deployments": res["teleport_steps"]}


data = {"fig1": fig1(), "fig2": fig2()}
OUT.write_text("window.A2_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")
print(OUT, OUT.stat().st_size, "bytes;", data["fig2"]["deployments"], "deployments")
for k, v in data["fig1"]["cands"].items():
    print(k, v["ray"], v["frontier"], v["score"])
