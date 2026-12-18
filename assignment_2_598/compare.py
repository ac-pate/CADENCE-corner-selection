"""Compare policies from one run_experiments.py experiment.

Reads   outputs/experiments/<name>/summary.csv
Writes  outputs/experiments/<name>/comparison/
            leaderboard.csv        one row per policy (the main result)
            per_map.csv            mean steps per map x policy
            head_to_head.csv       % of (map, seed) runs where ROW beat COLUMN
            steps_boxplot.png      spread of steps per policy        (needs matplotlib)
            steps_per_map.png      mean steps per map, one bar/policy (needs matplotlib)
            side_by_side/<map>_seed_<k>.gif and .png   (needs the run done with --gifs)

Lower steps = fewer agents deployed = better. In this starter agents are never
removed, so peak agents = final agents = steps + 1 (the depot).

Example:
    python compare.py --name smoke_compare
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common.visibility import ROOT

# Fixed colour per policy (validated categorical palette; random = neutral gray).
COLORS = {"random": "#8a8984", "gray": "#2a78d6", "min_dist": "#eb6834",
          "most_edge": "#1baf7a", "gray_dist": "#eda100", "gray_los": "#6250d6",
          "gray_los_A": "#2a78d6", "gray_los_wide": "#2a78d6", "ray_frontier": "#eda100", "expected_view": "#6250d6"}
ORDER = ["random", "most_edge", "gray", "gray_los", "gray_los_A", "gray_los_wide", "gray_dist",
         "ray_frontier", "expected_view", "min_dist"]


def load(summary):
    rows = []
    with summary.open() as f:
        for r in csv.DictReader(f):
            r["seed"] = int(r["seed"])
            r["success"] = r["success"] == "True"
            r["steps"] = int(r["steps_to_full_coverage"]) if r["success"] else None
            r["zero_gain_steps"] = int(r["zero_gain_steps"])
            r["runtime_seconds"] = float(r["runtime_seconds"])
            rows.append(r)
    return rows


def fmt_table(header, rows):
    widths = [max(len(str(x)) for x in col) for col in zip(header, *rows)]
    line = lambda r: "  ".join(str(x).ljust(w) for x, w in zip(r, widths))
    return "\n".join([line(header), line(["-" * w for w in widths])] + [line(r) for r in rows])


def write_csv(path, header, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="main", help="Experiment folder name")
    parser.add_argument("--gif-scale", type=float, default=0.6, help="Shrink each GIF panel")
    parser.add_argument("--no-gifs", action="store_true", help="Skip side-by-side GIFs")
    args = parser.parse_args()

    exp = ROOT / "outputs" / "experiments" / args.name
    rows = load(exp / "summary.csv")
    out = exp / "comparison"
    out.mkdir(exist_ok=True)

    policies = [p for p in ORDER if any(r["policy"] == p for r in rows)]
    policies += sorted({r["policy"] for r in rows} - set(policies))
    maps = sorted({r["map"] for r in rows}, key=lambda m: int("".join(c for c in m if c.isdigit()) or 0))
    # (map, seed) -> policy -> steps (inf if the run failed)
    runs = defaultdict(dict)
    for r in rows:
        runs[(r["map"], r["seed"])][r["policy"]] = r["steps"] if r["success"] else float("inf")
    keys = [k for k in runs if all(p in runs[k] for p in policies)]  # complete runs only

    # Average rank per (map, seed): 1 = fewest steps, ties share the mean rank.
    ranks = defaultdict(list)
    for k in keys:
        vals = sorted(runs[k][p] for p in policies)
        for p in policies:
            v = runs[k][p]
            first = vals.index(v) + 1
            ranks[p].append(first + (vals.count(v) - 1) / 2)

    # ---- leaderboard -------------------------------------------------------
    header = ["policy", "runs", "success%", "mean_steps", "std", "min", "max",
              "mean_peak_agents", "mean_zero_gain", "avg_rank", "vs_random W/T/L", "mean_runtime_s"]
    board = []
    for p in policies:
        mine = [r for r in rows if r["policy"] == p]
        steps = [r["steps"] for r in mine if r["success"]]
        w = t = l = 0
        if p != "random" and "random" in policies:
            for k in keys:
                a, b = runs[k][p], runs[k]["random"]
                w += a < b; t += a == b; l += a > b
        board.append([p, len(mine), f"{100 * len(steps) / len(mine):.0f}",
                      f"{statistics.mean(steps):.1f}" if steps else "-",
                      f"{statistics.stdev(steps):.1f}" if len(steps) > 1 else "-",
                      min(steps, default="-"), max(steps, default="-"),
                      f"{statistics.mean(steps) + 1:.1f}" if steps else "-",
                      f"{statistics.mean(r['zero_gain_steps'] for r in mine):.1f}",
                      f"{statistics.mean(ranks[p]):.2f}" if ranks[p] else "-",
                      "-" if p == "random" else f"{w}/{t}/{l}",
                      f"{statistics.mean(r['runtime_seconds'] for r in mine):.2f}"])
    board.sort(key=lambda r: float(r[9]) if r[9] != "-" else 99)
    write_csv(out / "leaderboard.csv", header, board)

    # ---- per map -----------------------------------------------------------
    per_map = []
    for m in maps:
        row = [m]
        for p in policies:
            s = [r["steps"] for r in rows if r["map"] == m and r["policy"] == p and r["success"]]
            row.append(f"{statistics.mean(s):.1f}" if s else "-")
        per_map.append(row)
    write_csv(out / "per_map.csv", ["map"] + policies, per_map)

    # ---- head to head ------------------------------------------------------
    h2h = []
    for a in policies:
        row = [a]
        for b in policies:
            row.append("-" if a == b else
                       f"{100 * sum(runs[k][a] < runs[k][b] for k in keys) / len(keys):.0f}%")
        h2h.append(row)
    write_csv(out / "head_to_head.csv", ["row beats col"] + policies, h2h)

    print(f"\n=== LEADERBOARD ({len(keys)} map/seed pairs; lower steps = better) ===")
    print(fmt_table(header, board))
    print("\n=== MEAN STEPS PER MAP ===")
    print(fmt_table(["map"] + policies, per_map))
    print("\n=== HEAD TO HEAD: % of runs where ROW used fewer steps than COLUMN ===")
    print(fmt_table(["row beats col"] + policies, h2h))
    print(f"\nWinner by average rank: {board[0][0]}")

    make_plots(rows, policies, maps, out)
    if not args.no_gifs:
        make_side_by_side(exp, policies, keys, runs, out / "side_by_side", args.gif_scale)
    print(f"\nEverything saved in: {out}")


def make_plots(rows, policies, maps, out):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("\n(matplotlib not installed -> skipping plots: pip install matplotlib)")
        return
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#52514e", "axes.labelcolor": "#0b0b0b",
                         "xtick.color": "#52514e", "ytick.color": "#52514e",
                         "axes.grid": True, "grid.color": "#e4e3df", "grid.linewidth": 0.8,
                         "axes.axisbelow": True, "font.size": 10})
    colors = [COLORS.get(p, "#6250d6") for p in policies]

    # 1) box plot: spread of steps per policy over all maps and seeds
    data = [[r["steps"] for r in rows if r["policy"] == p and r["success"]] for p in policies]
    fig, ax = plt.subplots(figsize=(7, 4))
    box = ax.boxplot(data, patch_artist=True, widths=0.5,
                     medianprops={"color": "#0b0b0b", "linewidth": 1.5})
    ax.set_xticks(range(1, len(policies) + 1), policies)
    for patch, c in zip(box["boxes"], colors):
        patch.set_facecolor(c); patch.set_alpha(0.85); patch.set_edgecolor("#52514e")
    for i, (d, c) in enumerate(zip(data, colors), start=1):  # individual runs as dots
        ax.scatter([i + (j % 7 - 3) * 0.03 for j in range(len(d))], d, s=10,
                   color="#0b0b0b", alpha=0.35, zorder=3)
    ax.set_ylabel("Steps to full coverage (= agents deployed)")
    ax.set_title("Steps per policy, all maps and seeds (lower is better)", loc="left")
    ax.grid(axis="x", visible=False)
    fig.tight_layout(); fig.savefig(out / "steps_boxplot.png", dpi=160); plt.close(fig)

    # 2) grouped bars: mean steps per map, with std error bars
    import numpy as np
    x = np.arange(len(maps))
    width = 0.8 / len(policies)
    fig, ax = plt.subplots(figsize=(max(7, 1.2 * len(maps) + 3), 4))
    for i, (p, c) in enumerate(zip(policies, colors)):
        means, stds = [], []
        for m in maps:
            s = [r["steps"] for r in rows if r["map"] == m and r["policy"] == p and r["success"]]
            means.append(statistics.mean(s) if s else 0)
            stds.append(statistics.stdev(s) if len(s) > 1 else 0)
        ax.bar(x + (i - (len(policies) - 1) / 2) * width, means, width * 0.92, yerr=stds,
               color=c, label=p, edgecolor="white", linewidth=1,
               error_kw={"elinewidth": 1, "ecolor": "#52514e", "capsize": 2})
    ax.set_xticks(x, [m.replace(".png", "") for m in maps], rotation=30, ha="right")
    ax.set_ylabel("Mean steps (Â± std over seeds)")
    ax.set_title("Mean steps per map (lower is better)", loc="left")
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, ncol=len(policies), loc="upper left", bbox_to_anchor=(0, -0.28))
    fig.tight_layout(); fig.savefig(out / "steps_per_map.png", dpi=160); plt.close(fig)
    print("\nPlots: steps_boxplot.png, steps_per_map.png")


def _font(size, bold=False):
    from PIL import ImageFont
    for name in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def _coverage_series(result):
    """Coverage fraction shown in each GIF frame (frame i = state after i deployments)."""
    total = result["total_free_cells"]
    series = [t["observed_cells_before"] / total for t in result["trace"]]
    series.append(result["covered_cells"] / total)
    return series


def make_side_by_side(exp, policies, keys, runs, folder, scale):
    """One GIF + final PNG per (map, seed): banner with the takeaway, one panel per
    policy with a live step/coverage counter and a stats card, and a shared
    coverage-vs-deployments chart with a moving cursor."""
    import json
    from PIL import Image, ImageDraw, ImageSequence
    INK, INK2, MUTED, SURFACE, GRID = "#0b0b0b", "#52514e", "#8a8984", "#fcfcfb", "#e4e3df"
    f_big, f_txt, f_small = _font(15, True), _font(14), _font(12)
    made = 0
    for m, seed in sorted(keys):
        stem = Path(m).stem
        dirs = [exp / p / stem / f"seed_{seed}" for p in policies]
        if not all((d / "exploration.gif").exists() and (d / "result.json").exists() for d in dirs):
            continue
        results = [json.loads((d / "result.json").read_text()) for d in dirs]
        clips = []
        for d in dirs:
            with Image.open(d / "exploration.gif") as im:
                frames = [f.convert("RGB") for f in ImageSequence.Iterator(im)]
            w, h = frames[0].size
            frames = [f.crop((0, 0, w, h - 52)) for f in frames]       # drop tiny footer text
            size = (int(w * scale), int((h - 52) * scale))
            clips.append([f.resize(size, Image.NEAREST) for f in frames])
        covs = [_coverage_series(r) for r in results]

        # --- static numbers + takeaway ------------------------------------
        steps = {p: (r["steps_to_full_coverage"] if r["success"] else None)
                 for p, r in zip(policies, results)}
        ok = sorted((s, p) for p, s in steps.items() if s is not None)
        rank = {p: (1 + sum(1 for s2, _ in ok if s2 < s)) if s is not None else None
                for p, s in steps.items()}
        zero = {p: sum(1 for t in r["trace"] if t["new_cells"] == 0) for p, r in zip(policies, results)}
        rnd = steps.get("random")
        best_s = ok[0][0] if ok else None
        winners = [p for s, p in ok if s == best_s]
        worst_s, worst_p = ok[-1] if ok else (None, "-")
        line1 = (f"{stem}  |  seed {seed}  |  same depot {tuple(results[0]['deployment_point'])} "
                 f"for every algorithm  |  lower deployments = fewer agents = better")
        line2 = f"Fewest agents: {' & '.join(winners)} ({best_s} deployments"
        if rnd and best_s is not None and "random" not in winners:
            line2 += f", {100 * (rnd - best_s) / rnd:.0f}% fewer than random"
        line2 += f")     Most: {worst_p} ({worst_s})"
        line2 += f"     Fewest wasted: {min(zero, key=zero.get)} ({min(zero.values())} zero-gain)"

        pw, ph = clips[0][0].size
        gap, pad = 8, 12
        banner_h, label_h, live_h, card_h, chart_h = 66, 28, 24, 118, 170
        W = pad * 2 + len(clips) * (pw + gap) - gap
        H = banner_h + label_h + ph + live_h + card_h + chart_h + pad
        n = max(len(c) for c in clips)
        maxx = max(len(c) for c in covs) - 1 or 1

        base = Image.new("RGB", (W, H), SURFACE)
        d = ImageDraw.Draw(base)
        d.text((pad, 10), line1, fill=INK2, font=f_txt)
        d.text((pad, 34), line2, fill=INK, font=f_big)
        y_card = banner_h + label_h + ph + live_h
        for j, (p, r) in enumerate(zip(policies, results)):
            x0 = pad + j * (pw + gap)
            d.rectangle((x0, banner_h, x0 + pw, banner_h + label_h), fill=COLORS.get(p, "#6250d6"))
            tag = f"#{rank[p]} of {len(policies)}" if rank[p] else "FAILED"
            d.text((x0 + 8, banner_h + 6), p, fill="white", font=f_big)
            d.text((x0 + pw - 8 - d.textlength(tag, font=f_big), banner_h + 6), tag,
                   fill="white", font=f_big)
            s = steps[p]
            vs = ("" if p == "random" or not rnd or s is None
                  else f"  ({100 * (s - rnd) / rnd:+.0f}% vs random)")
            lines = [(f"Deployments: {s if s is not None else r['teleport_steps']}{vs}", INK, f_txt),
                     (f"Agents incl. depot: {r['final_agents_including_depot']}", INK, f_txt),
                     (f"Wasted (0 new cells): {zero[p]}", INK, f_txt),
                     (f"Coverage {100 * r['coverage_fraction']:.0f}%  |  {r['status']}", INK2, f_small),
                     (f"Compute time: {r['runtime_seconds']:.2f} s", INK2, f_small)]
            d.rectangle((x0, y_card + 4, x0 + pw, y_card + card_h - 6), outline=GRID, width=1)
            for k, (t, c, f) in enumerate(lines):
                d.text((x0 + 8, y_card + 10 + k * 21), t, fill=c, font=f)
        cx0, cy0 = pad + 50, y_card + card_h + 24
        cx1, cy1 = W - pad - 10, H - pad - 22
        d.text((pad, y_card + card_h), "Coverage vs. deployments (reaching 100% sooner is better)",
               fill=INK, font=f_txt)
        for frac in (0, 0.5, 1.0):
            yy = cy1 - frac * (cy1 - cy0)
            d.line((cx0, yy, cx1, yy), fill=GRID)
            d.text((pad, yy - 7), f"{int(frac * 100)}%", fill=INK2, font=f_small)
        d.text((cx0, cy1 + 4), "0", fill=INK2, font=f_small)
        lbl = f"{maxx} deployments"
        d.text((cx1 - d.textlength(lbl, font=f_small), cy1 + 4), lbl, fill=INK2, font=f_small)

        def px(i):
            return cx0 + i / maxx * (cx1 - cx0)

        def py(v):
            return cy1 - v * (cy1 - cy0)

        out_frames = []
        for i in range(n):
            canvas = base.copy()
            dd = ImageDraw.Draw(canvas)
            for j, (p, clip, cov) in enumerate(zip(policies, clips, covs)):
                x0 = pad + j * (pw + gap)
                canvas.paste(clip[min(i, len(clip) - 1)], (x0, banner_h + label_h))
                k = min(i, len(cov) - 1)
                done = i >= len(clip) - 1
                live = (f"DONE after {k} deployments" if done
                        else f"deployment {k}   coverage {100 * cov[k]:.0f}%")
                dd.text((x0 + 4, banner_h + label_h + ph + 4), live,
                        fill=INK if done else INK2, font=f_txt)
                col = COLORS.get(p, "#6250d6")
                pts = [(px(t), py(v)) for t, v in enumerate(cov[:k + 1])]
                if len(pts) > 1:
                    dd.line(pts, fill=col, width=3 if p != "random" else 2)
                dd.ellipse((pts[-1][0] - 4, pts[-1][1] - 4, pts[-1][0] + 4, pts[-1][1] + 4),
                           fill=col, outline=SURFACE, width=2)
            xx = px(min(i, maxx))
            dd.line((xx, cy0, xx, cy1), fill=MUTED, width=1)
            out_frames.append(canvas)
        folder.mkdir(parents=True, exist_ok=True)
        out_base = folder / f"{stem}_seed_{seed}"
        out_frames[-1].save(out_base.with_suffix(".png"))
        out_frames[0].save(out_base.with_suffix(".gif"), save_all=True,
                           append_images=out_frames[1:] + [out_frames[-1]] * 6,
                           duration=450, loop=0)
        made += 1
    if made:
        print(f"Side-by-side GIFs: {made} in {folder}")
    else:
        print("(No side-by-side GIFs: rerun run_experiments.py with --gifs)")


if __name__ == "__main__":
    main()
