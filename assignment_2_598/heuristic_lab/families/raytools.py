"""Shared, fast (numpy) tools for observation-only heuristics.

Grid geometry (Bresenham rays) depends only on width/height, never on the hidden
map, so it is cached per process. State arrays come from the Observation only.
Flat index i = y * W + x. An extra sentinel cell (index W*H) is always "clear".
"""
from functools import lru_cache

import numpy as np

HEURISTICS = {}  # helper module, registers nothing


def bresenham(a, b):
    x, y = a
    dx, dy = abs(b[0] - x), abs(b[1] - y)
    sx, sy = (1 if x < b[0] else -1), (1 if y < b[1] else -1)
    err = dx - dy
    pts = []
    while True:
        pts.append((x, y))
        if (x, y) == b:
            return pts
        twice = 2 * err
        if twice > -dy:
            err -= dy
            x += sx
        if twice < dx:
            err += dx
            y += sy


@lru_cache(maxsize=512)
def rays(src, W, H):
    """(R, Lf): R is int16 (W*H, L) of flat indices of cells on line(src,t) and
    line(t,src) (excluding src and t), padded with sentinel W*H; the first Lf
    columns are the forward line only (used to count unknown cells once).
    Mutual Bresenham LOS (the simulator's rule) holds iff all R cells are free."""
    S = W * H
    tx = np.arange(S) % W
    ty = np.arange(S) // W
    sx = np.full(S, src[0]); sy = np.full(S, src[1])
    F = _lines(sx, sy, tx, ty, W, S)
    B = _lines(tx, ty, sx, sy, W, S)
    return np.concatenate([F, B], axis=1).astype(np.int16), F.shape[1]


def _lines(x, y, bx, by, W, S):
    x = x.astype(np.int64).copy(); y = y.astype(np.int64).copy()
    dx = np.abs(bx - x); dy = np.abs(by - y)
    sx = np.where(x < bx, 1, -1); sy = np.where(y < by, 1, -1)
    err = dx - dy
    n = int(max(dx.max(), dy.max())) + 1
    out = np.full((len(x), max(1, n)), S, dtype=np.int64)
    done = (x == bx) & (y == by)
    for i in range(n):
        two = 2 * err
        mx = (two > -dy) & ~done
        my = (two < dx) & ~done
        err = err - np.where(mx, dy, 0) + np.where(my, dx, 0)
        x = x + np.where(mx, sx, 0); y = y + np.where(my, sy, 0)
        done = done | ((x == bx) & (y == by))
        live = ~done
        out[live, i] = (y * W + x)[live]
    keep = (out != S).any(axis=0)
    return out[:, keep] if keep.any() else out[:, :1]


class State:
    """Per-decision arrays built once from an Observation (cache on the obs id)."""
    __slots__ = ("W", "H", "S", "free", "wall", "unk", "obs")

    def __init__(self, obs):
        W, H = obs.width, obs.height
        S = W * H
        free = np.zeros(S + 1, bool)
        wall = np.zeros(S + 1, bool)
        if obs.observed_free:
            fi = np.fromiter((y * W + x for x, y in obs.observed_free), np.int32)
            free[fi] = True
        if obs.observed_walls:
            wi = np.fromiter((y * W + x for x, y in obs.observed_walls), np.int32)
            wall[wi] = True
        unk = ~(free | wall)
        unk[S] = False
        self.W, self.H, self.S, self.free, self.wall, self.unk, self.obs = W, H, S, free, wall, unk, obs


_last = [None, None]


def state(obs):
    if _last[0] is not obs:
        _last[0], _last[1] = obs, State(obs)
    return _last[1]


def ray_gain(c, st, p=1.0, targets=None, wall_block=True):
    """Expected newly-seen cells from corner c: sum over unknown targets u of
    p^(#unknown cells on the ray before u), rays crossing an observed wall give 0.
    p=1 -> optimistic (unknown = see-through); small p -> only near frontier."""
    R, Lf = rays(c, st.W, st.H)
    tgt = np.flatnonzero(st.unk[:st.S]) if targets is None else targets
    if tgt.size == 0:
        return 0.0
    sub = R[tgt]
    blocked = st.wall[sub].any(axis=1) if wall_block else np.zeros(len(tgt), bool)
    if p >= 1.0:
        return float((~blocked).sum())
    k = st.unk[sub[:, :Lf]].sum(axis=1)
    return float(np.where(blocked, 0.0, p ** k).sum())


def visible_mask(c, st, targets):
    """Bool mask over `targets`: mutual LOS through OBSERVED free cells only."""
    R, _ = rays(c, st.W, st.H)
    sub = R[targets]
    clear = st.free.copy()
    clear[st.S] = True
    return clear[sub].all(axis=1)


def frontier_idx(st):
    """Flat indices of observed free cells with an in-bounds unknown 4-neighbour."""
    W, H, S = st.W, st.H, st.S
    unk = st.unk[:S].reshape(H, W)
    nb = np.zeros((H, W), bool)
    nb[1:, :] |= unk[:-1, :]
    nb[:-1, :] |= unk[1:, :]
    nb[:, 1:] |= unk[:, :-1]
    nb[:, :-1] |= unk[:, 1:]
    return np.flatnonzero((st.free[:S].reshape(H, W) & nb).ravel())
