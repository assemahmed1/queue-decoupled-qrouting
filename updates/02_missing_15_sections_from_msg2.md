# Standalone Paper Updates & Fixes (15-Section Rubric Alignment)

> **Purpose:** Separate update patch addressing every missing or structural discrepancy identified against the advisor's 15-section rubric, **without modifying any previously packaged archive (`paper_assets_bundle.zip` or `qrouting_v4_study_bundle*.zip`)**.

---

## 1. Status Matrix vs. Advisor's 15-Section Rubric

| # | Required Section | Fix Included in This Update |
|---|---|---|
| 1 | Title / Abstract / **Keywords** | Use `\textbf{Keywords---}` (or IEEE `\begin{IEEEkeywords}` + explicit Keywords line if custom template requires the exact heading). |
| 2 | Introduction | Retained; move problem definition and explicit objectives out into Sections II and III below. |
| 3 | **Problem Statement** | Added as a standalone section (`\section{Problem Statement}`). |
| 4 | **Research Objectives** | Added as a standalone section (`\section{Research Objectives}`) with numbered measurable objectives `O1–O5`. |
| 5 | **Related Work / Literature Review** | Expanded with explicit **Research Gap** synthesis paragraph tied directly to `Table III` (`tab:related_work`). |
| 6 | **Proposed Methodology** | Added as an explicit standalone section (`\section{Proposed Methodology}`) unifying workflow, decoupled formulation (`V5`), surprise adaptation (`V6`), and strict disjoint tuning/evaluation (`figP1_system_architecture`, `Algorithm 1`). |
| 7 | **Dataset and Experimental Setup** | Rewritten to explicitly explain why **no static tabular dataset, offline preprocessing, or feature selection exists**, defining SNDlib real topologies (`Abilene`, `GEANT`), synthetic scale-free topologies (`BA-15`, `BA-30`), `SimPy` Poisson traffic (`Load X`, `35% util`), `online`/`frozen`, and paired `config/seeds.yaml` replicates. |
| 8 | **AI/ML Model (Selection & Justification)** | Added as a dedicated section justifying **Distributed Tabular Reinforcement Learning (Q-Routing)** over supervised ML (`Decision Trees`, `SVM`, `CNN`) and heavy Deep RL (`DQN`). |
| 9 | Results and Evaluation | Keep current results mapped to `figP2`–`figP9` and `Tables IV–VIII` (metric focus: delay, loss, utilization, throughput, memory, lookup time). |
| 10 | **Discussion** | Separated cleanly into its own `\section{Discussion}` distinct from Limitations. |
| 11 | **Limitations** | Separated cleanly into `\subsection{Limitations}` / dedicated block for clarity. |
| 12 | Conclusion | Tightened to focus solely on validated findings. |
| 13 | **Future Work** | Promoted from a single sentence into an explicit standalone `\section{Future Work}` (`FW1–FW4`). |
| 14 | References | Keep existing IEEE-formatted references (`references.bib` + any additional references already in your draft). |
| 15 | **Advisor Sign-Off & Final Presentation** | Included below + standalone presentation deliverables in `paper_updates/`. |

---

## 2. Ready-to-Insert Text for Missing / Revised Sections (English)

### Replacement for Keywords Heading (Item 1)
> *Note:* Replace or supplement `\begin{IEEEkeywords}` with the heading **`Keywords`** if the advisor's template checks specifically for the word "Keywords":
>
> **Keywords:** Distributed Q-Routing, Packet-Level Routing Optimization, Reinforcement Learning, Queue Decoupling, Split-Horizon Feedback, Surprise-Adaptive Learning, Fault Tolerance, Discrete-Event Simulation.

---

