"""Family LA: set-cover weighting and lookahead on top of probabilistic ray gain.

P_c(u) = p^(#unknown cells before u on line c->u), 0 if an observed wall blocks
the mutual Bresenham line. Viewers V = observed corner-like cells (2x2 block with
3 observed free + 1 observed wall; the free cell diagonal to the wall), a proxy
for present/future candidates computed from the Observation only.
"""
import numpy as np

from families.raytools import rays, state, frontier_idx, visible_mask


def _pvec(c, st, tgt, p):
    R, Lf = rays(c, st.W, st.H)
    sub = R[tgt]
    blocked = st.wall[sub].any(axis=1)
    k = st.unk[sub[:, :Lf]].sum(axis=1)
    return np.where(blocked, 0.0, p ** k).astype(np.float32)


def _viewers(st):
    W, H, S = st.W, st.H, st.S
    f = st.free[:S].reshape(H, W)
    w = st.wall[:S].reshape(H, W)
    out = set()
    # 2x2 blocks: cells (y,x),(y,x+1),(y+1,x),(y+1,x+1); wall at one, free at the other three.
    a, b, c, d = (slice(None, -1), slice(None, -1)), (slice(None, -1), slice(1, None)), \
        (slice(1, None), slice(None, -1)), (slice(1, None), slice(1, None))
    blocks = [a, b, c, d]
    opp = {0: 3, 1: 2, 2: 1, 3: 0}
    offs = [(0, 0), (1, 0), (0, 1), (1, 1)]  # (dx, dy) of each block cell
    for wi in range(4):
        m = w[blocks[wi]].copy()
        for j in range(4):
            if j != wi:
                m &= f[blocks[j]]
        ys, xs = np.nonzero(m)
        dx, dy = offs[opp[wi]]
        for y, x in zip(ys, xs):
            out.add((int(x + dx), int(y + dy)))
    return sorted(out)


class Ctx:
    """Per-decision cache: viewer matrix and coverage of unknown targets."""

    def __init__(self, obs, p):
        st = state(obs)
        self.st, self.p, self.obs = st, p, obs
        self.tgt = np.flatnonzero(st.unk[:st.S])
        self.cache = {}
        self.V = [v for v in _viewers(st) if v not in set(obs.agent_positions)]
        if self.tgt.size and self.V:
            self.G = np.stack([self.vec(v) for v in self.V])
        else:
            self.G = np.zeros((0, self.tgt.size), np.float32)

    def vec(self, c):
        v = self.cache.get(c)
        if v is None:
            v = _pvec(c, self.st, self.tgt, self.p) if self.tgt.size else np.zeros(0, np.float32)
            self.cache[c] = v
        return v


_ctx = [None, None, None]


def ctx(obs, p):
    if _ctx[0] is not obs or _ctx[1] != p:
        _ctx[0], _ctx[1], _ctx[2] = obs, p, Ctx(obs, p)
    return _ctx[2]


def make_rare(p, alpha=1.0, eps=1.0, w_edge=0.0):
    """score = sum_u P_c(u) / (eps + cov(u))^alpha, cov(u) = sum_v P_v(u)."""
    def factory(obs):
        cx = ctx(obs, p)
        st = cx.st
        cov = cx.G.sum(axis=0) if cx.G.shape[0] else np.zeros(cx.tgt.size, np.float32)
        wt = 1.0 / (eps + cov) ** alpha
        fr = frontier_idx(st) if w_edge else None

        def key(c):
            s = float(cx.vec(c) @ wt) if cx.tgt.size else 0.0
            if w_edge and fr.size:
                s += w_edge * int(visible_mask(c, st, fr).sum())
            return (s, -obs.distances[c], -c[1], -c[0])
        return key
    return factory


def make_look(p, gamma=0.5, M=30, w_edge=0.0):
    """score = g(c) + gamma * max_{d in top-M viewers} sum_u (1-P_c(u)) P_d(u)."""
    def factory(obs):
        cx = ctx(obs, p)
        st = cx.st
        G = cx.G
        if G.shape[0]:
            g = G.sum(axis=1)
            top = np.argsort(-g, kind="stable")[:M]
            Gt = G[top]
        else:
            Gt = G
        fr = frontier_idx(st) if w_edge else None

        def key(c):
            if not cx.tgt.size:
                return (0.0, -obs.distances[c], -c[1], -c[0])
            P = cx.vec(c)
            s = float(P.sum())
            if Gt.shape[0]:
                s += gamma * float((Gt @ (1.0 - P)).max())
            if w_edge and fr.size:
                s += w_edge * int(visible_mask(c, st, fr).sum())
            return (s, -obs.distances[c], -c[1], -c[0])
        return key
    return factory


def _near_wall(st, tgt):
    W, H, S = st.W, st.H, st.S
    w = st.wall[:S].reshape(H, W)
    nb = np.zeros((H, W), bool)
    nb[1:, :] |= w[:-1, :]; nb[:-1, :] |= w[1:, :]
    nb[:, 1:] |= w[:, :-1]; nb[:, :-1] |= w[:, 1:]
    nb[1:, 1:] |= w[:-1, :-1]; nb[:-1, :-1] |= w[1:, 1:]
    nb[1:, :-1] |= w[:-1, 1:]; nb[:-1, 1:] |= w[1:, :-1]
    return nb.ravel()[tgt].astype(np.float32)


