"""Example execution for report section 2.2: how the selected corner changes.

Runs ONE CADENCE episode with a chosen heuristic and records, at every decision,
the candidate set, each candidate's score, and the corner that was picked.
The policy itself is not modified: we wrap choose_corner only to log its inputs.

Writes  outputs/example_trace/<heuristic>_<map>_seed_<k>/
            decisions.csv     one row per (step, candidate) with its score
            steps.csv         one row per step: #candidates, chosen corner, score, new cells
            snapshots.png     4 snapshots with candidates coloured by score (needs matplotlib)

Example:
    python example_trace.py --heuristic gray --map-name dungeon_12 --seed 0
"""
import argparse
import csv
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common.visibility import ROOT, map_files, prepare_map
from main_algo import CADENCE, corner_selection as cs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--heuristic", default="gray", choices=sorted(cs.HEURISTICS))
    ap.add_argument("--map-name", default="dungeon_12")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--snapshots", type=int, nargs="+", default=None,
                    help="Decision indices to draw (default: 4 spread over the run)")
    args = ap.parse_args()

    map_path = {m.stem: m for m in map_files()}[args.map_name]
    prepare_map(map_path)
    cs.ACTIVE_HEURISTIC = args.heuristic
    log = []                                     # (observation, candidates, scores, chosen)
    original = CADENCE.choose_corner

    def recording(candidates, observation, rng):
        make = cs.HEURISTICS[args.heuristic]
        key = make(observation, candidates) if args.heuristic in cs.NEEDS_CANDIDATES else make(observation)
        chosen = original(candidates, observation, rng)
        log.append((observation, candidates, {c: key(c) for c in candidates}, chosen))
        return chosen

    CADENCE.choose_corner = recording
    try:
        result = CADENCE.run_cadence(map_path, seed=args.seed, policy="student",
                                     deployment_seed=args.seed, quiet=True)
    finally:
        CADENCE.choose_corner = original

    out = ROOT / "outputs" / "example_trace" / f"{args.heuristic}_{args.map_name}_seed_{args.seed}"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "decisions.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["step", "candidate_x", "candidate_y", "score", "known_dist", "chosen"])
        for i, (obs, cands, scores, chosen) in enumerate(log):
            for c in cands:
                w.writerow([i + 1, c[0], c[1], scores[c][0], obs.distances[c], int(c == chosen)])
    with (out / "steps.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["step", "n_candidates", "chosen_x", "chosen_y", "score", "runner_up_score",
                    "known_dist", "new_cells", "coverage_after"])
        for i, ((obs, cands, scores, chosen), t) in enumerate(zip(log, result["trace"])):
            ranked = sorted((scores[c][0] for c in cands), reverse=True)
            w.writerow([i + 1, len(cands), chosen[0], chosen[1], scores[chosen][0],
                        ranked[1] if len(ranked) > 1 else "", obs.distances[chosen], t["new_cells"],
                        f"{t['observed_cells_after'] / result['total_free_cells']:.3f}"])
    print(f"{result['status']}: {result['teleport_steps']} deployments. Trace in {out}")
    draw(log, result, args, out)


def draw(log, result, args, out):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        print("matplotlib missing: skipping snapshots.png")
        return
    plt.rcParams.update({"font.family": "sans-serif",
                         "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
                         "mathtext.fontset": "dejavusans", "pdf.fonttype": 42, "font.size": 7.5})
    n = len(log)
    idx = args.snapshots or sorted({0, max(1, n // 6), max(2, n // 3), max(3, (2 * n) // 3)})
    idx = [i for i in idx if i < n]
    # Sized for a full-width figure (~6.8 in), so text prints at its nominal size.
    fig, axes = plt.subplots(1, len(idx), figsize=(1.5 * len(idx) + 0.3, 1.8),
                             gridspec_kw={"wspace": 0.08, "left": 0, "right": 1, "top": 1, "bottom": 0})
    axes = np.atleast_1d(axes)
    vmax = max(max(sc[0] for sc in log[i][2].values()) for i in idx) or 1   # one shared scale
    for ax, i in zip(axes, idx):
        obs, cands, scores, chosen = log[i]
        img = np.full((obs.height, obs.width, 3), 0.55)            # unknown = mid gray
        for x, y in obs.observed_free:
            img[y, x] = (0.85, 0.93, 0.91)
        for x, y in obs.observed_walls:
            img[y, x] = (0.12, 0.14, 0.17)
        ax.imshow(img, interpolation="nearest")
        vals = [scores[c][0] for c in cands]
        sc = ax.scatter([c[0] for c in cands], [c[1] for c in cands], c=vals, cmap="Blues",
                        vmin=0, vmax=vmax, s=11, edgecolors="#0b0b0b", linewidths=0.35, zorder=3)
        ax.scatter([p[0] for p in obs.agent_positions[1:]], [p[1] for p in obs.agent_positions[1:]],
                   marker="o", s=5, color="#eb6834", zorder=4)
        dx, dy = obs.deployment_point
        ax.scatter([dx], [dy], marker="s", s=14, color="#e34948", zorder=4)
        ax.scatter([chosen[0]], [chosen[1]], marker="*", s=85, color="#eda100",
                   edgecolors="#0b0b0b", linewidths=0.5, zorder=5)
        cov = len(obs.observed_free) / result["total_free_cells"]
        ax.set_title(f"decision {i + 1}: {len(cands)} candidates\n"
                     f"best score {scores[chosen][0]:.1f}, {100 * cov:.0f}% seen so far",
                     fontsize=7.5, pad=2.5, linespacing=1.15)
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_linewidth(0.6)
    fig.subplots_adjust(right=0.95)
    fig.canvas.draw()                                   # settle the equal-aspect panel boxes
    pos = axes[-1].get_position()
    cax = fig.add_axes([pos.x1 + 0.008, pos.y0, 0.009, pos.height])   # same height as maps
    cb = fig.colorbar(sc, cax=cax)
    cb.set_label("candidate score", fontsize=7.5, labelpad=2)
    cb.ax.tick_params(labelsize=7, length=2, pad=1.5)
    cb.outline.set_linewidth(0.5)
    from matplotlib.lines import Line2D

    def key(marker, face, label, size=5.0, edge="#0b0b0b", width=0.35):
        return Line2D([], [], linestyle="", marker=marker, markersize=size, markerfacecolor=face,
                      markeredgecolor=edge, markeredgewidth=width, label=label)
    handles = [key("s", (0.55, 0.55, 0.55), "unknown"),
               key("s", (0.85, 0.93, 0.91), "seen free"),
               key("s", (0.12, 0.14, 0.17), "seen wall"),
               key("o", "#6baed6", "candidate (darker = higher score)", size=4.2),
               key("*", "#eda100", "chosen corner", size=7.5, width=0.5),
               key("o", "#eb6834", "agent", size=3.2, edge="#eb6834"),
               key("s", "#e34948", "start point", size=4.2, edge="#e34948")]
    left, right = axes[0].get_position().x0, pos.x1
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=((left + right) / 2, pos.y0 - 0.01),
               ncol=len(handles), frameon=False, fontsize=7, handletextpad=0.25, columnspacing=1.3,
               borderaxespad=0, borderpad=0)
    fig.savefig(out / "snapshots.png", dpi=250, bbox_inches="tight", pad_inches=0.02)
    fig.savefig(out / "snapshots.pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print(f"Snapshots: {out / 'snapshots.png'}")


if __name__ == "__main__":
    main()
