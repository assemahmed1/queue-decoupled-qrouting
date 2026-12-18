# Paper Tables (Generated Programmatically from Code & CSVs)

## Table I: Benchmark Network Topologies

| Topology | Nodes | Links | Avg Degree | Avg Path Length | Diameter | 35% Util Load (pkt/s/pair) | Failure Edges Tested |
|---|---|---|---|---|---|---|---|
| Toy-6 | 6 | 7 | 2.33 | 1.67 | 3 | 9.800 | 0-3, 1-2 (L16: N=30) |
| Abilene | 12 | 15 | 2.50 | 2.50 | 5 | 3.182 | 3-6, 5-6 (L16, L8: N=20) |
| GEANT | 22 | 36 | 3.27 | 2.53 | 5 | 2.154 | 0-4, 2-12 (L16, L8: N=20) |
| BA-15 | 15 | 36 | 4.80 | 1.70 | 3 | 7.039 | --- |
| BA-30 | 30 | 81 | 5.40 | 2.04 | 4 | 3.200 | --- |

## Table II: Simulation Settings & Policy Hyperparameters

| Component / Policy | Specification / Selected Hyperparameters |
|---|---|
| Simulator & Links | SimPy discrete-event; capacity=100 pkt/s, prop=5 ms, FIFO q_limit=50, TTL=64 |
| Training Schedule | 25 episodes x 80 s, eps: 0.4->0.01 (decay 0.88), P_drop=1.0 s |
| Eval Durations & N | 35% util: 120s (N=20); Load: 200s (Ab:N=20, GE:N=10); Fail: 300s (t_fail=100s) |
| Dijkstra / ECMP | Static hop/cost shortest path; ECMP flow-hash across equal-cost next-hops |
| Damped Dijkstra | Queue-aware link cost re-computed every 1.0 s with EMA alpha_smooth=0.1 |
| LocalQueueECMP | Tuned classical: shortest-path tie-break via q_loc (tau=0.01 Ab, 0.0 Toy) |
| DampedWCMP | Tuned classical: EMA 0.5s (alpha_s=0.1), softmax tau=0.01 |
| V0--V2 (Tabular) | Original V0 (alpha=0.5), Low-alpha V1 (alpha=0.2), Visit-decay V2 (alpha>=0.05) |
| V3--V4 (Softmax Q) | V3 (alpha=0.5, tau=0.01, P_drop=0.5), V4 (tau=0.002 Ab / 0.01 Toy, visit-decay) |
| **V5 (Proposed)** | Decoupled q_loc+Q_down + Split-Horizon (tau=0.001 Ab / 0.0 Toy, P_drop=0.5) |
| **V6 (Proposed)** | V5 + Surprise-alpha (rel_err>0.25) + Drop Boost (tau=0.001, P_drop=0.5) |

## Table III: Qualitative Comparison with Related Work

| Study | Simulator / Queues | Topologies | Baselines | Link Failures | Tuned Classical? | Frozen Test? |
|---|---|---|---|---|---|---|
| Boyan & Littman (1994) | Custom / Unbounded | 6x6 grid, LATA | Shortest Path | No | No | Yes |
| Choi & Yeung (1996, PQ) | Custom / Unbounded | 6x6 grid, 15-node | Q-Routing | No | No | Partial |
| Kumar & Miikkulainen (1999) | Custom / Unbounded | 6x6 grid | Q-Routing, SP | No | No | No |
| Tekiner et al. (2004) | Custom | 6x6 grid | Shortest Path | Yes | No | No |
| Bitaillou et al. (2019) | Qualnet / Finite | 8-node, 6x6 grid | Bellman-Ford | No | No | Yes |
| Rovira-Sugranes et al. (2021) | Custom / FANET | Dynamic UAV | Q-Routing | Mobility | No | Yes |
| Alliche et al. (2022, PRISMA) | ns-3 / Finite | Abilene, GEANT | Shortest Path | Overlay | No | Yes |
| Boltres et al. (2024) | Packet-level DRL | Synthetic/Real | ECMP / SP | Yes | No | Partial |
| **This Study (V0--V6)** | **SimPy / Finite FIFO** | **Toy-6, Abilene, GEANT, BA-15/30** | **Dijkstra, ECMP, Tuned Classical** | **Load 16 & 8** | **Yes (3 variants)** | **Online & Frozen** |