### Section II — Problem Statement (Standalone)
Conventional shortest-path routing protocols (such as OSPF/Dijkstra) compute static minimum-hop or inverse-capacity paths that cannot respond to instantaneous queue build-ups, while equal-cost multipath (`ECMP`) splits traffic only across equal-length paths and degrades severely when links share bottlenecks (e.g., reaching `100.35 ± 0.46 ms` delay and `1.18%` loss for static Dijkstra on `GEANT` at `35%` utilization). Conversely, classic tabular Reinforcement Learning routing (`V0`, Boyan & Littman 1994) suffers from **queue-estimate coupling** and **learning-rate staleness** under realistic finite drop-tail FIFO buffers (`qlimit = 50` packets): stale transient queue delays become embedded inside long-term `Q`-values, and ping-pong echoes across neighbors introduce high cross-seed tail variance (`64.58 ± 14.60 ms` on `BA-30` vs. `37.52 ± 0.02 ms` for `ECMP`) as well as severe **frozen-policy collapse** once online updates are disabled (`1.95%`–`4.65%` packet loss across `Abilene`, `GEANT`, `BA-15`, and `BA-30`). Furthermore, aggressive constant step sizes or naive adaptations fail to reconcile conflicting objectives: converging reliably with near-zero tail variance in steady state while adapting within milliseconds to abrupt link failures and congestion spikes.

---

### Section III — Research Objectives (Standalone)
To resolve these failures under realistic packet-level discrete-event dynamics without centralized coordination, this study establishes five explicit research objectives:
1. **Objective O1 (Root-Cause Diagnosis & Tuned Baselines):** Quantify the failure modes of classic Q-Routing (`V0–V4`) under finite FIFO queues across real backbone (`Abilene`, `GEANT`) and scale-free (`BA-15`, `BA-30`) topologies, while tuning competitive distributed classical baselines (`LocalQueueECMP` and `DampedWCMP`) on strictly disjoint seeds for a fair comparison.
2. **Objective O2 (Queue Decoupling & Split-Horizon Estimation — `V5`):** Formulate a queue-decoupled estimator (`q_loc(u,y) + Q_down[u][d][y]`) with split-horizon echo exclusion (`z != u`) and per-tuple visit-decaying step size so routers react immediately to local queue buildup with zero signaling overhead while preserving loop-free downstream cost estimates.
3. **Objective O3 (Surprise-Driven Rapid Adaptation — `V6`):** Introduce a relative TD-error surprise boost (`rel_err > 0.25`) and drop-triggered step-size elevation (`alpha = 0.5`) to recover rapidly after link failures and saturation shifts without reintroducing steady-state oscillation.
4. **Objective O4 (Online & Frozen Stability Guarantee):** Eliminate frozen-policy packet drops (`0.000%` loss across all benchmark topologies at `35%` utilization) and eliminate heavy-tailed replicate outliers observed in `V0–V3`.
5. **Objective O5 (Lightweight Practical Overhead):** Verify that the proposed distributed architecture sustains sub-3 microsecond per-packet CPython forwarding decisions and `< 1 MB` per-network routing state memory up to 30-node scale-free topologies (`BA-30`).

---

### Addition to Section IV — Explicit Research Gap Statement (Literature Review)
> **Insert at the end of Related Work (right after referencing Table III / `tab:related_work`):**
>
> **Identified Research Gap:** As summarized in Table III (`tab:related_work`), existing reinforcement-learning routing studies exhibit four persistent methodological gaps: *(i)* classical tabular Q-Routing papers (`Boyan & Littman 1994`; `Choi & Yeung 1996`; `Kumar & Miikkulainen 1999`) predominantly evaluate regular `6x6` grids with idealized unbounded queues and static shortest-path baselines, masking buffer-overflow collapse and frozen-table failure; *(ii)* protocol-focused studies (`Bitaillou et al. 2019`; `Rovira-Sugranes et al. 2021`) omit systematic cross-topology frozen stability audits and rarely test link failures across multiple bottleneck edges; *(iii)* multi-agent deep RL simulators (`PRISMA 2022`; `Boltres et al. 2024`) rely on neural function approximation with orders-of-magnitude higher inference overhead and without contrasting against tuned adaptive classical multipath schemes; and *(iv)* almost none enforce disjoint tuning-vs-evaluation seeds or evaluate against tuned `LocalQueueECMP` and `DampedWCMP` baselines under paired traffic traces. This work directly closes these four gaps by introducing `V5` and `V6`, tuning enhanced classical baselines on disjoint seeds, and validating every design claim across 5 topologies, saturation sweeps, and Load 16/Load 8 link failures.

