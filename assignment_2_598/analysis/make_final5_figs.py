"""Report-style figures for the 5-way experiment (final_5way).

Writes outputs/experiments/final_5way/comparison/{relative_steps,useful_vs_wasted}.{png,pdf}
Same style as analysis/make_figures.py.

    python analysis/make_final5_figs.py
"""
import statistics as st
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import NullFormatter, NullLocator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_figures as mf  # noqa: E402  (reuses rcParams + loader)

NAME = "final_5way"
OUT = mf.EXP / NAME / "comparison"
POLS = ["random", "most_edge", "gray_los_A", "ray_frontier", "expected_view"]
COLORS = {"random": "#8a8984", "most_edge": "#1baf7a", "gray_los_A": "#e87ba4",
          "ray_frontier": "#eda100", "expected_view": "#6250d6"}
LABEL = {"random": "random", "most_edge": "most-edge [2]", "gray_los_A": "gray-LOS-A (ours)",
         "ray_frontier": "ray-frontier (ours)", "expected_view": "expected-view (ours)"}


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{name}.{ext}")
    plt.close(fig)
    print("wrote", OUT / f"{name}.png")


def main():
    rows = mf.load(NAME)
    by = {(r["policy"], r["map"], r["seed"]): r for r in rows}
    maps = sorted({r["map"] for r in rows})
    seeds = sorted({r["seed"] for r in rows})

    # ---- relative steps vs random (paired, log scale) ----
    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    hs = [p for p in POLS if p != "random"]
    data = [[by[(p, m, s)]["steps"] / by[("random", m, s)]["steps"] for m in maps for s in seeds
             if by[(p, m, s)]["success"] and by[("random", m, s)]["success"]] for p in hs]
    parts = ax.violinplot(data, positions=range(len(hs)), showextrema=False, widths=0.8)
    for body, p in zip(parts["bodies"], hs):
        body.set_facecolor(COLORS[p]); body.set_alpha(0.35); body.set_edgecolor("none")
    ax.boxplot(data, positions=range(len(hs)), widths=0.18, showfliers=False, patch_artist=True,
               medianprops={"color": "#0b0b0b"}, boxprops={"facecolor": "white", "edgecolor": "#52514e"},
               whiskerprops={"color": "#52514e"}, capprops={"color": "#52514e"})
    for i, d in enumerate(data):
        ax.text(i + 0.2, st.median(d), f"{st.median(d):.2f}", va="center", fontsize=7, color="#52514e")
    ax.axhline(1, color="#52514e", lw=0.9, ls="--")
    ax.text(-0.45, 1.03, "random = 1", ha="left", va="bottom", fontsize=7.5, color="#52514e")
    ax.set_xticks(range(len(hs)), [LABEL[p].replace(" (", "\n(") for p in hs])
    ax.set_ylabel("deployments / random\n(same map, depot, seed)")
    ax.set_yscale("log")
    ax.yaxis.set_minor_locator(NullLocator()); ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_yticks([0.125, 0.25, 0.5, 1, 2], ["0.125", "0.25", "0.5", "1", "2"])
    ax.grid(axis="x", visible=False)
    save(fig, "relative_steps")

    # ---- useful vs wasted deployments ----
    fig, ax = plt.subplots(figsize=(3.3, 2.3))
    for i, p in enumerate(POLS):
        rs = [r for r in rows if r["policy"] == p and r["success"]]
        useful = st.mean(r["steps"] - r["zero"] for r in rs)
        wasted = st.mean(r["zero"] for r in rs)
        ax.barh(i, useful, color=COLORS[p], height=0.62)
        ax.barh(i, wasted, left=useful, color=COLORS[p], alpha=0.35, height=0.62, hatch="////",
                edgecolor="white", lw=0)
        ax.text(useful + wasted + 0.6, i, f"{wasted:.1f}", va="center", fontsize=7.5, color="#52514e")
    ax.set_yticks(range(len(POLS)), [LABEL[p] for p in POLS])
    ax.invert_yaxis()
    ax.set_xlabel("mean deployments per run")
    ax.legend(handles=[Patch(color="#52514e", label="revealed new cells"),
                       Patch(facecolor="#52514e", alpha=0.35, hatch="////", edgecolor="white",
                             label="zero-gain (number shown)")],
              frameon=False, fontsize=7, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    ax.grid(axis="y", visible=False)
    save(fig, "useful_vs_wasted")


if __name__ == "__main__":
    main()
