# Final Research Presentation Outline (12 Slides)

Designed directly from the unified `V0–V6` assets (`paper_assets/figures/` and `paper_assets/tables/`). You can present `final_presentation.pdf` directly, compile `final_presentation_slides.tex` via Overleaf/Beamer, or copy these slides into PowerPoint/Google Slides.

---

## Slide 1 — Title Slide
- **Title:** Queue-Decoupled and Surprise-Adaptive Distributed Q-Routing (`V5` & `V6`): Eliminating Tail Instability and Frozen-Policy Collapse under Finite Buffers
- **Metadata:** Author(s), Affiliation, Date / Course / Advisor Name
- **Subtitle:** Packet-Level Discrete-Event Evaluation Across 5 Topologies, Tuned Classical Baselines, Load Sweeps & Link Failures

## Slide 2 — Problem Statement
- **Static Protocols Fail Dynamic Loads:** Static Dijkstra reaches `100.35 ± 0.46 ms` delay (`1.18%` loss) on `GEANT` at `35%` utilization; `ECMP` only balances equal-hop paths.
- **Classic Q-Routing (`V0`) Breaks Under Finite Queues (`qlimit=50`):**
  - Couples transient queue wait into `Q`-values -> severe replicate outliers (`64.58 ± 14.60 ms` on `BA-30`).
  - **Frozen-Mode Collapse:** `1.95%` loss on `Abilene`, `2.09%` on `GEANT`, `1.33%` on `BA-15`, `4.65%` on `BA-30`.
- **Conflict:** High `alpha` causes oscillation; low/decaying `alpha` slows recovery after link failures.

## Slide 3 — Research Objectives & Related Work Gap
- **5 Research Objectives (`O1–O5`):**
  - `O1`: Root-cause ablation (`V0–V4`) + fairly tuned classical baselines (`LocalQueueECMP`, `DampedWCMP`).
  - `O2`: Queue decoupling + split-horizon echoes (`V5`).
  - `O3`: Surprise-adaptive `alpha` & drop boost (`V6`).
  - `O4`: Zero frozen-policy loss (`0.000%`) across all 5 topologies.
  - `O5`: Sub-3 µs lookup latency and `< 1 MB` memory up to 30 nodes.
- **Research Gap (`Table III`):** Prior studies used `6x6` grids, unbounded queues, untuned baselines, and lacked frozen-stability audits or paired statistical tests.

## Slide 4 — AI/ML Model Justification & "Dataset" Nature
- **Why Distributed Tabular RL (`Q-Routing`) instead of Decision Trees / SVM / CNN / DQN?**
  - **No Pre-Labeled Dataset:** Optimal next-hops shift continuously with downstream queues; supervised training labels do not exist offline.
  - **Decentralized Autonomy:** Zero global telemetry or central SDN controller needed per packet.
  - **Microsecond Speed:** `1.60–2.54 µs/pkt` and `≤ 703.9 KB` (`Table VIII`) vs. millisecond neural CPU inference.
- **"Dataset" Clarification:** Real SNDlib topologies (`Abilene` 12n/15e, `GEANT` 22n/36e) + `Toy-6`, `BA-15`, `BA-30` (`fig01_topologies`) driven by `SimPy` Poisson arrivals (`100 pkt/s`, `5 ms`, `qlimit=50`), strictly zero static preprocessing/feature selection.

## Slide 5 — Experimental Protocol & Paired Statistical Design
- **Visual:** `fig01_topologies` (5 benchmark topologies).
- **Strict Anti-Leakage Design (`config/seeds.yaml`):**
  - Disjoint tuning on `Toy-6` & `Abilene` only (`N=5`, loads `12–24`), transferred untouched to `GEANT`, `BA-15`, `BA-30`.
  - Independent replicates (`N=20` @ `35% util` & `Abilene load`; `N=10` @ `GEANT load`; `N=30` Toy failures).
  - Exact paired evaluation traces (`1000+r`) -> Paired `t`-test, Wilcoxon signed-rank, Cohen's `d_z`.
  - Both **`online`** (`train=True, eps=0`) and **`frozen`** (`train=False, eps=0`) tests.

## Slide 6 — Proposed Architecture: V5 & V6 (`figP1_system_architecture` + Algorithm 1)
- **Visual:** `figP1_system_architecture`
- **`V5` (Queue-Decoupled + Split-Horizon):**
  - `est(u,d,y) = q_loc(u,y) + Q_down[u][d][y]` (`q_loc` observed locally at zero overhead; split-horizon echo `t_echo` excludes sender `u` and requires feedback/piggybacking in a real network).
