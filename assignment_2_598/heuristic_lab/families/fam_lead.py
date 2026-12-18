"""Lead family: learned linear scorer over observation-only features.

Features per candidate (all from the Observation): probabilistic ray gains at
several p, visible-frontier count, LOS-unknown in windows, distance. Each feature
is divided by its max over the current candidates (scale-free). Weights are fit
offline by heuristic_lab/learn.py on DEV maps only and stored in lead_weights.json.
"""
import json
from pathlib import Path

import numpy as np

from families.raytools import state, ray_gain, visible_mask, frontier_idx
from families.fam_base import glos

PS = (0.1, 0.2, 0.3, 0.5, 0.7, 1.0)
FEAT_NAMES = [f"g{int(p*100)}" for p in PS] + ["vf", "w3", "w6", "dist"]


def raw_features(c, st, obs, fr):
    f = [ray_gain(c, st, p) for p in PS]
    f.append(float(visible_mask(c, st, fr).sum()) if fr.size else 0.0)
    f.append(glos(c, st, 3))
    f.append(glos(c, st, 6))
    f.append(float(obs.distances[c]))
    return f


def feature_matrix(cands, obs):
    st = state(obs)
    fr = frontier_idx(st)
    X = np.array([raw_features(c, st, obs, fr) for c in cands], float)
    m = X.max(axis=0)
    m[m == 0] = 1.0
    return X / m


WEIGHTS_FILE = Path(__file__).with_name("lead_weights.json")


def make_learned(tag):
    def factory(obs):
        W = json.loads(WEIGHTS_FILE.read_text())[tag]
        w = np.array(W, float)
        cache = {}

        def key(c):
            # Candidates are unknown inside the factory, so the scores are
            # normalised against all corner targets that key() has seen so far.
            # max() calls key once per candidate; we therefore use raw features
            # with per-feature global scale (set in learn.py) instead.
            if c not in cache:
                st = state(obs)
                fr = frontier_idx(st) if "fr" not in cache else cache["fr"]
                cache["fr"] = fr
                x = np.array(raw_features(c, st, obs, fr), float)
                cache[c] = float(x @ w)
            return (round(cache[c], 9), -obs.distances[c], -c[1], -c[0])
        return key
    return factory


HEURISTICS = {}
if WEIGHTS_FILE.exists():
    for _tag in json.loads(WEIGHTS_FILE.read_text()):
        HEURISTICS[f"lead_{_tag}"] = make_learned(_tag)
