"""Offline fit of P(free | features) for fam_pm, from observation sequences on DEV maps 0-9 only.

Labels = the final observation's observed_free (full coverage). Run:
    python heuristic_lab/families/_pm_fit.py
"""
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB.parent)); sys.path.insert(0, str(LAB))

from common import visibility  # noqa: E402
from main_algo import corner_selection  # noqa: E402
from main_algo.CADENCE import run_cadence  # noqa: E402
from families import fam_ray, fam_pm  # noqa: E402
from families.raytools import State  # noqa: E402

snaps = []
last_seen = [None]
orig_observe = visibility.Sensor.observe


def observe(self, positions):
    r = orig_observe(self, positions)
    last_seen[0] = r[0]
    return r


visibility.Sensor.observe = observe
base = fam_ray.make_ray_edge(0.5, 0.5)


def rec(obs):
    snaps.append(State(obs))
    return base(obs)


corner_selection.HEURISTICS["_rec"] = rec
corner_selection.ACTIVE_HEURISTIC = "_rec"

maps = visibility.map_files()[:10]
rows = []
for m in maps:
    for seed in range(3):
        snaps.clear()
        run_cadence(str(m), seed=seed, policy="student", deployment_seed=seed, quiet=True)
        allfree = last_seen[0]
        for st in snaps:
            W, H, S = st.W, st.H, st.S
            lab = np.zeros(S, bool)
            lab[[y * W + x for x, y in allfree]] = True
            F = fam_pm.features(st)
            u = np.flatnonzero(st.unk[:S])
            rows.append(np.column_stack([F[u], lab[u]]))
D = np.concatenate(rows)
np.save(LAB / "results" / "pm_fit_data.npy", D)
print(D.shape)