- **`V6` (Surprise-Adaptive Learning & Drop Boost):**
  - Boosts `alpha` up to `0.5` when relative TD error `> 25%` or on packet drop (`P_drop = 0.5 s` Abilene-tuned; `Toy-6 V6` uses `1.0 s`).

## Slide 7 — Cross-Topology Performance & Frozen Stability (`figP2` & `Table IV`)
- **Visual:** `figP2_cross_topology_35util`
- **Results (`35%` util, `N=20`):**
  - **`V5` & `V6` achieve lowest delay across ALL 5 topologies:** e.g. `GEANT`: `45.08 ms` (`V5`) / `45.12 ms` (`V6`) vs. `46.83 ms` (`V4`), `49.26 ms` (`LocalQueueECMP`), `54.60 ms` (`ECMP`), `100.35 ms` (`Dijkstra`).
  - **Frozen Stability:** `0.000%` loss across all 5 topologies (`45.06 ms` V5 frozen on GEANT vs `66.66 ms, 2.09% loss` V0 frozen).
  - **Paired Stats (`Table V`):** All 20 comparisons vs `ECMP`, `LocalQueueECMP`, and `V4` are statistically significant (`p_t < 0.0001` on `Toy-6`, `Abilene`, `GEANT`, `BA-15`, and `< 0.013` on `BA-30`).

## Slide 8 — Tail Variance Collapse & Disjoint Tuning (`figP7` & `figP6`)
- **Visual:** `figP7_replicate_variance` (+ mention `figP6_unified_tuning`)
- `V0–V3` exhibit catastrophic outlier replicates (`~79–142 ms` on `BA-15`/`BA-30`/`GEANT`).
- `V5` and `V6` collapse replicate variance to near-deterministic bounds (`±0.01–0.05 ms` CIs across all 5 topologies).

## Slide 9 — Load Sweeps & Utilization Efficiency (`figP3` & `figP8`)
- **Visual:** `figP3_unified_load_sweeps` (X-axis = nominal load `X`, target util `X/28` via `normalized_load(G, X/28)`)
- At pre-saturation `Load 16` (`5.195 pkt/s/pair` Abilene, `3.516` GEANT):
  - `Abilene`: `V6 = 77.7 ms`, `V5 = 78.2 ms` (`0.00%` loss) vs `DampedWCMP = 104.2 ms`, `V4 = 178.1 ms (1.81% loss)`, `ECMP = 207.5 ms (2.62% loss)`.
  - `GEANT`: `V5 = 60.2 ms`, `V6 = 61.0 ms` (`0.00%` loss) vs `DampedWCMP = 79.6 ms`, `V4 = 165.8 ms (2.38% loss)`, `ECMP = 223.7 ms (7.92% loss)`.

## Slide 10 — Link-Failure Recovery: Load 16 & Load 8 (`figP4` & `figP5`)
- **Visual:** `figP4_unified_link_failures`
- `V6` excels during congestion/failure shocks:
  - `Abilene (3-6)` Load 16: `V6 = 156.1 ms` vs `V5 = 210.0 ms`, `ECMP = 403.2 ms`, `Recompute 0s = 503.6 ms`.
  - `GEANT (2-12)` Load 16: `V5 = 69.9 ms (0.02% loss)`, `V6 = 70.9 ms (0.01% loss)` vs `DampedWCMP = 102.6 ms`, `ECMP = 214.3 ms (10.60% loss)`.
  - Below-saturation `Load 8`: `V5` & `V6` match/beat `Recompute 0s` and `DampedWCMP` (`44.2 ms` on `GEANT 2-12` vs `50.5 ms` Recomputation).

## Slide 11 — Overhead Scalability (`figP9_overhead` & `Table VIII`)
- **Visual:** `figP9_overhead`
- Memory remains compact: `18.1 KB` (`Toy-6`), `81.5 KB` (`Abilene`), `282.3 KB` (`GEANT`), `703.9 KB` (`BA-30`).
- Per-packet CPython forwarding decision stays below **`2.54 µs/pkt`** across all graphs.

## Slide 12 — Discussion, Limitations, Conclusion & Future Work
- **Summary of Contributions:** `V5` & `V6` outperform tuned classical baselines (`LocalQueueECMP`, `DampedWCMP`) and prior Q-Routing (`V0–V4`), eliminate frozen-mode drops, and run in `< 3 µs` / `< 0.71 MB`.
- **Limitations:** `SimPy` idealized uniform `100 pkt/s` links, Poisson open-loop traffic, analytical-only comparison to `DQN/GNN`, `O(|V||E|)` tabular scaling.
- **Future Work:** `ns-3`/`Mininet` TCP evaluation, matched `DQN` latency-budget benchmarks, hierarchical BGP prefix aggregation, multi-class QoS.