## Table IV: Cross-Topology Delay (ms ± 95% CI) and Packet Loss (%) at 35% Utilization (N=20)

| Policy | Toy-6 | Abilene | GEANT | BA-15 | BA-30 |
|---|---|---|---|---|---|
| Dijkstra (static) | 30.95±0.08 | 45.42±0.07 | 100.35±0.46 (1.18%) | 33.06±0.05 | 60.86±0.28 (0.29%) |
| ECMP | 29.58±0.06 | 45.90±0.08 | 54.60±0.51 | 31.38±0.03 | 37.52±0.02 |
| Damped Dijkstra (1s, α=0.1) | 30.57±0.08 | 47.28±0.16 | 49.06±0.19 | 31.52±0.05 | 38.22±0.07 |
| LocalQueueECMP (classical) | 28.91±0.04 | 44.85±0.05 | 49.26±0.20 | 30.12±0.02 | 36.33±0.01 |
| DampedWCMP (classical) | 29.25±0.05 | 46.65±0.07 | 49.03±0.08 | 35.67±0.04 | 42.85±0.02 |
| V0 online (original) | 29.68±0.12 | 47.82±0.47 | 58.99±8.05 (0.01%) | 51.08±8.55 (0.04%) | 64.58±14.60 (0.14%) |
| V0 frozen | 29.81±0.41 | 58.63±19.34 (1.95%) | 66.66±17.12 (2.09%) | 53.58±10.88 (1.33%) | 74.32±42.17 (4.65%) |
| V1 online (low α) | 29.52±0.09 | 46.63±0.32 | 51.47±1.60 | 61.46±12.35 (0.11%) | 67.89±15.73 (0.15%) |
| V2 online (decay α) | 29.30±0.07 | 45.48±0.21 | 47.08±0.30 | 31.92±1.21 | 44.28±9.91 (0.05%) |
| V3 online (softmax) | 31.80±0.06 | 51.23±0.18 | 57.46±1.43 | 43.55±0.33 | 57.90±1.28 |
| V4 online (softmax+decay) | 31.77±0.05 | 45.38±0.21 | 46.83±0.15 | 30.63±0.15 | 38.16±2.07 (0.00%) |
| V4 frozen | 31.75±0.16 | 45.14±0.07 | 46.72±0.16 | 30.56±0.14 | 37.41±1.86 |
| **V5 online (proposed)** | 28.41±0.04 | 44.15±0.05 | 45.08±0.05 | 29.59±0.02 | 35.40±0.01 |
| **V5 frozen (proposed)** | 28.43±0.09 | 44.10±0.05 | 45.06±0.05 | 29.59±0.02 | 35.42±0.01 |
| **V6 online (proposed)** | 28.64±0.04 | 44.19±0.05 | 45.12±0.05 | 29.61±0.02 | 35.42±0.01 |
| **V6 frozen (proposed)** | 28.60±0.05 | 44.15±0.07 | 45.10±0.08 | 29.59±0.02 | 35.42±0.02 |

## Table V: Paired Statistical Significance at 35% Utilization (N=20 Matched Replicates, Δ < 0 favors Proposed)

