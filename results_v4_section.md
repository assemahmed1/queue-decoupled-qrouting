# Results for Tabular Q-Routing Algorithmic Variants (v4 Study)

This section reports empirical evaluations of algorithmic variants V0 to V4 against standard baselines (Dijkstra, ECMP, and Damped Dijkstra). All statistics are derived directly from experimental data files.

## 1. Hyperparameter Tuning on Tuning Seeds

Hyperparameters were tuned strictly on disjoint tuning seeds (traffic base 20000, RNG base 6000, eval base 100) across loads {12, 16, 20, 24} (N=5 replicates per cell). The winning configuration per variant was selected by minimizing average delay across loads, with loss as tie-breaker.

| Topology | Variant | Selected Configuration | Tuning Avg Delay (ms) | Tuning Loss (%) |
|---|---|---|---|---|
| Toy | V0 | `V0` (α=0.5, decay=False, softmax=False, τ=0.0, dp=1.0) | 86.23 | 0.14% |
| Toy | V1 | `V1_a0.2` (α=0.2, decay=False, softmax=False, τ=0.0, dp=1.0) | 88.87 | 0.26% |
| Toy | V2 | `V2_decay` (α=0.5, decay=True, softmax=False, τ=0.0, dp=1.0) | 89.40 | 0.41% |
| Toy | V3 | `V3_t0.01` (α=0.5, decay=False, softmax=True, τ=0.01, dp=1.0) | 68.20 | 0.02% |
| Toy | V4 | `V4_toy_t0.01` (α=0.2, decay=False, softmax=True, τ=0.01, dp=1.0) | 73.04 | 0.23% |
| **Toy Best** | **Overall** | **`V3_t0.01`** | **68.20** | **0.02%** |
| Abilene | V0 | `V0` (α=0.5, decay=False, softmax=False, τ=0.0, dp=1.0) | 278.26 | 6.24% |
| Abilene | V1 | `V1_a0.2` (α=0.2, decay=False, softmax=False, τ=0.0, dp=1.0) | 272.60 | 6.35% |
| Abilene | V2 | `V2_decay` (α=0.5, decay=True, softmax=False, τ=0.0, dp=1.0) | 264.79 | 6.32% |
| Abilene | V3 | `V3_t0.01_dp0.5` (α=0.5, decay=False, softmax=True, τ=0.01, dp=0.5) | 241.80 | 7.68% |
| Abilene | V4 | `V4_abilene_t0.002` (α=0.5, decay=True, softmax=True, τ=0.002, dp=1.0) | 247.32 | 7.42% |
| **Abilene Best** | **Overall** | **`V3_t0.01_dp0.5`** | **241.80** | **7.68%** |

Configurations selected on Abilene were transferred to GEANT, BA-15, and BA-30 without per-topology re-tuning.

### Mechanism Note: V2 Alpha and Visit Counters at Evaluation Time

Under the evaluation protocol, trained Q-tables are transferred to evaluation policies (`eval_policy_v4`). For variant V2 (alpha decay), the per-entry visit counters `visits(u, d, v)` are initialized to zero at the start of evaluation. Consequently, during online evaluation (`q-v2-online`), learning resumes with `alpha_0 = max(0.05, 0.5 / (1 + 0/50)) = 0.50`, decaying per forwarded packet as visits accumulate. In frozen evaluation (`q-v2-frozen`), learning is disabled (`train=False`, effective alpha = 0.00).

All statistical hypothesis families apply Holm-Bonferroni correction over the total number of variants compared simultaneously against each baseline.

## 2. Benchmark Topologies at 35% Utilization (Task 3a)

Evaluated on official evaluation seeds (N=20 independent training replicates). Statistical tests against ECMP and Damped Dijkstra use paired t-tests and Wilcoxon signed-rank tests with Holm-Bonferroni correction across the family of variants tested; a difference is categorized as win/loss only if both tests reject at p < 0.05 and the relative difference exceeds 2%.

### Mean End-to-End Delay (ms ± 95% CI)

| Policy | Toy-6 | Abilene | GEANT | BA-15 | BA-30 |
|---|---|---|---|---|---|
| Dijkstra (static) | 30.95 ± 0.08 | 45.42 ± 0.07 | 100.35 ± 0.46 | 33.06 ± 0.05 | 60.86 ± 0.28 |
| ECMP | 29.58 ± 0.06 | 45.90 ± 0.08 | 54.60 ± 0.51 | 31.38 ± 0.03 | 37.52 ± 0.02 |
| Damped Dijkstra (1s, α=0.1) | 30.57 ± 0.08 | 47.28 ± 0.16 | 49.06 ± 0.19 | 31.52 ± 0.05 | 38.22 ± 0.07 |
| V0 Online (original) | 29.68 ± 0.12 | 47.82 ± 0.47 | 58.99 ± 8.05 | 51.08 ± 8.55 | 64.58 ± 14.60 |
| V0 Frozen | 29.81 ± 0.41 | 58.63 ± 19.34 | 66.66 ± 17.12 | 53.58 ± 10.88 | 74.32 ± 42.17 |
| V1 Online (low α) | 29.52 ± 0.09 | 46.63 ± 0.32 | 51.47 ± 1.60 | 61.46 ± 12.35 | 67.89 ± 15.73 |
| V1 Frozen | 29.63 ± 0.17 | 46.83 ± 0.71 | 58.55 ± 14.64 | 73.36 ± 38.95 | 54.40 ± 5.74 |
| V2 Online (decay α) | 29.30 ± 0.07 | 45.48 ± 0.21 | 47.08 ± 0.30 | 31.92 ± 1.21 | 44.28 ± 9.91 |
| V2 Frozen | 29.19 ± 0.11 | 45.16 ± 0.13 | 46.62 ± 0.18 | 31.50 ± 1.27 | 39.19 ± 2.28 |
| V3 Online (softmax) | 31.80 ± 0.06 | 51.23 ± 0.18 | 57.46 ± 1.43 | 43.55 ± 0.33 | 57.90 ± 1.28 |
| V3 Frozen | 31.82 ± 0.25 | 51.41 ± 0.66 | 57.38 ± 1.61 | 44.69 ± 1.79 | 58.59 ± 1.62 |
| V4 Online (softmax + tuned α) | 31.77 ± 0.05 | 45.38 ± 0.21 | 46.83 ± 0.15 | 30.63 ± 0.15 | 38.16 ± 2.07 |
| V4 Frozen | 31.75 ± 0.16 | 45.14 ± 0.07 | 46.72 ± 0.16 | 30.56 ± 0.14 | 37.41 ± 1.86 |

