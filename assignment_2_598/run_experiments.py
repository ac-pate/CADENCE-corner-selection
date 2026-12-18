"""Run several corner-selection policies over several maps and seeds.

Policies: random (baseline) plus every heuristic in
main_algo/corner_selection.py::HEURISTICS (gray, min_dist, most_edge, gray_dist).
CADENCE.py is untouched: heuristics run through its "student" policy, and this
script switches corner_selection.ACTIVE_HEURISTIC before each run.

Output layout (relative to this folder):

    outputs/experiments/<name>/
        summary.csv                            one row per run
        <policy>/<map>/seed_<k>/result.json    (+ exploration.gif, final.png with --gifs)

Seed k is used for BOTH the corner-selection seed and the deployment seed, so
every policy starts from the same depot in each (map, seed) pair.

Then run compare.py --name <name> for the leaderboard, plots and side-by-side GIFs.
"""
import argparse
import csv
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.visibility import ROOT, map_files, prepare_map
from main_algo import corner_selection
from main_algo.CADENCE import run_cadence

ALL_POLICIES = ["random"] + list(corner_selection.HEURISTICS)
FIELDS = ["map", "policy", "seed", "deployment_seed", "deployment_point", "status",
          "success", "steps_to_full_coverage", "peak_agents_including_depot",
          "final_agents_including_depot", "covered_cells", "total_free_cells",
          "coverage_fraction", "zero_gain_steps", "runtime_seconds"]


def run_one(map_path, policy, seed, run_dir, gifs, deployment_seed=None):
    if policy == "random":
        sim_policy = "random"
    else:
        sim_policy = "student"
        corner_selection.ACTIVE_HEURISTIC = policy
    result = run_cadence(map_path, seed=seed, policy=sim_policy, deployment_seed=seed if deployment_seed is None else deployment_seed,
                         output=run_dir if gifs else None, quiet=True)
    result["policy"] = policy                     # store the real heuristic name
    result["simulator_policy"] = sim_policy
    (run_dir / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def _task(args):
    map_path, policy, seed, run_dir, gifs, dep_seed = args
    result = run_one(Path(map_path), policy, seed, Path(run_dir), gifs, dep_seed)
    row = {k: result.get(k) for k in FIELDS}
    row["zero_gain_steps"] = sum(1 for t in result["trace"] if t["new_cells"] == 0)
    return row, result["teleport_steps"], result["runtime_seconds"]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--maps", type=int, default=3, help="Use the first N maps (default 3)")
    parser.add_argument("--map-names", nargs="+", help="Specific map stems, e.g. dungeon_12")
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    parser.add_argument("--policies", nargs="+", default=ALL_POLICIES, choices=ALL_POLICIES)
    parser.add_argument("--name", default="main", help="Experiment folder name")
    parser.add_argument("--deployment-seed", type=int, default=None,
                        help="Fix the depot for every run (default: depot seed = seed k)")
    parser.add_argument("--all-maps", action="store_true", help="Use every prepared map")
    parser.add_argument("--gifs", action="store_true", help="Also save GIF/PNG per run (slower)")
    parser.add_argument("--workers", type=int, default=1, help="Parallel processes (default 1)")
    args = parser.parse_args()

    maps = map_files()
    if args.map_names:
        by_stem = {m.stem: m for m in maps}
        maps = [by_stem[n] for n in args.map_names]
    else:
        maps = maps if args.all_maps else maps[:args.maps]

    root = ROOT / "outputs" / "experiments" / args.name
    root.mkdir(parents=True, exist_ok=True)
    total = len(maps) * len(args.seeds) * len(args.policies)
    print(f"{len(maps)} maps x {len(args.seeds)} seeds x {len(args.policies)} policies = {total} runs")
    rows, done, start = [], 0, time.perf_counter()
    tasks = []
    for map_path in maps:
        prepare_map(map_path)
        for seed in args.seeds:
            for policy in args.policies:
                run_dir = root / policy / map_path.stem / f"seed_{seed}"
                run_dir.mkdir(parents=True, exist_ok=True)
                tasks.append((str(map_path), policy, seed, str(run_dir), args.gifs, args.deployment_seed))
    if args.workers > 1:
        pool = mp.get_context("spawn").Pool(args.workers)
        results = pool.imap(_task, tasks, chunksize=1)
    else:
        pool, results = None, map(_task, tasks)
    for (map_path, policy, seed, *_), (row, steps, sec) in zip(tasks, results):
        rows.append(row)
        done += 1
        print(f"[{done:4d}/{total}] {Path(map_path).stem:14s} seed {seed:2d}  {policy:13s} "
              f"{row['status']:8s} steps={steps:3d}  zero-gain={row['zero_gain_steps']:3d}  ({sec:.1f}s)",
              flush=True)
    if pool:
        pool.close()
        pool.join()

    summary = root / "summary.csv"
    with summary.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nDone in {time.perf_counter() - start:.0f}s. Summary: {summary}")
    print(f"Next: python compare.py --name {args.name}")


if __name__ == "__main__":
    main()
