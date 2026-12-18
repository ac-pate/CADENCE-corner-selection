"""Family PM: better occupancy prior q(u) for unknown cells (observation only).

expected gain(c) = sum_u q(u) * prod_{v unknown on forward ray before u} q(v),
0 if an OBSERVED wall is on the mutual Bresenham line.

Observation facts used:
- Sensor reports every blocked 4-neighbour of a seen cell as a wall, so an UNKNOWN
  cell 4-adjacent to an observed free cell is certainly free (q = 1).
- Map rule: outer border rows/cols are walls (q = 0).
- Dungeon structure: straight observed wall segments tend to continue into unknown
  space (lower q along their line); BFS distance (through unknown) from known free
  space lowers q.
"""
import numpy as np
from scipy import ndimage

from families.raytools import rays, state, frontier_idx, visible_mask

_cache = [None, None, None]

CROSS = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)


def qmap(st, cfg):
    """Return q over flat cells (len S+1): q in [0,1] for unknown, 1 for known free, 0 walls."""
    W, H, S = st.W, st.H, st.S
    free = st.free[:S].reshape(H, W)
    wall = st.wall[:S].reshape(H, W)
    unk = st.unk[:S].reshape(H, W)
    q = np.full((H, W), cfg.get("q0", 0.5))
    # distance (4-connected, through unknown) from known free
    dmax = cfg.get("dmax", 6)
    dist = np.full((H, W), dmax + 1, int)
    reach = free.copy()
    dist[free] = 0
    for d in range(1, dmax + 1):
        nr = ndimage.binary_dilation(reach, CROSS) & unk & ~reach
        dist[nr] = d
        reach |= nr
        if not nr.any():
            break
    qd = cfg.get("qd")  # dict d -> q for d>=2
    if qd:
        for d, v in qd.items():
            q[dist == d] = v
        q[(dist > max(qd)) & unk] = qd[max(qd)]
    # wall-line extrapolation
    wf = cfg.get("wf", 1.0)
    Lw = cfg.get("Lw", 0)
    if Lw and wf < 1.0:
        ext = np.zeros((H, W), float)  # multiplicative factor
        ext[:] = 1.0
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            # seg[y,x]: wall at (x,y) and at (x-dx, y-dy) (segment pointing in +d)
            seg = wall & np.roll(wall, (dy, dx), axis=(0, 1))
            cur = seg
            for k in range(1, Lw + 1):
                cur = np.roll(cur, (dy, dx), axis=(0, 1)) & unk
                if dy == 1:
                    cur[:k, :] = False
                if dy == -1:
                    cur[H - k:, :] = False
                if dx == 1:
                    cur[:, :k] = False
                if dx == -1:
                    cur[:, W - k:] = False
                if not cur.any():
                    break
                f = 1 - (1 - wf) * cfg.get("wdecay", 1.0) ** (k - 1)
                ext = np.where(cur, np.minimum(ext, f), ext)
        q = q * ext
    # certain-free next to observed free
    adj = ndimage.binary_dilation(free, CROSS) & unk
    q[adj] = cfg.get("qadj", 1.0)
    # border walls
    if cfg.get("border", True):
        q[0, :] = q[-1, :] = 0.0
        q[:, 0] = q[:, -1] = 0.0
    q = np.where(unk, q, np.where(free, 1.0, 0.0))
    out = np.ones(S + 1)
    out[:S] = q.ravel()
    return out


def _line_ext(src, unk, L):
    """min k (1..L) such that a cell is the k-th unknown cell continuing a 2-cell
    segment of `src` along one of 4 directions; 0 if none."""
    H, W = unk.shape
    best = np.zeros((H, W), int)
    pad = L + 2
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        s = np.pad(src, pad); u = np.pad(unk, pad)
        cur = s & np.roll(s, (dy, dx), axis=(0, 1))
        for k in range(1, L + 1):
            cur = np.roll(cur, (dy, dx), axis=(0, 1)) & u
            if not cur.any():
                break
            c = cur[pad:-pad, pad:-pad]
            best = np.where(c & ((best == 0) | (best > k)), k, best)
    return best


def features(st, L=8):
    """int features per flat cell (S, 6): dist-from-free, wall-line ext k,
    free-line ext k, #walls 5x5, #free 5x5, border flag."""
    W, H, S = st.W, st.H, st.S
    free = st.free[:S].reshape(H, W)
    wall = st.wall[:S].reshape(H, W)
    unk = st.unk[:S].reshape(H, W)
    dist = np.full((H, W), 8, int)
    reach = free.copy(); dist[free] = 0
    for d in range(1, 8):
        nr = ndimage.binary_dilation(reach, CROSS) & unk & ~reach
        dist[nr] = d; reach |= nr
    we = _line_ext(wall, unk, L)
    fe = _line_ext(free, unk, L)
    k = np.ones((5, 5))
    nw = np.rint(ndimage.convolve(wall.astype(float), k, mode="constant")).astype(int)
    nf = np.rint(ndimage.convolve(free.astype(float), k, mode="constant")).astype(int)
    b = np.zeros((H, W), int); b[0, :] = b[-1, :] = b[:, 0] = b[:, -1] = 1
    return np.stack([dist, we, fe, nw, nf, b], axis=-1).reshape(S, 6)


