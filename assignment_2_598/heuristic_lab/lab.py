"""Token-free heuristic search lab.

Every module in heuristic_lab/families/*.py exposes HEURISTICS = {name: factory},
where factory(observation) -> key(candidate) and max(candidates, key=key) is chosen
(same contract as main_algo/corner_selection.py). Names must be unique; when you
change a heuristic's code, give it a NEW name (results are cached by name).

Usage (from assignment_2_598, venv active):
    python heuristic_lab/lab.py --set dev  --h ray_p80 ray_p90          # screen
    python heuristic_lab/lab.py --set dev10 --h ray_p80                 # confirm on dev
    python heuristic_lab/lab.py --set test --h ray_p80                  # held-out (final only)
    python heuristic_lab/lab.py --set dev --h 'ray_*'                   # glob over names
    python heuristic_lab/lab.py --list

Baselines most_edge, gray, random are always included in the leaderboard.
Sets:  dev   = maps 0-9,  seeds 0-4   (50 instances, screening)
       dev10 = maps 0-9,  seeds 0-9   (100 instances)
       test  = maps 10-29, seeds 0-9  (200 instances, HELD OUT: final check only)
Output: compact leaderboard printed + saved to heuristic_lab/results/lb_<set>.txt
"""
import argparse
import fnmatch
import importlib
import json
import math
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

LAB = Path(__file__).resolve().parent
ROOT = LAB.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(LAB))

RESULTS = LAB / "results"
CACHE = RESULTS / "cache.jsonl"
BASELINES = ["most_edge", "gray_los_A", "random"]


def load_registry():
    from main_algo import corner_selection
    reg = dict(corner_selection.HEURISTICS)
    for f in sorted((LAB / "families").glob("*.py")):
        if f.stem.startswith("_"):
            continue
        mod = importlib.import_module(f"families.{f.stem}")
        for k, v in getattr(mod, "HEURISTICS", {}).items():
            if k in reg and reg[k] is not v:
                raise ValueError(f"duplicate heuristic name {k} in {f.name}")
            reg[k] = v
    return reg


def instances(name):
    from common.visibility import map_files
    maps = map_files()
    if name == "dev":
        return [(m, s) for m in maps[:10] for s in range(5)]
    if name == "dev10":
        return [(m, s) for m in maps[:10] for s in range(10)]
    if name == "test":
        return [(m, s) for m in maps[10:30] for s in range(10)]
    if name == "tiny":
        return [(m, s) for m in maps[:4] for s in range(2)]
    raise ValueError(name)


_REG = None


def _init():
    global _REG
    _REG = load_registry()


def _work(task):
    name, map_path, seed = task
    from main_algo import corner_selection
    from main_algo.CADENCE import run_cadence
    t0 = time.perf_counter()
    try:
        if name == "random":
            r = run_cadence(map_path, seed=seed, policy="random", deployment_seed=seed, quiet=True)
        else:
            corner_selection.HEURISTICS[name] = _REG[name]
            corner_selection.ACTIVE_HEURISTIC = name
            r = run_cadence(map_path, seed=seed, policy="student", deployment_seed=seed, quiet=True)
        return {"h": name, "map": Path(map_path).stem, "seed": seed, "ok": bool(r["success"]),
                "steps": r["teleport_steps"], "zero": sum(1 for t in r["trace"] if t["new_cells"] == 0),
                "sec": round(time.perf_counter() - t0, 3)}
    except Exception as e:  # keep the batch alive, record the failure
        return {"h": name, "map": Path(map_path).stem, "seed": seed, "ok": False, "steps": None,
                "zero": None, "sec": round(time.perf_counter() - t0, 3), "err": repr(e)[:200]}


def read_cache():
    out = {}
    if CACHE.exists():
        for line in CACHE.read_text().splitlines():
            try:
                r = json.loads(line)
                out[(r["h"], r["map"], r["seed"])] = r
            except (ValueError, KeyError):
                pass  # skip blank/interleaved lines from parallel writers
    return out


