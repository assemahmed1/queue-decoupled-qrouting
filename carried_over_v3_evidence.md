# Carried-Over v3 Evidence (V0 Only)

This document preserves and specifies the verified v3 baseline evidence (Toy-6 load sweep, hyperparameter sensitivity, convergence curves, and computational overhead) retained in the main tree for RQ1, RQ3, and training cost analysis.

## Re-Verified Evidence & Training Schedules

Every value below is verified against the actual simulation scripts (`exp_load.py`, `exp_hyperparams.py`, `exp_convergence.py`, `exp_overhead.py`), the configuration parameters in `config/seeds.yaml`, and the raw output CSVs in `results/`.

| Evidence Set | Script & Result File | Topology | Evaluated Policies / Variant | Training Schedule & Parameters | Evaluation Protocol | Citations (Code & Data) |
|---|---|---|---|---|---|---|
| **Toy-6 Load Sweep** | `exp_load.py`<br>`results/load_raw.csv`<br>(1,440 rows) | Toy-6 (6 nodes, 7 links) | **V0 only**:<br>• `dijkstra`<br>• `ecmp`<br>• `dyn-dijkstra` (2s)<br>• `dyn-1s-a0.1` (1s, α=0.1)<br>• `q-online` (greedy, online)<br>• `q-frozen` (greedy, fixed) | **Standard Schedule** (no overrides):<br>• Episodes: 25<br>• Episode dur: 80.0 s<br>• α: 0.5, ε₀: 0.4<br>• ε_decay: 0.88, ε_min: 0.01<br>• drop_penalty: 1.0 | • Loads: {5, 8, 12, 16, 20, 24, 28, 32}<br>• N = 30 replicates per load/policy<br>• Eval duration: 200.0 s<br>• Eval seeds: 1000 + r | • Topology: `exp_load.py:35,57`<br>• Schedule: `config/seeds.yaml:20-26`<br>• Calls: `exp_load.py:41` (no overrides)<br>• Loads: `config/seeds.yaml:45`<br>• Rows: `results/load_raw.csv` (1,440 rows) |
| **Hyperparameter Sensitivity** | `exp_hyperparams.py`<br>`results/hyper_tune_raw.csv` (175 rows)<br>`results/hyper_test_raw.csv` (60 rows) | Toy-6 (6 nodes, 7 links) | **V0 only**:<br>• Stage 1 (Tune): 35 cells (α × ε₀)<br>• Stage 2 (Test): `best_tuned` (α=0.05, ε₀=0.5) vs `default` (α=0.5, ε₀=0.4)<br>Mode: `q-online` | **Tuning Schedule** (explicit overrides):<br>• Episodes: 15 (`T_EPIS = 15`)<br>• Episode dur: 60.0 s (`T_DUR = 60.0`)<br>• ε_decay: 0.88 (default)<br>• Load: 16 pkt/s/pair | • Stage 1: N = 5 reps/cell on disjoint tuning seeds<br>• Stage 2: N = 30 reps/config on test seeds (1000 + r)<br>• Winning cell: α=0.05, ε₀=0.5<br>• Eval duration: 100.0 s (`E_DUR = 100.0`) | • Parameters: `exp_hyperparams.py:15-18`<br>• Tuning/test calls: `exp_hyperparams.py:26,30`<br>• Winning cell: `exp_hyperparams.py:53-58`<br>• Replicates: `config/seeds.yaml:36-37`<br>• Rows: `hyper_test_raw.csv` (60 rows) |
| **Convergence Curves** | `exp_convergence.py`<br>`results/convergence_raw.csv`<br>(2,400 rows) | Toy-6 (6 nodes, 7 links) | **V0 only**:<br>• `q-online` (snapshot eval)<br>• `q-frozen` (snapshot eval)<br>• `dijkstra` (reference trace) | **Convergence Schedule**:<br>• Episodes: 40 (episodes 0..39)<br>• Episode dur: 80.0 s (default)<br>• α: 0.5 (default)<br>• ε schedule: ε₀=0.4, decay=0.88, ε_min=0.01 | • Loads: {8, 16, 20} (low, med, high; no load 24)<br>• N = 10 replicates per load<br>• Eval duration: 100.0 s per ep<br>• Total evaluations: 10 reps × 3 loads × 40 eps × 2 modes = 2,400 | • Topology: `exp_convergence.py:12,23,28`<br>• Episodes: `config/seeds.yaml:48`, `exp_convergence.py:15`<br>• Loads: `config/seeds.yaml:47`, `exp_convergence.py:14`<br>• Replicates: `config/seeds.yaml:35`<br>• Rows: `convergence_raw.csv` (2,400 rows) |
| **Computational Overhead** | `exp_overhead.py`<br>`results/overhead.csv`<br>(5 rows) | 5 Topologies:<br>• Toy-6 (6n, 7e)<br>• Abilene (12n, 15e)<br>• BA-15 (15n, 36e)<br>• GEANT (22n, 36e)<br>• BA-30 (30n, 81e) | **V0 only**:<br>• `Dijkstra`<br>• `ECMP`<br>• `Dynamic Dijkstra`<br>• `Q-Routing` | **No dynamic training simulation**:<br>Static data structure benchmarking & latency profiling across 50,000 synthetic packet lookups. | • State size: table entry count & memory (KB via deep `sys.getsizeof`)<br>• Latency: **microseconds (µs)** (`lookup_us = ns / 1000`) | • Topologies: `exp_overhead.py:36-42`<br>• Trials: `exp_overhead.py:44`<br>• µs conversion: `exp_overhead.py:95,124-126`<br>• CSV columns: `results/overhead.csv:1` (`*_lookup_us`) |