def make_combo(p, gamma=0.3, M=30, w_edge=0.5, alpha=0.0, p_end=None, tau=0.0, beta=0.0):
    """Rarity-weighted gain + lookahead residual + visible-frontier term.
    wt(u) = (1+cov(u))^-alpha; score = P_c.wt + gamma*max_d (1-P_c)*wt.P_d + w_edge*vf(c).
    Endgame: if best viewer gain < tau, rescore with p_end (more optimistic)."""
    def factory(obs):
        cx = ctx(obs, p)
        st = cx.st
        G = cx.G
        nT = cx.tgt.size
        if nT and G.shape[0]:
            cov = G.sum(axis=0)
            g = G.sum(axis=1)
            gmax = float(g.max())
        else:
            cov = np.zeros(nT, np.float32); g = np.zeros(0); gmax = 0.0
        wt = (1.0 / (1.0 + cov) ** alpha).astype(np.float32) if alpha else np.ones(nT, np.float32)
        if beta and nT:
            wt = wt * (1.0 + beta * _near_wall(st, cx.tgt))
        end = p_end is not None and gmax < tau and nT > 0
        if end:
            cx2 = Ctx(obs, p_end) if p_end != p else cx
        if G.shape[0] and gamma:
            gw = G @ wt
            top = np.argsort(-gw, kind="stable")[:M]
            Gt = G[top] * wt
        else:
            Gt = None
        fr = frontier_idx(st) if w_edge else None

        def key(c):
            if not nT:
                return (0.0, -obs.distances[c], -c[1], -c[0])
            if end:
                s = float(cx2.vec(c).sum())
            else:
                P = cx.vec(c)
                s = float(P @ wt)
                if Gt is not None:
                    s += gamma * float((Gt @ (1.0 - P)).max())
            if w_edge and fr.size:
                s += w_edge * int(visible_mask(c, st, fr).sum())
            return (s, -obs.distances[c], -c[1], -c[0])
        return key
    return factory


# ---- v2: same combo on top of fam_pm's occupancy prior q(u) ----
PM_LR = {"kind": "lr", "shift": 0.0, "scale": 0.5}


class PmCtx:
    def __init__(self, obs, cfg):
        from families import fam_pm
        st = state(obs)
        self.st, self.obs = st, obs
        q = fam_pm.qmap(st, cfg)
        with np.errstate(divide="ignore"):
            lq = np.log(np.maximum(q, 1e-12))
        lq[~st.unk] = 0.0
        self.q, self.lq = q, lq
        self.tgt = np.flatnonzero(st.unk[:st.S] & (q[:st.S] > 0))
        self.qt = q[self.tgt].astype(np.float32)
        self.cache = {}
        ap = set(obs.agent_positions)
        self.V = [v for v in _viewers(st) if v not in ap]
        if self.tgt.size and self.V:
            self.G = np.stack([self.vec(v) for v in self.V])
        else:
            self.G = np.zeros((0, self.tgt.size), np.float32)

    def vec(self, c):
        v = self.cache.get(c)
        if v is None:
            if self.tgt.size:
                R, Lf = rays(c, self.st.W, self.st.H)
                sub = R[self.tgt]
                blocked = self.st.wall[sub].any(axis=1)
                s = self.lq[sub[:, :Lf]].sum(axis=1)
                v = np.where(blocked, 0.0, self.qt * np.exp(s)).astype(np.float32)
            else:
                v = np.zeros(0, np.float32)
            self.cache[c] = v
        return v


_pmctx = [None, None, None]


def pmctx(obs, cfg):
    k = tuple(sorted(cfg.items()))
    if _pmctx[0] is not obs or _pmctx[1] != k:
        _pmctx[:] = [obs, k, PmCtx(obs, cfg)]
    return _pmctx[2]


def make_pmc(cfg=PM_LR, gamma=0.3, M=30, w_edge=0.0, alpha=0.0):
    """pm gain with rarity weights (1+cov)^-alpha, lookahead residual, edge term.
    Lookahead uses 'seen' prob P_c(u) (visibility AND free), approx."""
    def factory(obs):
        cx = pmctx(obs, cfg)
        st, G, nT = cx.st, cx.G, cx.tgt.size
        cov = G.sum(axis=0) if (nT and G.shape[0]) else np.zeros(nT, np.float32)
        wt = (1.0 / (1.0 + cov) ** alpha).astype(np.float32) if alpha else np.ones(nT, np.float32)
        Gt = None
        if gamma and G.shape[0] and nT:
            top = np.argsort(-(G @ wt), kind="stable")[:M]
            Gt = G[top] * wt
        fr = frontier_idx(st) if w_edge else None

        def key(c):
            if not nT:
                return (0.0, -obs.distances[c], -c[1], -c[0])
            P = cx.vec(c)
            s = float(P @ wt)
            if Gt is not None:
                s += gamma * float((Gt @ (1.0 - P)).max())
            if w_edge and fr.size:
                s += w_edge * int(visible_mask(c, st, fr).sum())
            return (s, -obs.distances[c], -c[1], -c[0])
        return key
    return factory


