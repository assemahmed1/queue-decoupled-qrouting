# Missing Specifications Requested (Message 1)

This file answers every missing detail from the first checklist (`ناقص منك (محتاجه عشان أبدأ)`) directly from the codebase and verified experiment outputs.

---

## 1. Publication Venue & Template Format
- **Recommended Venue Type:** **IEEE Conference (`IEEEtran`, 2-column, 6–8 pages)** — matches the table widths (`table*`), `algorithm2e` block, and existing 300-dpi figure aspect ratios in `paper_assets/`.
- **Advisor Confirmation Note:** Ask your advisor to confirm that standard **`IEEEtran` conference** format is acceptable (vs. an institution-specific single-column Word/LaTeX template).

## 2. Authors, Affiliations, Emails & Funding (Fill In Your Details)
```text
Author 1: [Your Full Name] — [Department, Faculty, University, City, Country] — [your.email@university.edu]
Author 2 (Supervisor): [Advisor Full Name] — [Department, Faculty, University] — [advisor.email@university.edu]
Acknowledgments / Funding: [None / Grant Number if applicable]
```

## 3. Paper Title & Core Scientific Contributions (`V5` & `V6`)
- **Suggested Paper Title:**  
  *Queue-Decoupled and Surprise-Adaptive Distributed Q-Routing: Eliminating Tail Instability and Frozen-Policy Collapse under Finite Buffers*
- **Core Contributions:**
  1. **Diagnosis & Fair Classical Tuning:** Isolates queue-coupling and stale-estimate collapse in classic tabular Q-Routing (`V0–V4`) under finite FIFO buffers (`q_limit = 50`), and tunes adaptive multipath classical heuristics (`LocalQueueECMP`, `DampedWCMP`) on strictly disjoint tuning seeds (`N=5`).
  2. **Proposed `V5` (Queue-Decoupled + Split-Horizon Q-Routing):** Decouples instantaneous local outgoing queue wait `q_loc(u,y)` (zero signaling overhead) from learned downstream delay `Q_down[u][d][y]`, updated via split-horizon echo exclusion (`z != u`) and per-tuple visit-decaying step size `alpha`.
  3. **Proposed `V6` (Surprise-Adaptive Alpha & Drop Boost):** Keeps low steady-state `alpha` while boosting `alpha` up to `0.5` on relative TD spikes (`> 25%`) or packet drops (`P_drop = 0.5 s` on Abilene), achieving rapid failure recovery, `0.000%` frozen-policy packet loss across all 5 topologies, and `< 2.54 µs/pkt` CPU forwarding latency.

## 4. Exact Traffic, Utilization, Frozen Mode & Replicate Definitions
*(Extracted verbatim from `simulator.py`, `topologies.py`, `config/seeds.yaml`, and `exp_qrouting_v5.py`)*

- **Simulator & Link Specs:** Python discrete-event simulator (`SimPy`). Every graph edge is bidirectional with two symmetric directed FIFO queues: link capacity `= 100 pkt/s`, propagation delay `= 5 ms`, finite drop-tail queue limit `q_limit = 50 packets`, unit packet size `1.0`, and `TTL = 64` hops.
- **Definition of `"Load X"` (e.g., `Load 8`, `Load 12..28`, `Load 16`):**
  - **Crucial Clarification (Code Ground Truth):** On `Abilene`, `GEANT`, `BA-15`, and `BA-30`, `"Load X"` is **NOT** `X` pkt/s per pair. Instead, tuning (`exp_tune_v4.py`, `exp_qrouting_v5.py`), load-sweep (`exp_eval_v4_tasks3b_4.py`), and link-failure (`exp_failure_load8_posthoc.py`) scripts map nominal level `X` to a target average link utilization of `X / 28` via:
    `per_pair_rate = topologies.normalized_load(G, X / 28.0)`
  - Examples of actual per-`(src, dst)`-pair Poisson arrival rates (`rng.expovariate(rate)`):
    - `Abilene`: `X=12 -> 3.896`, `X=16 -> 5.195`, `X=20 -> 6.494`, `X=24 -> 7.792`, `X=28 -> 9.091 pkt/s/pair` (actual measured `avg_util` ~ `0.43–0.45 / 0.58–0.60 / 0.69–0.75 / 0.75–0.80 / 0.79–0.85`; busiest link hits `100%` from `X >= 20`).
    - `GEANT`: `X=12 -> 2.637`, `X=16 -> 3.516`, `X=20 -> 4.396`, `X=24 -> 5.275`, `X=28 -> 6.154 pkt/s/pair`.
    - Only on `Toy-6` does nominal `Load X` equal `X` pkt/s per ordered pair (`normalized_load(Toy-6, X / 28) == X`).