---

### Section V — AI/ML Model Selection & Justification (Dedicated Section)
#### Model Choice: Distributed Tabular Reinforcement Learning (Q-Routing)
This study employs **distributed per-node Tabular Q-Learning (Q-Routing)** rather than standard supervised machine learning classifiers/regressors (e.g., Decision Trees, Support Vector Machines, or Convolutional Neural Networks) or centralized Deep Reinforcement Learning (`DQN`/`PPO`). This architectural choice is justified by four fundamental properties of packet-level network routing:
1. **Absence of Ground-Truth Labels for Supervised Learning:** Supervised models (Decision Trees, SVM, CNN) require a static, pre-labeled training dataset of `(network_state -> optimal_next_hop)` pairs. In a dynamic packet network under unpredictable traffic bursts and link failures, optimal next-hop labels depend continuously on instantaneous queue lengths at downstream routers and cannot be pre-computed offline at packet granularity without running an oracle simulator across every failure combinatorial state.
2. **Distributed Local Decision-Making Without Global Telemetry:** Decision Trees/SVMs or centralized DRL agents require gathering global link-state features (`|E|` queue occupancies per packet decision) at a central controller, violating decentralized per-hop autonomy and adding control-plane latency. Tabular Q-Routing makes asynchronous hop-by-hop decisions using only local queue occupancy `q_loc(u,y)` and downstream hop-echo delays `Q_down[u][d][y]` piggybacked or echoed between direct neighbors.
3. **Sub-Microsecond / Low-Microsecond Inference & Tiny Memory Budget:** Router forwarding tables must operate at line rate. As measured in Table VIII (`figP9_overhead`), our tabular `V5/V6` forwarding lookup requires only **`1.60–2.54 µs`** per packet in CPython and **`18.1–703.9 KB`** total state memory across the entire network (`Toy-6` through `BA-30`), whereas deep neural forward passes (`CNN`/`DQN`) incur millisecond-scale CPU latency per packet without GPU batching.
4. **Online Closed-Loop Credit Assignment (`Q-Learning` Temporal Difference):** Unlike static supervised regression, Q-Routing continuously corrects path latency estimates via Temporal Difference echoes (`target = tx + prop + t_echo`), allowing `V6` to detect an abrupt `> 25%` delay spike or packet drop immediately after a link failure (`t_fail = 100 s`) and shift traffic away without retraining.

---

