# Unified Paper Assets Folder (`paper_assets/`)

All figures and tables in this directory present the unified study from **V0 through V6** alongside classical (`Dijkstra`, `ECMP`, `Damped Dijkstra`) and tuned classical (`LocalQueueECMP`, `DampedWCMP`) baselines. No V0-only or V0–V4-only figures remain.

## Directory Contents
- **`figures/`** (10 unified figures, each in `.pdf`, `.svg`, and 300-dpi `.png` + `captions_paper.md`):
  1. `fig01_topologies` — Topology Suite (Toy-6, Abilene, GEANT, BA-15, BA-30)
  2. `figP1_system_architecture` — System Model Diagram (V5 & V6)
  3. `figP2_cross_topology_35util` — 35% Util Across 5 Topologies (Online & Frozen)
  4. `figP3_unified_load_sweeps` — Abilene & GEANT Load Sweeps (Delay & Loss)
  5. `figP4_unified_link_failures` — Link Failures at Load 16 & Load 8 (Delay & Loss)
  6. `figP5_gain_summary` — Delay Reduction Gain (%) Summary Matrix
  7. `figP6_unified_tuning` — Disjoint Tuning Comparison Across V0..V6
  8. `figP7_replicate_variance` — Replicate Variance Across V0..V6 + ECMP
  9. `figP8_util_throughput` — Throughput & Avg Link Utilization vs. Load
  10. `figP9_overhead` — Memory & Lookup Latency Overhead (Dijkstra, ECMP, V0-V4, V5/V6)
  11. `figP10_loops_ttl` — Packet Loop Events & Buffer/TTL Drop Breakdown (35% Util, N=20)
- **`tables/`**: `all_paper_tables.tex` & `all_paper_tables.md` (**Tables I–VIII**: Topologies, Sim Parameters & Hyperparameters, Related Work Matrix, 35% Util Results, Paired Statistical Tests, Load Sweeps, Load 16 & Load 8 Failures, Overhead — all computed programmatically from code/CSVs).
- **`algorithms.tex`**: LaTeX pseudocode for Algorithm 1 (`V5` & `V6`).
- **`references.bib`**: 12 verified BibTeX citations.
- **`latex_setup_snippet.tex`**: Ready-to-use LaTeX package imports and `\includegraphics` / `\input` wiring hints (without paper prose).
