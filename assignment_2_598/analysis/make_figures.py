"""Build every report figure/table from the experiment folders.

Reads  outputs/experiments/{full,ablation,random_var}/summary.csv (+ result.json traces)
Writes ../report/figures/*.pdf|png and ../report/tables/*.tex, plus analysis/numbers.json

    python analysis/make_figures.py
"""
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXP = ROOT / "outputs" / "experiments"
REPORT = ROOT.parent / "report"
FIG = REPORT / "figures"
TAB = REPORT / "tables"
FIG.mkdir(parents=True, exist_ok=True)
TAB.mkdir(parents=True, exist_ok=True)

MAIN = ["random", "gray", "gray_los", "gray_los_adapt", "gray_dist", "most_edge", "min_dist"]
MAIN_RULE = "gray_los_adapt"
COLORS = {"random": "#8a8984", "gray": "#2a78d6", "min_dist": "#eb6834", "most_edge": "#1baf7a",
          "gray_dist": "#eda100", "gray_los": "#6250d6", "gray_los_adapt": "#e87ba4"}
LABEL = {"random": "random", "gray": "gray (ours)", "gray_los": "gray-LOS (ours)", "gray_los_adapt": "gray-LOS-A (ours)",
         "gray_dist": "gray/dist (ours)", "most_edge": "most-edge [2]", "min_dist": "min-dist [2]"}
TEX = {"random": r"\texttt{random}", "gray": r"\texttt{gray}", "gray_los": r"\texttt{gray\_los}",
       "gray_dist": r"\texttt{gray\_dist}", "most_edge": r"\texttt{most\_edge}",
       "min_dist": r"\texttt{min\_dist}", "gray_los_adapt": r"\texttt{gray\_los\_A}"}

plt.rcParams.update({
    "font.family": "serif", "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9,
    "legend.fontsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#52514e",
    "xtick.color": "#52514e", "ytick.color": "#52514e", "axes.grid": True,
    "grid.color": "#e4e3df", "grid.linewidth": 0.6, "axes.axisbelow": True,
    "savefig.bbox": "tight", "savefig.dpi": 220})


def load(name):
    rows = []
    with (EXP / name / "summary.csv").open() as f:
        for r in csv.DictReader(f):
            r["seed"] = int(r["seed"])
            r["success"] = r["success"] == "True"
            r["steps"] = int(r["steps_to_full_coverage"]) if r["success"] else None
            r["peak"] = int(r["peak_agents_including_depot"])
            r["final"] = int(r["final_agents_including_depot"])
            r["zero"] = int(r["zero_gain_steps"])
            r["runtime"] = float(r["runtime_seconds"])
            r["free"] = int(r["total_free_cells"])
            rows.append(r)
    return rows


def trace_of(name, policy, mapname, seed):
    if name == "full" and policy == "gray_los_adapt":
        name = "full_adapt"
    p = EXP / name / policy / Path(mapname).stem / f"seed_{seed}" / "result.json"
    return json.loads(p.read_text())


