"""Figures, table and numbers for the rewritten report (5-policy final_5way set).

Reads   outputs/experiments/final_5way (+ full for the first `gray` rule, random_var)
Writes  ../report/figures/v2_*.pdf|png, ../report/tables/v2_summary.tex,
        analysis/numbers_v2.json

    python analysis/make_report_v2.py
"""
import json
import shutil
import statistics as st
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import NullFormatter, NullLocator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_figures as mf  # noqa: E402  (rcParams, loader, sign test)

NAME = "final_5way"
MAIN = "ray_frontier"      # the rule the report presents as final
POLS = ["random", "most_edge", "gray_los_wide", "ray_frontier", "expected_view"]
COLORS = {"random": "#8a8984", "most_edge": "#1baf7a", "gray_los_wide": "#e87ba4",
          "ray_frontier": "#eda100", "expected_view": "#6250d6"}
LABEL = {"random": "random", "most_edge": "most-edge", "gray_los_wide": "gray-LOS-wide",
         "ray_frontier": "ray-frontier", "expected_view": "expected-view"}
TEX = {p: r"\texttt{" + p.replace("_", r"\_") + "}" for p in POLS}

# Sans-serif text in every report figure; small margins so the caption sits close.
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "mathtext.fontset": "dejavusans", "pdf.fonttype": 42,
    "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "legend.fontsize": 7.5, "savefig.pad_inches": 0.02})

# Fig. 4 and Fig. 5 sit side by side: identical page size and axes rectangle (figure fractions).
PAIR_SIZE = (3.4, 1.95)                        # inches
PAIR_RECT = dict(left=0.125, right=0.985, bottom=0.185, top=0.87)
PAIR_XLABEL_Y = -0.17                          # x label height, axes fraction (same in both)


def save(fig, name, tight=True):
    with plt.rc_context({"savefig.bbox": "tight" if tight else "standard"}):
        for ext in ("pdf", "png"):
            fig.savefig(mf.FIG / f"{name}.{ext}")
    plt.close(fig)


def pair_axes():
    fig = plt.figure(figsize=PAIR_SIZE)
    fig.subplots_adjust(**PAIR_RECT)
    ax = fig.add_subplot()
    ax.set_ylim(0, 70)
    ax.set_yticks([0, 20, 40, 60])
    ax.grid(axis="x", visible=False)
    ax.xaxis.set_label_coords(0.5, PAIR_XLABEL_Y)
    return fig, ax


def pair_legend(ax, **kw):
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(-0.01, 0.98), borderaxespad=0,
              handletextpad=0.2, columnspacing=1.0, borderpad=0.1, **kw)


def trace(policy, m, s):
    p = mf.EXP / NAME / policy / Path(m).stem / f"seed_{s}" / "result.json"
    return json.loads(p.read_text())


def wtl(by, a, b, maps, seeds):
    w = sum(by[(a, m, s)]["steps"] < by[(b, m, s)]["steps"] for m in maps for s in seeds)
    t = sum(by[(a, m, s)]["steps"] == by[(b, m, s)]["steps"] for m in maps for s in seeds)
    return [w, t, len(maps) * len(seeds) - w - t]


