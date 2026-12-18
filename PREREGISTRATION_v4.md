# Preregistration v4: Tabular Q-Routing Algorithmic Variants

**Date:** 2026-11-21  
**Status:** Frozen prior to experiment execution (Anti-Cherry-Picking Protocol).

---

## 1. Algorithmic Variants Under Test

All variants subclass the standard Policy interface and preserve identical loop detection and TTL handling. The base update rule follows tabular Q-Routing:
$$Q_x(d, y) \leftarrow (1 - \alpha) Q_x(d, y) + \alpha (t_{\text{hop}} + \min_{z} Q_y(d, z))$$
When drops occur, the update is:
$$Q_x(d, y) \leftarrow (1 - \alpha) Q_x(d, y) + \alpha (\text{drop\_penalty})$$

The variants are:
1. **V0 (Original Baseline):** Fixed learning rate $\alpha = 0.5$, greedy next-hop selection ($\arg\min_y Q_x(d, y)$ during evaluation, $\epsilon$-greedy during training with $\epsilon_0=0.4$ decaying to 0.01), `drop_penalty = 1.0`.
2. **V1 (Low Alpha):** Fixed low learning rate $\alpha \in \{0.1, 0.2\}$, greedy selection ($\arg\min$), default `drop_penalty = 1.0`.
3. **V2 (Alpha Decay):** Learning rate decaying per state-action-destination tuple:
   $$\alpha_t(x, d, y) = \max\left(0.05, \frac{0.5}{1 + \text{visits}(x, d, y) / 50}\right)$$
   Greedy selection ($\arg\min$), default `drop_penalty = 1.0`.
4. **V3 (Softmax Routing):** Exploration / multipath routing via Boltzmann/softmax distribution:
   $$P(y) = \frac{\exp(-Q_x(d, y) / \tau)}{\sum_{y' \in \text{neighbors}} \exp(-Q_x(d, y') / \tau)}$$
   Temperature $\tau \in \{0.002, 0.005, 0.01, 0.02\}$ seconds. Softmax sampling is active during both training and evaluation (using policy's own seeded RNG), with default $\alpha = 0.5$ and `drop_penalty = 1.0`.
5. **V4 (Softmax + Tuned Alpha):** Combines softmax temperature $\tau \in \{0.002, 0.005, 0.01, 0.02\}$ with the best alpha mechanism identified in V1 or V2 on tuning seeds.
6. **Drop Penalty Tuning (Best Variant):** Evaluates `drop_penalty` $\in \{0.5, 1.0, 2.0\}$ on the overall best variant from V1–V4 on tuning seeds.

---

## 2. Tuning Protocol and Selection Rule

- **Tuning Topologies:** Toy-6 and Abilene.
- **Tuning Loads:** Nominal loads $\{12, 16, 20, 24\}$ (mapped via `normalized_load(G, l/28.0)` on Abilene).
- **Tuning Seeds (Strictly Disjoint from Evaluation):**
  - Replicates: $N = 5$ independent training replicates per configuration.
  - Evaluation traffic base seed: `100 + rep`.
  - Training traffic base seed: `20000 + 100*rep + ep`.
  - Training RNG base seed: `6000 + rep`.
- **Selection Metric:** Configuration with the lowest mean end-to-end delay averaged over all four tuning loads $\{12, 16, 20, 24\}$. Packet loss serves as tie-breaker.
- **Transferred Tuning:** The optimal hyperparameter configuration tuned on Abilene is transferred directly to GEANT, BA-15, and BA-30 for the final evaluation (no tuning on evaluation seeds).
- **Log Destination:** The entire grid of tuning results is saved to `results/tune_v4.csv`.

---

## 3. Evaluation Protocol

- **Evaluation Seeds (Disjoint from Tuning):**
  - Evaluation traffic base seed: `1000 + rep`.
  - Training traffic base seed: `10000 + 100*rep + ep`.
  - Training RNG base seed: `5000 + rep`.
- **Replicate Count:** $N = 20$ independent replicates for topologies (Abilene, Toy-6, BA-15, BA-30) and $N = 10$ or $20$ for GEANT.
- **Baselines (Strictly Unchanged):**
  - Static Dijkstra.
  - Non-learning ECMP.
  - Damped queue-aware Dijkstra (`dyn-1s-a0.1`: 1 s recomputation, EMA $\alpha=0.1$).
- **Statistical Testing:**
  - Paired comparisons against ECMP and against Damped Dijkstra.
  - Both two-sided paired Student's t-test and Wilcoxon signed-rank test.
  - Holm-Bonferroni correction applied across the family of variants compared.
  - Practical significance threshold: relative difference $> 2\%$.
  - Classification: Win (statistically significantly lower delay), Loss (statistically significantly higher delay), or Tie.
  - Metric caveat: Delay is computed on delivered packets only; packet loss and throughput are reported alongside delay.

---

## 4. Execution Order Notes & Deviations

- **Execution Order Change (2026-11-23):** Task 4 (link failure evaluation on Toy-6, Abilene, and GEANT) is scheduled and executed prior to the Task 3(b) GEANT load sweep. This is an execution-order schedule change only. All variants, loads, seeds, $N$, topologies, and selection rules remain strictly identical to the preregistered protocol.
- **Post-Hoc Link Failure Experiment (2026-11-23):** Marked as post-hoc, added because load-16 failure runs on Abilene/GEANT are saturated (all policies ~25% loss on Abilene). Evaluates link failure at load 8 (below saturation) on Abilene (links 5-6 and 3-6) and GEANT (links 0-4 and 2-12), N=20 replicates, policies V0, V2, ECMP, recompute_0.0 only. Same timing (fail at t=100s, dur=300s, sim_time=600s) and evaluation metrics.