---

# Results (auto-generated from `results/summary.json`; do not edit numbers by hand)

## A. Experimental protocol

Every reported figure is the mean over **independent training replicates** (Toy-6 load sweep N=30, Abilene sweep N=20, GEANT sweep N=10, failure N=30, topologies N=20, convergence N=10) with 95% confidence intervals from Student's t (df = N-1). A replicate trains a Q-table from scratch on its own training traffic and exploration RNG (the Q-table initialisation is a deterministic hop-count heuristic, so replicates differ through traffic and exploration only) and is evaluated on its own evaluation traffic seed; Dijkstra, ECMP and the queue-aware Dijkstra see exactly the same evaluation trace (paired design). Tests: paired t-test and Wilcoxon signed-rank, Holm-Bonferroni corrected across load levels; with N=30 the smallest attainable two-sided Wilcoxon p is 1.86e-09; for Abilene (N=20) it is 1.91e-06 and for GEANT (N=10) the Wilcoxon floor is 2/2^10 = 1.95e-03 before Holm-Bonferroni correction. A difference is called a win/loss only if both corrected tests reject at 0.05 **and** the relative difference exceeds 2%; otherwise it is reported as a tie. 

**Q-Routing modes.** *Online* = the policy keeps updating Q-values while serving the evaluation traffic (greedy, ε=0); *frozen* = Q-table fixed at evaluation (greedy, ε=0). Online is the primary mode, but it means the method continues to learn on the test traffic, which the static baselines cannot do; both modes are reported everywhere.

**Metric caveat.** Delay is averaged over *delivered* packets only. When loss differs between methods, delay must be read together with loss and throughput (a method that delivers more packets under saturation can show a higher mean delay).

## B. Learning curves (Fig. 2)

| Load (pkt/s/pair) | Mode | Episode-0 delay | Final delay (last 5 ep.) | Dijkstra | Replicates settled within ±5% (never leaving band) |
|---|---|---|---|---|---|
| 8 | frozen | 0.0285 | 0.0285 ± 0.0002 | 0.0291 | 10/10 |
| 8 | online | 0.0285 | 0.0284 ± 0.0002 | 0.0291 | 10/10 |
| 16 | frozen | 0.1853 | 0.0665 ± 0.0152 | 0.0811 | 2/10 |
| 16 | online | 0.0424 | 0.0398 ± 0.0006 | 0.0811 | 7/10 |
| 20 | frozen | 0.2807 | 0.1569 ± 0.0339 | 0.2406 | 0/10 |
| 20 | online | 0.0866 | 0.0674 ± 0.0041 | 0.2406 | 2/10 |

Curves cover 40 episodes. The online policy is already close to its final delay at episode 0 (the hop-count initialisation plus online learning is enough), whereas the frozen policy needs many episodes and has large replicate-to-replicate variance at loads ≥16. Under the stated criterion most replicates at loads 16 and 20 do **not** stay inside the ±5% band, so we make no monotonic-convergence claim.

## C. Load sweep (Figs. 3-5)

| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | Dijkstra | ECMP | Queue-aware Dijkstra (2 s) | Damped Dijkstra (1 s, α=0.1) | Q-Routing online | Q-Routing frozen |
|---|---|---|--- | --- | --- | --- | --- | ---|
| 5 | 17.9% | 30.3% | 27.0 ± 0.0 | 26.7 ± 0.0 | 27.0 ± 0.0 | 26.9 ± 0.0 | 26.7 ± 0.0 | 26.8 ± 0.0 |
| 8 | 28.6% | 48.4% | 29.0 ± 0.0 | 28.3 ± 0.0 | 29.0 ± 0.0 | 28.8 ± 0.0 | 28.4 ± 0.1 | 28.4 ± 0.1 |
| 12 | 42.8% | 72.4% | 34.9 ± 0.1 | 31.8 ± 0.1 | 42.4 ± 1.5 | 33.9 ± 0.1 | 31.7 ± 0.2 | 33.3 ± 2.2 |
| 16 | 57.1% | 96.3% | 80.0 ± 2.4 | 40.5 ± 0.2 | 372.6 ± 3.4 | 53.6 ± 0.5 | 39.5 ± 1.1 | 65.8 ± 21.0 |
| 20 | 66.0% | 100.0% | 243.4 ± 1.8 | 154.6 ± 4.0 | 511.9 ± 2.9 | 134.8 ± 2.4 | 65.2 ± 6.1 | 207.6 ± 42.0 |
| 24 | 72.3% | 100.0% | 362.7 ± 2.5 | 276.0 ± 1.7 | 542.0 ± 4.6 | 268.8 ± 1.8 | 176.0 ± 9.0 | 334.5 ± 35.3 |
| 28 | 77.2% | 100.0% | 420.2 ± 2.9 | 380.5 ± 2.5 | 533.8 ± 3.8 | 415.7 ± 3.0 | 488.4 ± 4.2 | 457.3 ± 23.5 |
| 32 | 81.8% | 100.0% | 421.4 ± 4.2 | 431.7 ± 1.6 | 550.2 ± 1.7 | 530.5 ± 2.8 | 512.9 ± 2.4 | 501.3 ± 21.6 |

*Mean end-to-end delay in ms ± 95% CI.*

| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | Dijkstra | ECMP | Queue-aware Dijkstra (2 s) | Damped Dijkstra (1 s, α=0.1) | Q-Routing online | Q-Routing frozen |
|---|---|---|--- | --- | --- | --- | --- | ---|
| 5 | 17.9% | 30.3% | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| 8 | 28.6% | 48.4% | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| 12 | 42.8% | 72.4% | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| 16 | 57.1% | 96.3% | 0.02 ± 0.01 | 0.00 ± 0.00 | 5.93 ± 0.13 | 0.00 ± 0.00 | 0.00 ± 0.00 | 1.41 ± 1.72 |
| 20 | 66.0% | 100.0% | 6.59 ± 0.06 | 0.44 ± 0.05 | 15.23 ± 0.16 | 0.18 ± 0.02 | 0.02 ± 0.01 | 9.17 ± 3.14 |
| 24 | 72.3% | 100.0% | 13.88 ± 0.09 | 7.64 ± 0.08 | 20.68 ± 0.33 | 2.15 ± 0.08 | 0.26 ± 0.06 | 14.31 ± 2.81 |
| 28 | 77.2% | 100.0% | 20.53 ± 0.16 | 14.89 ± 0.08 | 24.22 ± 0.41 | 9.57 ± 0.08 | 8.42 ± 0.11 | 19.88 ± 2.41 |
| 32 | 81.8% | 100.0% | 25.94 ± 0.17 | 21.46 ± 0.11 | 28.49 ± 0.32 | 18.13 ± 0.08 | 17.21 ± 0.09 | 25.68 ± 1.82 |

*Packet loss in % ± 95% CI.*

**Where Q-Routing (online) wins, ties, loses (delay, Holm-corrected, >2% effect):**

- vs. static Dijkstra: lower delay at loads [8, 12, 16, 20, 24]; tie at [5]; higher delay at [28, 32].
- vs. ECMP: lower delay at loads [20, 24]; tie at [5, 8, 12, 16]; higher delay at [28, 32].
- vs. best damped adaptive baseline (dyn-1s-a0.1): lower delay at loads [12, 16, 20, 24, 32]; tie at [5, 8]; higher delay at [28].

At load 16: Dijkstra 80.0 ms, ECMP 40.5 ms, Q-online 39.5 ms; Q-online is 2.03x faster than Dijkstra (paired d_z = 5.3) but statistically indistinguishable from ECMP (Holm-corrected p_t = 0.333). The advantage over Dijkstra at moderate load is therefore largely multipath load balancing, which a non-learning baseline also provides.

At load 20: Q-online 65.2 ms vs. ECMP 154.6 ms and Dijkstra 243.4 ms; loss 0.02% vs. 0.44% and 6.59%.

At saturation (load 28): Q-online delay 488.4 ms vs. Dijkstra 420.2 ms (higher), but loss 8.4% vs. 20.5% and throughput 767 vs. 666 pkt/s: Q-online delivers more packets, but delay is measured on delivered packets only; whether Dijkstra's lower delivered delay at saturation reflects a survivorship bias (packets that would endure high queue delays being dropped rather than delivered) is an untested hypothesis.

At saturation (load 32): Q-online delay 512.9 ms vs. Dijkstra 421.4 ms (higher), but loss 17.2% vs. 25.9% and throughput 792 vs. 709 pkt/s: Q-online delivers more packets, but delay is measured on delivered packets only; whether Dijkstra's lower delivered delay at saturation reflects a survivorship bias (packets that would endure high queue delays being dropped rather than delivered) is an untested hypothesis.