def main():
    num = {}
    rows = mf.load(NAME)
    by = {(r["policy"], r["map"], r["seed"]): r for r in rows}
    maps = sorted({r["map"] for r in rows}, key=lambda m: int("".join(c for c in m if c.isdigit())))
    seeds = sorted({r["seed"] for r in rows})
    num["n_maps"], num["n_seeds"], num["n_runs"] = len(maps), len(seeds), len(rows)
    num["free_cells_range"] = [min(r["free"] for r in rows), max(r["free"] for r in rows)]
    num["peak_equals_steps_plus_1"] = all(r["peak"] == r["final"] == r["steps"] + 1 for r in rows)

    # ---- summary table ----
    summ, lines = {}, []
    for p in POLS:
        rs = [r for r in rows if r["policy"] == p]
        steps = [r["steps"] for r in rs]
        ratios = [by[(p, m, s)]["steps"] / by[("random", m, s)]["steps"] for m in maps for s in seeds]
        dec = sum(steps)
        summ[p] = dict(success=100 * sum(r["success"] for r in rs) / len(rs), mean=st.mean(steps),
                       sd=st.stdev(steps), min=min(steps), max=max(steps),
                       peak=st.mean(r["peak"] for r in rs), final=st.mean(r["final"] for r in rs),
                       ratio=st.mean(ratios), worst_ratio=max(ratios),
                       zero_per_run=st.mean(r["zero"] for r in rs),
                       zero_share=100 * sum(r["zero"] for r in rs) / dec,
                       wtl=wtl(by, p, "random", maps, seeds),
                       ms_per_decision=1000 * sum(r["runtime"] for r in rs) / dec,
                       seed_sd_per_map=st.mean(st.stdev(by[(p, m, s)]["steps"] for s in seeds) for m in maps))
        s = summ[p]
        w = "--" if p == "random" else "/".join(map(str, s["wtl"]))
        name = r"\textbf{" + TEX[p] + "}" if p == MAIN else TEX[p]
        lines.append(f"{name} & {s['success']:.0f} & {s['mean']:.1f} $\\pm$ {s['sd']:.1f} & {s['peak']:.1f} & "
                     f"{s['ratio']:.2f} & {s['zero_per_run']:.1f} & {w} \\\\")
    (mf.TAB / "v2_summary.tex").write_text("\n".join(lines) + "\n")
    num["summary"] = summ

    # ---- first rule (gray) from the earlier `full` set: same maps, seeds and random runs ----
    full = {(r["policy"], r["map"], r["seed"]): r for r in mf.load("full")}
    num["full_random_identical"] = all(full[("random", m, s)]["steps"] == by[("random", m, s)]["steps"]
                                       for m in maps for s in seeds)
    g = [full[("gray", m, s)] for m in maps for s in seeds]
    num["gray"] = dict(mean=st.mean(r["steps"] for r in g), zero_per_run=st.mean(r["zero"] for r in g),
                       wtl=[sum(full[("gray", m, s)]["steps"] < by[("random", m, s)]["steps"] for m in maps for s in seeds),
                            sum(full[("gray", m, s)]["steps"] == by[("random", m, s)]["steps"] for m in maps for s in seeds),
                            sum(full[("gray", m, s)]["steps"] > by[("random", m, s)]["steps"] for m in maps for s in seeds)])

    # ---- head to head and per-map: where expected_view is not the best ----
    ev = MAIN
    num["main"] = MAIN
    num["main_vs"] = {p: wtl(by, ev, p, maps, seeds) for p in POLS if p != ev}
    clean = [p for p in POLS if p != "expected_view"]
    pm = {m: {p: st.mean(by[(p, m, s)]["steps"] for s in seeds) for p in POLS} for m in maps}
    num["main_best_maps_clean"] = sum(pm[m][ev] <= min(pm[m][p] for p in clean) + 1e-9 for m in maps)
    num["main_not_best_maps_clean"] = {m: pm[m] for m in maps
                                       if pm[m][ev] > min(pm[m][p] for p in clean) + 1e-9}
    for other in ("gray_los_wide", "most_edge"):
        num["main_worst_vs_" + other] = sorted(
            ((by[(ev, m, s)]["steps"] - by[(other, m, s)]["steps"], m, s, by[(ev, m, s)]["steps"],
              by[(other, m, s)]["steps"]) for m in maps for s in seeds), reverse=True)[:4]
    num["main_closest_to_random"] = sorted(((by[(ev, m, s)]["steps"] / by[("random", m, s)]["steps"], m, s,
                                             by[(ev, m, s)]["steps"], by[("random", m, s)]["steps"])
                                            for m in maps for s in seeds), reverse=True)[:3]
    num["most_edge_losses_to_random"] = [(m, s, by[("most_edge", m, s)]["steps"], by[("random", m, s)]["steps"])
                                         for m in maps for s in seeds
                                         if by[("most_edge", m, s)]["steps"] > by[("random", m, s)]["steps"]]

    # ---- Fig: paired ratio to random ----
    fig, ax = plt.subplots(figsize=(3.45, 1.85))
    hs =[p for p in POLS if p != "random"]
    data = [[by[(p, m, s)]["steps"] / by[("random", m, s)]["steps"] for m in maps for s in seeds] for p in hs]
    parts = ax.violinplot(data, positions=range(len(hs)), showextrema=False, widths=0.85)
    for body, p in zip(parts["bodies"], hs):
        body.set_facecolor(COLORS[p]); body.set_alpha(0.45); body.set_edgecolor("none")
    ax.boxplot(data, positions=range(len(hs)), widths=0.16, showfliers=False, patch_artist=True,
               medianprops={"color": "#0b0b0b"}, boxprops={"facecolor": "white", "edgecolor": "#52514e"},
               whiskerprops={"color": "#52514e"}, capprops={"color": "#52514e"})
    for i, d in enumerate(data):
        ax.text(i + 0.14, st.median(d), f"{st.median(d):.2f}", va="center", fontsize=7, color="#0b0b0b")
    num["median_ratio"] = {p: st.median(d) for p, d in zip(hs, data)}
    ax.axhline(1, color="#52514e", lw=0.9, ls="--")
    ax.text(len(hs) - 0.5, 1.03, "random = 1", ha="right", va="bottom", fontsize=7, color="#52514e")
    ax.set_xticks(range(len(hs)), ["-\n".join(LABEL[p].rsplit("-", 1)) for p in hs], fontsize=7.5)
    ax.tick_params(axis="x", pad=2)
    ax.set_xlim(-0.55, len(hs) - 0.45)
    ax.set_ylabel("deployments / random")
    ax.set_yscale("log")
    ax.yaxis.set_minor_locator(NullLocator()); ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_yticks([0.125, 0.25, 0.5, 1], ["0.125", "0.25", "0.5", "1"])
    ax.set_ylim(0.12, 1.6)
    ax.grid(axis="x", visible=False)
    save(fig, "v2_relative")

    # ---- Fig: mean deployments per map (10 seeds), maps sorted by random's mean ----
    show = ["random", "gray_los_wide", MAIN]
    order = sorted(maps, key=lambda m: pm[m]["random"])
    fig, ax = pair_axes()
    for p in show:
        for i, m in enumerate(order):
            v = [by[(p, m, s)]["steps"] for s in seeds]
            ax.plot([i, i], [min(v), max(v)], color=COLORS[p], lw=1.0, alpha=0.35, zorder=1)
        ax.scatter(range(len(order)), [pm[m][p] for m in order], s=11 if p != MAIN else 15,
                   marker="D" if p == MAIN else "o", color=COLORS[p], zorder=3 if p == MAIN else 2,
                   edgecolors="white", linewidths=0.3, label=LABEL[p])
    num["per_map_main_better_than_random"] = sum(pm[m][MAIN] < pm[m]["random"] for m in maps)
    num["per_map_main_max_below_random_min"] = sum(
        max(by[(MAIN, m, s)]["steps"] for s in seeds) < min(by[("random", m, s)]["steps"] for s in seeds)
        for m in maps)
    num["per_map_gray_los_wide_better_than_main"] = sum(pm[m]["gray_los_wide"] < pm[m][MAIN] for m in maps)
    ax.set_xticks([])
    ax.set_xlabel("30 maps, sorted by random's mean")
    ax.set_ylabel("deployments")
    ax.set_xlim(-0.8, len(order) - 0.2)
    pair_legend(ax, ncol=3)
    save(fig, "v2_per_map", tight=False)

    # ---- deployments to reach 90 / 99 % coverage (text only) ----
    H = 60
    reach = {}
    for p in POLS:
        acc, r90, r99 = np.zeros(H + 1), [], []
        for m in maps:
            for s in seeds:
                res = trace(p, m, s)
                tot = res["total_free_cells"]
                cov = [res["trace"][0]["observed_cells_before"] / tot] + \
                      [t["observed_cells_after"] / tot for t in res["trace"]]
                r90.append(next(i for i, c in enumerate(cov) if c >= 0.90))
                r99.append(next(i for i, c in enumerate(cov) if c >= 0.99))
                acc += np.array((cov + [cov[-1]] * (H + 1))[:H + 1])
        reach[p] = {"t90": st.mean(r90), "t99": st.mean(r99)}
    num["reach"] = reach
    # ---- variability of random at one fixed depot (30 seeds, 6 maps) ----
    rv = mf.load("random_var")
    vmaps = sorted({r["map"] for r in rv})
    var, better, tot = {}, 0, 0
    for m in vmaps:
        vals = [r["steps"] for r in rv if r["map"] == m]
        e = by[(ev, m, 0)]["steps"]
        var[m] = dict(n=len(vals), mean=st.mean(vals), sd=st.stdev(vals), min=min(vals), max=max(vals),
                      cv=st.stdev(vals) / st.mean(vals), main=e)
        better += sum(v < e for v in vals); tot += len(vals)
    num["random_var"] = var
    num["random_var_cv_range"] = [min(v["cv"] for v in var.values()), max(v["cv"] for v in var.values())]
    num["random_beats_main_fixed_depot"] = [better, tot]
    fig, ax = pair_axes()
    for i, m in enumerate(vmaps):
        vals = [r["steps"] for r in rv if r["map"] == m]
        jit = (np.random.default_rng(i).random(len(vals)) - 0.5) * 0.36
        ax.scatter(i + jit, vals, s=8, color=COLORS["random"], alpha=0.65, lw=0, zorder=2,
                   label="random (30 seeds)" if i == 0 else None)
        ax.scatter([i], [by[(ev, m, 0)]["steps"]], marker="D", s=26, color=COLORS[ev], zorder=3,
                   edgecolors="white", linewidths=0.5, label=LABEL[ev] if i == 0 else None)
    ax.set_xticks(range(len(vmaps)), [m.replace(".png", "").replace("dungeon_", "") for m in vmaps])
    ax.set_xlabel("map id (one fixed start point)")
    ax.set_ylabel("deployments")
    ax.tick_params(axis="x", pad=2)
    pair_legend(ax, ncol=2)
    save(fig, "v2_random_var", tight=False)
    for name in ("v2_per_map", "v2_random_var"):       # sanity: same page in both
        print(name, "page (pt):", (mf.FIG / f"{name}.pdf").read_bytes().split(b"MediaBox")[1][:40])

    # ---- example run (Q2.2) and one side-by-side frame ----
    tdir = mf.ROOT / "outputs" / "example_trace" / f"{MAIN}_dungeon_12_seed_0"
    if tdir.exists():
        shutil.copy(tdir / "snapshots.pdf", mf.FIG / "v2_trace.pdf")
        shutil.copy(tdir / "snapshots.png", mf.FIG / "v2_trace.png")
    sbs = mf.EXP / NAME / "comparison" / "side_by_side" / "dungeon_483_seed_0.png"
    if sbs.exists():
        shutil.copy(sbs, mf.FIG / "v2_sidebyside_dungeon_483_seed_0.png")

    (mf.HERE / "numbers_v2.json").write_text(json.dumps(num, indent=2, default=float))
    print(json.dumps(num, indent=1, default=float))


if __name__ == "__main__":
    main()