| Topology | Proposed | vs. ECMP (Δ ms / p_t / p_w / d_z) | vs. LocalQueueECMP (Δ ms / p_t / p_w / d_z) | vs. V4 online (Δ ms / p_t / p_w / d_z) |
|---|---|---|---|---|
| Toy-6 | V5 online | -1.16 ms (p_t=<0.0001, p_w=<0.0001, d_z=-12.60) | -0.49 ms (p_t=<0.0001, p_w=<0.0001, d_z=-9.41) | -3.35 ms (p_t=<0.0001, p_w=<0.0001, d_z=-38.24) |
| Toy-6 | V6 online | -0.94 ms (p_t=<0.0001, p_w=<0.0001, d_z=-12.59) | -0.27 ms (p_t=<0.0001, p_w=<0.0001, d_z=-9.45) | -3.13 ms (p_t=<0.0001, p_w=<0.0001, d_z=-38.78) |
| Abilene | V5 online | -1.76 ms (p_t=<0.0001, p_w=<0.0001, d_z=-13.74) | -0.70 ms (p_t=<0.0001, p_w=<0.0001, d_z=-13.56) | -1.24 ms (p_t=<0.0001, p_w=<0.0001, d_z=-2.91) |
| Abilene | V6 online | -1.71 ms (p_t=<0.0001, p_w=<0.0001, d_z=-13.85) | -0.66 ms (p_t=<0.0001, p_w=<0.0001, d_z=-15.15) | -1.20 ms (p_t=<0.0001, p_w=<0.0001, d_z=-2.80) |
| GEANT | V5 online | -9.52 ms (p_t=<0.0001, p_w=<0.0001, d_z=-9.16) | -4.18 ms (p_t=<0.0001, p_w=<0.0001, d_z=-10.57) | -1.75 ms (p_t=<0.0001, p_w=<0.0001, d_z=-6.55) |
| GEANT | V6 online | -9.49 ms (p_t=<0.0001, p_w=<0.0001, d_z=-9.08) | -4.14 ms (p_t=<0.0001, p_w=<0.0001, d_z=-10.30) | -1.72 ms (p_t=<0.0001, p_w=<0.0001, d_z=-6.35) |
| BA-15 | V5 online | -1.79 ms (p_t=<0.0001, p_w=<0.0001, d_z=-44.99) | -0.54 ms (p_t=<0.0001, p_w=<0.0001, d_z=-29.93) | -1.05 ms (p_t=<0.0001, p_w=<0.0001, d_z=-3.21) |
| BA-15 | V6 online | -1.77 ms (p_t=<0.0001, p_w=<0.0001, d_z=-48.43) | -0.52 ms (p_t=<0.0001, p_w=<0.0001, d_z=-22.73) | -1.02 ms (p_t=<0.0001, p_w=<0.0001, d_z=-3.13) |
| BA-30 | V5 online | -2.12 ms (p_t=<0.0001, p_w=<0.0001, d_z=-77.53) | -0.93 ms (p_t=<0.0001, p_w=<0.0001, d_z=-42.16) | -2.75 ms (p_t=0.0118, p_w=<0.0001, d_z=-0.62) |
| BA-30 | V6 online | -2.10 ms (p_t=<0.0001, p_w=<0.0001, d_z=-60.97) | -0.91 ms (p_t=<0.0001, p_w=<0.0001, d_z=-40.29) | -2.74 ms (p_t=0.0124, p_w=<0.0001, d_z=-0.62) |

## Table VI: Abilene (N=20) & GEANT (N=10) Load Sweeps

| Topo | Load | ECMP | DampedWCMP | V0 online | V4 online | V5 online | V6 online |
|---|---|---|---|---|---|---|---|
| Abilene | 12 | 53.2 (0.00%) | 52.0 (0.00%) | 58.4 (0.00%) | 52.4 (0.00%) | 47.6 (0.00%) | 47.8 (0.00%) |
| Abilene | 16 | 207.5 (2.62%) | 104.2 (0.00%) | 132.1 (0.20%) | 178.1 (1.81%) | 78.2 (0.00%) | 77.7 (0.00%) |
| Abilene | 20 | 300.4 (9.63%) | 387.8 (7.96%) | 403.6 (7.97%) | 346.1 (11.00%) | 397.8 (7.91%) | 411.8 (7.91%) |
| Abilene | 24 | 493.9 (17.76%) | 488.0 (17.01%) | 505.9 (16.82%) | 462.1 (18.49%) | 485.7 (16.52%) | 504.4 (15.96%) |
| Abilene | 28 | 569.2 (25.60%) | 549.9 (24.66%) | 568.2 (24.40%) | 513.0 (25.80%) | 568.5 (23.78%) | 586.9 (23.35%) |
| GEANT | 12 | 125.3 (1.53%) | 54.1 (0.00%) | 72.8 (0.02%) | 68.1 (0.07%) | 48.1 (0.00%) | 48.2 (0.00%) |
| GEANT | 16 | 223.7 (7.92%) | 79.6 (0.00%) | 131.6 (0.13%) | 165.8 (2.38%) | 60.2 (0.00%) | 61.0 (0.00%) |
| GEANT | 20 | 250.5 (14.10%) | 324.3 (3.15%) | 354.7 (3.46%) | 301.3 (8.87%) | 387.1 (2.77%) | 394.4 (2.76%) |
| GEANT | 24 | 333.7 (19.45%) | 406.1 (11.71%) | 438.0 (11.53%) | 371.7 (14.99%) | 409.2 (11.34%) | 424.5 (10.93%) |
| GEANT | 28 | 442.7 (25.10%) | 448.5 (18.06%) | 507.0 (18.07%) | 456.9 (22.78%) | 421.6 (17.61%) | 468.4 (17.37%) |

