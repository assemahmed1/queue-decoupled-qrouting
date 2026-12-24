# ML Routing: Tabular Q-Routing Algorithmic Variants Study (v4)

Empirical evaluation of tabular Q-Routing variants (V0 baseline, V1 low alpha, V2 alpha decay, V3 softmax exploration, V4 softmax + decay) against standard baselines (Dijkstra, ECMP, and Damped Dijkstra).

Start with `PREREGISTRATION_v4.md` (frozen anti-cherry-picking protocol), then `results_v4_section.md` (auto-generated statistical report), `figures/captions.md`, and `figures/fig13_cross_topology_delay.png` / `.pdf`.

## Tree Layout

- **Shared Infrastructure:** `config/seeds.yaml` (preregistered seeds and schedules) · `simulator.py` (discrete-event packet simulator) · `topologies.py` (network topologies) · `common.py` (experiment helpers, statistical tests) · `qrouting.py` (baseline policy interface) · `data/` (Abilene & GEANT matrices).
- **v4 Algorithms & Experiments:** `qrouting_v4.py` (variants V0..V4) · `validate_task0.py` (analytical M/D/1/K queueing validator) · `exp_tune_v4.py` (hyperparameter tuning on tuning seeds) · `exp_eval_v4.py` (Task 3a scalability benchmark at 35% utilization) · `exp_eval_v4_tasks3b_4.py` (Task 4 failure at load 16 and Task 3b load sweeps on Abilene & GEANT) · `exp_failure_load8_posthoc.py` (post-hoc link failure at load 8 below saturation).
- **Analysis & Verification:** `analyze_v4.py` (produces `results_v4_section.md`) · `plots_v4.py` (generates all publication figures in `figures/`) · `check_text_vs_data.py` (independent audit: **546 PASS, 0 FAIL**).
- **Carried-Over v3 Evidence (V0 Only):** Documented in `carried_over_v3_evidence.md` · `results/convergence_raw.csv` (`exp_convergence.py`, `figures/fig09_convergence_toy6.*`) · `results/load_raw.csv` (`exp_load.py`, `figures/fig04_load_toy6.*`) · `results/hyper_tune_raw.csv` & `results/hyper_test_raw.csv` (`exp_hyperparams.py`, `figures/fig10_hyperparams_toy6.*`) · `results/overhead.csv` (`exp_overhead.py`, `figures/fig11_overhead.*`).
- **Archive:** `archive_v3/` (superseded v3 scripts, figures, and raw CSVs; not imported by main tree).

## Run Order

1. `python validate_task0.py`
2. `python exp_tune_v4.py`
3. `python exp_eval_v4.py`
4. `python exp_eval_v4_tasks3b_4.py`
5. `python exp_failure_load8_posthoc.py`
6. `python analyze_v4.py`
7. `python plots_v4.py`
8. `python check_text_vs_data.py`

Design: Disjoint tuning vs evaluation seeds. Paired evaluation on identical traffic traces. Statistical significance determined via paired Student's t-test and Wilcoxon signed-rank test with Holm-Bonferroni correction and >2% effect threshold.

## Load Definition

Across `Abilene`, `GEANT`, `BA-15`, and `BA-30`, nominal `"Load X"` in tuning, load-sweep (`X in {12, 16, 20, 24, 28}`), and link-failure (`X in {8, 16}`) scripts does **not** inject `X` pkt/s per pair directly; instead, it maps `X` to a target average link utilization of `X / 28` via `per_pair_rate = topologies.normalized_load(G, X / 28.0)` (for example, `Abilene X=16 -> 5.195 pkt/s/pair`, `X=28 -> 9.091 pkt/s/pair`; `GEANT X=16 -> 3.516 pkt/s/pair`). Only on `Toy-6` does nominal `Load X` equal `X` pkt/s per ordered pair (`normalized_load(Toy-6, X / 28) == X`). Measured Abilene average utilization at `X = 12/16/20/24/28` is approximately `0.43–0.45 / 0.58–0.60 / 0.69–0.75 / 0.75–0.80 / 0.79–0.85` depending on policy, with the busiest link reaching `100%` utilization for `X >= 20`.