- **Signaling vs. Local Observation (`V5` / `V6`):**
  - Only the instantaneous local outgoing queue term `q_loc(u,y) = |queue(u,y)| / rate(u,y)` has **zero signaling overhead**.
  - The downstream split-horizon echo `t_echo = min_{z in N(v)\{u}} est(v,d,z)` is computed by next-hop `v`, so it **requires feedback signaling / piggybacking in a real network** (read directly in simulation).
  - `drop_penalty = 0.5 s` is Abilene-tuned (`Toy-6 V6` uses `1.0 s`).
- **Loop & Drop Decomposition Evidence (`results/loop_ttl_summary.csv`, `figP10_loops_ttl`):**
  - The simulator records `loop_events` (revisits to already-visited nodes) and separates `drops_buffer`, `drops_ttl`, and `drops_linkdown`.
  - At 35% utilization (`N=20`): `q-v0-frozen` averages `4987.25` loops (`Abilene`), `10853.35` (`GEANT`), `5745.20` (`BA-15`), `39241.70` (`BA-30`) with `1.32%–4.61%` buffer drops and `0.01%–0.05%` TTL drops, whereas `q-v5-frozen` drops loop events to `15.30`, `47.40`, `14.15`, `21.60` with `0.000%` loss. On `Toy-6`, `q-v4-online` averages `1932.25` loop events (`q-v0-online`: `22.15`).
- **Definition of `"35% util"` (`topologies.py: normalized_load`):**
  - Per-pair arrival rate computed analytically from target utilization `U = 0.35`:
    `load_0.35 = (0.35 * C_total) / (N_pairs * h_bar)`
    where `C_total = 2 * |E| * 100 pkt/s` and `h_bar` is the average unweighted shortest-path hop distance across all ordered pairs.
  - Exact normalized loads: `Toy-6 = 9.800`, `Abilene = 3.182`, `GEANT = 2.154`, `BA-15 = 7.039`, `BA-30 = 3.200 pkt/s/pair`.
  - Measured utilization (`simulator.py: metrics`): per directed link `l`, `u_l = l.busy / duration`; reported `avg_util = mean(u_l)`, `max_util = max(u_l)`.
- **Definition of `"online"` vs. `"frozen"` Policies:**
  - All RL agents first train for `25` episodes x `80 s` (`eps0 = 0.4 -> eps_min = 0.01`, decay `0.88`).
  - **`online`**: evaluated with `eps = 0.0` and `train = True` (continues updating `Q`-tables via `observe` and `observe_drop` during live evaluation).
  - **`frozen`**: evaluated with `eps = 0.0` and `train = False` (weights are locked after training; zero `Q`-table updates during testing, while `V5/V6` still observe local `q_loc(u,y)` locally at zero signaling overhead).
- **Replicates & Seeds (`config/seeds.yaml`):**
  - Each replicate `r in {0, ..., N-1}` is a fully independent training-and-evaluation unit:
    - Q-agent RNG seed: `5000 + r` (tuning: `6000 + r`).
    - Training traffic seed for episode `e`: `10000 + 100*r + e` (tuning: `20000 + 100*r + e`).
    - Paired evaluation traffic seed: `1000 + r` (shared identically across all policies via `f"{seed}-{s}-{d}"`, giving paired statistical samples).
  - Disjoint tuning uses `N=5` on `Toy-6` & `Abilene` only (loads `{12, 16, 20, 24}`, `15 x 60 s`) and transfers untouched to `GEANT`, `BA-15`, `BA-30`.
  - Official replicate counts: `N=20` (`35% util` & `Abilene load`), `N=10` (`GEANT load`), `N=30` (`Toy-6 failure`), `N=20` (`Abilene/GEANT failure`).

## 5. Code & Raw CSV Reference (Included in `reference_code_and_csvs/`)
- Suggested GitHub repo name for Data/Code Availability: `queue-decoupled-qrouting` (or `qd-qrouting`).
- Included directly inside `تحديثات/reference_code_and_csvs/` for exact number verification:
  - Simulator & models: `simulator.py`, `topologies.py`, `qrouting_v4.py`, `exp_qrouting_v5.py`, `exp_overhead_v5.py`, `seeds.yaml`
  - Raw CSVs & best JSON configs: `scalability_v4_raw.csv`, `load_abilene_v4_raw.csv`, `load_geant_v4_raw.csv`, `failure_v4_raw.csv`, `failure_load8_posthoc_raw.csv`, `tune_v4.csv`, `classical_enhanced_*.csv`, `qrouting_v5_*.csv`, `overhead_v5.csv`, `loop_ttl_summary.csv`, `best_configs_v4.json`, `classical_enhanced_best.json`, `qrouting_v5_best.json`.