The queue-aware Dijkstra baseline (re-weighting every 2 s from instantaneous queue lengths) performs **worse** than static Dijkstra at loads ≥12 (e.g. 372.6 ms at load 16). One possible explanation consistent with this observation is synchronised switching of all flows to the currently emptiest links; this is a property of this particular implementation (single 2 s period, no damping) and was not formally tested. It is not evidence about all adaptive shortest-path schemes.

To give the strongest reasonable non-learning adaptive baseline a fair chance, a grid over interval {1, 2, 5, 10} s and smoothing factor α {0.1, 0.3, 0.5} was tuned on tuning seeds (disjoint from evaluation seeds); dyn-1s-a0.1 achieved the lowest delay on tuning seeds and was evaluated on the official evaluation seeds. At load 16 it achieves 53.6 ms vs. static Dijkstra 80.0 ms.

The frozen policy has a large replicate-to-replicate spread (load 16: 65.8 ± 21.0 ms). Per-replicate variance is high, so results based on a single frozen Q-table draw may not be representative of average frozen-policy performance.

Sanity checks over all 1200 load-sweep runs: max packets in flight at end of run = 507 (generated = delivered + dropped + in-flight holds by construction); TTL drops of Q-online = 0; loop events Q-online = 53969 vs. frozen = 537108.


### C.1 Load sweep on Abilene (real SNDlib, 12 nodes, 15 links, N=20)

| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | Dijkstra | ECMP | Queue-aware Dijkstra (2 s) | Damped Dijkstra (1 s, α=0.1) | Q-Routing online | Q-Routing frozen |
|---|---|---|--- | --- | --- | --- | --- | ---|
| 8 | 28.6% | 54.5% | 42.8 ± 0.0 | 43.0 ± 0.0 | 44.3 ± 0.4 | 43.5 ± 0.1 | 44.0 ± 0.2 | 44.8 ± 2.3 |
| 12 | 42.8% | 81.9% | 51.5 ± 0.1 | 53.2 ± 0.2 | 402.7 ± 16.9 | 62.6 ± 0.8 | 58.4 ± 2.5 | 88.2 ± 22.2 |
| 16 | 56.3% | 100.0% | 186.6 ± 1.7 | 207.5 ± 2.7 | 562.3 ± 3.2 | 201.6 ± 1.5 | 132.1 ± 5.7 | 227.3 ± 26.3 |
| 20 | 66.1% | 100.0% | 355.8 ± 3.2 | 300.4 ± 1.8 | 606.4 ± 3.0 | 380.9 ± 3.2 | 403.6 ± 5.2 | 376.9 ± 30.9 |
| 24 | 72.0% | 100.0% | 535.6 ± 2.5 | 493.9 ± 6.8 | 628.5 ± 1.7 | 478.7 ± 2.5 | 505.9 ± 6.4 | 539.7 ± 16.8 |
| 28 | 75.8% | 100.0% | 597.2 ± 3.2 | 569.2 ± 3.7 | 661.2 ± 2.7 | 544.5 ± 2.4 | 568.2 ± 3.9 | 603.0 ± 22.5 |
| 32 | 78.8% | 100.0% | 598.9 ± 4.8 | 609.0 ± 4.2 | 684.0 ± 1.9 | 586.7 ± 4.4 | 598.5 ± 4.6 | 641.1 ± 28.8 |

*Mean end-to-end delay in ms ± 95% CI.*

| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | Dijkstra | ECMP | Queue-aware Dijkstra (2 s) | Damped Dijkstra (1 s, α=0.1) | Q-Routing online | Q-Routing frozen |
|---|---|---|--- | --- | --- | --- | --- | ---|
| 8 | 28.6% | 54.5% | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.37 ± 0.78 |
| 12 | 42.8% | 81.9% | 0.00 ± 0.00 | 0.00 ± 0.00 | 7.70 ± 0.32 | 0.00 ± 0.00 | 0.00 ± 0.00 | 5.63 ± 4.49 |
| 16 | 56.3% | 100.0% | 1.89 ± 0.05 | 2.62 ± 0.06 | 21.19 ± 0.12 | 1.44 ± 0.05 | 0.20 ± 0.20 | 17.90 ± 8.41 |
| 20 | 66.1% | 100.0% | 8.86 ± 0.07 | 9.63 ± 0.07 | 28.24 ± 0.17 | 9.10 ± 0.06 | 7.97 ± 0.07 | 19.73 ± 3.05 |
| 24 | 72.0% | 100.0% | 18.11 ± 0.09 | 17.76 ± 0.08 | 35.07 ± 0.07 | 18.18 ± 0.10 | 16.82 ± 0.18 | 28.46 ± 3.28 |
| 28 | 75.8% | 100.0% | 26.25 ± 0.08 | 25.60 ± 0.10 | 40.54 ± 0.10 | 25.70 ± 0.09 | 24.40 ± 0.15 | 31.64 ± 2.36 |
| 32 | 78.8% | 100.0% | 32.75 ± 0.07 | 32.02 ± 0.11 | 44.59 ± 0.09 | 32.12 ± 0.10 | 30.78 ± 0.14 | 35.46 ± 1.97 |

