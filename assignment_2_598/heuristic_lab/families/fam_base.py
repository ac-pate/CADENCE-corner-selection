"""Baselines re-implemented in numpy: gray_los (r=3) and the report's gray_los_A
(adaptive radius 3,6,12,24,50 when every candidate scores 0). Ties: closer, y, x."""
import numpy as np
from families.raytools import state, ray_gain


def window_targets(c, st, r):
    W, H = st.W, st.H
    x0, x1 = max(0, c[0] - r), min(W - 1, c[0] + r)
    y0, y1 = max(0, c[1] - r), min(H - 1, c[1] + r)
    unk = st.unk[:st.S].reshape(H, W)[y0:y1 + 1, x0:x1 + 1]
    ys, xs = np.nonzero(unk)
    return (ys + y0) * W + (xs + x0)


def glos(c, st, r):
    return ray_gain(c, st, 1.0, targets=window_targets(c, st, r))


def glos_A_factory(radii=(3, 6, 12, 24, 50)):
    """max() calls key on each candidate; we need all candidates to pick the radius,
    so the radius is chosen from candidates on the first call via obs.distances keys?
    No: candidates are not in the observation. We therefore score lazily: key returns
    a tuple over ALL radii (r3, r6, ...) only used when earlier entries tie at 0.
    Lexicographic (s3, s6, s12, ...) with zeros == adaptive rule whenever s3>0 for
    some candidate the remaining entries only break ties (gray_los_A breaks ties by
    distance instead), so we gate: entries after the first nonzero radius are dropped."""
    def factory(obs):
        st = state(obs)

        def key(c):
            vals = []
            for r in radii:
                v = glos(c, st, r)
                vals.append(v)
                if v > 0:
                    break
            # pad: a candidate positive at a smaller radius dominates all that are 0 there
            vals += [0.0] * (len(radii) - len(vals))
            return tuple(vals) + (-obs.distances[c], -c[1], -c[0])
        return key
    return factory


HEURISTICS = {
    "glos_np": lambda obs: (lambda st: (lambda c: (glos(c, st, 3), -obs.distances[c], -c[1], -c[0])))(state(obs)),
    "gray_los_A": glos_A_factory(),
}
