"""STUDENTS: ADD YOUR CORNER-SELECTION HEURISTIC HERE.

Only edit choose_corner() and add helpers that use its inputs. The simulator
keeps eligibility, observation updates, and deployment rules outside this file.
Never load a map, shelf, future observation, or simulator Sensor from a policy.
"""
from dataclasses import dataclass
import os
import random
from typing import FrozenSet, Mapping, Tuple

# Pure raster LOS test (same Bresenham rule the simulator uses). We only ever
# call it on observation.observed_free, so it never sees the hidden map.
from common.geometry import line_clear, neighbors

Point = Tuple[int, int]


@dataclass(frozen=True)
class Observation:
    """Information available now. Every coordinate is an image cell (x, y).

    Cells absent from both observed sets are UNKNOWN, not known walls.
    distances contains depot-to-cell distances through observed free space only.
    agent_positions includes the fixed depot at index zero.
    """
    width: int
    height: int
    step: int
    deployment_point: Point
    agent_positions: Tuple[Point, ...]
    observed_free: FrozenSet[Point]
    observed_walls: FrozenSet[Point]
    distances: Mapping[Point, int]


def random_corner(candidates: Tuple[Point, ...], observation: Observation,
                  rng: random.Random) -> Point:
    """Original random baseline. Keep this unchanged for comparisons."""
    return rng.choice(candidates)


# Which heuristic `--policy student` uses. run_experiments.py sets this per run;
# for a single CADENCE.py run set the env var, e.g. CADENCE_HEURISTIC=min_dist.
ACTIVE_HEURISTIC = os.environ.get("CADENCE_HEURISTIC", "ray_frontier")  # final rule


def choose_corner(candidates: Tuple[Point, ...], observation: Observation,
                  rng: random.Random) -> Point:
    """STUDENT CODE STARTS HERE: replace this random rule with your heuristic.

    candidates is a sorted, nonempty tuple of currently seen, valid, unoccupied
    targets reachable from the depot through observed free cells. Return ONE
    candidate as an (x, y) tuple. State your score and tie-breaking in the report.

    Use observation for known geometry and rng for seeded random tie-breaking.
    Do not change candidates or the simulator's corner-validity convention.
    This starter intentionally supplies no improved heuristic.
    """
    if ACTIVE_HEURISTIC not in HEURISTICS:
        raise ValueError(f"Unknown heuristic {ACTIVE_HEURISTIC!r}; pick one of {sorted(HEURISTICS)}")
    make_key = HEURISTICS[ACTIVE_HEURISTIC]
    if ACTIVE_HEURISTIC in NEEDS_CANDIDATES:
        key = make_key(observation, candidates)
    else:
        key = make_key(observation)
    return max(candidates, key=key)
    # STUDENT CODE ENDS HERE.


# ---------------------------------------------------------------------------
# Shared helpers (all use only the current observation)
# ---------------------------------------------------------------------------
WINDOW_RADIUS = 3  # 3 -> a 7x7 square centred on the corner


def is_unknown(p: Point, observation: Observation) -> bool:
    return p not in observation.observed_free and p not in observation.observed_walls


def unknown_in_window(corner: Point, observation: Observation,
                      radius: int = WINDOW_RADIUS) -> int:
    """Count in-bounds cells near `corner` that are neither observed free nor
    observed wall, i.e. still unknown. Cells outside the image are ignored."""
    cx, cy = corner
    count = 0
    for y in range(max(0, cy - radius), min(observation.height, cy + radius + 1)):
        for x in range(max(0, cx - radius), min(observation.width, cx + radius + 1)):
            if is_unknown((x, y), observation):
                count += 1
    return count


def frontier_cells(observation: Observation):
    """Observed free cells with at least one in-bounds unknown 4-neighbour."""
    w, h = observation.width, observation.height
    return [p for p in observation.observed_free
            if any(0 <= q[0] < w and 0 <= q[1] < h and is_unknown(q, observation)
                   for q in neighbors(p))]


def visible_frontier(corner: Point, frontier, free) -> int:
    """Frontier cells with mutual LOS to `corner` through OBSERVED free cells."""
    return sum(1 for f in frontier
               if line_clear(corner, f, free) and line_clear(f, corner, free))


# ---------------------------------------------------------------------------
# Heuristics. Each returns a sort key; max() picks the best corner.
# Every key ends with (-y, -x) so ties are broken deterministically
# (smaller y, then smaller x). None of them uses the rng.
# ---------------------------------------------------------------------------
def gray_key(observation):
    """MINE. 1) most unknown cells in the 7x7 window, 2) closer to depot, 3) y, x."""
    def key(c):
        return (unknown_in_window(c, observation), -observation.distances[c], -c[1], -c[0])
    return key


