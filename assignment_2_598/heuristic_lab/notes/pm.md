# pm_ family: occupancy prior q(u) (fam_pm.py)
Key fact: sensor reports every blocked 4-neighbour of a seen cell, so unknown cells 4-adjacent to observed free are CERTAINLY free (q=1).
gain(c) = sum_u q(u) * prod_{unknown v on fwd ray before u} q(v); 0 if observed wall on mutual line. Border cells q=0.
Fit data (dev maps 0-9 only, 3 seeds, rayedge trajectory): P(free|dist from free) d1=1.0 d2=.56 d3=.39 d4=.29 d5=.23 d6=.19 d7=.17 far=.08;
  wall-line extension k=1..8: .01-.07; free-line (corridor) extension k=2..8: .81->.42.
## dev (50 inst) steps
pm_wall_a 12.88 (q0=.5, adj=1, wall-ext Lw=8 wf=.3)
pm_wall_a_w0.5 12.98
pm_adj_q30 13.08 (adj=1, const q0=.3)
pm_dist_a 13.16 (adj=1, q by dist)
pm_adj_q30_w0.5 13.38
pm_adj_q50_w0.5 13.78
pm_adj_q50 14.42
pm_wall_b 12.88 (dist-decayed q + wall-ext wf=.1)
pm_wall_c 12.78 (q0=.4, wall-ext Lw=8 wf=.1) | dev10 12.98
pm_wall_a dev10 12.97 | pm_wall_b dev10 12.97 | pm_adj_q30 dev10 13.08
pm_wall_a_mavg 12.82 (avg of fwd/bwd Bresenham log-products) | dev10 12.88
pm_wall_a_mmin 12.90
pm_wall_d 13.04 (q0=.6) ; pm_wall_e 13.02 (q0=.35 wf=.05)
pm_adj_q40 13.92 (constant q is non-monotone/noisy: q30 13.08, q40 13.92, q50 14.42)
LR = logistic q(features: dist-from-free, wall-line ext k, free-line ext k, #walls 5x5, #free 5x5), fitted on dev maps; q = sigmoid(scale*z + shift)
pm_lr_s+0.0 13.18 ; pm_lr_s-0.5 13.06 ; pm_lr_s-1.0 13.02 (dev10 12.95) ; pm_lr_s+0.5 13.08
pm_lr_s+0.0_w0.5 13.48 ; pm_lr_s-0.5_w0.5 13.16 (frontier term hurts slightly)
pm_lr_s-1.0_mmin 13.02 ; pm_lr_x1.5_s-1.0 13.00
pm_lr_x0.7_s-0.5 12.92 (dev10 12.83) ; _mavg 12.92
pm_lr_x0.5_s-0.5 12.70 (dev10 12.69) ; pm_lr_x0.5_s+0.0 12.72 (dev10 12.64 BEST) ; pm_lr_x0.5_s-1.0 12.78 (dev10 12.88) ; pm_lr_x0.3_s-0.5 12.70 (dev10 12.71)
pm_wf_a 13.12 ; pm_wf_b 12.96 ; pm_wf_c 13.04 (hand corridor boost: no gain over lr)
Conclusion: ~all gain is from q=1 on unknown cells 4-adjacent to observed free (zero-gain steps 1.6 -> 0). Prior shape beyond that is within noise (12.6-13.0).
