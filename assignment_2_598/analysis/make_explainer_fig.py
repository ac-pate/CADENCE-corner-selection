"""Explainer figure for the ray-frontier rule (page 1 of the report).

A hand-made toy observation is scored with the REAL functions in
main_algo/corner_selection.py (_Grid, _rays, _ray_gain, _frontier, _sees,
RF_P, RF_W). Every number and every shaded cell in the figure comes from them.

Writes  ../report/figures/v2_how_it_works.pdf|png

    python analysis/make_explainer_fig.py
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Rectangle

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from main_algo import corner_selection as cs  # noqa: E402

FIG = ROOT.parent / "report" / "figures"

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Arial", "Helvetica", "DejaVu Sans"]
plt.rcParams["mathtext.fontset"] = "dejavusans"
plt.rcParams["font.size"] = 8
plt.rcParams["pdf.fonttype"] = 42

# Toy observation.  '.' seen free   '#' seen wall   '?' unknown
#                   'o' existing agent (on seen free)   A/B/C candidate corners
TOY = """
??????????????
#######???????
.......C??????
.######???????
.....#????????
...A.#????????
.o...#????????
.....##..?????
.........?????
....B....?????
........??????
"""
SHOW = "B"          # candidate used in panels 2 and 3

C_FREE, C_WALL, C_UNK = "#f6f5f1", "#1e1e1e", "#bdbcb7"
C_AGENT = "#e07b00"
C_W = {1.0: "#1f4e9c", 0.3: "#5f8fd0", 0.09: "#a9c3e8"}   # ray weights
C_FR_SEEN = "#118a5e"                                      # frontier cells
C_STOP = "#d8392b"
INK, MUTED = "#0b0b0b", "#52514e"


def parse(txt):
    rows = [r for r in txt.strip().splitlines()]
    H, W = len(rows), len(rows[0])
    free, walls, cands, agents = set(), set(), {}, []
    for y, r in enumerate(rows):
        assert len(r) == W
        for x, ch in enumerate(r):
            if ch in ".o" or ch.isalpha() and ch.isupper():
                free.add((x, y))
            if ch == "#":
                walls.add((x, y))
            if ch == "o":
                agents.append((x, y))
            elif ch.isupper():
                cands[ch] = (x, y)
    obs = SimpleNamespace(width=W, height=H, observed_free=free, observed_walls=walls,
                          distances={c: 0 for c in cands.values()})
    return obs, cands, agents


def cell_weights(c, g):
    """Per-unknown-cell term of _ray_gain(c, g, RF_P): 0 if a seen wall is on the
    mutual line, else RF_P ** (#unknown cells on the forward line before u)."""
    R, Lf = cs._rays(c, g.W, g.H)
    w = np.full(g.S, np.nan)
    for u in np.flatnonzero(g.unk[:g.S]):
        sub = R[u]
        w[u] = 0.0 if g.wall[sub].any() else cs.RF_P ** int(g.unk[sub[:Lf]].sum())
    return w


def first_wall(c, u, g):
    """First seen wall on the forward line from c to u (flat index) or None."""
    R, Lf = cs._rays(c, g.W, g.H)
    for v in R[u][:Lf]:
        if v < g.S and g.wall[v]:
            return int(v)
    return None


def xy(i, W):
    return i % W, i // W


def draw_map(ax, g, cands, agents, fill=None, sel=None):
    W, H = g.W, g.H
    for i in range(g.S):
        x, y = xy(i, W)
        col = C_WALL if g.wall[i] else C_FREE if g.free[i] else C_UNK
        if fill and i in fill:
            col = fill[i]
        ax.add_patch(Rectangle((x - .5, y - .5), 1, 1, fc=col, ec="white", lw=0.35, zorder=1))
    for (x, y) in agents:
        ax.add_patch(Circle((x, y), 0.36, fc=C_AGENT, ec=INK, lw=0.6, zorder=6))
    for k, (x, y) in cands.items():
        hi = k == sel
        ax.add_patch(Circle((x, y), 0.52, fc="white", ec=INK, lw=1.4 if hi else 0.7, zorder=6))
        ax.text(x, y + 0.04, k, ha="center", va="center", fontsize=7, fontweight="bold",
                color=INK, zorder=7)
    ax.set_xlim(-.5, W - .5)
    ax.set_ylim(H - .5, -.5)
    ax.set_aspect("equal")
    ax.axis("off")


def main():
    obs, cands, agents = parse(TOY)
    g = cs._Grid(obs)
    W = g.W
    fr = cs._frontier(g)
    key = cs.ray_frontier_key(obs)

    scores = {}
    for k, c in cands.items():
        ray = cs._ray_gain(c, g, cs.RF_P)
        vf = int(cs._sees(c, g, fr).sum()) if fr.size else 0
        w = cell_weights(c, g)
        assert abs(np.nansum(w) - ray) < 1e-9          # per-cell terms add up to the real sum
        assert abs(key(c)[0] - (ray + cs.RF_W * vf)) < 1e-9
        scores[k] = (ray, vf, ray + cs.RF_W * vf)
    best = max(cands, key=lambda k: key(cands[k]))
    for k, (r, f, s) in sorted(scores.items()):
        print(f"{k} {cands[k]}: ray {r:.2f} + frontier {f} = {s:.2f}{'  <- picked' if k == best else ''}")

    c = cands[SHOW]
    w = cell_weights(c, g)
    seen_fr = fr[cs._sees(c, g, fr)]

    # ---- layout (all sizes in inches) ---------------------------------------
    FW = 7.1
    PAD = 0.02                         # savefig pad; content + 2*PAD = FW
    MW = 2.165                         # map width
    MH = MW * g.H / g.W                # map height (square cells)
    GAP = (FW - 2 * PAD - 3 * MW) / 2
    TITLE_H = 0.19                     # room for the panel title
    ROW = 0.138                        # legend line pitch
    NROW = 5
    LEG_TOP = 0.035                    # gap between map and first legend line
    LEG_H = LEG_TOP + (NROW - 0.5) * ROW + 0.02
    FH = TITLE_H + MH + LEG_H
    fig = plt.figure(figsize=(FW, FH))
    lefts = [i * (MW + GAP) for i in range(3)]
    axs = [fig.add_axes([l / FW, LEG_H / FH, MW / FW, MH / FH]) for l in lefts]
    titles = ["1. What the team knows", "2. Rays into the unknown (a guess)",
              "3. Frontier it can see (certain)"]
    for ax, t in zip(axs, titles):
        ax.set_title(t, fontsize=8, fontweight="bold", loc="left", pad=3, color=INK)

    # legend axes under each map, data units = inches, y grows downward
    legs = []
    for l in lefts:
        la = fig.add_axes([l / FW, 0, MW / FW, LEG_H / FH])
        la.set_xlim(0, MW)
        la.set_ylim(LEG_H, 0)
        la.axis("off")
        legs.append(la)

    def yrow(j):
        return LEG_TOP + (j + 0.5) * ROW

    SQ = 0.085                         # legend square side (inches)
    X0 = 0.02                          # shared left edge of every legend
    PC = X0 + SQ / 2                   # centre of the symbol column
    TX = X0 + SQ + 0.05                # text column

    def sq(la, xc, j, col):
        la.add_patch(Rectangle((xc - SQ / 2, yrow(j) - SQ / 2), SQ, SQ,
                               fc=col, ec=MUTED, lw=0.5, zorder=2))

    def mark(la, xc, j, **kw):
        la.plot([xc], [yrow(j)], ls="none", zorder=3, clip_on=False, **kw)

    def txt(la, x0, j, s, **kw):
        kw.setdefault("fontsize", 7)
        return la.text(x0, yrow(j), s, va="center_baseline", color=kw.pop("color", INK),
                       **kw)

    # ---- panel 1 ----------------------------------------------------------
    draw_map(axs[0], g, cands, agents)
    la = legs[0]
    for j, (col, lab) in enumerate([(C_FREE, "seen free"), (C_WALL, "seen wall"),
                                    (C_UNK, "unknown")]):
        sq(la, PC, j, col)
        txt(la, TX, j, lab)
    mark(la, PC, 3, marker="o", ms=5, mfc=C_AGENT, mec=INK, mew=0.6)
    txt(la, TX, 3, "existing agent")
    mark(la, PC, 4, marker="o", ms=7, mfc="white", mec=INK, mew=0.7)
    t = txt(la, TX, 4, "candidate corner")
    la.annotate(" (the next agent's options)", xy=(1, 0), xycoords=t, va="bottom",
                fontsize=7, color=MUTED)

    # ---- panel 2: ray weights for candidate SHOW ---------------------------
    fill = {}
    for u in np.flatnonzero(g.unk[:g.S]):
        for lvl in (1.0, 0.3, 0.09):
            if abs(w[u] - lvl) < 1e-9:
                fill[int(u)] = C_W[lvl]
    draw_map(axs[1], g, cands, agents, fill=fill, sel=SHOW)
    ax = axs[1]
    # ray 1: straight along the candidate's row; weights printed in the first cells
    row = sorted(i for i in np.flatnonzero(g.unk[:g.S]) if i // W == c[1])
    ax.annotate("", xy=(xy(row[0], W)[0] - 0.45, c[1]), xytext=c, zorder=4,
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.8, shrinkA=6, shrinkB=0,
                                mutation_scale=7))
    for u in row[:3]:
        x, y = xy(u, W)
        lvl = round(w[u], 2)
        ax.text(x, y, {1.0: "1", 0.3: ".3", 0.09: ".09"}[lvl], ha="center",
                va="center_baseline", fontsize=7,
                fontweight="bold" if lvl > 0.1 else "normal",
                color="white" if lvl == 1.0 else INK, zorder=8)
    # ray 2: stopped by a seen wall
    blocked = [int(u) for u in np.flatnonzero(g.unk[:g.S]) if w[u] == 0.0]
    tgt = min(blocked, key=lambda u: (abs(xy(u, W)[0] - 7) + abs(xy(u, W)[1] - 4)))
    wx, wy = xy(first_wall(c, tgt, g), W)
    ax.plot([c[0], wx], [c[1], wy], color=INK, lw=0.8, zorder=4)
    ax.plot([wx, xy(tgt, W)[0]], [wy, xy(tgt, W)[1]], color=INK, lw=0.7, ls=(0, (1.2, 1.6)), zorder=4)
    ax.plot([wx], [wy], marker="x", ms=6, mew=1.6, color=C_STOP, zorder=5)
    la = legs[1]
    txt(la, X0, 0, "weight of an unknown cell along a ray:")
    for xc, lvl, lab in [(PC, 1.0, "1"), (PC + 0.33, 0.3, "0.3"), (PC + 0.76, 0.09, "0.09")]:
        sq(la, xc, 1, C_W[lvl])
        txt(la, xc - PC + TX, 1, lab)
    mark(la, PC, 2, marker="x", ms=5, mew=1.4, color=C_STOP)
    txt(la, TX, 2, "seen wall: cells behind it count 0")
    txt(la, X0, 3, "each unknown cell crossed may be a wall,", color=MUTED)
    txt(la, X0, 4, "so it multiplies the weight by 0.3", color=MUTED)

    # ---- panel 3: visible frontier + score readout -------------------------
    draw_map(axs[2], g, cands, agents, fill={int(i): C_FR_SEEN for i in seen_fr}, sel=SHOW)
    ax = axs[2]
    for i in seen_fr:
        x, y = xy(int(i), W)
        if (x, y) != c:
            ax.plot([c[0], x], [c[1], y], color=C_FR_SEEN, lw=0.6, zorder=3)
    la = legs[2]
    sq(la, PC, 0, C_FR_SEEN)
    txt(la, TX, 0, f"frontier cell visible from {SHOW}")
    xr, xp, xf, xe, xs = X0 + 0.40, X0 + 0.62, X0 + 0.86, X0 + 1.10, X0 + 1.50
    txt(la, xr, 1, "rays", ha="center", style="italic", color=MUTED)
    txt(la, xf, 1, "frontier", ha="center", style="italic", color=MUTED)
    txt(la, xs, 1, "score", ha="right", style="italic", color=MUTED)
    for j, k in enumerate(sorted(cands)):
        r, f, s_ = scores[k]
        jj, wt = 2 + j, ("bold" if k == best else "normal")
        txt(la, PC, jj, k, ha="center", fontweight="bold")
        txt(la, xr, jj, f"{r:.1f}", ha="center", fontweight=wt)
        txt(la, xp, jj, "+", ha="center", fontweight=wt)
        txt(la, xf, jj, f"{f}", ha="center", fontweight=wt)
        txt(la, xe, jj, "=", ha="center", fontweight=wt)
        txt(la, xs, jj, f"{s_:.1f}", ha="right", fontweight=wt)
        if k == best:
            mark(la, xs + 0.11, jj, marker="*", ms=8, mfc=C_AGENT, mec=INK, mew=0.5)

    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"v2_how_it_works.{ext}", dpi=300, bbox_inches="tight",
                    pad_inches=PAD)
    print(f"figure size {FW:.2f} x {FH:.2f} in (before tight crop)")
    plt.close(fig)


if __name__ == "__main__":
    main()