*Packet loss in % ± 95% CI.*

**Where Q-Routing (online) wins, ties, loses on Abilene (delay, Holm-corrected, >2% effect):**

- vs. static Dijkstra: lower delay at loads [16, 24, 28]; tie at [32]; higher delay at [8, 12, 20].
- vs. ECMP: lower delay at loads [16]; tie at [28, 32]; higher delay at [8, 12, 20, 24].
- vs. best damped adaptive baseline (dyn-1s-a0.1): lower delay at loads [12, 16]; tie at [8]; higher delay at [20, 24, 28, 32].

### C.2 Load sweep on GEANT (real SNDlib, 22 nodes, 36 links, N=10)

| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | Dijkstra | ECMP | Queue-aware Dijkstra (2 s) | Damped Dijkstra (1 s, α=0.1) | Q-Routing online | Q-Routing frozen |
|---|---|---|--- | --- | --- | --- | --- | ---|
| 8 | 28.6% | 91.5% | 52.4 ± 0.7 | 45.7 ± 0.1 | 56.1 ± 1.2 | 44.9 ± 0.1 | 46.0 ± 0.5 | 48.0 ± 4.2 |
| 12 | 41.5% | 100.0% | 186.4 ± 1.8 | 125.3 ± 1.0 | 287.2 ± 14.1 | 61.1 ± 0.6 | 72.8 ± 9.7 | 73.1 ± 12.1 |
| 16 | 50.1% | 100.0% | 316.3 ± 2.4 | 223.7 ± 1.5 | 476.2 ± 4.7 | 183.0 ± 2.2 | 131.6 ± 9.8 | 240.2 ± 41.2 |
| 20 | 57.4% | 100.0% | 352.1 ± 3.2 | 250.5 ± 2.2 | 604.2 ± 9.7 | 320.6 ± 2.7 | 354.7 ± 11.6 | 432.7 ± 46.4 |
| 24 | 63.6% | 100.0% | 424.9 ± 3.8 | 333.7 ± 6.1 | 694.5 ± 17.4 | 444.7 ± 1.4 | 438.0 ± 5.9 | 545.8 ± 47.1 |
| 28 | 67.6% | 100.0% | 543.5 ± 5.7 | 442.7 ± 6.8 | 702.1 ± 22.5 | 539.7 ± 2.6 | 507.0 ± 13.6 | 609.0 ± 36.7 |
| 32 | 70.0% | 100.0% | 563.3 ± 6.1 | 533.0 ± 4.4 | 673.9 ± 7.8 | 640.2 ± 2.4 | 612.0 ± 13.2 | 649.2 ± 30.4 |

*Mean end-to-end delay in ms ± 95% CI.*

| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | Dijkstra | ECMP | Queue-aware Dijkstra (2 s) | Damped Dijkstra (1 s, α=0.1) | Q-Routing online | Q-Routing frozen |
|---|---|---|--- | --- | --- | --- | --- | ---|
| 8 | 28.6% | 91.5% | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.03 ± 0.03 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.32 ± 0.72 |
| 12 | 41.5% | 100.0% | 3.87 ± 0.06 | 1.53 ± 0.05 | 8.81 ± 1.12 | 0.02 ± 0.02 | 0.02 ± 0.04 | 1.90 ± 2.14 |
| 16 | 50.1% | 100.0% | 14.04 ± 0.06 | 7.92 ± 0.08 | 24.97 ± 0.43 | 1.58 ± 0.15 | 0.13 ± 0.11 | 12.87 ± 5.64 |
| 20 | 57.4% | 100.0% | 22.47 ± 0.11 | 14.10 ± 0.07 | 39.81 ± 0.57 | 6.16 ± 0.07 | 3.46 ± 0.19 | 17.52 ± 3.51 |
| 24 | 63.6% | 100.0% | 29.28 ± 0.12 | 19.45 ± 0.09 | 47.24 ± 1.13 | 12.64 ± 0.10 | 11.53 ± 0.21 | 25.75 ± 3.91 |
| 28 | 67.6% | 100.0% | 35.54 ± 0.20 | 25.10 ± 0.11 | 52.83 ± 0.80 | 19.98 ± 0.09 | 18.07 ± 0.18 | 28.22 ± 3.32 |
| 32 | 70.0% | 100.0% | 41.06 ± 0.20 | 30.84 ± 0.13 | 57.42 ± 0.37 | 27.08 ± 0.11 | 24.72 ± 0.19 | 31.01 ± 0.84 |

