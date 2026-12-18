"""Family A (lead): expected-gain ray casting.

score(c) = sum over unknown cells u of p^(unknown cells between c and u),
0 if an OBSERVED wall is on the mutual Bresenham line. Ties: closer, y, x.
"""
from families.raytools import ray_gain, state, frontier_idx, visible_mask


def make_ray(p):
    def factory(obs):
        st = state(obs)

        def key(c):
            return (ray_gain(c, st, p), -obs.distances[c], -c[1], -c[0])
        return key
    return factory


def make_ray_edge(p, w):
    """ray gain + w * visible frontier (most_edge term)."""
    def factory(obs):
        st = state(obs)
        fr = frontier_idx(st)

        def key(c):
            vf = int(visible_mask(c, st, fr).sum()) if fr.size else 0
            return (ray_gain(c, st, p) + w * vf, -obs.distances[c], -c[1], -c[0])
        return key
    return factory


def me_np(obs):
    """numpy re-implementation of most_edge (sanity check: should equal most_edge)."""
    st = state(obs)
    fr = frontier_idx(st)

    def key(c):
        return (int(visible_mask(c, st, fr).sum()) if fr.size else 0, -obs.distances[c], -c[1], -c[0])
    return key


HEURISTICS = {"me_np": me_np}
for p in (0.3, 0.5, 0.65, 0.8, 0.9, 0.95, 1.0):
    HEURISTICS[f"ray_p{int(p * 100):03d}"] = make_ray(p)
for p in (0.5, 0.8):
    for w in (0.5, 2.0):
        HEURISTICS[f"rayedge_p{int(p * 100):03d}_w{w}"] = make_ray_edge(p, w)


# --- round 2 (lead): finer p x w grid, low p, zero-score fallback to optimistic gain
def make_ray_edge_fb(p, w, p_fb=1.0):
    """rayedge, but if the main score is ~0 for this corner fall back to optimistic
    unbounded gain (second key entry) so the zero-gain tail still moves outward."""
    def factory(obs):
        st = state(obs)
        fr = frontier_idx(st)

        def key(c):
            vf = int(visible_mask(c, st, fr).sum()) if fr.size else 0
            main = ray_gain(c, st, p) + w * vf
            return (round(main, 6), ray_gain(c, st, p_fb), -obs.distances[c], -c[1], -c[0])
        return key
    return factory


for p in (0.1, 0.2, 0.3, 0.4, 0.5):
    for w in (0.0, 0.25, 0.5, 1.0):
        n = f"re2_p{int(p * 100):03d}_w{w}"
        if p == 0.1 or w > 0 or p in (0.2, 0.4):
            HEURISTICS[n] = make_ray_edge(p, w)
for p, w in ((0.3, 0.5), (0.5, 0.5), (0.4, 0.25)):
    HEURISTICS[f"refb_p{int(p * 100):03d}_w{w}"] = make_ray_edge_fb(p, w)