### Section VI — Dataset and Experimental Setup (Explicit Clarification)
> **Dataset Nature (Important Methodological Clarification):**
> Unlike supervised machine learning pipelines built on static offline CSV datasets (e.g., NSL-KDD or CIC-IDS), distributed online routing has **no static tabular dataset, no offline train/test row split, no missing-value imputation, and no feature scaling or feature-selection pipeline**. Instead, packet streams are generated **on the fly** inside a continuous-time packet-level **SimPy discrete-event simulator** running over real and synthetic network topology graphs:
- **Network Topologies (Table I):** Real Internet backbone topologies parsed from SNDlib native specifications — **Abilene** (`12` nodes, `15` bidirectional links) and **GÉANT** (`22` nodes, `36` links) — paired with a diagnostic **Toy-6** ring-chord graph (`6` nodes, `7` links) and Barabási–Albert scale-free graphs **BA-15** (`15` nodes, `36` links) and **BA-30** (`30` nodes, `81` links). All directional links have symmetric capacity `100 pkt/s`, propagation delay `5 ms`, finite drop-tail FIFO queue buffer `q_limit = 50 packets`, packet size `1.0`, and `TTL = 64` hops.
- **Traffic Model (`Load X` & `35% Utilization`):** For every ordered source-destination pair `(s, d)` (`s != d`, totaling `N_pairs = |V|(|V|-1)` streams), packet arrivals follow an independent Poisson process (`expovariate(rate)`). On `Toy-6`, nominal load level `X` equals `X pkt/s/pair`; on `Abilene`, `GEANT`, `BA-15`, and `BA-30`, nominal `"Load X"` (`X in {8, 12, 16, 20, 24, 28}`) maps to a target average link utilization of `X / 28` via `rate = topologies.normalized_load(G, X / 28.0)` (e.g., `Abilene X=16 -> 5.195 pkt/s/pair`, `X=28 -> 9.091`; `GEANT X=16 -> 3.516`). At `35%` utilization (`load_0.35 = (0.35 * C_total) / (N_pairs * h_bar)`), exact rates are `9.800` (`Toy-6`), `3.182` (`Abilene`), `2.154` (`GEANT`), `7.039` (`BA-15`), and `3.200 pkt/s/pair` (`BA-30`).
- **Loop & Drop Diagnostics (`loop_ttl_summary.csv`, `figP10_loops_ttl`):** The simulator tracks `loop_events` (revisits) alongside `drops_buffer`, `drops_ttl`, and `drops_linkdown`, confirming that `V5/V6` collapse frozen-mode loops from `4,987–39,242` (`V0 frozen`) down to `14–47` with `0.000%` drops.
- **Disjoint Tuning, Independent Replicates, & Online vs. Frozen Modes (`config/seeds.yaml`):** Every replicate `r in {0, ..., N-1}` is an independent end-to-end training-and-evaluation unit (exploration RNG seed `5000+r`, training traffic `10000+100*r+e` over `25 episodes x 80s`). Hyperparameters for `V0–V6` and enhanced classical baselines (`LocalQueueECMP`, `DampedWCMP`) are tuned strictly on disjoint tuning seeds (`N=5`, loads `{12,16,20,24}`, `15x60s`) on `Toy-6` and `Abilene` only, then transferred untouched to `GEANT`, `BA-15`, and `BA-30`. Evaluation executes paired traffic traces (`1000+r`) in both **`online`** mode (`train=True, eps=0.0`, continuous updates) and **`frozen`** mode (`train=False, eps=0.0`, Q-table locked after training).

---

### Section VII — Proposed Methodology (Explicit Structural Wrapper)
1. **End-to-End Pipeline:** Hyperparameter selection on disjoint tuning seeds (`figP6_unified_tuning`, `Table II`) -> independent training across `N` replicates -> paired evaluation across (`i`) cross-topology 35% utilization (`online` & `frozen`), (`ii`) offered load sweeps (`12–28`), (`iii`) abrupt link failures (`t_fail = 100 s` at saturated Load 16 and below-saturation Load 8), and (`iv`) memory/lookup overhead profiling (`figP9_overhead`).
2. **Baseline Spectrum (`V0–V4` & Tuned Classical):** Contrast vanilla shortest path (`Dijkstra`), multipath (`ECMP`), queue-aware periodic (`Damped Dijkstra 1s`), tuned heuristic multipath (`LocalQueueECMP`, `DampedWCMP`), and progressive tabular Q-Routing ablations (`V0` original, `V1` low fixed `alpha=0.2`, `V2` visit-decaying `alpha`, `V3` softmax exploration, `V4` softmax+decay).
3. **Proposed Architecture (`V5` & `V6`, `figP1_system_architecture` & `Algorithm 1`):**
   - **`V5` (Queue-Decoupled Split-Horizon):** Separates `q_loc(u,y) = |queue(u,y)| / rate(u,y)` (observed locally with zero signaling overhead) from `Q_down[u][d][y]`, initialized via hop heuristic `0.015 * (1 + hops(y,d))` and updated via split-horizon echo `t_echo = min_{z in N(v) \ {u}} (q_loc(v,z) + Q_down[v][d][z])` (computed by neighbor `v` and requiring feedback/piggybacking in a physical network) using per-tuple visit decay `alpha = max(0.05, 0.5 / (1 + visits/50))`.
   - **`V6` (Surprise-Adaptive Learning & Drop Boost):** Triggers adaptive step elevation up to `alpha = 0.5` whenever relative TD surprise exceeds `25%` (`|target - Q_down| / max(Q_down, 0.015) > 0.25`) or upon packet drops (`ObserveDrop` sets `alpha = 0.5`), paired with `drop_penalty` tuning (`0.5 s` on Abilene).