def min_dist_key(observation):
    """Paper (arXiv:2609.23060): closest to the depot by known-free BFS distance.
    No de-allocation exists here, so 'nearest de-allocated agent' does not apply."""
    def key(c):
        return (-observation.distances[c], -c[1], -c[0])
    return key


def most_edge_key(observation):
    """Paper (arXiv:2609.23060): most frontier cells visible from the corner.
    Visibility is computed in the OBSERVED map only. Ties: closer, then y, x."""
    frontier = frontier_cells(observation)          # computed once per decision
    free = observation.observed_free

    def key(c):
        return (visible_frontier(c, frontier, free), -observation.distances[c], -c[1], -c[0])
    return key


def gray_dist_key(observation):
    """NEW (modified gray): unknown-in-window per unit of distance,
    score = unknown / (1 + d). Ties: more unknown, then y, x."""
    def key(c):
        u = unknown_in_window(c, observation)
        return (u / (1 + observation.distances[c]), u, -c[1], -c[0])
    return key


def unknown_in_window_los(corner: Point, observation: Observation,
                          radius: int = WINDOW_RADIUS) -> int:
    """Like unknown_in_window, but an unknown cell only counts if the straight
    raster line from the corner to it crosses no OBSERVED wall (unknown cells
    are optimistically treated as transparent). Removes 'gray behind a wall'."""
    cx, cy = corner
    xs = range(max(0, cx - radius), min(observation.width, cx + radius + 1))
    ys = range(max(0, cy - radius), min(observation.height, cy + radius + 1))
    passable = {(x, y) for y in ys for x in xs if (x, y) not in observation.observed_walls}
    count = 0
    for y in ys:
        for x in xs:
            p = (x, y)
            if is_unknown(p, observation) and line_clear(corner, p, passable) \
                    and line_clear(p, corner, passable):
                count += 1
    return count


def gray_los_key(observation):
    """Refined gray: unknown cells in the 7x7 window that are not hidden behind an
    observed wall. Ties: closer to depot, then y, x."""
    def key(c):
        return (unknown_in_window_los(c, observation), -observation.distances[c], -c[1], -c[0])
    return key


ADAPTIVE_RADII = (3, 6, 12, 24, 50)


def gray_los_adaptive_key(observation, candidates=None):
    """Gray-LOS with an adaptive window: start at r=3; if EVERY candidate scores 0
    (no visible unknown nearby, typical at the end of a run), retry with a larger
    window until some candidate scores > 0. Ties: closer to depot, then y, x.
    Needs the candidate set, so choose_corner passes it in."""
    cache = {}

    def score(c, r):
        if (c, r) not in cache:
            cache[(c, r)] = unknown_in_window_los(c, observation, r)
        return cache[(c, r)]

    radius = ADAPTIVE_RADII[0]
    if candidates is not None:
        for r in ADAPTIVE_RADII:
            radius = r
            if any(score(c, r) > 0 for c in candidates):
                break

    def key(c):
        return (score(c, radius), -observation.distances[c], -c[1], -c[0])
    return key


def gray_radius_key(radius):
    """Ablation: gray with a different window radius (window = (2r+1)^2)."""
    def make(observation):
        def key(c):
            return (unknown_in_window(c, observation, radius), -observation.distances[c], -c[1], -c[0])
        return key
    return make


HEURISTICS = {
    "gray": gray_key,
    "min_dist": min_dist_key,
    "most_edge": most_edge_key,
    "gray_dist": gray_dist_key,
    "gray_los": gray_los_key,
    "gray_los_adapt": gray_los_adaptive_key,
}
NEEDS_CANDIDATES = {"gray_los_adapt"}
# Window-size ablation for gray (gray_r3 == gray).
for _r in (1, 2, 4, 5, 7):
    HEURISTICS[f"gray_r{_r}"] = gray_radius_key(_r)


# ===========================================================================
# Ray-casting heuristics (numpy). Everything below uses ONLY the Observation:
# observed_free, observed_walls, distances, width, height. Ray geometry depends
# only on the grid size, never on the hidden map.
# ===========================================================================
from functools import lru_cache  # noqa: E402

import numpy as np  # noqa: E402


