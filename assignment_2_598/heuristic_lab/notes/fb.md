# fb_ (frontier / visibility refinements) — notes

score(c) = ray_gain(c, p) + w * sum over visible frontier f of weight(f); keys end (-dist,-y,-x).
novelty(f) = 1 - max_a |cos(angle between ray c->f and ray a->f)| over existing agents a.

Dev steps (50 inst; rayedge_p050_w0.5 = 15.32, gray_los_A = 16.58):
- fb_fall_p050_w0.5 (rayedge + optimistic p=1 tie-break when gain==0): 15.32, identical (never triggers)
- fb_nb_* (frontier weighted by 1+a*(#unknown 8-nbrs-1)): best a0.2 p0.4 15.42; a>=0.5 worse (15.6-16.2)
- fb_seg_p050_w0.5_s5 (+5 per 8-connected visible-frontier segment): 17.38, bad
- fb_nov p0.5 w0.5 b0.5: 15.54; b0 (pure novelty) w1: 16.10; base matters
- fb_nov p0.4 w0.5 b0.5: 15.34; p0.3/0.35: 15.10/15.16
- fb_nov: raising w is the main lever: p0.5 w1 14.88, w1.5 14.26, w2 13.92, w3 14.00, w5 13.98
- fb_nov p0.4: w1 14.46, w1.5 14.10, w2 14.10, w3 13.86
- fb_n2 (nov^gamma): g0.5 13.88, g2 13.84 (b0.5 w3 p0.4) — shape barely matters
- fb_n2 + nb a0.2: 14.04 (no help); w20 (frontier-only, ray just tie-break): 14.72
- fb_n2 base sweep p0.4: w3 b0.3 13.60, w3 b0.2 13.68, w4 b0.2 13.56, w5 b0.3 13.56; p0.5 w3 b0.3 13.74
- fb_n2 p0.4 w4 b0.25: 13.46; p0.45 w4 b0.25 13.42 (best dev); p0.35 13.46; w4 b0.3 13.46; w6 b0.25 13.48
- fb_n3 (novelty only vs agents that SEE f, unseen f -> e): w4 b0.2 13.64, e0.5 13.56 — no gain over n2
- dev10: fb_n2_p040_w4_b0.2 13.58, fb_n2_p040_w5_b0.3 13.61, fb_n2_p040_w3_b0.3 13.71, fb_nov_p040_w3_b0.5 13.87,
  fb_nov_p050_w2_b0.5 14.05; fb_n2_p040_w4_b0.25 dev10 hit MemoryError on 6/100 runs (shared-machine RAM), 13.78 on 94 (incomplete)

On top of fam_pm gain (coordinator: adjacent-unknown is certainly free):
- fb_pmlr_w{0.5,1,2,4}_b0.25 (pm_lr_x0.5_s+0.0 gain + w*novelty frontier): 12.74/12.86/13.10/13.12 vs pm_lr alone 12.72 -> no help, worse as w grows
- fb_pmadj30_w2_b0.25: 12.82 vs pm_adj_q30 alone 13.08 -> helps the constant-q model, but not the better lr model
Conclusion: novelty-weighted frontier mostly compensated for a poor unknown model; once q is good (pm_lr) it adds nothing.
