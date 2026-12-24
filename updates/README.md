# Updated Paper Package & Missing Specs (`updates/`)

Contains all **corrected ground-truth specifications**, **15-section rubric additions**, **updated reference CSVs (including `loop_ttl_summary.csv`)**, and **presentation materials** aligned with the latest Dec 21 fixes (`X/28` load mapping, echo piggybacking clarification, Load-8 `DampedWCMP`, and `figP10_loops_ttl`):

1. **`01_missing_specs_from_msg1.md`** — Publication venue recommendation (`IEEEtran`), author placeholders, `V5`/`V6` contributions, exact `Load X -> normalized_load(G, X/28)` definition, echo piggybacking vs. local zero overhead, `loop_ttl_summary.csv` numbers, and full seed/replicate methodology.
2. **`02_missing_15_sections_from_msg2.md`** & **`02_missing_15_sections_from_msg2.tex`** — Ready-to-insert missing/revised sections matching the 15-section rubric (`Keywords`, `Problem Statement`, `Research Objectives`, `Related Work Research Gap`, `AI/ML Model Justification`, `Dataset & Experimental Setup`, `Proposed Methodology`, separated `Discussion` & `Limitations`, `Future Work`).
3. **`03_final_presentation.pdf`** + **`03_final_presentation_slides.tex`** + **`03_final_presentation_outline.md`** — 12-slide presentation materials aligned with `paper_assets/figures/`.
4. **`reference_code_and_csvs/`** — Core simulator, experiment, and plotting scripts (`simulator.py`, `topologies.py`, `qrouting_v4.py`, `exp_qrouting_v5.py`, `exp_overhead_v5.py`, `build_paper_assets.py`, `plots_v4.py`, `seeds.yaml`, `README.md`) plus all raw result CSVs including `loop_ttl_summary.csv` and `overhead_v5.csv`.
