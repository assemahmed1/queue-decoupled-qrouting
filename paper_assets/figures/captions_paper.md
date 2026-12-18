# Unified Paper Figure Captions (`paper_assets/figures/`)

Every policy-evaluation figure below presents the complete algorithmic spectrum (`V0` through `V6`) alongside static, multipath, and tuned classical baselines.

1. **fig01_topologies**: Evaluated network topology suite: `Toy-6` (6n, 7e), `Abilene` (12n, 15e), `GEANT` (22n, 36e), and synthetic Barabasi-Albert scale-free graphs `BA-15` (15n, 36e) and `BA-30` (30n, 81e).
2. **figP1_system_architecture**: Decentralized architecture of proposed `V5` (Queue-Decoupled + Split-Horizon Q-Routing) and `V6` (Surprise-Adaptive Learning Rate & Drop Boost). Local outgoing queue delay `local_q` is observed at zero control overhead, combined with learned downstream `Q_down`, and updated via split-horizon echoes (`z != u`).
3. **figP2_cross_topology_35util**: Cross-topology delay and stability at 35% utilization (`N=20`, 95% Student-t CIs). (a) Online evaluation comparing `ECMP`, `LocalQueueECMP`, `V0`, `V4`, `V5`, and `V6`. (b) Frozen-policy stability comparing `V0`, `V1`, `V4`, `V5`, and `V6`: `V5` and `V6` eliminate frozen-mode packet drops (`0.000%` loss across all 5 topologies).
4. **figP3_unified_load_sweeps**: Mean delay (top) and packet loss (bottom) vs. offered load `{12, 16, 20, 24, 28}` on **Abilene** (`N=20`) and **GEANT** (`N=10`) across `ECMP`, `DampedWCMP`, `V0`, `V4`, `V5`, and `V6`.
5. **figP4_unified_link_failures**: Link-failure recovery across Load 16 (a–b, all 6 edges; `Toy-6 N=30`, `Abilene/GEANT N=20`) and below-saturation Load 8 (c–d, all 4 edges, `N=20`), comparing `recompute_0.0`, `ECMP`, `DampedWCMP`, `V0/V2`, `V4`, `V5`, and `V6`.
6. **figP5_gain_summary**: End-to-end delay reduction gain (`%`) of proposed `V5` and `V6` over `ECMP`, `V4`, and tuned classical baselines across all benchmark regimes.
7. **figP6_unified_tuning**: Disjoint tuning-seed comparison across all algorithmic variants `V0` through `V6` on `Toy-6` and `Abilene` (`N=5`, averaged over loads `{12, 16, 20, 24}`).
8. **figP7_replicate_variance**: Per-replicate delay distributions (`N=20`, 35% util) across `ECMP`, `V0`, `V1`, `V2`, `V3`, `V4`, `V5`, and `V6` on `GEANT`, `BA-15`, and `BA-30`, showing the collapse of tail variance in `V5` and `V6`.
9. **figP8_util_throughput**: Delivered throughput (top) and average link utilization (bottom) vs. load on **Abilene** (`N=20`) and **GEANT** (`N=10`) across `ECMP`, `DampedWCMP`, `V0`, `V4`, `V5`, and `V6`.
10. **figP9_overhead**: Routing state memory (`KB`, panel a) and CPython per-packet lookup latency (`µs`, panel b) across all 5 topologies for `Dijkstra`, `ECMP`, `V0–V4 (tabular)`, and `V5/V6 (queue-decoupled)`.
