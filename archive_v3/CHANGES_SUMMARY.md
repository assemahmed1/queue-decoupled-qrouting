# CHANGES SUMMARY (read first)

## Summary of claim status updates (v3 -> final full replication)
- **Topologies (Claim 9): REVERSED / RESOLVED.** Real SNDlib native network files (`abilene.txt`: 12 nodes, 15 links; `geant.txt`: 22 nodes, 36 links) are now parsed and used. All figures and tables now use exact SNDlib networks labelled "Abilene" and "GEANT" (not approximations / "-like").
- **Topology wins for Q-Routing: WEAKER / NO WIN OVER ECMP.** With real topologies and N=20 independent training replicates, Q-online does **not** achieve a statistically significant win over ECMP on any of the 5 benchmark topologies at 35% utilization (ties on Toy-6 and GEANT; loses on Abilene, BA-15, and BA-30). Against static Dijkstra, Q-online wins on Toy-6 and GEANT, ties on BA-30, and loses on Abilene and BA-15.
- **Real-topology load sweeps (Abilene N=20, GEANT N=10): RESOLVED.** Dedicated load sweeps across normalized loads 8..32 confirm that the heavy-load Toy-6 win does not generalize unconditionally: on Abilene, ECMP achieves lower delay than Q-online at loads 8, 12, 20, and 24; on GEANT, ECMP beats Q-online at loads 20..32.
- **Adaptive baselines (Claim 7): EXPANDED with tuned Damped Dijkstra.** The original undamped queue-aware Dijkstra (2 s) suffered severe degradation (372.6 ms at load 16). A damped variant (`dyn-1s-a0.1`, EMA queue smoothing with α=0.1, recomputed every 1 s) selected via grid tuning on separate seeds achieved 53.6 ms at load 16 and 134.8 ms at load 20 on official evaluation seeds. Q-online beats this strongest adaptive baseline at loads 12, 16, 20, 24, and 32 on Toy-6; however, on Abilene and GEANT the damped queue-aware Dijkstra beats Q-online at several loads.
- **Replicate sample size (Claim 4): RESOLVED.** Full replicates executed: load sweep N=30, link failure N=30, topologies N=20, convergence N=10, hyperparameter test N=30. Wilcoxon floors: 1.86e-09 (N=30) and 1.91e-06 (N=20).
- **Load normalization scale consistency (Section E vs. Section C sweeps): RESOLVED.** Section E evaluates topologies at a fixed 35% link utilisation target (target_util=0.35, yielding 3.18 pkt/s/pair and 45.4 ms Dijkstra delay on Abilene). In the Abilene load sweep, nominal load 8 corresponds to target utilisation 8/28 = 28.57% (2.60 pkt/s/pair and 42.8 ms Dijkstra delay), and nominal load 12 corresponds to 12/28 = 42.86% (3.90 pkt/s/pair and 51.5 ms Dijkstra delay). The delay at 35% utilisation (45.4 ms) interpolates directly between load 8 (42.8 ms) and load 12 (51.5 ms), consistent with the different normalization scales across experiments.

---

## Conclusions that changed from earlier legacy studies

1. **Q-Routing no longer "loses at load 20".**
   That erroneous finding resulted from a single frozen Q-table draw. In primary online mode (ε=0) across 30 independent training replicates:
   - Load 20: Q-online achieves 65.2 ± 6.1 ms delay and 0.02% loss vs. Dijkstra's 243.4 ± 1.8 ms delay and 6.59% loss, and ECMP's 154.6 ± 4.0 ms delay and 0.44% loss.
   - Load 24: Q-online achieves 176.0 ± 9.0 ms and 0.26% loss vs. Dijkstra's 362.7 ± 2.5 ms and 13.88% loss, and ECMP's 276.0 ± 1.7 ms and 7.64% loss.
   - At saturation (loads 28, 32): Q-online delay is higher than Dijkstra (load 28: 488.4 ms vs 420.2 ms; load 32: 512.9 ms vs 421.4 ms), but loss is substantially lower (8.4% vs 20.5% at load 28; 17.2% vs 25.9% at load 32) and throughput higher (767 vs 666 pkt/s at load 28; 792 vs 709 pkt/s at load 32). This delay difference may be explained by survivorship bias (untested hypothesis) in Dijkstra's delivered packets (hypothesis: Dijkstra drops packets that would endure extreme queue delays, leaving only rapidly delivered packets in its sample).

2. **The moderate-load win over Dijkstra is multipath load balancing, not RL intelligence.**
   At load 16 and below, ECMP (non-learning equal-cost multipath) matches Q-online statistically (Holm-corrected paired t-test p = 0.333; Q-online 39.5 ± 1.1 ms vs. ECMP 40.5 ± 0.2 ms). Q-Routing's genuine adaptive advantage over ECMP emerges only at loads 20 and 24 on Toy-6 only (Q-online loses to ECMP at saturation loads 28 and 32); on Abilene it beats ECMP only at load 16 and on GEANT only at loads 12 and 16.