---

### Section IX & X — Separated Discussion & Limitations
- **Discussion (Standalone Interpretation):** Analyze *why* queue decoupling eliminates `V0–V3` tail variance (`Table IV` & `figP7_replicate_variance`) and eliminates frozen-policy drops (`0.000%` vs `1.95%–4.65%` for `V0 frozen`), explain why `V5/V6` outperform tuned `LocalQueueECMP` across all 5 topologies (`p_t < 0.0001` via paired tests in `Table V`), and contrast steady-state optimality (`V5` slightly lower mean delay on `Toy-6`: `28.41 ms` vs `28.64 ms`) against post-failure recovery where `V6` achieves dramatic gains under congestion (`Abilene 3-6` Load 16: `156.1 ms` vs `210.0 ms` for `V5` and `403.2 ms` for `ECMP`). Also highlight load-saturation boundaries (`Abilene` saturates near ~20–26% loss at Load 16 failures while `GEANT` spans `0.01%–15.99%` loss depending on edge criticality).
- **Limitations (Explicitly Separated):** (1) Simulation-only evaluation in `SimPy` with idealized propagation (`5 ms` per hop) and symmetric `100 pkt/s` links rather than hardware testbeds (`Mininet`/physical P4 switches); (2) homogeneous Poisson packet flows without bursty self-similar/TCP closed-loop congestion control; (3) no empirical comparison against Deep RL agents (`DQN`/`PPO`/`PRISMA`) within the exact same simulator loop; (4) tabular state size scales as `O(|V| * |E|)` (`703.9 KB` on `BA-30`), motivating function approximation only for `>1000`-node AS topologies.

---

### Section XII — Future Work (Standalone Section)
1. **FW1 (TCP & Heavy-Tailed Traffic Integration):** Evaluate `V5`/`V6` under closed-loop TCP congestion control and bursty Pareto/ON-OFF traffic flows in `ns-3` or hardware-emulated `Mininet` environments.
2. **FW2 (Direct Deep-RL Benchmark):** Benchmark tabular `V5/V6` against packet-level Graph Neural Network / `DQN` models (`PRISMA`, `Boltres et al.`) under matched lookup latency and memory constraints.
3. **FW3 (Hierarchical / Prefix Aggregation for Large AS Topologies):** Reduce `Q_down` table growth on `>100`-node networks by clustering destinations by BGP prefix/subnet rather than flat per-node keys.
4. **FW4 (Heterogeneous Link Capacities & Multi-Class QoS):** Extend queue-decoupled delay states with weighted multi-queue priorities and loss-sensitive SLA penalties for mixed real-time and bulk flows.

---

## 3. Advisor Action Checklist (Before Final Submission)
1. **Confirm Specific Algorithm Approval:** Your advisor's list explicitly includes *"Machine Learning for Routing Optimization"*, so confirm explicitly that **Tabular Q-Routing (Reinforcement Learning)** satisfies the requirement (Section V in `paper_sections_patch.tex` gives full academic justification vs Decision Trees/SVM/CNN).
2. **Confirm Formatting Template:** Ask whether standard **IEEE two-column (`IEEEtran`)** is approved or if an institution-specific single-column Word/LaTeX template is mandatory.
3. **Final Presentation:** Use the newly generated **`paper_updates/final_presentation.pdf`** (and editable **`final_presentation_slides.tex`** / **`final_presentation_outline.md`**) included alongside this patch.
