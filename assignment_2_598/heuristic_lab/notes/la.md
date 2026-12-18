# LA family (set-cover / lookahead) - heuristic_lab/families/fam_la.py

Viewers V = observed corner-like cells (2x2 block, 3 obs free + 1 obs wall). P_c(u) = prob c sees unknown u.
rare: wt(u)=(1+cov(u))^-alpha, cov=sum_v P_v(u). look: + gamma*max_{d in top-M V} sum_u (1-P_c)wt P_d. e = visible-frontier weight.

## p^k ray model (dev steps; dev10 in brackets)
- la_rare_p050 19.24 | la_rare_p030 18.56 | la_rare_p050_a05 17.30 (rarity alone, no edge term: bad)
- la_look_p050_g05 17.38 | la_look_p030_g05 16.32 | la_look_p050_g05_e05 15.18
- la_look_p050_g03_e05 15.08 [15.37] | la_look_p050_g10_e05 15.30 | la_look_p040_g05_e05 15.00 [15.23] | la_look_p050_g05_e10 15.44
- la_rare_p050_a025_e05 15.38
- la_c_p040_g03_e05 15.24 | _end (p_end .9, tau 2: never fires) 15.24 | _end8 (p_end .8, tau 8) 17.82 | la_c_p040_g03_e03 15.56 | la_c_p035_g03_e05 15.10
- la_c_p040_g03_e05_a025 15.04 [15.17] | la_c_p040_g03_e07_a025 15.10 | la_c_p040_g05_e05_a025 14.94 | la_c_p040_g02_e06_a025 14.94
- la_c_p040_g03_e05_b05 15.18 | _b15 15.18 (near-wall target boost: no help) | M10/M80 identical to M30
- la_c_p040_g03_e05_a015 15.18 | a040 14.60 [14.66] | a050 14.72 | a065 15.06 | a080 14.66 [14.47]
- la_c_p040_g03_e03_a040 15.56 | e07_a040 14.74 [14.62] | e10_a040 15.32 | e10_a080 14.80 [14.72] | g05_a040 14.72 [14.67] | g00_a040 15.18 | p035_a040 14.90 | p050_a040 15.24
- reference rayedge_p050_w0.5: dev 15.32 [15.66]

## on fam_pm q(u) prior (pm_lr_x0.5_s+0.0: dev 12.72)
- la_pm_g03 12.72 | la_pm_g05 12.58 | la_pm_g07 12.60 | la_pm_g10 13.38 | g05_M10/M80 = g05
- la_pm_g03_a020 12.68 | la_pm_g05_a010 12.70 | la_pm_g03_a040 12.92 | la_pm_a040 12.96 (1 MemoryError run) | la_pm_g03_a040_e05 13.34
- dev10: la_pm_g05 12.52 | la_pm_g07 12.60 | la_pm_g03_a020 12.61 | la_pm_g03 12.63 | pm_lr_x0.5_s+0.0 12.64
- Takeaway: with the pm prior, rarity and edge terms hurt; lookahead gamma~0.5 gives a small (~0.1) gain.