*Packet loss in % ± 95% CI.*

**Where Q-Routing (online) wins, ties, loses on GEANT (delay, Holm-corrected, >2% effect):**

- vs. static Dijkstra: lower delay at loads [8, 12, 16, 28]; tie at [20]; higher delay at [24, 32].
- vs. ECMP: lower delay at loads [12, 16]; tie at [8]; higher delay at [20, 24, 28, 32].
- vs. best damped adaptive baseline (dyn-1s-a0.1): lower delay at loads [16, 28, 32]; tie at [24]; higher delay at [8, 12, 20].
## D. Link failure at t = 100 s, load 16 (Figs. 6-7)


**Failed link 0-3** (N=30; whole-run = 0-300 s, post = after failure; delay on delivered packets)

| Policy | Pre-failure delay (ms) | Post-failure delay (ms) | Whole-run loss (%) | Post-failure loss (%) | Time to loss ≤1% (s) | Time to delay within 10% of its steady state (s) |
|---|---|---|---|---|---|---|
| static | 81.6 | 80.2 ± 1.9 | 8.875 ± 0.030 | 13.306 ± 0.044 | never (0/30) | 18.5 |
| recompute_0.0 | 81.6 | 82.6 ± 2.4 | 0.025 ± 0.009 | 0.027 ± 0.012 | 0.0 | 16.7 |
| recompute_0.1 | 81.6 | 82.6 ± 2.4 | 0.029 ± 0.009 | 0.034 ± 0.013 | 0.0 | 16.3 |
| recompute_1.0 | 81.6 | 82.5 ± 2.4 | 0.070 ± 0.009 | 0.094 ± 0.013 | 5.0 | 15.8 |
| recompute_5.0 | 81.6 | 82.5 ± 2.4 | 0.245 ± 0.011 | 0.357 ± 0.016 | 5.0 | 16.8 |
| ecmp | 40.4 | 82.3 ± 2.6 | 0.010 ± 0.004 | 0.015 ± 0.006 | 0.5 | 12.5 |
| q-online | 39.4 | 52.1 ± 0.6 | 0.006 ± 0.000 | 0.009 ± 0.001 | 0.0 | 13.7 |

**Failed link 1-2** (N=30; whole-run = 0-300 s, post = after failure; delay on delivered packets)

| Policy | Pre-failure delay (ms) | Post-failure delay (ms) | Whole-run loss (%) | Post-failure loss (%) | Time to loss ≤1% (s) | Time to delay within 10% of its steady state (s) |
|---|---|---|---|---|---|---|
| static | 81.6 | 56.3 ± 1.3 | 15.561 ± 0.035 | 23.334 ± 0.052 | never (0/30) | 14.0 |
| recompute_0.0 | 81.6 | 175.2 ± 2.0 | 3.862 ± 0.038 | 5.787 ± 0.055 | never (0/30) | 4.2 |
| recompute_0.1 | 81.6 | 175.2 ± 2.0 | 3.867 ± 0.038 | 5.795 ± 0.055 | never (0/30) | 3.5 |
| recompute_1.0 | 81.6 | 175.2 ± 1.9 | 3.919 ± 0.037 | 5.873 ± 0.054 | never (0/30) | 3.8 |
| recompute_5.0 | 81.6 | 174.4 ± 1.9 | 4.153 ± 0.037 | 6.224 ± 0.053 | never (0/30) | 2.8 |
| ecmp | 40.4 | 162.7 ± 1.8 | 1.628 ± 0.038 | 2.443 ± 0.056 | reached in only 1/30 replicates | 5.0 |
| q-online | 39.4 | 53.8 ± 1.9 | 0.006 ± 0.000 | 0.009 ± 0.001 | 0.0 | 16.8 |
- Link 0-3: post-failure delay Q-online vs recompute_0.0: -30.5 ms (Q minus reference; paired p_t=<0.001, d_z=5.1, N=30).
- Link 0-3: post-failure delay Q-online vs ecmp: -30.2 ms (Q minus reference; paired p_t=<0.001, d_z=4.5, N=30).
- Link 1-2: post-failure delay Q-online vs recompute_0.0: -121.4 ms (Q minus reference; paired p_t=<0.001, d_z=15.1, N=30).
- Link 1-2: post-failure delay Q-online vs ecmp: -108.9 ms (Q minus reference; paired p_t=<0.001, d_z=13.8, N=30).

