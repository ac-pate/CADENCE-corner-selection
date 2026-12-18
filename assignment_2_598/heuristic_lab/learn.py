"""Offline data + fit for fam_lead (DEV maps 0-9 only; seeds 10-29 => new depots).
Data generation uses the simulator Sensor to LABEL true gains: training only,
the resulting policy uses observation features alone."""
import sys, json, random, multiprocessing as mp
from pathlib import Path
import numpy as np
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent)); sys.path.insert(0, str(LAB))
OUT = LAB / "results" / "learn_data.npz"

def gen(args):
    m, seed = args
    from common.visibility import Sensor
    from main_algo.CADENCE import make_observation
    from families.fam_lead import raw_features
    from families.raytools import state, frontier_idx
    rng = random.Random(1000 + seed)
    s = Sensor(m)
    rows = []
    try:
        pos = [random.Random(seed).choice(sorted(s.free))]
        step = 0
        while True:
            obs, cands = make_observation(s, pos, step)
            if len(obs.observed_free) == len(s.free) or not cands or step > 80:
                break
            st = state(obs); fr = frontier_idx(st)
            X = [raw_features(c, st, obs, fr) for c in cands]
            y = [len(s.visible_from(c) - obs.observed_free) for c in cands]
            rows.append((X, y))
            # behaviour: mostly best-predicted (g30 + vf), sometimes random -> diverse states
            if rng.random() < 0.25:
                c = rng.choice(cands)
            else:
                c = cands[int(np.argmax([x[2] + x[6] for x in X]))]
            pos.append(c); step += 1
    finally:
        s.close()
    return rows

def main():
    from common.visibility import map_files
    if not OUT.exists() or "--regen" in sys.argv:
        inst = [(str(m), k) for m in map_files()[:10] for k in range(10, 30)]
        with mp.get_context("spawn").Pool(6) as p:
            res = p.map(gen, inst, chunksize=1)
        Xs, ys, gid = [], [], []
        g = 0
        for rows in res:
            for X, y in rows:
                Xs += X; ys += y; gid += [g] * len(y); g += 1
        np.savez(OUT, X=np.array(Xs), y=np.array(ys), g=np.array(gid))
    d = np.load(OUT); X, y, g = d["X"], d["y"].astype(float), d["g"]
    print("decisions", g.max() + 1, "rows", len(y))
    from families.fam_lead import FEAT_NAMES
    groups = np.split(np.arange(len(y)), np.flatnonzero(np.diff(g)) + 1)
    def evaluate(score):
        hit = reg = 0.0
        for idx in groups:
            yt = y[idx]; best = yt.max()
            if best == 0: continue
            pick = idx[np.argmax(score[idx])]
            reg += (best - y[pick]) / best; hit += y[pick] == best
        n = sum(1 for idx in groups if y[idx].max() > 0)
        return hit / n, reg / n
    for j, n in enumerate(FEAT_NAMES):
        sgn = -1 if n == "dist" else 1
        h, r = evaluate(sgn * X[:, j]); print(f"  single {n:5s} hit {h:.3f} regret {r:.3f}")
    h, r = evaluate(X[:, 2] + X[:, 6]); print(f"  g30+vf      hit {h:.3f} regret {r:.3f}")
    # listwise softmax fit, target = softmax(y/T) within each decision
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    out = {}
    for T, l2 in ((1.0, 1e-3), (5.0, 1e-3), (0.3, 1e-3)):
        w = np.zeros(Z.shape[1]); lr = 0.05
        tgt = np.zeros(len(y))
        for idx in groups:
            e = np.exp((y[idx] - y[idx].max()) / T); tgt[idx] = e / e.sum()
        for it in range(600):
            s = Z @ w
            grad = np.zeros_like(w)
            for idx in groups:
                e = np.exp(s[idx] - s[idx].max()); p = e / e.sum()
                grad += Z[idx].T @ (p - tgt[idx])
            w -= lr * (grad / len(groups) + l2 * w)
        h, r = evaluate(Z @ w)
        tag = f"T{T}"
        print(f"  fit {tag:6s} hit {h:.3f} regret {r:.3f}  w={np.round(w,2).tolist()}")
        out[tag] = (w / sd).tolist()
    (LAB / "families" / "lead_weights.json").write_text(json.dumps(out))

if __name__ == "__main__":
    main()
