# Shared brief for heuristic-search subagents

Goal: corner-selection heuristic for CADENCE (teleport one agent per step to a seen
corner, unlimited-range mutual Bresenham LOS, no deallocation) that minimises
deployments to full coverage. Beat most_edge and ideally gray_los_A (report's best).

Repo: D:\Desktop\Classes\Fall_2026\COMP 598\Assignment_2\assignment_2_598 (bash: source .venv/Scripts/activate)
Read: heuristic_lab/lab.py (docstring), heuristic_lab/families/raytools.py (numpy ray cache,
State, ray_gain, visible_mask, frontier_idx), families/fam_ray.py, families/fam_base.py,
main_algo/corner_selection.py (Observation contract), common/visibility.py::Sensor.observe.

Contract: factory(observation) -> key(candidate); max(candidates, key) picks. End keys with
(-dist, -y, -x) for deterministic ties. Register in your own families/<file>.py HEURISTICS dict.

HARD RULES
- Use ONLY the Observation (observed_free, observed_walls, distances, agent_positions, width,
  height, step, deployment_point). Never open map PNGs/shelves/Sensor. Grid geometry is fine.
- Deterministic. Do not edit lab.py, raytools.py, fam_ray.py, fam_base.py, CADENCE.py,
  corner_selection.py. Only your own file(s) + notes/<prefix>.md.
- Names are cache keys: any code change -> NEW name. Use your prefix.
- Only --set dev (50 inst) or dev10 (100). NEVER --set test (held out).
- Always pass --workers 4 --only (CPU is shared with 3 other searches).
- Keep avg runtime under ~10 s/run (column sec).
- Read only the leaderboard lines lab.py prints (pipe through tail). Do not dump big outputs.

Current dev leaderboard (50 inst): rayedge_p050_w0.5 15.32, rayedge_p050_w2.0 15.48,
gray_los_A 16.58, ray_p030 16.58, ray_p050 17.30, ray_p100 22.30, most_edge 25.08, random 41.2.
Insight: probabilistic ray gain (p^unknown-cells-before) with small p ~0.3-0.5 beats
optimistic counting; adding visible-frontier term helps; zero-gain deployments matter.
