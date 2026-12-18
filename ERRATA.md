# Errata & Methodological Clarifications

This document records errata and clarifications for earlier preregistration and experimental documentation without modifying frozen text files (`results_v4_section.md` and `PREREGISTRATION_v4.md`).

---

### Erratum 1: Network Saturation Claim on GEANT at Load 16

- **Affected Text:**
  - `results_v4_section.md` (Section 5, Line 290):
    > *"Marked as post-hoc, added because load-16 failure runs on Abilene/GEANT are saturated (all policies ~25% loss on Abilene)."*
  - `PREREGISTRATION_v4.md` (Timeline / Amendments, Line 68):
    > *"Marked as post-hoc, added because load-16 failure runs on Abilene/GEANT are saturated (all policies ~25% loss on Abilene)."*

- **Imprecision:**
  The phrase *"load-16 failure runs on Abilene/GEANT are saturated"* is imprecise with respect to GEANT.

- **Ground-Truth Data (`results/failure_v4_raw.csv`):**
  1. **Abilene Network:** At load 16 (16 pkt/s/pair), single-link failures drive the network into deep uniform saturation across all evaluated routing policies:
     - Link 5-6 failure: `recompute_0.0` incurs 25.75% post-failure loss, `ecmp` 25.31%, `q-v0-online` 25.40%, `q-v2-online` 25.38%, `q-v4-online` 25.37%.
     - Link 3-6 failure: `recompute_0.0` incurs 24.71% loss, `ecmp` 21.10%, `q-v0-online` 22.38%, `q-v2-online` 19.80%, `q-v4-online` 21.51%.
     - Overall Abilene post-failure loss spans 19.8% to 25.8% (about 20–26% loss across all schemes).
  2. **GEANT Network:** By contrast, GEANT is **not uniformly saturated** at load 16; post-failure performance varies substantially across links and routing schemes:
     - Link 2-12 failure: `recompute_0.0` incurs 15.93% loss and `ecmp` incurs 10.60% loss, whereas Q-Routing policies maintain minimal packet loss: `q-v0-online` incurs only **0.61%**, `q-v2-online` incurs **0.88%**, and `q-v4-online` incurs **5.84%**.
     - Link 0-4 failure: `recompute_0.0` incurs 15.99% loss, `q-v4-online` 10.91%, `ecmp` 6.47%, `q-v0-online` 5.66%, and `q-v2-online` 5.63%.
     - Overall GEANT post-failure loss spans 0.6% to 16.0%.

- **Clarification:**
  The post-hoc load 8 experiment was primarily motivated by the deep saturation on Abilene at load 16, where link capacity exhaustion obscured transient recovery differences. On GEANT, while certain bottleneck links experience congestion under shortest-path baselines, the network as a whole is not uniformly saturated, and Q-Routing variants demonstrate effective local rerouting around failed links.