## Table VII: Link Failures at Load 16 & Load 8

| Regime | Edge | Recompute 0s | ECMP | DampedWCMP | V0/V2 | V4 online | V5 online | V6 online |
|---|---|---|---|---|---|---|---|---|
| Load 16 | Toy-6 (0-3) | 82.6 (0.03%) | 82.3 (0.02%) | 47.5 (0.00%) | 52.1 (0.01%) | 51.4 (0.01%) | 43.7 (0.03%) | 44.1 (0.01%) |
| Load 16 | Toy-6 (1-2) | 175.2 (5.79%) | 162.7 (2.44%) | 51.7 (0.00%) | 53.8 (0.01%) | 54.4 (0.02%) | 48.2 (0.05%) | 48.6 (0.01%) |
| Load 16 | Abilene (3-6) | 503.6 (24.71%) | 403.2 (21.10%) | 347.8 (19.91%) | 208.9 (22.38%) | 229.9 (21.51%) | 210.0 (19.33%) | 156.1 (20.36%) |
| Load 16 | Abilene (5-6) | 309.2 (25.75%) | 277.8 (25.31%) | 264.6 (25.32%) | 253.3 (25.40%) | 251.9 (25.37%) | 217.1 (25.35%) | 190.8 (25.46%) |
| Load 16 | GEANT (0-4) | 387.6 (15.99%) | 292.7 (6.47%) | 243.3 (4.61%) | 233.2 (5.66%) | 163.3 (10.91%) | 220.4 (4.66%) | 206.5 (4.85%) |
| Load 16 | GEANT (2-12) | 347.9 (15.93%) | 214.3 (10.60%) | 102.6 (0.01%) | 163.6 (0.61%) | 182.5 (5.84%) | 69.9 (0.02%) | 70.9 (0.01%) |
| Load 8 (post-hoc) | Abilene (3-6) | 65.0 (0.000%) | 59.8 (0.000%) | 60.9 (0.000%) | 60.4 (0.039%) | --- | 59.4 (0.069%) | 59.6 (0.019%) |
| Load 8 (post-hoc) | Abilene (5-6) | 83.0 (0.002%) | 82.9 (0.002%) | 84.3 (0.002%) | 96.5 (0.166%) | --- | 80.0 (0.163%) | 83.4 (0.027%) |
| Load 8 (post-hoc) | GEANT (0-4) | 53.0 (0.000%) | 47.4 (0.000%) | 49.0 (0.000%) | 47.0 (0.010%) | --- | 46.2 (0.024%) | 46.1 (0.015%) |
| Load 8 (post-hoc) | GEANT (2-12) | 50.5 (0.000%) | 51.5 (0.000%) | 47.4 (0.000%) | 45.3 (0.010%) | --- | 44.2 (0.016%) | 44.2 (0.014%) |

## Table VIII: Overhead Across Topologies (Dijkstra, ECMP, V0-V4, V5/V6)

| Topology | Dijkstra (KB / us) | ECMP (KB / us) | V0-V4 (KB / us) | V5/V6 (KB / us) |
|---|---|---|---|---|
| Toy-6 | 5.2 / 0.068 | 4.4 / 0.236 | 9.7 / 0.713 | 18.1 / 1.631 |
| Abilene | 19.9 / 0.052 | 19.7 / 0.162 | 44.3 / 0.558 | 81.5 / 1.600 |
| BA-15 | 27.1 / 0.058 | 28.4 / 0.160 | 86.9 / 0.712 | 151.9 / 2.369 |
| GEANT | 66.2 / 0.053 | 55.1 / 0.154 | 158.0 / 0.601 | 282.3 / 1.906 |
| BA-30 | 106.3 / 0.052 | 111.6 / 0.164 | 405.1 / 0.689 | 703.9 / 2.535 |
