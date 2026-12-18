"""Family FB: frontier / visibility refinements on top of ray_gain.

All terms use only the Observation. Keys end with (-dist, -y, -x).
"""
import numpy as np
from scipy import ndimage

from families.raytools import ray_gain, state, frontier_idx, visible_mask

_cache = [None, None]


def _ctx(obs):
    """Per-observation frontier info: frontier idx, #unknown 8-neighbours."""
    if _cache[0] is obs:
        return _cache[1]
    st = state(obs)
    W, H, S = st.W, st.H, st.S
    fr = frontier_idx(st)
    unk = st.unk[:S].reshape(H, W).astype(np.int32)
    pad = np.pad(unk, 1)
    n8 = sum(pad[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
             for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dx, dy) != (0, 0)).ravel()
    fx = (fr % W).astype(float)
    fy = (fr // W).astype(float)
    ag = np.array(obs.agent_positions, float).reshape(-1, 2)
    # unit vectors agent -> frontier for every agent (A, F, 2)
    if fr.size and ag.size:
        vx = fx[None, :] - ag[:, 0:1]
        vy = fy[None, :] - ag[:, 1:2]
        nn = np.hypot(vx, vy)
        nn[nn == 0] = 1.0
        agv = np.stack([vx / nn, vy / nn], axis=-1)
    else:
        agv = None
    ctx = {"st": st, "fr": fr, "n8": n8[fr] if fr.size else n8[:0], "fx": fx, "fy": fy, "agv": agv}
    _cache[0], _cache[1] = obs, ctx
    return ctx


def _tail(obs, c):
    return (-obs.distances[c], -c[1], -c[0])


def make_nb(p, w, alpha):
    """ray_gain(p) + w * sum_visible_frontier (1 + alpha*(n8-1))/... weight by unknown neighbours."""
    def factory(obs):
        cx = _ctx(obs)
        st, fr = cx["st"], cx["fr"]
        wt = 1.0 + alpha * (cx["n8"] - 1) if fr.size else None

        def key(c):
            v = float(wt[visible_mask(c, st, fr)].sum()) if fr.size else 0.0
            return (ray_gain(c, st, p) + w * v,) + _tail(obs, c)
        return key
    return factory


def make_nov(p, w, base, mode="max"):
    """ray_gain(p) + w * sum_visible_frontier (base + novelty), novelty = 1 - max_a |cos|
    between ray c->f and rays a->f over existing agents."""
    def factory(obs):
        cx = _ctx(obs)
        st, fr = cx["st"], cx["fr"]

        def key(c):
            v = 0.0
            if fr.size:
                m = visible_mask(c, st, fr)
                if m.any():
                    dx = cx["fx"][m] - c[0]
                    dy = cx["fy"][m] - c[1]
                    nn = np.hypot(dx, dy)
                    nn[nn == 0] = 1.0
                    ux, uy = dx / nn, dy / nn
                    cos = np.abs(cx["agv"][:, m, 0] * ux + cx["agv"][:, m, 1] * uy)
                    nov = 1.0 - cos.max(axis=0)
                    v = float((base + nov).sum())
            return (ray_gain(c, st, p) + w * v,) + _tail(obs, c)
        return key
    return factory


def make_seg(p, w, ws):
    """ray_gain(p) + w*visible frontier + ws * #8-connected visible frontier segments."""
    def factory(obs):
        cx = _ctx(obs)
        st, fr = cx["st"], cx["fr"]
        W, H = st.W, st.H

        def key(c):
            v = 0.0
            if fr.size:
                m = visible_mask(c, st, fr)
                k = int(m.sum())
                v = w * k
                if k:
                    g = np.zeros(W * H, bool)
                    g[fr[m]] = True
                    _, ns = ndimage.label(g.reshape(H, W), structure=np.ones((3, 3)))
                    v += ws * ns
            return (ray_gain(c, st, p) + v,) + _tail(obs, c)
        return key
    return factory


def make_fallback(p, w):
    """rayedge with optimistic (p=1) ray gain as secondary key: breaks zero-gain ties."""
    def factory(obs):
        cx = _ctx(obs)
        st, fr = cx["st"], cx["fr"]

        def key(c):
            vf = int(visible_mask(c, st, fr).sum()) if fr.size else 0
            g = ray_gain(c, st, p) + w * vf
            g2 = ray_gain(c, st, 1.0, wall_block=False) if g < 1e-9 else 0.0
            return (g, g2) + _tail(obs, c)
        return key
    return factory


def make_nov2(p, w, base, gamma=1.0, alpha=0.0):
    """ray_gain(p) + w * sum_visible_frontier (base + nov^gamma) * (1 + alpha*(n8-1))."""
    def factory(obs):
        cx = _ctx(obs)
        st, fr = cx["st"], cx["fr"]
        nbw = 1.0 + alpha * (cx["n8"] - 1) if fr.size else None

        def key(c):
            v = 0.0
            if fr.size:
                m = visible_mask(c, st, fr)
                if m.any():
                    dx = cx["fx"][m] - c[0]
                    dy = cx["fy"][m] - c[1]
                    nn = np.hypot(dx, dy)
                    nn[nn == 0] = 1.0
                    cos = np.abs(cx["agv"][:, m, 0] * (dx / nn) + cx["agv"][:, m, 1] * (dy / nn))
                    nov = np.clip(1.0 - cos.max(axis=0), 0.0, 1.0) ** gamma
                    v = float(((base + nov) * nbw[m]).sum())
            return (ray_gain(c, st, p) + w * v,) + _tail(obs, c)
        return key
    return factory


_seen_cache = [None, None]


def _seen_by(obs):
    """(A, F) bool: agent a has observed-free mutual LOS to frontier cell f."""
    if _seen_cache[0] is obs:
        return _seen_cache[1]
    cx = _ctx(obs)
    st, fr = cx["st"], cx["fr"]
    if not fr.size:
        out = None
    else:
        out = np.stack([visible_mask(tuple(a), st, fr) for a in obs.agent_positions])
    _seen_cache[0], _seen_cache[1] = obs, out
    return out


def make_nov3(p, w, base, gamma=1.0, empty=1.0):
    """Like nov2 but novelty only against agents that SEE f; frontier not seen
    by any agent gets novelty `empty`."""
    def factory(obs):
        cx = _ctx(obs)
        st, fr = cx["st"], cx["fr"]
        sb = _seen_by(obs)

        def key(c):
            v = 0.0
            if fr.size:
                m = visible_mask(c, st, fr)
                if m.any():
                    dx = cx["fx"][m] - c[0]
                    dy = cx["fy"][m] - c[1]
                    nn = np.hypot(dx, dy)
                    nn[nn == 0] = 1.0
                    cos = np.abs(cx["agv"][:, m, 0] * (dx / nn) + cx["agv"][:, m, 1] * (dy / nn))
                    s_ = sb[:, m]
                    cmax = np.where(s_, cos, -1.0).max(axis=0)
                    nov = np.where(cmax < 0, empty, np.clip(1.0 - cmax, 0.0, 1.0) ** gamma)
                    v = float((base + nov).sum())
            return (ray_gain(c, st, p) + w * v,) + _tail(obs, c)
        return key
    return factory


def make_pmnov(cfg, w, base, tag):
    """fam_pm probabilistic gain (adjacent-unknown-is-free rule) + w * novelty-weighted
    visible frontier count, novelty as in make_nov2 (gamma=1)."""
    from families import fam_pm

    def factory(obs):
        st, q, lq, tgt = fam_pm.prep(obs, cfg, tag)
        cx = _ctx(obs)
        fr = cx["fr"]

        def key(c):
            v = 0.0
            if fr.size and w:
                m = visible_mask(c, st, fr)
                if m.any():
                    dx = cx["fx"][m] - c[0]
                    dy = cx["fy"][m] - c[1]
                    nn = np.hypot(dx, dy)
                    nn[nn == 0] = 1.0
                    cos = np.abs(cx["agv"][:, m, 0] * (dx / nn) + cx["agv"][:, m, 1] * (dy / nn))
                    v = float((base + np.clip(1.0 - cos.max(axis=0), 0.0, 1.0)).sum())
            return (fam_pm.pm_gain(c, st, q, lq, tgt) + w * v,) + _tail(obs, c)
        return key
    return factory


HEURISTICS = {
    "fb_nb_p050_w0.5_a0.5": make_nb(0.5, 0.5, 0.5),
    "fb_nb_p050_w0.25_a1": make_nb(0.5, 0.25, 1.0),
    "fb_nov_p050_w0.5_b0.5": make_nov(0.5, 0.5, 0.5),
    "fb_nov_p050_w1_b0": make_nov(0.5, 1.0, 0.0),
    "fb_seg_p050_w0.5_s5": make_seg(0.5, 0.5, 5.0),
    "fb_fall_p050_w0.5": make_fallback(0.5, 0.5),
    "fb_nov_p050_w0.5_b1": make_nov(0.5, 0.5, 1.0),
    "fb_nov_p050_w0.25_b1": make_nov(0.5, 0.25, 1.0),
    "fb_nov_p040_w0.5_b0.5": make_nov(0.4, 0.5, 0.5),
    "fb_nov_p050_w0.35_b0.5": make_nov(0.5, 0.35, 0.5),
    "fb_nov_p050_w1_b0.5": make_nov(0.5, 1.0, 0.5),
    "fb_nb_p050_w0.5_a0.2": make_nb(0.5, 0.5, 0.2),
    "fb_nov_p030_w0.5_b0.5": make_nov(0.3, 0.5, 0.5),
    "fb_nov_p035_w0.5_b0.5": make_nov(0.35, 0.5, 0.5),
    "fb_nov_p040_w0.75_b0.5": make_nov(0.4, 0.75, 0.5),
    "fb_nov_p040_w0.35_b0.5": make_nov(0.4, 0.35, 0.5),
    "fb_nov_p045_w0.5_b0.5": make_nov(0.45, 0.5, 0.5),
    "fb_nb_p040_w0.5_a0.2": make_nb(0.4, 0.5, 0.2),
    "fb_nov_p050_w1.5_b0.5": make_nov(0.5, 1.5, 0.5),
    "fb_nov_p050_w2_b0.5": make_nov(0.5, 2.0, 0.5),
    "fb_nov_p040_w1_b0.5": make_nov(0.4, 1.0, 0.5),
    "fb_nov_p040_w1.5_b0.5": make_nov(0.4, 1.5, 0.5),
    "fb_nov_p050_w1_b0.25": make_nov(0.5, 1.0, 0.25),
    "fb_nov_p050_w1_b1": make_nov(0.5, 1.0, 1.0),
    "fb_nov_p040_w2_b0.5": make_nov(0.4, 2.0, 0.5),
    "fb_nov_p040_w3_b0.5": make_nov(0.4, 3.0, 0.5),
    "fb_nov_p050_w3_b0.5": make_nov(0.5, 3.0, 0.5),
    "fb_nov_p050_w5_b0.5": make_nov(0.5, 5.0, 0.5),
    "fb_nov_p050_w2_b0.25": make_nov(0.5, 2.0, 0.25),
    "fb_nov_p050_w2_b1": make_nov(0.5, 2.0, 1.0),
    "fb_n2_p040_w3_b0.5_g0.5": make_nov2(0.4, 3.0, 0.5, 0.5),
    "fb_n2_p040_w3_b0.5_g2": make_nov2(0.4, 3.0, 0.5, 2.0),
    "fb_n2_p040_w3_b0.5_a0.2": make_nov2(0.4, 3.0, 0.5, 1.0, 0.2),
    "fb_n2_p040_w3_b0.3": make_nov2(0.4, 3.0, 0.3),
    "fb_n2_p040_w20_b0.5": make_nov2(0.4, 20.0, 0.5),
    "fb_n2_p030_w3_b0.5": make_nov2(0.3, 3.0, 0.5),
    "fb_n2_p040_w3_b0.2": make_nov2(0.4, 3.0, 0.2),
    "fb_n2_p040_w3_b0.1": make_nov2(0.4, 3.0, 0.1),
    "fb_n2_p040_w4_b0.2": make_nov2(0.4, 4.0, 0.2),
    "fb_n2_p040_w5_b0.3": make_nov2(0.4, 5.0, 0.3),
    "fb_n2_p040_w3_b0.2_g2": make_nov2(0.4, 3.0, 0.2, 2.0),
    "fb_n2_p050_w3_b0.3": make_nov2(0.5, 3.0, 0.3),
    "fb_n3_p040_w4_b0.2": make_nov3(0.4, 4.0, 0.2),
    "fb_n3_p040_w3_b0.3": make_nov3(0.4, 3.0, 0.3),
    "fb_n3_p040_w4_b0.2_e0.5": make_nov3(0.4, 4.0, 0.2, 1.0, 0.5),
    "fb_n2_p040_w4_b0.25": make_nov2(0.4, 4.0, 0.25),
    "fb_n2_p040_w4_b0.3": make_nov2(0.4, 4.0, 0.3),
    "fb_n2_p045_w4_b0.25": make_nov2(0.45, 4.0, 0.25),
    "fb_n2_p035_w4_b0.25": make_nov2(0.35, 4.0, 0.25),
    "fb_n2_p040_w6_b0.25": make_nov2(0.4, 6.0, 0.25),
    "fb_pmlr_w0.5_b0.25": make_pmnov({"kind": "lr", "shift": 0.0, "scale": 0.5}, 0.5, 0.25, "fb_pmlr_w0.5_b0.25"),
    "fb_pmlr_w1.0_b0.25": make_pmnov({"kind": "lr", "shift": 0.0, "scale": 0.5}, 1.0, 0.25, "fb_pmlr_w1.0_b0.25"),
    "fb_pmlr_w2.0_b0.25": make_pmnov({"kind": "lr", "shift": 0.0, "scale": 0.5}, 2.0, 0.25, "fb_pmlr_w2.0_b0.25"),
    "fb_pmlr_w4.0_b0.25": make_pmnov({"kind": "lr", "shift": 0.0, "scale": 0.5}, 4.0, 0.25, "fb_pmlr_w4.0_b0.25"),
    "fb_pmadj30_w2_b0.25": make_pmnov({"q0": 0.3}, 2.0, 0.25, "fb_pmadj30_w2_b0.25"),
}