def sign_p(w, l):
    """Two-sided exact sign test p-value (ties dropped)."""
    n = w + l
    if n == 0:
        return 1.0
    k = min(w, l)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def leaderboard(names, inst, cache, set_name):
    keys = [(Path(m).stem, s) for m, s in inst]
    base = {k: cache.get(("most_edge",) + k) for k in keys}
    base2 = {k: cache.get(("gray_los_A",) + k) for k in keys}
    rows = []
    for h in names:
        rs = [cache.get((h,) + k) for k in keys]
        rs = [r for r in rs if r]
        if not rs:
            continue
        ok = [r for r in rs if r["ok"]]
        steps = [r["steps"] for r in ok]
        w = t = l = 0
        ratios = []
        for r in ok:
            b = base.get((r["map"], r["seed"]))
            if b and b["ok"]:
                ratios.append(r["steps"] / b["steps"])
                w += r["steps"] < b["steps"]; t += r["steps"] == b["steps"]; l += r["steps"] > b["steps"]
        w2 = t2 = l2 = 0
        for r in ok:
            b = base2.get((r["map"], r["seed"]))
            if b and b["ok"]:
                w2 += r["steps"] < b["steps"]; t2 += r["steps"] == b["steps"]; l2 += r["steps"] > b["steps"]
        errs = [r for r in rs if r.get("err")]
        rows.append((sum(steps) / max(1, len(steps)), h, len(rs), 100 * len(ok) / len(rs),
                     (sum(ratios) / len(ratios) - 1) * 100 if ratios else float("nan"),
                     w, t, l, sign_p(w, l), sum(r["zero"] for r in ok) / max(1, len(ok)),
                     sum(r["sec"] for r in rs) / len(rs), errs[0]["err"] if errs else "", w2, t2, l2, sign_p(w2, l2)))
    rows.sort()
    lines = [f"[{set_name}] {len(keys)} instances | dSteps% = mean paired % change vs most_edge (negative = better); gLA = gray_los_A (report's best)",
             f"{'heuristic':28s} {'n':>4s} {'ok%':>4s} {'steps':>7s} {'dSteps%':>8s} {'W/T/L vs ME':>12s} {'p':>6s} {'zero':>5s} {'sec':>6s} {'W/T/L vs gLA':>13s} {'p2':>6s}"]
    for mean, h, n, okp, d, w, t, l, p, z, sec, err, w2, t2, l2, p2 in rows:
        lines.append(f"{h:28s} {n:4d} {okp:4.0f} {mean:7.2f} {d:+8.2f} {f'{w}/{t}/{l}':>12s} {p:6.3f} {z:5.2f} {sec:6.2f} {f'{w2}/{t2}/{l2}':>13s} {p2:6.3f}"
                     + (f"  ERR {err}" if err else ""))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", default="dev", choices=["tiny", "dev", "dev10", "test"])
    ap.add_argument("--h", nargs="*", default=[], help="heuristic names or globs")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--fresh", action="store_true", help="rerun even if cached")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", action="store_true", help="leaderboard only for --h (+ most_edge)")
    ap.add_argument("--top", type=int, default=40, help="max rows printed")
    args = ap.parse_args()

    reg = load_registry()
    if args.list:
        print(" ".join(sorted(reg)))
        return
    names = []
    for pat in args.h:
        hits = [n for n in sorted(reg) if fnmatch.fnmatch(n, pat)] if any(c in pat for c in "*?[") else [pat]
        for n in hits:
            if n != "random" and n not in reg:
                raise SystemExit(f"unknown heuristic {n}")
            if n not in names:
                names.append(n)
    run_names = BASELINES + [n for n in names if n not in BASELINES]
    inst = instances(args.set)
    RESULTS.mkdir(exist_ok=True)
    cache = read_cache()
    tasks = [(n, str(m), s) for n in run_names for m, s in inst
             if args.fresh and n in names or (n, m.stem, s) not in cache]
    if tasks:
        t0 = time.perf_counter()
        print(f"running {len(tasks)} runs on {args.workers} workers...", flush=True)
        with mp.get_context("spawn").Pool(args.workers, initializer=_init) as pool, CACHE.open("a") as f:
            for i, r in enumerate(pool.imap_unordered(_work, tasks, chunksize=1), 1):
                f.write(json.dumps(r) + "\n")
                f.flush()
                cache[(r["h"], r["map"], r["seed"])] = r
                if i % 100 == 0:
                    print(f"  {i}/{len(tasks)}  {time.perf_counter() - t0:.0f}s", flush=True)
        print(f"done in {time.perf_counter() - t0:.0f}s")
    if args.only:
        show = ["most_edge"] + [n for n in names if n != "most_edge"]
    else:
        # every heuristic with full coverage of this set in the cache
        keys = {(m.stem, s) for m, s in inst}
        have = {}
        for (h, m, s) in cache:
            if (m, s) in keys:
                have[h] = have.get(h, 0) + 1
        show = [h for h, c in have.items() if c == len(keys)]
    text = leaderboard(show, inst, cache, args.set)
    lines = text.splitlines()
    print("\n".join(lines[:2 + args.top]))
    (RESULTS / f"lb_{args.set}.txt").write_text(text + "\n")


if __name__ == "__main__":
    main()