### Packet Loss (% ± 95% CI)

| Policy | Toy-6 | Abilene | GEANT | BA-15 | BA-30 |
|---|---|---|---|---|---|
| Dijkstra (static) | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.183 ± 0.046 | 0.000 ± 0.000 | 0.293 ± 0.013 |
| ECMP | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| Damped Dijkstra (1s, α=0.1) | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| V0 Online (original) | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.013 ± 0.024 | 0.036 ± 0.035 | 0.136 ± 0.137 |
| V0 Frozen | 0.000 ± 0.000 | 1.946 ± 3.464 | 2.094 ± 2.109 | 1.334 ± 1.264 | 4.648 ± 7.762 |
| V1 Online (low α) | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.114 ± 0.085 | 0.149 ± 0.158 |
| V1 Frozen | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.667 ± 2.554 | 6.930 ± 9.411 | 0.399 ± 0.784 |
| V2 Online (decay α) | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.054 ± 0.112 |
| V2 Frozen | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| V3 Online (softmax) | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| V3 Frozen | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.006 ± 0.013 |
| V4 Online (softmax + tuned α) | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.002 |
| V4 Frozen | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |

### Statistical Verdicts vs. ECMP (Delay, Holm-corrected, >2% effect)


**Toy-6 vs. ECMP:**
  - **V0 Online (original)**: TIE (Δ=+0.10 ms, Holm p_t=0.295, p_w=0.422)
  - **V0 Frozen**: TIE (Δ=+0.23 ms, Holm p_t=0.522, p_w=0.818)
  - **V1 Online (low α)**: TIE (Δ=-0.06 ms, Holm p_t=0.509, p_w=0.736)
  - **V1 Frozen**: TIE (Δ=+0.05 ms, Holm p_t=0.607, p_w=0.818)
  - **V2 Online (decay α)**: TIE (Δ=-0.28 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V2 Frozen**: TIE (Δ=-0.39 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+2.22 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+2.24 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: LOSS (higher delay) (Δ=+2.19 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Frozen**: LOSS (higher delay) (Δ=+2.17 ms, Holm p_t=<0.001, p_w=<0.001)

**Abilene vs. ECMP:**
  - **V0 Online (original)**: LOSS (higher delay) (Δ=+1.92 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V0 Frozen**: TIE (Δ=+12.73 ms, Holm p_t=0.185, p_w=<0.001)
  - **V1 Online (low α)**: TIE (Δ=+0.73 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V1 Frozen**: LOSS (higher delay) (Δ=+0.93 ms, Holm p_t=0.021, p_w=0.015)
  - **V2 Online (decay α)**: TIE (Δ=-0.42 ms, Holm p_t=0.002, p_w=0.005)
  - **V2 Frozen**: TIE (Δ=-0.75 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+5.33 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+5.51 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: TIE (Δ=-0.52 ms, Holm p_t=<0.001, p_w=0.002)
  - **V4 Frozen**: TIE (Δ=-0.76 ms, Holm p_t=<0.001, p_w=<0.001)

**GEANT vs. ECMP:**
  - **V0 Online (original)**: TIE (Δ=+4.38 ms, Holm p_t=0.552, p_w=0.522)
  - **V0 Frozen**: TIE (Δ=+12.05 ms, Holm p_t=0.459, p_w=0.985)
  - **V1 Online (low α)**: WIN (lower delay) (Δ=-3.14 ms, Holm p_t=0.006, p_w=0.005)
  - **V1 Frozen**: TIE (Δ=+3.94 ms, Holm p_t=0.580, p_w=0.120)
  - **V2 Online (decay α)**: WIN (lower delay) (Δ=-7.52 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V2 Frozen**: WIN (lower delay) (Δ=-7.99 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+2.85 ms, Holm p_t=0.010, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+2.78 ms, Holm p_t=0.016, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: WIN (lower delay) (Δ=-7.77 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Frozen**: WIN (lower delay) (Δ=-7.88 ms, Holm p_t=<0.001, p_w=<0.001)

**BA-15 vs. ECMP:**
  - **V0 Online (original)**: LOSS (higher delay) (Δ=+19.70 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V0 Frozen**: LOSS (higher delay) (Δ=+22.20 ms, Holm p_t=0.002, p_w=<0.001)
  - **V1 Online (low α)**: LOSS (higher delay) (Δ=+30.08 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V1 Frozen**: TIE (Δ=+41.98 ms, Holm p_t=0.108, p_w=<0.001)
  - **V2 Online (decay α)**: TIE (Δ=+0.55 ms, Holm p_t=0.710, p_w=0.330)
  - **V2 Frozen**: TIE (Δ=+0.13 ms, Holm p_t=0.835, p_w=0.066)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+12.17 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+13.31 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: WIN (lower delay) (Δ=-0.74 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Frozen**: WIN (lower delay) (Δ=-0.82 ms, Holm p_t=<0.001, p_w=<0.001)

**BA-30 vs. ECMP:**
  - **V0 Online (original)**: LOSS (higher delay) (Δ=+27.06 ms, Holm p_t=0.006, p_w=<0.001)
  - **V0 Frozen**: TIE (Δ=+36.81 ms, Holm p_t=0.417, p_w=<0.001)
  - **V1 Online (low α)**: LOSS (higher delay) (Δ=+30.37 ms, Holm p_t=0.005, p_w=<0.001)
  - **V1 Frozen**: LOSS (higher delay) (Δ=+16.88 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V2 Online (decay α)**: TIE (Δ=+6.77 ms, Holm p_t=0.564, p_w=0.624)
  - **V2 Frozen**: TIE (Δ=+1.67 ms, Holm p_t=0.564, p_w=0.674)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+20.38 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+21.07 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: TIE (Δ=+0.64 ms, Holm p_t=1.000, p_w=0.036)
  - **V4 Frozen**: TIE (Δ=-0.11 ms, Holm p_t=1.000, p_w=0.003)

### Statistical Verdicts vs. Damped Dijkstra (dyn-1s-a0.1)


**Toy-6 vs. Damped Dijkstra:**
  - **V0 Online (original)**: WIN (lower delay) (Δ=-0.89 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V0 Frozen**: WIN (lower delay) (Δ=-0.76 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V1 Online (low α)**: WIN (lower delay) (Δ=-1.05 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V1 Frozen**: WIN (lower delay) (Δ=-0.94 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V2 Online (decay α)**: WIN (lower delay) (Δ=-1.27 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V2 Frozen**: WIN (lower delay) (Δ=-1.37 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+1.24 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+1.25 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: LOSS (higher delay) (Δ=+1.20 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Frozen**: LOSS (higher delay) (Δ=+1.18 ms, Holm p_t=<0.001, p_w=<0.001)

**Abilene vs. Damped Dijkstra:**
  - **V0 Online (original)**: TIE (Δ=+0.54 ms, Holm p_t=0.113, p_w=0.209)
  - **V0 Frozen**: TIE (Δ=+11.35 ms, Holm p_t=0.335, p_w=0.784)
  - **V1 Online (low α)**: TIE (Δ=-0.65 ms, Holm p_t=0.001, p_w=0.003)
  - **V1 Frozen**: TIE (Δ=-0.45 ms, Holm p_t=0.335, p_w=0.246)
  - **V2 Online (decay α)**: WIN (lower delay) (Δ=-1.80 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V2 Frozen**: WIN (lower delay) (Δ=-2.13 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+3.94 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+4.12 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: WIN (lower delay) (Δ=-1.90 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Frozen**: WIN (lower delay) (Δ=-2.15 ms, Holm p_t=<0.001, p_w=<0.001)

**GEANT vs. Damped Dijkstra:**
  - **V0 Online (original)**: TIE (Δ=+9.93 ms, Holm p_t=0.057, p_w=<0.001)
  - **V0 Frozen**: TIE (Δ=+17.60 ms, Holm p_t=0.089, p_w=<0.001)
  - **V1 Online (low α)**: LOSS (higher delay) (Δ=+2.41 ms, Holm p_t=0.016, p_w=<0.001)
  - **V1 Frozen**: TIE (Δ=+9.49 ms, Holm p_t=0.190, p_w=0.004)
  - **V2 Online (decay α)**: WIN (lower delay) (Δ=-1.98 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V2 Frozen**: WIN (lower delay) (Δ=-2.44 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+8.40 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+8.33 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: WIN (lower delay) (Δ=-2.23 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Frozen**: WIN (lower delay) (Δ=-2.34 ms, Holm p_t=<0.001, p_w=<0.001)

**BA-15 vs. Damped Dijkstra:**
  - **V0 Online (original)**: LOSS (higher delay) (Δ=+19.57 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V0 Frozen**: LOSS (higher delay) (Δ=+22.06 ms, Holm p_t=0.002, p_w=<0.001)
  - **V1 Online (low α)**: LOSS (higher delay) (Δ=+29.94 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V1 Frozen**: TIE (Δ=+41.84 ms, Holm p_t=0.110, p_w=<0.001)
  - **V2 Online (decay α)**: TIE (Δ=+0.41 ms, Holm p_t=0.989, p_w=0.123)
  - **V2 Frozen**: TIE (Δ=-0.01 ms, Holm p_t=0.989, p_w=0.043)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+12.04 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+13.18 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: WIN (lower delay) (Δ=-0.88 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Frozen**: WIN (lower delay) (Δ=-0.95 ms, Holm p_t=<0.001, p_w=<0.001)

**BA-30 vs. Damped Dijkstra:**
  - **V0 Online (original)**: LOSS (higher delay) (Δ=+26.35 ms, Holm p_t=0.008, p_w=<0.001)
  - **V0 Frozen**: TIE (Δ=+36.10 ms, Holm p_t=0.445, p_w=<0.001)
  - **V1 Online (low α)**: LOSS (higher delay) (Δ=+29.66 ms, Holm p_t=0.006, p_w=<0.001)
  - **V1 Frozen**: LOSS (higher delay) (Δ=+16.18 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V2 Online (decay α)**: TIE (Δ=+6.06 ms, Holm p_t=0.863, p_w=1.000)
  - **V2 Frozen**: TIE (Δ=+0.96 ms, Holm p_t=1.000, p_w=1.000)
  - **V3 Online (softmax)**: LOSS (higher delay) (Δ=+19.68 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V3 Frozen**: LOSS (higher delay) (Δ=+20.37 ms, Holm p_t=<0.001, p_w=<0.001)
  - **V4 Online (softmax + tuned α)**: TIE (Δ=-0.07 ms, Holm p_t=1.000, p_w=0.036)
  - **V4 Frozen**: TIE (Δ=-0.82 ms, Holm p_t=1.000, p_w=0.003)

## 3. Dedicated Load Sweeps on Abilene (N=20)

### Mean End-to-End Delay (ms ± 95% CI)

| Load | dijkstra | ecmp | dyn-1s-a0.1 | q-v0-online | q-v0-frozen | q-v2-online | q-v2-frozen | q-v4-online | q-v4-frozen |
|---|------|---|---|---|---|---|---|---|---|
| 12 | 51.54 ± 0.15 | 53.17 ± 0.17 | 62.59 ± 0.80 | 58.41 ± 2.49 | 88.19 ± 22.23 | 55.41 ± 2.42 | 55.73 ± 2.47 | 52.37 ± 1.41 | 52.01 ± 1.43 |
| 16 | 186.64 ± 1.71 | 207.53 ± 2.73 | 201.63 ± 1.53 | 132.09 ± 5.67 | 227.26 ± 26.27 | 125.48 ± 7.56 | 173.41 ± 29.66 | 178.06 ± 14.06 | 179.34 ± 14.25 |
| 20 | 355.76 ± 3.18 | 300.35 ± 1.79 | 380.94 ± 3.17 | 403.59 ± 5.25 | 376.92 ± 30.91 | 385.49 ± 9.01 | 387.34 ± 27.08 | 346.07 ± 20.28 | 344.43 ± 19.67 |
| 24 | 535.56 ± 2.46 | 493.91 ± 6.85 | 478.66 ± 2.55 | 505.85 ± 6.38 | 539.67 ± 16.85 | 490.31 ± 7.37 | 488.83 ± 16.07 | 462.15 ± 14.24 | 463.33 ± 14.51 |
| 28 | 597.16 ± 3.24 | 569.17 ± 3.70 | 544.49 ± 2.38 | 568.15 ± 3.94 | 602.96 ± 22.54 | 543.89 ± 8.17 | 563.60 ± 16.44 | 512.96 ± 20.46 | 513.76 ± 20.15 |

### Packet Loss (% ± 95% CI)

| Load | dijkstra | ecmp | dyn-1s-a0.1 | q-v0-online | q-v0-frozen | q-v2-online | q-v2-frozen | q-v4-online | q-v4-frozen |
|---|------|---|---|---|---|---|---|---|---|
| 12 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.001 | 0.001 ± 0.002 | 5.632 ± 4.485 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| 16 | 1.886 ± 0.052 | 2.622 ± 0.061 | 1.441 ± 0.051 | 0.200 ± 0.205 | 17.898 ± 8.412 | 0.142 ± 0.067 | 5.508 ± 4.128 | 1.810 ± 0.646 | 1.950 ± 0.708 |
| 20 | 8.858 ± 0.069 | 9.634 ± 0.066 | 9.104 ± 0.064 | 7.975 ± 0.072 | 19.732 ± 3.046 | 8.075 ± 0.118 | 12.509 ± 2.831 | 11.002 ± 0.921 | 11.174 ± 0.902 |
| 24 | 18.112 ± 0.092 | 17.764 ± 0.084 | 18.177 ± 0.105 | 16.818 ± 0.183 | 28.464 ± 3.284 | 16.883 ± 0.155 | 18.466 ± 1.284 | 18.490 ± 0.573 | 18.500 ± 0.569 |
| 28 | 26.252 ± 0.078 | 25.604 ± 0.096 | 25.702 ± 0.089 | 24.401 ± 0.147 | 31.641 ± 2.360 | 24.351 ± 0.151 | 26.046 ± 0.948 | 25.801 ± 0.458 | 25.766 ± 0.467 |

## 3. Dedicated Load Sweeps on GEANT (N=10)

### Mean End-to-End Delay (ms ± 95% CI)

| Load | dijkstra | ecmp | dyn-1s-a0.1 | q-v0-online | q-v0-frozen | q-v2-online | q-v2-frozen | q-v4-online | q-v4-frozen |
|---|------|---|---|---|---|---|---|---|---|
| 12 | 186.36 ± 1.79 | 125.33 ± 0.99 | 61.08 ± 0.64 | 72.82 ± 9.72 | 73.12 ± 12.14 | 68.11 ± 3.73 | 73.71 ± 12.98 | 68.15 ± 7.42 | 68.15 ± 7.42 |
| 16 | 316.28 ± 2.35 | 223.74 ± 1.46 | 183.01 ± 2.21 | 131.55 ± 9.81 | 240.16 ± 41.21 | 125.23 ± 13.09 | 189.38 ± 43.01 | 165.82 ± 18.37 | 167.59 ± 19.60 |
| 20 | 352.13 ± 3.23 | 250.46 ± 2.15 | 320.56 ± 2.70 | 354.73 ± 11.64 | 432.72 ± 46.40 | 325.04 ± 16.55 | 339.77 ± 18.07 | 301.34 ± 11.02 | 299.54 ± 11.48 |
| 24 | 424.93 ± 3.81 | 333.68 ± 6.10 | 444.70 ± 1.42 | 438.03 ± 5.92 | 545.85 ± 47.06 | 410.62 ± 14.31 | 427.17 ± 25.46 | 371.72 ± 18.59 | 362.66 ± 21.13 |
| 28 | 543.53 ± 5.69 | 442.66 ± 6.80 | 539.73 ± 2.57 | 507.02 ± 13.57 | 609.04 ± 36.71 | 478.57 ± 14.47 | 532.26 ± 31.70 | 456.93 ± 8.78 | 453.25 ± 12.67 |

### Packet Loss (% ± 95% CI)

| Load | dijkstra | ecmp | dyn-1s-a0.1 | q-v0-online | q-v0-frozen | q-v2-online | q-v2-frozen | q-v4-online | q-v4-frozen |
|---|------|---|---|---|---|---|---|---|---|
| 12 | 3.872 ± 0.065 | 1.533 ± 0.049 | 0.019 ± 0.015 | 0.019 ± 0.042 | 1.902 ± 2.141 | 0.002 ± 0.002 | 1.420 ± 3.209 | 0.066 ± 0.149 | 0.066 ± 0.149 |
| 16 | 14.037 ± 0.065 | 7.918 ± 0.081 | 1.578 ± 0.145 | 0.131 ± 0.105 | 12.867 ± 5.635 | 0.217 ± 0.119 | 9.388 ± 7.998 | 2.384 ± 1.375 | 2.791 ± 1.272 |
| 20 | 22.472 ± 0.106 | 14.097 ± 0.072 | 6.157 ± 0.071 | 3.465 ± 0.194 | 17.516 ± 3.507 | 4.095 ± 0.230 | 12.138 ± 5.446 | 8.874 ± 0.889 | 9.561 ± 0.863 |
| 24 | 29.275 ± 0.117 | 19.448 ± 0.094 | 12.641 ± 0.105 | 11.526 ± 0.208 | 25.749 ± 3.907 | 11.882 ± 0.266 | 15.376 ± 2.503 | 14.991 ± 1.143 | 15.279 ± 1.277 |
| 28 | 35.535 ± 0.199 | 25.095 ± 0.115 | 19.979 ± 0.092 | 18.066 ± 0.182 | 28.216 ± 3.321 | 18.708 ± 0.329 | 22.381 ± 1.142 | 22.778 ± 0.736 | 23.216 ± 0.770 |

## 4. Link Failure Evaluation at Load 16 (Task 4)

Failure at t=100s under load 16. Evaluated for Toy-6 (links 0-3, 1-2, N=30), Abilene and GEANT (most utilized and random non-bridge, N=20).

| Topology | Edge | Policy | Pre-failure delay (ms) | Post-failure delay (ms) | Whole-run loss (%) | Post-failure loss (%) | Time to loss ≤1% (s) | Steady-state settling (s) |
|---|---|---|---|---|---|---|---|---|
| Abilene | 3-6 | recompute_0.0 | 189.9 | 503.6 ± 5.8 | 17.062 ± 0.074 | 24.709 ± 0.089 | never (0/20) | 0.0 (20/20) |
| Abilene | 3-6 | ecmp | 208.8 | 403.2 ± 5.3 | 14.907 ± 0.076 | 21.101 ± 0.094 | never (0/20) | 0.0 (20/20) |
| Abilene | 3-6 | q-v0-online | 133.3 | 208.9 ± 15.2 | 14.997 ± 0.740 | 22.384 ± 1.101 | never (0/20) | 22.5 (20/20) |
| Abilene | 3-6 | q-v2-online | 126.9 | 277.7 ± 16.6 | 13.247 ± 0.235 | 19.801 ± 0.339 | never (0/20) | 24.8 (20/20) |
| Abilene | 3-6 | q-v4-online | 177.9 | 229.9 ± 22.6 | 14.915 ± 0.784 | 21.514 ± 0.967 | never (0/20) | 23.2 (20/20) |
| Abilene | 5-6 | recompute_0.0 | 189.9 | 309.2 ± 7.3 | 17.764 ± 0.064 | 25.745 ± 0.071 | never (0/20) | 0.0 (20/20) |
| Abilene | 5-6 | ecmp | 208.8 | 277.8 ± 2.3 | 17.721 ± 0.057 | 25.311 ± 0.068 | never (0/20) | 2.5 (20/20) |
| Abilene | 5-6 | q-v0-online | 133.3 | 253.3 ± 11.4 | 17.005 ± 0.097 | 25.400 ± 0.086 | never (0/20) | 28.5 (20/20) |
| Abilene | 5-6 | q-v2-online | 126.9 | 265.9 ± 3.1 | 16.963 ± 0.063 | 25.375 ± 0.071 | never (0/20) | 19.8 (20/20) |
| Abilene | 5-6 | q-v4-online | 177.9 | 251.9 ± 4.0 | 17.486 ± 0.226 | 25.372 ± 0.073 | never (0/20) | 8.8 (20/20) |
| GEANT | 0-4 | recompute_0.0 | 318.3 | 387.6 ± 2.1 | 15.288 ± 0.056 | 15.986 ± 0.078 | never (0/20) | 0.0 (20/20) |
| GEANT | 0-4 | ecmp | 224.5 | 292.7 ± 2.0 | 6.910 ± 0.057 | 6.468 ± 0.068 | never (0/20) | 2.0 (20/20) |
| GEANT | 0-4 | q-v0-online | 123.1 | 233.2 ± 16.6 | 3.825 ± 0.326 | 5.660 ± 0.469 | never (0/20) | 35.8 (20/20) |
| GEANT | 0-4 | q-v2-online | 121.3 | 245.5 ± 6.7 | 3.814 ± 0.216 | 5.632 ± 0.334 | never (0/20) | 35.8 (20/20) |
| GEANT | 0-4 | q-v4-online | 170.3 | 163.3 ± 11.7 | 8.125 ± 0.734 | 10.908 ± 0.824 | never (0/20) | 12.8 (20/20) |
| GEANT | 2-12 | recompute_0.0 | 318.3 | 347.9 ± 1.6 | 15.253 ± 0.052 | 15.931 ± 0.072 | never (0/20) | 0.0 (20/20) |
| GEANT | 2-12 | ecmp | 224.5 | 214.3 ± 1.6 | 9.665 ± 0.052 | 10.599 ± 0.063 | never (0/20) | 1.8 (20/20) |
| GEANT | 2-12 | q-v0-online | 123.1 | 163.6 ± 8.9 | 0.458 ± 0.221 | 0.609 ± 0.297 | 8.2 (19/20) | 33.0 (20/20) |
| GEANT | 2-12 | q-v2-online | 121.3 | 168.6 ± 12.6 | 0.645 ± 0.126 | 0.877 ± 0.176 | 49.5 (19/20) | 58.5 (20/20) |
| GEANT | 2-12 | q-v4-online | 170.3 | 182.5 ± 9.0 | 4.745 ± 0.959 | 5.839 ± 1.093 | never (0/20) | 4.8 (20/20) |
| Toy-6 | 0-3 | recompute_0.0 | 81.6 | 82.6 ± 2.4 | 0.025 ± 0.009 | 0.027 ± 0.012 | 0.0 (30/30) | 16.7 (30/30) |
| Toy-6 | 0-3 | ecmp | 40.4 | 82.3 ± 2.6 | 0.010 ± 0.004 | 0.015 ± 0.006 | 0.5 (30/30) | 12.5 (30/30) |
| Toy-6 | 0-3 | q-v0-online | 39.4 | 52.1 ± 0.6 | 0.006 ± 0.000 | 0.009 ± 0.001 | 0.0 (30/30) | 13.7 (30/30) |
| Toy-6 | 0-3 | q-v2-online | 40.0 | 54.4 ± 3.6 | 0.018 ± 0.006 | 0.026 ± 0.008 | 1.2 (30/30) | 12.0 (30/30) |
| Toy-6 | 0-3 | q-v4-online | 37.7 | 51.4 ± 1.3 | 0.009 ± 0.001 | 0.013 ± 0.002 | 0.0 (30/30) | 12.7 (30/30) |
| Toy-6 | 1-2 | recompute_0.0 | 81.6 | 175.2 ± 2.0 | 3.862 ± 0.038 | 5.787 ± 0.055 | never (0/30) | 4.2 (30/30) |
| Toy-6 | 1-2 | ecmp | 40.4 | 162.7 ± 1.8 | 1.628 ± 0.038 | 2.443 ± 0.056 | 100.0 (1/30) | 5.0 (30/30) |
| Toy-6 | 1-2 | q-v0-online | 39.4 | 53.8 ± 1.9 | 0.006 ± 0.000 | 0.009 ± 0.001 | 0.0 (30/30) | 16.8 (30/30) |
| Toy-6 | 1-2 | q-v2-online | 40.0 | 59.2 ± 4.9 | 0.033 ± 0.009 | 0.049 ± 0.013 | 2.8 (30/30) | 19.0 (30/30) |
| Toy-6 | 1-2 | q-v4-online | 37.7 | 54.4 ± 2.3 | 0.011 ± 0.002 | 0.016 ± 0.003 | 0.3 (30/30) | 13.7 (30/30) |

### Statistical Verdicts on Load 16 Link Failure (Holm-corrected across V2 & V4, p<0.05 & >2% effect)

* **Abilene 3-6:** V2 vs V0 delay: LOSS (Δ=+68.78ms); V4 vs V0 delay: TIE (Δ=+20.98ms); V2 vs V0 loss: WIN (Δ=-2.58pp); V4 vs V0 loss: TIE (Δ=-0.87pp); V2 vs ECMP delay: WIN (Δ=-125.46ms); V4 vs ECMP delay: WIN (Δ=-173.27ms); V2 vs ECMP loss: WIN (Δ=-1.30pp); V4 vs ECMP loss: TIE (Δ=+0.41pp); V2 vs Rec0 delay: WIN (Δ=-225.86ms); V4 vs Rec0 delay: WIN (Δ=-273.66ms); V2 vs Rec0 loss: WIN (Δ=-4.91pp); V4 vs Rec0 loss: WIN (Δ=-3.20pp)
* **Abilene 5-6:** V2 vs V0 delay: TIE (Δ=+12.61ms); V4 vs V0 delay: TIE (Δ=-1.48ms); V2 vs V0 loss: TIE (Δ=-0.02pp); V4 vs V0 loss: TIE (Δ=-0.03pp); V2 vs ECMP delay: WIN (Δ=-11.82ms); V4 vs ECMP delay: WIN (Δ=-25.91ms); V2 vs ECMP loss: TIE (Δ=+0.06pp); V4 vs ECMP loss: TIE (Δ=+0.06pp); V2 vs Rec0 delay: WIN (Δ=-43.30ms); V4 vs Rec0 delay: WIN (Δ=-57.39ms); V2 vs Rec0 loss: TIE (Δ=-0.37pp); V4 vs Rec0 loss: TIE (Δ=-0.37pp)
* **GEANT 0-4:** V2 vs V0 delay: TIE (Δ=+12.28ms); V4 vs V0 delay: WIN (Δ=-69.88ms); V2 vs V0 loss: TIE (Δ=-0.03pp); V4 vs V0 loss: LOSS (Δ=+5.25pp); V2 vs ECMP delay: WIN (Δ=-47.19ms); V4 vs ECMP delay: WIN (Δ=-129.36ms); V2 vs ECMP loss: WIN (Δ=-0.84pp); V4 vs ECMP loss: LOSS (Δ=+4.44pp); V2 vs Rec0 delay: WIN (Δ=-142.18ms); V4 vs Rec0 delay: WIN (Δ=-224.34ms); V2 vs Rec0 loss: WIN (Δ=-10.35pp); V4 vs Rec0 loss: WIN (Δ=-5.08pp)
* **GEANT 2-12:** V2 vs V0 delay: TIE (Δ=+4.96ms); V4 vs V0 delay: LOSS (Δ=+18.89ms); V2 vs V0 loss: TIE (Δ=+0.27pp); V4 vs V0 loss: LOSS (Δ=+5.23pp); V2 vs ECMP delay: WIN (Δ=-45.68ms); V4 vs ECMP delay: WIN (Δ=-31.74ms); V2 vs ECMP loss: WIN (Δ=-9.72pp); V4 vs ECMP loss: WIN (Δ=-4.76pp); V2 vs Rec0 delay: WIN (Δ=-179.28ms); V4 vs Rec0 delay: WIN (Δ=-165.35ms); V2 vs Rec0 loss: WIN (Δ=-15.05pp); V4 vs Rec0 loss: WIN (Δ=-10.09pp)
* **Toy-6 0-3:** V2 vs V0 delay: TIE (Δ=+2.30ms); V4 vs V0 delay: TIE (Δ=-0.65ms); V2 vs V0 loss: LOSS (Δ=+0.02pp); V4 vs V0 loss: LOSS (Δ=+0.00pp); V2 vs ECMP delay: WIN (Δ=-27.94ms); V4 vs ECMP delay: WIN (Δ=-30.89ms); V2 vs ECMP loss: LOSS (Δ=+0.01pp); V4 vs ECMP loss: TIE (Δ=-0.00pp); V2 vs Rec0 delay: WIN (Δ=-28.20ms); V4 vs Rec0 delay: WIN (Δ=-31.16ms); V2 vs Rec0 loss: TIE (Δ=-0.00pp); V4 vs Rec0 loss: TIE (Δ=-0.01pp)
* **Toy-6 1-2:** V2 vs V0 delay: TIE (Δ=+5.39ms); V4 vs V0 delay: TIE (Δ=+0.58ms); V2 vs V0 loss: LOSS (Δ=+0.04pp); V4 vs V0 loss: LOSS (Δ=+0.01pp); V2 vs ECMP delay: WIN (Δ=-103.48ms); V4 vs ECMP delay: WIN (Δ=-108.30ms); V2 vs ECMP loss: WIN (Δ=-2.39pp); V4 vs ECMP loss: WIN (Δ=-2.43pp); V2 vs Rec0 delay: WIN (Δ=-116.02ms); V4 vs Rec0 delay: WIN (Δ=-120.83ms); V2 vs Rec0 loss: WIN (Δ=-5.74pp); V4 vs Rec0 loss: WIN (Δ=-5.77pp)

## 5. Post-Hoc Link Failure Evaluation at Load 8 (Below Saturation)

Marked as post-hoc, added because load-16 failure runs on Abilene/GEANT are saturated (all policies ~25% loss on Abilene). Evaluated on Abilene (links 5-6, 3-6) and GEANT (links 0-4, 2-12), N=20 replicates, for policies V0, V2, ECMP, recompute_0.0.

| Topology | Edge | Policy | Pre-failure delay (ms) | Post-failure delay (ms) | Whole-run loss (%) | Post-failure loss (%) | Time to loss ≤1% (s) | Steady-state settling (s) |
|---|---|---|---|---|---|---|---|---|
| Abilene | 3-6 | recompute_0.0 | 42.7 | 65.0 ± 0.4 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.0 (20/20) | 6.5 (20/20) |
| Abilene | 3-6 | ecmp | 43.0 | 59.8 ± 0.3 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.0 (20/20) | 3.8 (20/20) |
| Abilene | 3-6 | q-v0-online | 43.8 | 64.4 ± 1.4 | 0.017 ± 0.002 | 0.025 ± 0.002 | 0.5 (20/20) | 13.0 (20/20) |
| Abilene | 3-6 | q-v2-online | 42.8 | 60.4 ± 0.4 | 0.026 ± 0.001 | 0.039 ± 0.002 | 5.0 (20/20) | 8.8 (20/20) |
| Abilene | 5-6 | recompute_0.0 | 42.7 | 83.0 ± 2.0 | 0.001 ± 0.001 | 0.002 ± 0.002 | 0.0 (20/20) | 8.5 (20/20) |
| Abilene | 5-6 | ecmp | 43.0 | 82.9 ± 2.0 | 0.001 ± 0.001 | 0.002 ± 0.002 | 0.0 (20/20) | 8.5 (20/20) |
| Abilene | 5-6 | q-v0-online | 43.8 | 99.1 ± 3.2 | 0.113 ± 0.088 | 0.170 ± 0.132 | 13.8 (20/20) | 28.5 (20/20) |
| Abilene | 5-6 | q-v2-online | 42.8 | 96.5 ± 3.4 | 0.111 ± 0.021 | 0.166 ± 0.032 | 10.2 (20/20) | 31.0 (20/20) |
| GEANT | 0-4 | recompute_0.0 | 52.7 | 53.0 ± 0.1 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.0 (20/20) | 0.0 (20/20) |
| GEANT | 0-4 | ecmp | 45.8 | 47.4 ± 0.0 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.0 (20/20) | 0.0 (20/20) |
| GEANT | 0-4 | q-v0-online | 46.1 | 50.9 ± 1.6 | 0.011 ± 0.001 | 0.016 ± 0.002 | 0.0 (20/20) | 1.2 (20/20) |
| GEANT | 0-4 | q-v2-online | 44.1 | 47.0 ± 0.1 | 0.007 ± 0.001 | 0.010 ± 0.001 | 0.0 (20/20) | 0.0 (20/20) |
| GEANT | 2-12 | recompute_0.0 | 52.7 | 50.5 ± 0.1 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.0 (20/20) | 0.0 (20/20) |
| GEANT | 2-12 | ecmp | 45.8 | 51.5 ± 0.3 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.0 (20/20) | 2.0 (20/20) |
| GEANT | 2-12 | q-v0-online | 46.1 | 48.0 ± 0.4 | 0.009 ± 0.001 | 0.013 ± 0.001 | 0.0 (20/20) | 0.0 (20/20) |
| GEANT | 2-12 | q-v2-online | 44.1 | 45.3 ± 0.1 | 0.006 ± 0.000 | 0.010 ± 0.000 | 0.0 (20/20) | 0.0 (20/20) |

### Statistical Verdicts on Load 8 Link Failure (p<0.05 & >2% effect, absolute loss diff in pp)

* **Abilene 3-6:** V2 vs V0 delay: WIN (Δ=-4.02ms); V2 vs V0 loss: LOSS (Δ=+0.01pp); V2 vs ECMP delay: TIE (Δ=+0.65ms); V2 vs ECMP loss: LOSS (Δ=+0.04pp); V2 vs Rec0 delay: WIN (Δ=-4.60ms); V2 vs Rec0 loss: LOSS (Δ=+0.04pp)
* **Abilene 5-6:** V2 vs V0 delay: TIE (Δ=-2.54ms); V2 vs V0 loss: TIE (Δ=-0.00pp); V2 vs ECMP delay: LOSS (Δ=+13.65ms); V2 vs ECMP loss: LOSS (Δ=+0.16pp); V2 vs Rec0 delay: LOSS (Δ=+13.50ms); V2 vs Rec0 loss: LOSS (Δ=+0.16pp)
* **GEANT 0-4:** V2 vs V0 delay: WIN (Δ=-3.85ms); V2 vs V0 loss: WIN (Δ=-0.01pp); V2 vs ECMP delay: TIE (Δ=-0.38ms); V2 vs ECMP loss: LOSS (Δ=+0.01pp); V2 vs Rec0 delay: WIN (Δ=-5.96ms); V2 vs Rec0 loss: LOSS (Δ=+0.01pp)
* **GEANT 2-12:** V2 vs V0 delay: WIN (Δ=-2.72ms); V2 vs V0 loss: WIN (Δ=-0.00pp); V2 vs ECMP delay: WIN (Δ=-6.24ms); V2 vs ECMP loss: LOSS (Δ=+0.01pp); V2 vs Rec0 delay: WIN (Δ=-5.25ms); V2 vs Rec0 loss: LOSS (Δ=+0.01pp)