The whole-run static-Dijkstra loss and the post-failure loss are different quantities (whole-run averages the 100 healthy seconds); both are given. Q-Routing has no failure-detection input: it learns the failure from drops, whereas the recompute baselines are told about the topology change after the stated detection delay. Q-online's pre-failure advantage over Dijkstra (static single path, high delay at this load) exists before the failure; the comparison with ECMP is the fairer reference for post-failure delay. The lower post-failure delay of static Dijkstra on link 1-2 coincides with high drop rates; this pattern is consistent with survivorship bias (where packets that would endure extreme queue delays are dropped rather than delivered), but this hypothesis was not formally tested. For link 1-2, static Dijkstra and all recompute baselines never bring loss below 1% (0/30 replicates), while ECMP reaches below 1% in only 1 of 30 replicates; only Q-online reduces loss to 0.009% across all 30 replicates (0.0 s). Failure experiments were run on Toy-6 only and must not be generalized. On link 1-2, Q-online requires ~14-17 s to settle (16.8 s mean), whereas recompute baselines settle faster (mean 2.8–4.2 s). Note that the settling metric (time to delay within 10% of steady state) is relative to each policy's own final steady state and does not measure recovery quality: the recompute baselines may settle quickly into a congested high-delay state, while Q-online may take longer to settle into a less congested alternative path. We do not claim sub-second recovery: the time-to-steady-state metric above is measured at 5 s bin resolution.

## E. Topologies (Fig. 8, Fig. 10)

N=20 independent training replicates per topology; load normalised to 35% average link utilisation. Abilene (12 nodes, 15 links) and GEANT (22 nodes, 36 links) are loaded directly from SNDlib native files; BA graphs use a fixed seed (42), so topology variability is not sampled.

| Topology | Nodes | Links | Dijkstra | ECMP | Q frozen | Q online | Q-online loss (%) | Q-online loop events |
|---|---|---|---|---|---|---|---|---|
| Abilene | 12 | 15 | 45.4 ± 0.1 | 45.9 ± 0.1 | 58.6 ± 19.3 | 47.8 ± 0.5 | 0.000 | 254 |
| BA-15 | 15 | 36 | 33.1 ± 0.0 | 31.4 ± 0.0 | 53.6 ± 10.9 | 51.1 ± 8.6 | 0.036 | 1961 |
| BA-30 | 30 | 81 | 60.9 ± 0.3 | 37.5 ± 0.0 | 74.3 ± 42.2 | 64.6 ± 14.6 | 0.136 | 5757 |
| GEANT | 22 | 36 | 100.3 ± 0.5 | 54.6 ± 0.5 | 66.7 ± 17.1 | 59.0 ± 8.0 | 0.013 | 2431 |
| Toy-6 | 6 | 7 | 31.0 ± 0.1 | 29.6 ± 0.1 | 29.8 ± 0.4 | 29.7 ± 0.1 | 0.000 | 22 |

*Mean delay in ms ± 95% CI.*

- Q-online vs. dijkstra: Abilene: Q higher (Δ=+2.4 ms, Holm p_t=<0.001); BA-15: Q higher (Δ=+18.0 ms, Holm p_t=<0.001); BA-30: tie (Δ=+3.7 ms, Holm p_t=0.598); GEANT: Q lower (Δ=-41.4 ms, Holm p_t=<0.001); Toy-6: Q lower (Δ=-1.3 ms, Holm p_t=<0.001).
- Q-online vs. ecmp: Abilene: Q higher (Δ=+1.9 ms, Holm p_t=<0.001); BA-15: Q higher (Δ=+19.7 ms, Holm p_t=<0.001); BA-30: Q higher (Δ=+27.1 ms, Holm p_t=0.003); GEANT: tie (Δ=+4.4 ms, Holm p_t=0.276); Toy-6: tie (Δ=+0.1 ms, Holm p_t=0.148).

With N=20 the Wilcoxon test floor is p=1.91e-06; topology verdicts use both the Holm-corrected paired t-test AND Wilcoxon signed-rank test (both must reject at 0.05) plus the >2% relative effect rule.

**Note on load scale consistency:** Section E evaluates topologies at a fixed target of 35% average link utilisation (target_util=0.35, yielding 3.18 pkt/s/pair on Abilene with Dijkstra delay 45.4 ms), whereas the load sweeps (Section C.1 and C.2) evaluate nominal load indices l ∈ [8..32] mapped via normalized_load(G, l/28.0). In the sweep, nominal load 8 corresponds to 8/28 = 28.57% target utilisation (rate 2.60 pkt/s/pair, Dijkstra delay 42.8 ms) and nominal load 12 corresponds to 12/28 = 42.86% target utilisation (rate 3.90 pkt/s/pair, Dijkstra delay 51.5 ms). Thus, Section E's 35% utilisation represents a higher load than sweep point 8, explaining why Dijkstra delay at 35% utilisation (45.4 ms) lies consistently between sweep load 8 (42.8 ms) and sweep load 12 (51.5 ms).