def _lines(x, y, bx, by, W, S):
    """Vectorised Bresenham (same rule as common.geometry.line_clear) from every
    (x, y) to (bx, by). Row i = flat indices of the cells strictly between the two
    endpoints, padded with the sentinel index S."""
    x = x.astype(np.int64).copy()
    y = y.astype(np.int64).copy()
    dx, dy = np.abs(bx - x), np.abs(by - y)
    sx, sy = np.where(x < bx, 1, -1), np.where(y < by, 1, -1)
    err = dx - dy
    n = int(max(dx.max(), dy.max())) + 1
    out = np.full((len(x), max(1, n)), S, dtype=np.int64)
    done = (x == bx) & (y == by)
    for i in range(n):
        two = 2 * err
        mx = (two > -dy) & ~done
        my = (two < dx) & ~done
        err = err - np.where(mx, dy, 0) + np.where(my, dx, 0)
        x = x + np.where(mx, sx, 0)
        y = y + np.where(my, sy, 0)
        done = done | ((x == bx) & (y == by))
        out[~done, i] = (y * W + x)[~done]
    keep = (out != S).any(axis=0)
    return out[:, keep] if keep.any() else out[:, :1]


@lru_cache(maxsize=512)
def _rays(src, W, H):
    """For corner `src`: (R, Lf). R[t] = cells on line(src,t) and line(t,src)
    (mutual LOS, the simulator's rule) excluding both ends; the first Lf columns
    are the forward line only (used to count unknown cells once)."""
    S = W * H
    tx, ty = np.arange(S) % W, np.arange(S) // W
    sx, sy = np.full(S, src[0]), np.full(S, src[1])
    F = _lines(sx, sy, tx, ty, W, S)
    B = _lines(tx, ty, sx, sy, W, S)
    return np.concatenate([F, B], axis=1).astype(np.int16), F.shape[1]


class _Grid:
    """Flat boolean arrays of the current observation (+1 sentinel cell)."""
    def __init__(self, obs):
        W, H = obs.width, obs.height
        S = W * H
        self.W, self.H, self.S = W, H, S
        self.free = np.zeros(S + 1, bool)
        self.wall = np.zeros(S + 1, bool)
        if obs.observed_free:
            self.free[np.fromiter((y * W + x for x, y in obs.observed_free), np.int64)] = True
        if obs.observed_walls:
            self.wall[np.fromiter((y * W + x for x, y in obs.observed_walls), np.int64)] = True
        self.unk = ~(self.free | self.wall)
        self.unk[S] = False


def _shift(a, dy, dx):
    """Shift a 2-D array by (dy, dx) with zero fill (no wrap-around)."""
    out = np.zeros_like(a)
    H, W = a.shape
    ys, yd = (slice(0, H - dy), slice(dy, H)) if dy >= 0 else (slice(-dy, H), slice(0, H + dy))
    xs, xd = (slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx))
    out[yd, xd] = a[ys, xs]
    return out


def _frontier(g):
    """Observed free cells with an unknown 4-neighbour (flat indices)."""
    unk = g.unk[:g.S].reshape(g.H, g.W)
    nb = _shift(unk, 1, 0) | _shift(unk, -1, 0) | _shift(unk, 0, 1) | _shift(unk, 0, -1)
    return np.flatnonzero((g.free[:g.S].reshape(g.H, g.W) & nb).ravel())


def _sees(c, g, targets):
    """Mask over `targets`: mutual LOS from c through OBSERVED free cells only."""
    R, _ = _rays(c, g.W, g.H)
    clear = g.free.copy()
    clear[g.S] = True
    return clear[R[targets]].all(axis=1)


def _ray_gain(c, g, p=1.0, targets=None):
    """sum over unknown targets u of p^(#unknown cells on the line before u);
    0 if an observed wall is on the mutual line. p=1 -> optimistic count."""
    R, Lf = _rays(c, g.W, g.H)
    tgt = np.flatnonzero(g.unk[:g.S]) if targets is None else targets
    if tgt.size == 0:
        return 0.0
    sub = R[tgt]
    blocked = g.wall[sub].any(axis=1)
    if p >= 1.0:
        return float((~blocked).sum())
    k = g.unk[sub[:, :Lf]].sum(axis=1)
    return float(np.where(blocked, 0.0, p ** k).sum())


# --- most-unknown-LOS-Adaptive (gray_los_A, from the report) ---------------
GRAY_LOS_A_RADII = (3, 6, 12, 24, 50)


