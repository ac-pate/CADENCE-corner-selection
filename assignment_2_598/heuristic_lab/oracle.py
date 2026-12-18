"""NOT a policy: greedy with TRUE visibility (cheats) -> headroom reference only."""
import sys, random, multiprocessing as mp
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.visibility import Sensor, map_files

def run(args):
    m, seed = args
    s = Sensor(m)
    try:
        dp = random.Random(seed).choice(sorted(s.free))
        pos = [dp]
        while True:
            seen, walls, cands, dist = s.observe(pos)
            if len(seen) == len(s.free):
                return len(pos) - 1
            best = max(cands, key=lambda c: (len(s.visible_from(c) - seen), -dist[c], -c[1], -c[0]))
            pos.append(best)
    finally:
        s.close()

if __name__ == "__main__":
    inst = [(str(m), k) for m in map_files()[10:30] for k in range(10)]
    with mp.get_context("spawn").Pool(8) as p:
        r = p.map(run, inst)
    print("oracle greedy TEST mean steps:", sum(r) / len(r))