On BA-15 the frozen policy's outcome varies across training replicates (per-replicate bars in Fig. 10: some replicates are clean, others contain forwarding loops and loss). In online mode loop events are reduced but not eliminated, and Q-Routing does not beat Dijkstra or ECMP on BA-15.

## F. Hyper-parameter sensitivity (Fig. 9)

Grid over α and ε₀ at load 16, N=5 replicates per cell on tuning seeds (disjoint from evaluation seeds). Cell means range from 36.9 to 52.2 ms; the median across-replicate std of a cell is 2.4 ms, and 8 of 35 cells lie within one such std of the best, so most of the grid is not distinguishable. Best on tuning seeds: α=0.05, ε₀=0.5. Re-evaluated on 30 fresh test replicates: tuned 44.72 ± 5.02 ms vs. default (α=0.5, ε₀=0.4) 39.78 ± 0.82 ms (paired p_t = 0.062). The measured difference (tuned 44.72 ± 5.02 vs default 39.78 ± 0.82, p=0.062, not significant) indicates that hyperparameter tuning did not improve performance over default parameters. No 'sweet spot' claim is made.

## G. Overhead (simulator measurements, not hardware performance)

| Topology | Nodes | Dijkstra entries | Q entries | State ratio | Dijkstra KB | Q-table KB | Lookup Dijkstra (µs) | Lookup Q (µs) |
|---|---|---|---|---|---|---|---|---|
| Toy-6 | 6 | 36 | 70 | 1.94 | 5.21 | 9.72 | 0.0544 | 0.707 |
| Abilene | 12 | 144 | 330 | 2.29 | 19.93 | 44.28 | 0.0545 | 0.7256 |
| BA-15 | 15 | 225 | 1008 | 4.48 | 27.14 | 86.93 | 0.0549 | 0.8278 |
| GEANT | 22 | 484 | 1512 | 3.12 | 66.23 | 158.03 | 0.0546 | 0.7722 |
| BA-30 | 30 | 900 | 4698 | 5.22 | 106.27 | 405.1 | 0.0546 | 0.8547 |

Timings are CPython microbenchmarks inside the simulator; memory is a recursive `sys.getsizeof`. Tabular Q state grows with nodes × destinations × neighbours.

## H. Limitations and threats to validity

- Simulation only (SimPy, Poisson traffic, uniform 100 pkt/s links, 5 ms propagation, 50-packet buffers); no real traffic traces or packet-level TCP flow control.
- Statistics are over 30/30/20 independent training replicates (with N=30, the Wilcoxon floor is 1.86e-09; CIs are wider for high-variance conditions such as frozen policy and BA-15).
- Online mode keeps learning on the evaluation traffic; static baselines do not adapt. ECMP is the fairest non-learning reference: across all 5 evaluated topologies at 35% utilization, ECMP is better than (lower delay on Abilene, BA-15, BA-30) or statistically tied with (Toy-6, GEANT) Q-online (computed via Holm-corrected paired t-test and Wilcoxon, >2% effect); Q-Routing does not achieve a statistically significant win over ECMP on any tested topology at this utilization.
- Load sweep scope: The load sweep (loads 8..32) was conducted primarily on Toy-6, with additional sweeps on real Abilene and GEANT networks. Results on the simple Toy-6 topology (where Q-online outperforms static Dijkstra and ECMP at heavy load) do not generalize universally across larger mesh and backbone topologies.
- Damped baseline tuning scope: The damped queue-aware Dijkstra baseline was tuned via grid search on separate tuning seeds only at load 16 on Toy-6; the selected parameter configuration (interval 1 s, α=0.1) was applied across all load levels and topologies without per-load re-tuning.
- Failure evaluation scope: Link failure experiments were evaluated exclusively at load 16 on Toy-6 for two single-link failure scenarios (links 0-3 and 1-2). Failure dynamics under saturated load, multiple simultaneous failures, or on larger topologies were not evaluated.
- Topologies: Abilene (12 nodes, 15 links) and GEANT (22 nodes, 36 links) topologies use real SNDlib native networks; BA topologies use a single Barabási-Albert random graph seed (seed 42), so topological variance within graph families was not sampled.
- Delay is measured on delivered packets only; whether survivorship bias explains Dijkstra's lower delay under high loss at saturation remains an untested hypothesis. Loss excludes the few packets still in flight at the end of a run.
- Tabular Q-routing state grows with nodes × destinations × neighbours; overhead timings are simulator measurements.
- Failure detection: Q-Routing learns failures from packet drops without explicit signaling; recompute baselines are explicitly informed after a fixed detection delay.