def sign_test(wins, losses):
    """Two-sided exact sign test p-value (ties dropped)."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png")
    plt.close(fig)


def main():
    numbers = {}
    full = load("full")
    if (EXP / "full_adapt" / "summary.csv").exists():
        full += load("full_adapt")
    pols = [p for p in MAIN if any(r["policy"] == p for r in full)]
    maps = sorted({r["map"] for r in full}, key=lambda m: int("".join(c for c in m if c.isdigit())))
    seeds = sorted({r["seed"] for r in full})
    by = {(r["policy"], r["map"], r["seed"]): r for r in full}
    numbers["n_maps"], numbers["n_seeds"] = len(maps), len(seeds)
    numbers["free_cells_range"] = [min(r["free"] for r in full), max(r["free"] for r in full)]

    # ---------------- Table 1: main summary --------------------------------
    lines = []
    summ = {}
    for p in pols:
        rs = [r for r in full if r["policy"] == p]
        ok = [r for r in rs if r["success"]]
        steps = [r["steps"] for r in ok]
        w = t = l = 0
        ratios = []
        for m in maps:
            for s in seeds:
                a, b = by[(p, m, s)], by[("random", m, s)]
                if a["success"] and b["success"]:
                    w += a["steps"] < b["steps"]; t += a["steps"] == b["steps"]; l += a["steps"] > b["steps"]
                    ratios.append(a["steps"] / b["steps"])
        dec = sum(r["steps"] or 0 for r in ok)
        summ[p] = dict(success=100 * len(ok) / len(rs), mean=st.mean(steps), std=st.stdev(steps),
                       median=st.median(steps), peak=st.mean(r["peak"] for r in rs),
                       final=st.mean(r["final"] for r in rs),
                       zero=100 * sum(r["zero"] for r in ok) / max(1, dec),
                       ratio=st.mean(ratios), w=w, t=t, l=l, p=sign_test(w, l),
                       ms_per_decision=1000 * sum(r["runtime"] for r in ok) / max(1, dec),
                       runs=len(rs))
    numbers["summary"] = summ
    for p in pols:
        s = summ[p]
        wtl = "--" if p == "random" else f"{s['w']}/{s['t']}/{s['l']}"
        pv = "--" if p == "random" else (r"$<\!10^{-6}$" if s["p"] < 1e-6 else f"{s['p']:.1e}")
        rel = "1.00" if p == "random" else f"{s['ratio']:.2f}"
        lines.append(f"{TEX[p]} & {s['success']:.0f} & {s['mean']:.1f} $\\pm$ {s['std']:.1f} & "
                     f"{s['peak']:.1f} & {s['final']:.1f} & {rel} & {s['zero']:.0f} & {wtl} & {pv} & "
                     f"{s['ms_per_decision']:.1f} \\\\")
    (TAB / "main_summary.tex").write_text("\n".join(lines) + "\n")

    # ---------------- Fig: relative steps vs random (paired) ---------------
    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    hs = [p for p in pols if p != "random"]
    data = []
    for p in hs:
        data.append([by[(p, m, s)]["steps"] / by[("random", m, s)]["steps"]
                     for m in maps for s in seeds
                     if by[(p, m, s)]["success"] and by[("random", m, s)]["success"]])
    parts = ax.violinplot(data, positions=range(len(hs)), showextrema=False, widths=0.8)
    for body, p in zip(parts["bodies"], hs):
        body.set_facecolor(COLORS[p]); body.set_alpha(0.35); body.set_edgecolor("none")
    ax.boxplot(data, positions=range(len(hs)), widths=0.18, showfliers=False, patch_artist=True,
               medianprops={"color": "#0b0b0b"}, boxprops={"facecolor": "white", "edgecolor": "#52514e"},
               whiskerprops={"color": "#52514e"}, capprops={"color": "#52514e"})
    ax.axhline(1, color="#52514e", lw=0.9, ls="--")
    ax.text(-0.45, 1.03, "random = 1", ha="left", va="bottom", fontsize=7.5, color="#52514e")
    ax.set_xticks(range(len(hs)), [LABEL[p].replace(" (", "\n(") for p in hs])
    ax.set_ylabel("deployments / random\n(same map, depot, seed)")
    ax.set_yscale("log")
    from matplotlib.ticker import NullFormatter, NullLocator
    ax.yaxis.set_minor_locator(NullLocator()); ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_yticks([0.25, 0.5, 1, 2], ["0.25", "0.5", "1", "2"])
    ax.grid(axis="x", visible=False)
    save(fig, "relative_steps")

    # ---------------- Fig: per-map mean steps (dot plot) -------------------
    order = sorted(maps, key=lambda m: st.mean(by[("random", m, s)]["steps"] for s in seeds))
    fig, ax = plt.subplots(figsize=(6.8, 3.0))
    x = np.arange(len(order))
    for p in [q for q in pols if q in ("random", "gray", "gray_los_adapt", "most_edge", "min_dist")]:
        means = [st.mean(by[(p, m, s)]["steps"] for s in seeds if by[(p, m, s)]["success"]) for m in order]
        ax.plot(x, means, marker="o" if p != "random" else "s", ms=3.6 if p != "random" else 4,
                lw=0.9 if p != "random" else 1.4, color=COLORS[p], label=LABEL[p],
                alpha=0.95, zorder=3 if p != "random" else 2)
    rnd_sd = [st.stdev(by[("random", m, s)]["steps"] for s in seeds) for m in order]
    rnd_mu = [st.mean(by[("random", m, s)]["steps"] for s in seeds) for m in order]
    ax.fill_between(x, np.array(rnd_mu) - rnd_sd, np.array(rnd_mu) + rnd_sd, color=COLORS["random"],
                    alpha=0.15, lw=0, label="random $\\pm$1 sd")
    ax.set_xticks(x, [m.replace("dungeon_", "").replace(".png", "") for m in order], rotation=90)
    ax.set_xlabel("map id (sorted by random's mean)")
    ax.set_ylabel("mean deployments (10 seeds)")
    ax.legend(ncol=3, frameon=False, loc="upper left")
    ax.grid(axis="x", visible=False)
    save(fig, "per_map")

    # ---------------- Fig: mean coverage curve ----------------------------
    fig, ax = plt.subplots(figsize=(3.3, 2.6))
    H = 60
    curves = {}
    for p in pols:
        acc = np.zeros(H + 1)
        n = 0
        for m in maps:
            for s in seeds:
                res = trace_of("full", p, m, s)
                tot = res["total_free_cells"]
                cov = [res["trace"][0]["observed_cells_before"] / tot if res["trace"] else 1.0]
                cov += [t["observed_cells_after"] / tot for t in res["trace"]]
                cov = (cov + [cov[-1]] * (H + 1))[:H + 1]
                acc += np.array(cov); n += 1
        curves[p] = acc / n
        ax.plot(range(H + 1), 100 * curves[p], color=COLORS[p], lw=1.6 if p != "random" else 1.3,
                ls="-" if p != "random" else "--", label=LABEL[p])
    ax.set_xlabel("deployments $t$")
    ax.set_ylabel("mean coverage (%)")
    ax.set_xlim(0, H); ax.set_ylim(0, 101)
    ax.legend(frameon=False, loc="lower right", fontsize=7)
    save(fig, "coverage_curves")
    # deployments to reach 90 / 99 % coverage (mean over runs)
    reach = {}
    for p in pols:
        r90, r99 = [], []
        for m in maps:
            for s in seeds:
                res = trace_of("full", p, m, s)
                tot = res["total_free_cells"]
                cov = [res["trace"][0]["observed_cells_before"] / tot] + \
                      [t["observed_cells_after"] / tot for t in res["trace"]]
                r90.append(next(i for i, c in enumerate(cov) if c >= 0.90))
                r99.append(next(i for i, c in enumerate(cov) if c >= 0.99))
        reach[p] = {"t90": st.mean(r90), "t99": st.mean(r99)}
    numbers["reach"] = reach

    # ---------------- Fig: where the deployments go (gain vs waste) -------
    fig, ax = plt.subplots(figsize=(3.3, 2.6))
    for i, p in enumerate(pols):
        rs = [r for r in full if r["policy"] == p and r["success"]]
        useful = st.mean(r["steps"] - r["zero"] for r in rs)
        wasted = st.mean(r["zero"] for r in rs)
        ax.barh(i, useful, color=COLORS[p], height=0.62)
        ax.barh(i, wasted, left=useful, color=COLORS[p], alpha=0.35, height=0.62, hatch="////",
                edgecolor="white", lw=0)
        ax.text(useful + wasted + 0.6, i, f"{wasted:.1f}", va="center", fontsize=7.5, color="#52514e")
    ax.set_yticks(range(len(pols)), [LABEL[p] for p in pols])
    ax.invert_yaxis()
    ax.set_xlabel("mean deployments per run")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color="#52514e", label="revealed new cells"),
                       Patch(facecolor="#52514e", alpha=0.35, hatch="////", edgecolor="white",
                             label="zero-gain (number shown)")],
              frameon=False, fontsize=7, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    ax.grid(axis="y", visible=False)
    save(fig, "useful_vs_wasted")

    # ---------------- Random variability at a fixed depot -----------------
    if (EXP / "random_var" / "summary.csv").exists():
        rv = load("random_var")
        vmaps = sorted({r["map"] for r in rv}, key=lambda m: int("".join(c for c in m if c.isdigit())))
        fig, ax = plt.subplots(figsize=(3.4, 2.9))
        var_stats = {}
        for i, m in enumerate(vmaps):
            vals = [r["steps"] for r in rv if r["map"] == m and r["success"]]
            jitter = (np.random.default_rng(i).random(len(vals)) - 0.5) * 0.3 - 0.2
            ax.scatter(i + jitter, vals, s=9, color=COLORS["random"], alpha=0.7, zorder=2,
                       label="random (30 seeds)" if i == 0 else None)
            var_stats[m] = dict(mean=st.mean(vals), sd=st.stdev(vals), min=min(vals), max=max(vals),
                                cv=st.stdev(vals) / st.mean(vals))
            # deterministic heuristics at the same depot (deployment_seed 0 == full seed 0)
            for k, p in enumerate([q for q in pols if q != "random"]):
                v = by[(p, m, 0)]["steps"]
                ax.scatter([i + 0.06 + 0.06 * k], [v], color=COLORS[p], marker="D", s=16, zorder=3,
                           edgecolors="white", linewidths=0.4, label=LABEL[p] if i == 0 else None)
        ax.set_xticks(range(len(vmaps)), [m.replace(".png", "").replace("dungeon_", "") for m in vmaps])
        ax.set_xlabel("map id")
        ax.set_ylabel("deployments")
        ax.legend(ncol=2, frameon=False, fontsize=6.5, loc="lower left", bbox_to_anchor=(-0.02, 1.0),
                  handletextpad=0.3, columnspacing=0.8)
        ax.grid(axis="x", visible=False)
        save(fig, "random_variability")
        numbers["random_var"] = var_stats
        # fraction of random seeds that beat gray / most_edge at the same depot
        beat = {}
        for p in [q for q in pols if q != "random"]:
            tot = better = 0
            for m in vmaps:
                v = by[(p, m, 0)]["steps"]
                for r in rv:
                    if r["map"] == m and r["success"]:
                        tot += 1; better += r["steps"] < v
            beat[p] = better / tot
        numbers["random_beats_at_fixed_depot"] = beat

    # ---------------- Ablation: window radius -----------------------------
    if (EXP / "ablation" / "summary.csv").exists():
        ab = load("ablation")
        abby = {(r["policy"], r["map"], r["seed"]): r for r in ab}
        radii = {"gray_r1": 1, "gray_r2": 2, "gray": 3, "gray_r4": 4, "gray_r5": 5, "gray_r7": 7}
        amaps = sorted({r["map"] for r in ab}); aseeds = sorted({r["seed"] for r in ab})
        xs, mu, lo, hi = [], [], [], []
        abl = {}
        for p, r in radii.items():
            vals = [abby[(p, m, s)]["steps"] / by[("random", m, s)]["steps"]
                    for m in amaps for s in aseeds if (p, m, s) in abby and abby[(p, m, s)]["success"]]
            if not vals:
                continue
            xs.append(r); mu.append(st.mean(vals))
            se = st.stdev(vals) / math.sqrt(len(vals))
            lo.append(1.96 * se); hi.append(1.96 * se)
            abl[r] = dict(ratio=st.mean(vals), mean_steps=st.mean(abby[(p, m, s)]["steps"] for m in amaps
                                                                    for s in aseeds))
        fig, ax = plt.subplots(figsize=(3.3, 2.4))
        ax.errorbar(xs, mu, yerr=[lo, hi], color=COLORS["gray"], marker="o", ms=4, lw=1.4, capsize=2.5)
        ax.axhline(summ["most_edge"]["ratio"], color=COLORS["most_edge"], ls=":", lw=1.2)
        ax.text(xs[-1], summ["most_edge"]["ratio"], "most-edge", color=COLORS["most_edge"], fontsize=7,
                ha="right", va="bottom")
        ax.set_xticks(xs, [f"{r}\n({2*r+1}x{2*r+1})" for r in xs])
        ax.set_xlabel("window radius $r$")
        ax.set_ylabel("deployments / random")
        save(fig, "ablation_radius")
        numbers["ablation"] = abl

    # ---------------- Map size vs gain ------------------------------------
    fig, ax = plt.subplots(figsize=(3.3, 2.4))
    for p in ["gray", "most_edge", "min_dist"]:
        if p not in pols:
            continue
        xs_, ys_ = [], []
        for m in maps:
            free = by[("random", m, 0)]["free"]
            ratio = st.mean(by[(p, m, s)]["steps"] / by[("random", m, s)]["steps"] for s in seeds)
            xs_.append(free); ys_.append(ratio)
        ax.scatter(xs_, ys_, s=12, color=COLORS[p], label=LABEL[p], alpha=0.85)
        numbers.setdefault("corr_free_ratio", {})[p] = float(np.corrcoef(xs_, ys_)[0, 1])
    ax.axhline(1, color="#52514e", lw=0.8, ls="--")
    ax.set_xlabel("free cells in map")
    ax.set_ylabel("mean deployments / random")
    ax.legend(frameon=False, fontsize=7)
    save(fig, "size_vs_gain")

    # ---------------- per-map loss cases for 'gray' vs random -------------
    losses = []
    for p in ["gray", "gray_los", "most_edge"]:
        for m in maps:
            for s in seeds:
                a, b = by[(p, m, s)], by[("random", m, s)]
                if a["steps"] >= b["steps"]:
                    losses.append(dict(policy=p, map=m, seed=s, steps=a["steps"], random=b["steps"]))
    numbers["not_better_cases"] = losses
    # gray vs most_edge head-to-head
    h2h = {}
    for a in pols:
        for b in pols:
            if a != b:
                h2h[f"{a}>{b}"] = sum(by[(a, m, s)]["steps"] < by[(b, m, s)]["steps"]
                                      for m in maps for s in seeds) / (len(maps) * len(seeds))
    numbers["h2h"] = h2h
    # ---------------- example trace (Q2.2) + tex snippets -----------------
    import shutil
    tdir = ROOT / "outputs" / "example_trace" / f"{MAIN_RULE}_dungeon_12_seed_0"
    if tdir.exists():
        shutil.copy(tdir / "snapshots.pdf", FIG / "trace_graylos.pdf")
        shutil.copy(tdir / "snapshots.png", FIG / "trace_graylos.png")
        with (tdir / "steps.csv").open() as f:
            tr = list(csv.DictReader(f))
        body = [r"\begin{tabular}{rrcrrrr}", r"\toprule",
                r"$t$ & $|S_t|$ & $c_t$ & score & 2nd & $d_t(c_t)$ & new \\", r"\midrule"]
        show = tr[:8] + tr[-3:]
        for k, r in enumerate(show):
            if k == 8:
                body.append(r"\multicolumn{7}{c}{$\vdots$} \\")
            body.append(f"{r['step']} & {r['n_candidates']} & ({r['chosen_x']},{r['chosen_y']}) & {r['score']} & "
                        f"{r['runner_up_score'] or '--'} & {r['known_dist']} & {r['new_cells']} " + r"\\")
        body += [r"\bottomrule", r"\end{tabular}"]
        (TAB / "trace_table.tex").write_text("\n".join(body) + "\n")
        (TAB / "trace_maxS.tex").write_text(str(max(int(r["n_candidates"]) for r in tr)))
        numbers["trace"] = {"deployments": len(tr), "zero_gain": sum(r["new_cells"] == "0" for r in tr)}
    n_runs = sum(summ[p]["runs"] for p in pols)
    (TAB / "n_runs.tex").write_text(f"{n_runs} runs on {len(maps)} maps with {len(seeds)} seeds each")
    s0 = summ[MAIN_RULE]
    (TAB / "headline.tex").write_text(
        f"{100 * (1 - s0['ratio']):.0f}" + r"\%" + " fewer deployments than random on average "
        f"(fewer in {s0['w']} of {s0['w'] + s0['t'] + s0['l']} paired runs)")
    # per-map table (appendix): mean deployments over seeds, best per row in bold
    rows_tex = [r"\begin{table*}[t]", r"\centering",
                r"\caption{Mean deployments to complete coverage per map (10 seeds each; lower is better; "
                r"best per row in bold). $|W|$ is the number of free cells.}",
                r"\label{tab:permap}", r"\footnotesize",
                r"\begin{tabular}{lr" + "r" * len(pols) + "}", r"\toprule",
                "map & $|W|$ & " + " & ".join(TEX[p] for p in pols) + r" \\", r"\midrule"]
    for m in maps:
        vals = {p: st.mean(by[(p, m, s)]["steps"] for s in seeds) for p in pols}
        best = min(vals.values())
        cells = [(r"\textbf{%.1f}" % v) if abs(v - best) < 1e-9 else "%.1f" % v for v in vals.values()]
        rows_tex.append(m.replace(".png", "").replace("_", r"\_") + f" & {by[('random', m, 0)]['free']} & "
                        + " & ".join(cells) + r" \\")
    rows_tex += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    (TAB / "per_map.tex").write_text("\n".join(rows_tex) + "\n")
    (HERE / "numbers.json").write_text(json.dumps(numbers, indent=2, default=float))
    print(json.dumps({k: v for k, v in numbers.items() if k != "not_better_cases"}, indent=1,
                     default=float)[:6000])
    print("loss cases:", len(losses))


if __name__ == "__main__":
    main()