3. **No Q-Routing win over ECMP across topologies.**
   On the 5 benchmark topologies at 35% link utilization (N=20 replicates):
   - **Abilene (real SNDlib, 12 nodes, 15 links):** ECMP is 45.9 ± 0.1 ms, Dijkstra is 45.4 ± 0.1 ms, Q-online is 47.8 ± 0.5 ms (Q-online loses to both, Holm p < 0.001).
   - **BA-15 (15 nodes, 36 links):** ECMP is 31.4 ± 0.0 ms, Dijkstra is 33.1 ± 0.0 ms, Q-online is 51.1 ± 8.6 ms (Q-online loses to both, Holm p < 0.001). Replicate-to-replicate variability in Q-Routing is large (Fig. 10).
   - **BA-30 (30 nodes, 81 links):** ECMP is 37.5 ± 0.0 ms, Dijkstra is 60.9 ± 0.3 ms, Q-online is 64.6 ± 14.6 ms (Q-online ties Dijkstra, p = 0.598; loses to ECMP by +27.1 ms, p = 0.003).
   - **GEANT (real SNDlib, 22 nodes, 36 links):** Dijkstra is 100.3 ± 0.5 ms, ECMP is 54.6 ± 0.5 ms, Q-online is 59.0 ± 8.0 ms (Q-online beats Dijkstra by -41.4 ms, p < 0.001; ties ECMP, p = 0.276).
   - **Toy-6 (6 nodes, 7 links):** Dijkstra is 31.0 ± 0.1 ms, ECMP is 29.6 ± 0.1 ms, Q-online is 29.7 ± 0.1 ms (Q-online beats Dijkstra, p < 0.001; ties ECMP, p = 0.148).

4. **Rigorous statistical confidence intervals.**
   All statistics are computed over independent training replicates (N=30 load, N=30 failure, N=20 scalability, N=10 convergence, N=30 hyperparameter test) using Student's t critical values (df = N-1) and paired Wilcoxon signed-rank tests with Holm-Bonferroni correction. Narrow single-model CIs and unrealistic p-values (< 1e-12) from older studies have been eliminated.

5. **Learning curves and convergence.**
   In online mode, initial hop-count heuristic Q-values enable high performance from episode 0 (e.g. load 16 delay is 0.0424 s at ep 0 vs. 0.0398 s final). Frozen Q-tables exhibit erratic learning trajectories and high variance at loads ≥ 16; monotonic convergence does not occur (frozen 0/10, online 2/10 replicates settle within ±5% at load 20).

6. **Link failure recovery.**
   Under link failures at load 16 (N=30 replicates), Q-Routing has significantly lower post-failure delay than Dijkstra recomputation baselines (even with 0 s detection delay) and ECMP:
   - Failed link 0-3: Q-online post-failure delay 52.1 ± 0.6 ms vs. ECMP 82.3 ± 2.6 ms and Recompute-0s 82.6 ± 2.4 ms; post-failure loss 0.009% vs. 0.027%.
   - Failed link 1-2: Q-online post-failure delay 53.8 ± 1.9 ms vs. ECMP 162.7 ± 1.8 ms and Recompute-0s 175.2 ± 2.0 ms; post-failure loss 0.009% vs. 5.79% (Recompute) and 2.44% (ECMP).
   - Recompute baselines fail to bring loss below 1% on link 1-2, consistent with bottleneck congestion on shortest alternate paths (not tested); consistent with Q-Routing routing around congestion (mechanism not tested).
   - Steady-state settling takes ~13.7 s (link 0-3) and ~16.8 s (link 1-2) measured at 5 s bin resolution.

7. **Damped queue-aware Dijkstra vs. Q-Routing.**
   Undamped queue-aware Dijkstra (2 s period) degradation is consistent with severe route oscillation (not tested). Introducing exponential queue smoothing (`dyn-1s-a0.1`) stabilizes routing and reduces load 16 delay from 372.6 ms to 53.6 ms. However, at load 20, Q-online (65.2 ms, 0.02% loss) outperforms damped Dijkstra (134.8 ms, 0.18% loss) by 2.07×.

8. **Hyper-parameter tuning did not improve on defaults.**
   A grid over learning rate α ∈ [0.05, 0.9] and exploration ε₀ ∈ [0.05, 0.5] on tuning seeds identified (0.05, 0.5) as the lowest delay configuration. However, 8 of 35 cells were within one standard deviation of the minimum. Evaluation on N=30 fresh test replicates revealed no statistically significant advantage over default parameters (tuned: 44.72 ± 5.02 ms vs. default: 39.78 ± 0.82 ms, paired t-test p = 0.062).