def _window_unknown(c, g, r):
    x0, x1 = max(0, c[0] - r), min(g.W - 1, c[0] + r)
    y0, y1 = max(0, c[1] - r), min(g.H - 1, c[1] + r)
    ys, xs = np.nonzero(g.unk[:g.S].reshape(g.H, g.W)[y0:y1 + 1, x0:x1 + 1])
    return (ys + y0) * g.W + (xs + x0)


def gray_los_A_key(observation):
    """Unknown cells in a (2r+1)^2 window not hidden behind an observed wall,
    r=3; if a corner scores 0 its score at r=6, 12, 24, 50 decides instead.
    Ties: closer to depot, then y, x."""
    g = _Grid(observation)

    def key(c):
        vals = []
        for r in GRAY_LOS_A_RADII:
            vals.append(_ray_gain(c, g, 1.0, _window_unknown(c, g, r)))
            if vals[-1] > 0:
                break
        vals += [0.0] * (len(GRAY_LOS_A_RADII) - len(vals))
        return tuple(vals) + (-observation.distances[c], -c[1], -c[0])
    return key


# --- ray_frontier (lab name re2_p030_w1.0) ----------------------------------
RF_P, RF_W = 0.3, 1.0


def ray_frontier_key(observation):
    """score = sum_u 0.3^(unknown cells before u)  +  1.0 * (frontier cells seen
    from c through observed free space). Ties: closer, y, x."""
    g = _Grid(observation)
    fr = _frontier(g)

    def key(c):
        vf = int(_sees(c, g, fr).sum()) if fr.size else 0
        return (_ray_gain(c, g, RF_P) + RF_W * vf, -observation.distances[c], -c[1], -c[0])
    return key


# --- expected_view (lab name pm_wall_c) -------------------------------------
EV_Q0 = 0.4        # default chance an unknown cell is free
EV_WALL_Q = 0.1    # multiplier for unknown cells continuing a straight observed wall
EV_WALL_LEN = 8    # how far (cells) a wall is extrapolated


def expected_view_q(g):
    """Chance q of each cell being free, from the observation only:
    known free 1, known wall 0; unknown: 1 if 4-adjacent to observed free (the
    sensor reports every wall touching a seen cell, so such a cell cannot be a
    wall), 0 on the outer border (maps have a black border), 0.4*0.1 if it
    continues a straight observed wall within 8 cells, else 0.4."""
    H, W, S = g.H, g.W, g.S
    free = g.free[:S].reshape(H, W)
    wall = g.wall[:S].reshape(H, W)
    unk = g.unk[:S].reshape(H, W)
    q = np.full((H, W), EV_Q0)
    ext = np.ones((H, W))
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        cur = wall & _shift(wall, dy, dx)          # 2-cell wall segment pointing (dy,dx)
        for _ in range(EV_WALL_LEN):
            cur = _shift(cur, dy, dx) & unk
            if not cur.any():
                break
            ext[cur] = np.minimum(ext[cur], EV_WALL_Q)
    q = q * ext
    adj = (_shift(free, 1, 0) | _shift(free, -1, 0) | _shift(free, 0, 1) | _shift(free, 0, -1)) & unk
    q[adj] = 1.0
    q[0, :] = q[-1, :] = 0.0
    q[:, 0] = q[:, -1] = 0.0
    q = np.where(unk, q, np.where(free, 1.0, 0.0))
    out = np.ones(S + 1)
    out[:S] = q.ravel()
    return out


def expected_view_key(observation):
    """score(c) = expected number of unknown cells c will newly see
             = sum_u q(u) * prod_{unknown v on the line c->u before u} q(v),
    and 0 for u if an observed wall lies on the mutual line. Ties: closer, y, x."""
    g = _Grid(observation)
    q = expected_view_q(g)
    with np.errstate(divide="ignore"):
        lq = np.log(np.maximum(q, 1e-12))
    lq[~g.unk] = 0.0
    tgt = np.flatnonzero(g.unk[:g.S] & (q[:g.S] > 0))

    def key(c):
        if tgt.size == 0:
            score = 0.0
        else:
            R, Lf = _rays(c, g.W, g.H)
            sub = R[tgt]
            blocked = g.wall[sub].any(axis=1)
            v = q[tgt] * np.exp(lq[sub[:, :Lf]].sum(axis=1))
            score = float(v[~blocked].sum())
        return (score, -observation.distances[c], -c[1], -c[0])
    return key


HEURISTICS["gray_los_A"] = gray_los_A_key
HEURISTICS["gray_los_wide"] = gray_los_A_key  # same rule; the name used in the report
HEURISTICS["ray_frontier"] = ray_frontier_key
HEURISTICS["expected_view"] = expected_view_key
