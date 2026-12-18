"""Export the data behind the results charts on the Assignment 2 page.

Same inputs and definitions as analysis/make_report_v2.py (final_5way and
random_var experiment sets), so the charts match the report's figures.

    python export_charts.py <path to assignment_2_598>

Writes ../assets/charts.js
"""
import csv
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np

SRC = Path(sys.argv[1]).resolve()
EXP = SRC / "outputs" / "experiments"
OUT = Path(__file__).resolve().parent.parent / "assets" / "charts.js"
POLS = ["random", "most_edge", "gray_los_wide", "ray_frontier", "expected_view"]
MAIN = "ray_frontier"


def load(name):
    with (EXP / name / "summary.csv").open(newline="") as f:
        return [dict(policy=r["policy"], map=r["map"], seed=int(r["seed"]),
                     steps=int(r["steps_to_full_coverage"])) for r in csv.DictReader(f)]


def mapnum(m):
    return int("".join(c for c in m if c.isdigit()))


rows = load("final_5way")
by = {(r["policy"], r["map"], r["seed"]): r["steps"] for r in rows}
maps = sorted({r["map"] for r in rows}, key=mapnum)
seeds = sorted({r["seed"] for r in rows})
assert len(rows) == len(POLS) * len(maps) * len(seeds) == 1500

# ---- Fig 3: deployments / random's on the same map and start ----
rel = {}
for p in POLS[1:]:
    d = np.array([by[(p, m, s)] / by[("random", m, s)] for m in maps for s in seeds])
    q1, med, q3 = np.percentile(d, [25, 50, 75])
    iqr = q3 - q1
    lo, hi = d[d >= q1 - 1.5 * iqr].min(), d[d <= q3 + 1.5 * iqr].max()
    # violin outline: Gaussian KDE on the plotted values (Scott's rule), like matplotlib's violinplot
    h = d.std(ddof=1) * len(d) ** (-1 / 5)
    ys = np.linspace(d.min(), d.max(), 48)
    dens = np.exp(-0.5 * ((ys[:, None] - d[None, :]) / h) ** 2).sum(axis=1)
    rel[p] = dict(vals=[round(float(v), 4) for v in d], q1=float(q1), med=float(med), q3=float(q3),
                  lo=float(lo), hi=float(hi), ys=[round(float(v), 4) for v in ys],
                  dens=[round(float(v), 4) for v in dens / dens.max()])

# ---- Fig 4: mean deployments per map, maps sorted by random's mean ----
pm = {m: {p: st.mean(by[(p, m, s)] for s in seeds) for p in POLS} for m in maps}
order = sorted(maps, key=lambda m: pm[m]["random"])
permap = {p: [dict(mean=round(pm[m][p], 2), min=min(by[(p, m, s)] for s in seeds),
                   max=max(by[(p, m, s)] for s in seeds)) for m in order]
          for p in ("random", "gray_los_wide", MAIN)}

# ---- Fig 5: random from one fixed start, 30 seeds, against the rule ----
rv = load("random_var")
vmaps = sorted({r["map"] for r in rv})
rvar = [dict(map=str(mapnum(m)), vals=[r["steps"] for r in rv if r["map"] == m], main=by[(MAIN, m, 0)])
        for m in vmaps]

# ---- extra: mean share of the map seen after each deployment ----
H = 60
cov = {}
for p in POLS:
    acc = np.zeros(H + 1)
    for m in maps:
        for s in seeds:
            res = json.loads((EXP / "final_5way" / p / Path(m).stem / f"seed_{s}" / "result.json").read_text())
            tot = res["total_free_cells"]
            c = [res["trace"][0]["observed_cells_before"] / tot] + \
                [t["observed_cells_after"] / tot for t in res["trace"]]
            acc += np.array((c + [c[-1]] * (H + 1))[:H + 1])
    cov[p] = [round(float(v), 4) for v in acc / (len(maps) * len(seeds))]

data = dict(rel=rel, permap=permap, rvar=rvar, cov=cov)
OUT.write_text("window.A2_CHARTS = " + json.dumps(data, separators=(",", ":")) + ";\n")
print(OUT, OUT.stat().st_size, "bytes")
print("medians", {p: round(v["med"], 2) for p, v in rel.items()})
print("cov at 10 deployments", {p: v[10] for p, v in cov.items()})
print("rvar", [(r["map"], min(r["vals"]), max(r["vals"]), r["main"]) for r in rvar])