def prep(obs, cfg, key):
    if _cache[0] is obs and _cache[1] == key:
        return _cache[2]
    st = state(obs)
    q = qmap(st, cfg)
    with np.errstate(divide="ignore"):
        lq = np.log(np.maximum(q, 1e-12))
    lq[~st.unk] = 0.0  # known cells cost nothing on the ray (walls handled by blocked)
    tgt = np.flatnonzero(st.unk[:st.S] & (q[:st.S] > 0))
    res = (st, q, lq, tgt)
    _cache[:] = [obs, key, res]
    return res


def pm_gain(c, st, q, lq, tgt):
    if tgt.size == 0:
        return 0.0
    R, Lf = rays(c, st.W, st.H)
    sub = R[tgt]
    blocked = st.wall[sub].any(axis=1)
    s = lq[sub[:, :Lf]].sum(axis=1)
    v = q[tgt] * np.exp(s)
    return float(v[~blocked].sum())


def make_pm(cfg, name, w=0.0):
    def factory(obs):
        st, q, lq, tgt = prep(obs, cfg, name)
        fr = frontier_idx(st) if w else None

        def key(c):
            g = pm_gain(c, st, q, lq, tgt)
            if w and fr.size:
                g += w * int(visible_mask(c, st, fr).sum())
            return (g, -obs.distances[c], -c[1], -c[0])
        return key
    return factory


HEURISTICS = {}


def reg(name, cfg, w=0.0):
    HEURISTICS[name] = make_pm(cfg, name, w)


# v1: certain-adjacent + constant q0
for q0 in (0.3, 0.5):
    reg(f"pm_adj_q{int(q0*100):02d}", {"q0": q0})
    reg(f"pm_adj_q{int(q0*100):02d}_w0.5", {"q0": q0}, 0.5)
# distance-decay
reg("pm_dist_a", {"q0": 0.5, "qd": {2: 0.6, 3: 0.5, 4: 0.4, 5: 0.35, 6: 0.3}})
# wall extrapolation
reg("pm_wall_a", {"q0": 0.5, "Lw": 8, "wf": 0.3})
reg("pm_wall_a_w0.5", {"q0": 0.5, "Lw": 8, "wf": 0.3}, 0.5)


# ---- v2: logistic occupancy model fitted offline on dev maps 0-9 (see _pm_fit.py) ----
LR_D = np.array([1.5, 0.11, -0.75, -1.24, -1.51, -1.66, -2.14])           # dist 2..8
LR_WE = np.array([0, -2.85, -1.29, -1.04, -1.51, -1.39, -1.11, -0.66, -0.59])  # wall-ext 0..8
LR_FE = np.array([0, 0, 2.76, 2.03, 1.81, 1.85, 1.78, 1.68, 1.93])        # free-ext 0..8
LR_NW = np.array([0, -0.91, -1.03, -1.18, -1.35, -1.1, -1.54, -2.22, -3.28])  # #walls 5x5, cap 8
LR_NF = np.array([0, -0.38, -0.87, -1.09, -1.4, -0.92, -1.71])            # #free 5x5, cap 6


def qmap_lr(st, cfg):
    S = st.S
    F = features(st)
    d, we, fe, nw, nf, b = F.T
    z = (LR_D[np.clip(d, 2, 8) - 2] + LR_WE[we] + LR_FE[fe]
         + LR_NW[np.minimum(nw, 8)] + LR_NF[np.minimum(nf, 6)])
    z = cfg.get("scale", 1.0) * z + cfg.get("shift", 0.0)
    q = 1 / (1 + np.exp(-z))
    q[d == 1] = cfg.get("qadj", 1.0)
    q[b == 1] = 0.0
    unk = st.unk[:S]
    q = np.where(unk, q, np.where(st.free[:S], 1.0, 0.0))
    out = np.ones(S + 1)
    out[:S] = q
    return out


_qbuilders = {"base": qmap, "lr": qmap_lr}
_orig_qmap = qmap


def qmap(st, cfg):  # noqa: F811  dispatch on cfg["kind"]
    return qmap_lr(st, cfg) if cfg.get("kind") == "lr" else _orig_qmap(st, cfg)