HEURISTICS = {
    "la_rare_p050": make_rare(0.5),
    "la_rare_p030": make_rare(0.3),
    "la_rare_p050_a05": make_rare(0.5, alpha=0.5),
    "la_look_p050_g05": make_look(0.5, 0.5),
    "la_look_p030_g05": make_look(0.3, 0.5),
    "la_look_p050_g05_e05": make_look(0.5, 0.5, w_edge=0.5),
    "la_look_p050_g03_e05": make_look(0.5, 0.3, w_edge=0.5),
    "la_look_p050_g10_e05": make_look(0.5, 1.0, w_edge=0.5),
    "la_look_p040_g05_e05": make_look(0.4, 0.5, w_edge=0.5),
    "la_look_p050_g05_e10": make_look(0.5, 0.5, w_edge=1.0),
    "la_rare_p050_a025_e05": make_rare(0.5, alpha=0.25, w_edge=0.5),
    "la_c_p040_g03_e05": make_combo(0.4, 0.3),
    "la_c_p040_g03_e05_a025": make_combo(0.4, 0.3, alpha=0.25),
    "la_c_p040_g03_e03": make_combo(0.4, 0.3, w_edge=0.3),
    "la_c_p040_g03_e05_end": make_combo(0.4, 0.3, p_end=0.9, tau=2.0),
    "la_c_p035_g03_e05": make_combo(0.35, 0.3),
    "la_c_p040_g03_e05_end8": make_combo(0.4, 0.3, p_end=0.8, tau=8.0),
    "la_c_p040_g05_e05_a025": make_combo(0.4, 0.5, alpha=0.25),
    "la_c_p040_g03_e07_a025": make_combo(0.4, 0.3, w_edge=0.7, alpha=0.25),
    "la_c_p040_g03_e05_b05": make_combo(0.4, 0.3, beta=0.5),
    "la_c_p040_g03_e05_b15": make_combo(0.4, 0.3, beta=1.5),
    "la_c_p040_g03_e05_a015": make_combo(0.4, 0.3, alpha=0.15),
    "la_c_p040_g03_e05_a040": make_combo(0.4, 0.3, alpha=0.4),
    "la_c_p040_g03_e05_a025_M10": make_combo(0.4, 0.3, M=10, alpha=0.25),
    "la_c_p040_g03_e05_a025_M80": make_combo(0.4, 0.3, M=80, alpha=0.25),
    "la_c_p045_g03_e05_a025": make_combo(0.45, 0.3, alpha=0.25),
    "la_c_p040_g02_e06_a025": make_combo(0.4, 0.2, w_edge=0.6, alpha=0.25),
    "la_c_p040_g03_e05_a050": make_combo(0.4, 0.3, alpha=0.5),
    "la_c_p040_g03_e05_a065": make_combo(0.4, 0.3, alpha=0.65),
    "la_c_p040_g03_e05_a080": make_combo(0.4, 0.3, alpha=0.8),
    "la_c_p040_g03_e03_a040": make_combo(0.4, 0.3, w_edge=0.3, alpha=0.4),
    "la_c_p040_g05_e05_a040": make_combo(0.4, 0.5, alpha=0.4),
    "la_c_p050_g03_e05_a040": make_combo(0.5, 0.3, alpha=0.4),
    "la_c_p040_g03_e07_a040": make_combo(0.4, 0.3, w_edge=0.7, alpha=0.4),
    "la_c_p040_g03_e10_a040": make_combo(0.4, 0.3, w_edge=1.0, alpha=0.4),
    "la_c_p040_g03_e10_a080": make_combo(0.4, 0.3, w_edge=1.0, alpha=0.8),
    "la_c_p035_g03_e05_a040": make_combo(0.35, 0.3, alpha=0.4),
    "la_c_p040_g00_e05_a040": make_combo(0.4, 0.0, alpha=0.4),
    "la_pm_g03": make_pmc(gamma=0.3),
    "la_pm_a040": make_pmc(gamma=0.0, alpha=0.4),
    "la_pm_g03_a040": make_pmc(gamma=0.3, alpha=0.4),
    "la_pm_g03_a040_e05": make_pmc(gamma=0.3, alpha=0.4, w_edge=0.5),
    "la_pm_g03_a020": make_pmc(gamma=0.3, alpha=0.2),
    "la_pm_g05": make_pmc(gamma=0.5),
    "la_pm_g07": make_pmc(gamma=0.7),
    "la_pm_g10": make_pmc(gamma=1.0),
    "la_pm_g05_a010": make_pmc(gamma=0.5, alpha=0.1),
    "la_pm_g05_M10": make_pmc(gamma=0.5, M=10),
    "la_pm_g05_M80": make_pmc(gamma=0.5, M=80),
}