for sh in (0.0, -0.5, -1.0, 0.5):
    reg(f"pm_lr_s{sh:+.1f}", {"kind": "lr", "shift": sh})
reg("pm_lr_s+0.0_w0.5", {"kind": "lr", "shift": 0.0}, 0.5)
reg("pm_lr_s-0.5_w0.5", {"kind": "lr", "shift": -0.5}, 0.5)
reg("pm_wall_b", {"q0": 0.4, "Lw": 8, "wf": 0.1, "qd": {2: 0.6, 3: 0.45, 4: 0.35, 5: 0.3, 6: 0.25}})


# ---- v3: mutual-line ray probability (both Bresenham directions) ----
def pm_gain_m(c, st, q, lq, tgt, mode):
    if tgt.size == 0:
        return 0.0
    R, Lf = rays(c, st.W, st.H)
    sub = R[tgt]
    blocked = st.wall[sub].any(axis=1)
    sf = lq[sub[:, :Lf]].sum(axis=1)
    sb = lq[sub[:, Lf:]].sum(axis=1) - lq[tgt] * 0  # backward line excludes both endpoints too
    s = np.minimum(sf, sb) if mode == "min" else 0.5 * (sf + sb)
    v = q[tgt] * np.exp(s)
    return float(v[~blocked].sum())


def make_pm_m(cfg, name, mode):
    def factory(obs):
        st, q, lq, tgt = prep(obs, cfg, name)

        def key(c):
            return (pm_gain_m(c, st, q, lq, tgt, mode), -obs.distances[c], -c[1], -c[0])
        return key
    return factory


WALL_A = {"q0": 0.5, "Lw": 8, "wf": 0.3}
HEURISTICS["pm_wall_a_mavg"] = make_pm_m(WALL_A, "pm_wall_a_mavg", "avg")
HEURISTICS["pm_wall_a_mmin"] = make_pm_m(WALL_A, "pm_wall_a_mmin", "min")
HEURISTICS["pm_lr_s-1.0_mmin"] = make_pm_m({"kind": "lr", "shift": -1.0}, "pm_lr_s-1.0_mmin", "min")
reg("pm_lr_x1.5_s-1.0", {"kind": "lr", "shift": -1.0, "scale": 1.5})
reg("pm_lr_x0.7_s-0.5", {"kind": "lr", "shift": -0.5, "scale": 0.7})
reg("pm_wall_c", {"q0": 0.4, "Lw": 8, "wf": 0.1})
reg("pm_wall_d", {"q0": 0.6, "Lw": 8, "wf": 0.2})


# ---- v4: hand prior + corridor (free-line) extension boost ----
def qmap_wf(st, cfg):
    out = _orig_qmap(st, cfg)
    S, H, W = st.S, st.H, st.W
    fe = _line_ext(st.free[:S].reshape(H, W), st.unk[:S].reshape(H, W), cfg.get("Lfe", 8)).ravel()
    m = (fe >= 2) & (out[:S] > 0) & (out[:S] < 1)
    qf = cfg["qf0"] * cfg.get("fdecay", 0.93) ** (fe - 2)
    out[:S] = np.where(m, np.maximum(out[:S], qf), out[:S])
    return out


def qmap(st, cfg):  # noqa: F811
    k = cfg.get("kind")
    if k == "lr":
        return qmap_lr(st, cfg)
    if k == "wf":
        return qmap_wf(st, cfg)
    return _orig_qmap(st, cfg)


reg("pm_wf_a", {"kind": "wf", "q0": 0.4, "Lw": 8, "wf": 0.1, "qf0": 0.8})
reg("pm_wf_b", {"kind": "wf", "q0": 0.3, "Lw": 8, "wf": 0.1, "qf0": 0.7})
reg("pm_wf_c", {"kind": "wf", "q0": 0.4, "Lw": 8, "wf": 0.1, "qf0": 0.6, "fdecay": 0.9})
reg("pm_wall_e", {"q0": 0.35, "Lw": 10, "wf": 0.05})
HEURISTICS["pm_lr_x0.7_s-0.5_mavg"] = make_pm_m({"kind": "lr", "shift": -0.5, "scale": 0.7}, "pm_lr_x0.7_s-0.5_mavg", "avg")
reg("pm_lr_x0.5_s-0.5", {"kind": "lr", "shift": -0.5, "scale": 0.5})
reg("pm_lr_x0.3_s-0.5", {"kind": "lr", "shift": -0.5, "scale": 0.3})
reg("pm_lr_x0.5_s-1.0", {"kind": "lr", "shift": -1.0, "scale": 0.5})
reg("pm_lr_x0.5_s+0.0", {"kind": "lr", "shift": 0.0, "scale": 0.5})
reg("pm_adj_q40", {"q0": 0.4})
