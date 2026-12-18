"""analyze_v4.py - Statistical analysis and report generation for Q-Routing v4 study.

Auto-generates:
  - results_v4_section.md (markdown tables with mean +- 95% CI, win/tie/loss lists vs ECMP and damped Dijkstra)
  - figures/fig_v4_variants_scalability.png / .pdf
Strict adherence to anti-cherry-picking rules and non-causal language.
"""
import copy
import json
import math
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy.stats as st

import common
from common import PROJ, RES, FIG, paired, holm, tci, fmt_p

SCAL_CSV = os.path.join(RES, "scalability_v4_raw.csv")
LOAD_AB_CSV = os.path.join(RES, "load_abilene_v4_raw.csv")
LOAD_GE_CSV = os.path.join(RES, "load_geant_v4_raw.csv")
FAIL_CSV = os.path.join(RES, "failure_v4_raw.csv")
BEST_JSON = os.path.join(RES, "best_configs_v4.json")
OUT_MD = os.path.join(PROJ, "results_v4_section.md")


def run_analysis():
    md = []
    w = md.append

    w("# Results for Tabular Q-Routing Algorithmic Variants (v4 Study)\n")
    w("This section reports empirical evaluations of algorithmic variants V0 to V4 against standard baselines (Dijkstra, ECMP, and Damped Dijkstra). All statistics are derived directly from experimental data files.\n")

    # 1. Tuning summary & V2 evaluation behavior
    if os.path.exists(BEST_JSON):
        with open(BEST_JSON) as f:
            best_cfg = json.load(f)
        w("## 1. Hyperparameter Tuning on Tuning Seeds\n")
        w("Hyperparameters were tuned strictly on disjoint tuning seeds (traffic base 20000, RNG base 6000, eval base 100) across loads {12, 16, 20, 24} (N=5 replicates per cell). The winning configuration per variant was selected by minimizing average delay across loads, with loss as tie-breaker.\n")
        w("| Topology | Variant | Selected Configuration | Tuning Avg Delay (ms) | Tuning Loss (%) |\n|---|---|---|---|---|")
        for topo in ["toy", "abilene"]:
            for v in ["V0", "V1", "V2", "V3", "V4"]:
                c = best_cfg[topo][v]
                w(f"| {topo.capitalize()} | {v} | `{c['name']}` (α={c['alpha']}, decay={c['alpha_decay']}, softmax={c['softmax']}, τ={c['tau']}, dp={c['drop_penalty']}) | {c['tune_avg_delay']*1000:.2f} | {c['tune_loss']*100:.2f}% |")
            ov = best_cfg[topo]["overall_best"]
            w(f"| **{topo.capitalize()} Best** | **Overall** | **`{ov['name']}`** | **{ov['tune_avg_delay']*1000:.2f}** | **{ov['tune_loss']*100:.2f}%** |")
        w("\nConfigurations selected on Abilene were transferred to GEANT, BA-15, and BA-30 without per-topology re-tuning.\n")

    w("### Mechanism Note: V2 Alpha and Visit Counters at Evaluation Time\n")
    w("Under the evaluation protocol, trained Q-tables are transferred to evaluation policies (`eval_policy_v4`). For variant V2 (alpha decay), the per-entry visit counters `visits(u, d, v)` are initialized to zero at the start of evaluation. Consequently, during online evaluation (`q-v2-online`), learning resumes with `alpha_0 = max(0.05, 0.5 / (1 + 0/50)) = 0.50`, decaying per forwarded packet as visits accumulate. In frozen evaluation (`q-v2-frozen`), learning is disabled (`train=False`, effective alpha = 0.00).\n")
    w("All statistical hypothesis families apply Holm-Bonferroni correction over the total number of variants compared simultaneously against each baseline.\n")

    # 2. Task 3(a): 35% utilization across 5 topologies
    if os.path.exists(SCAL_CSV):
        df_sc = pd.read_csv(SCAL_CSV)
        w("## 2. Benchmark Topologies at 35% Utilization (Task 3a)\n")
        w(f"Evaluated on official evaluation seeds (N={df_sc.rep.nunique()} independent training replicates). Statistical tests against ECMP and Damped Dijkstra use paired t-tests and Wilcoxon signed-rank tests with Holm-Bonferroni correction across the family of variants tested; a difference is categorized as win/loss only if both tests reject at p < 0.05 and the relative difference exceeds 2%.\n")

        topos = [t for t in ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"] if t in df_sc.topology.unique()]
        pols = ["dijkstra", "ecmp", "dyn-1s-a0.1"]
        for v in ["v0", "v1", "v2", "v3", "v4"]:
            pols.extend([f"q-{v}-online", f"q-{v}-frozen"])

        pol_labels = {
            "dijkstra": "Dijkstra (static)",
            "ecmp": "ECMP",
            "dyn-1s-a0.1": "Damped Dijkstra (1s, α=0.1)",
            "q-v0-online": "V0 Online (original)",
            "q-v0-frozen": "V0 Frozen",
            "q-v1-online": "V1 Online (low α)",
            "q-v1-frozen": "V1 Frozen",
            "q-v2-online": "V2 Online (decay α)",
            "q-v2-frozen": "V2 Frozen",
            "q-v3-online": "V3 Online (softmax)",
            "q-v3-frozen": "V3 Frozen",
            "q-v4-online": "V4 Online (softmax + tuned α)",
            "q-v4-frozen": "V4 Frozen",
        }

        # Table of Delay
        w("### Mean End-to-End Delay (ms ± 95% CI)\n")
        w("| Policy | " + " | ".join(topos) + " |\n|---|" + "|".join(["---"] * len(topos)) + "|")
        for p in pols:
            row = [pol_labels.get(p, p)]
            for t in topos:
                sub = df_sc[(df_sc.topology == t) & (df_sc.policy == p)]
                if not sub.empty:
                    m, _, ci, _ = tci(sub.avg_delay.values * 1000)
                    row.append(f"{m:.2f} ± {ci:.2f}")
                else:
                    row.append("-")
            w("| " + " | ".join(row) + " |")

        # Table of Loss
        w("\n### Packet Loss (% ± 95% CI)\n")
        w("| Policy | " + " | ".join(topos) + " |\n|---|" + "|".join(["---"] * len(topos)) + "|")
        for p in pols:
            row = [pol_labels.get(p, p)]
            for t in topos:
                sub = df_sc[(df_sc.topology == t) & (df_sc.policy == p)]
                if not sub.empty:
                    m, _, ci, _ = tci(sub.loss.values * 100)
                    row.append(f"{m:.3f} ± {ci:.3f}")
                else:
                    row.append("-")
            w("| " + " | ".join(row) + " |")

        # Statistical comparisons vs ECMP and vs Damped Dijkstra
        w("\n### Statistical Verdicts vs. ECMP (Delay, Holm-corrected, >2% effect)\n")
        for t in topos:
            sub_t = df_sc[df_sc.topology == t]
            ecmp_vals = sub_t[sub_t.policy == "ecmp"].sort_values("rep").avg_delay.values
            res_v = []
            tested_pols = [p for p in pols if p.startswith("q-")]
            raw_p, raw_pw, diffs = {}, {}, {}
            for p in tested_pols:
                p_vals = sub_t[sub_t.policy == p].sort_values("rep").avg_delay.values
                if len(p_vals) == len(ecmp_vals) and len(p_vals) > 0:
                    r = paired(ecmp_vals, p_vals)
                    raw_p[p] = r["p_t"]
                    raw_pw[p] = r["p_w"] if r["p_w"] == r["p_w"] else 1.0
                    diffs[p] = (np.mean(p_vals) - np.mean(ecmp_vals), np.mean(ecmp_vals))
            adj_p = holm(raw_p)
            adj_pw = holm(raw_pw)
            for p in tested_pols:
                if p in adj_p:
                    d_ms, mean_ref = diffs[p][0] * 1000, diffs[p][1] * 1000
                    rel = abs(d_ms) / max(mean_ref, 1e-6)
                    sig = adj_p[p] < 0.05 and adj_pw[p] < 0.05 and rel > 0.02
                    verdict = "TIE"
                    if sig:
                        verdict = "WIN (lower delay)" if d_ms < 0 else "LOSS (higher delay)"
                    res_v.append(f"  - **{pol_labels.get(p, p)}**: {verdict} (Δ={d_ms:+.2f} ms, Holm p_t={fmt_p(adj_p[p])}, p_w={fmt_p(adj_pw[p])})")
            w(f"\n**{t} vs. ECMP:**\n" + "\n".join(res_v))

        w("\n### Statistical Verdicts vs. Damped Dijkstra (dyn-1s-a0.1)\n")
        for t in topos:
            sub_t = df_sc[df_sc.topology == t]
            damp_vals = sub_t[sub_t.policy == "dyn-1s-a0.1"].sort_values("rep").avg_delay.values
            res_v = []
            tested_pols = [p for p in pols if p.startswith("q-")]
            raw_p, raw_pw, diffs = {}, {}, {}
            for p in tested_pols:
                p_vals = sub_t[sub_t.policy == p].sort_values("rep").avg_delay.values
                if len(p_vals) == len(damp_vals) and len(p_vals) > 0:
                    r = paired(damp_vals, p_vals)
                    raw_p[p] = r["p_t"]
                    raw_pw[p] = r["p_w"] if r["p_w"] == r["p_w"] else 1.0
                    diffs[p] = (np.mean(p_vals) - np.mean(damp_vals), np.mean(damp_vals))
            adj_p = holm(raw_p)
            adj_pw = holm(raw_pw)
            for p in tested_pols:
                if p in adj_p:
                    d_ms, mean_ref = diffs[p][0] * 1000, diffs[p][1] * 1000
                    rel = abs(d_ms) / max(mean_ref, 1e-6)
                    sig = adj_p[p] < 0.05 and adj_pw[p] < 0.05 and rel > 0.02
                    verdict = "TIE"
                    if sig:
                        verdict = "WIN (lower delay)" if d_ms < 0 else "LOSS (higher delay)"
                    res_v.append(f"  - **{pol_labels.get(p, p)}**: {verdict} (Δ={d_ms:+.2f} ms, Holm p_t={fmt_p(adj_p[p])}, p_w={fmt_p(adj_pw[p])})")
            w(f"\n**{t} vs. Damped Dijkstra:**\n" + "\n".join(res_v))

    # 3. Task 3(b): Load sweeps on Abilene and GEANT {12, 16, 20, 24, 28}
    for topo_f, label in [(LOAD_AB_CSV, "Abilene (N=20)"), (LOAD_GE_CSV, "GEANT (N=10)")]:
        if os.path.exists(topo_f):
            df_l = pd.read_csv(topo_f)
            w(f"\n## 3. Dedicated Load Sweeps on {label}\n")
            loads = sorted(df_l.load.unique())
            lpols = [p for p in ["dijkstra", "ecmp", "dyn-1s-a0.1", "q-v0-online", "q-v0-frozen",
                                 "q-v2-online", "q-v2-frozen", "q-v4-online", "q-v4-frozen"] if p in df_l.policy.unique()]
            w("### Mean End-to-End Delay (ms ± 95% CI)\n")
            w("| Load | " + " | ".join(lpols) + " |\n|---|---" + "|".join(["---"] * len(lpols)) + "|")
            for l in loads:
                row = [str(l)]
                for p in lpols:
                    sub = df_l[(df_l.load == l) & (df_l.policy == p)]
                    if not sub.empty:
                        m, _, ci, _ = tci(sub.avg_delay.values * 1000)
                        row.append(f"{m:.2f} ± {ci:.2f}")
                    else:
                        row.append("-")
                w("| " + " | ".join(row) + " |")

            w("\n### Packet Loss (% ± 95% CI)\n")
            w("| Load | " + " | ".join(lpols) + " |\n|---|---" + "|".join(["---"] * len(lpols)) + "|")
            for l in loads:
                row = [str(l)]
                for p in lpols:
                    sub = df_l[(df_l.load == l) & (df_l.policy == p)]
                    if not sub.empty:
                        m, _, ci, _ = tci(sub.loss.values * 100)
                        row.append(f"{m:.3f} ± {ci:.3f}")
                    else:
                        row.append("-")
                w("| " + " | ".join(row) + " |")

    # 4. Task 4: Link Failure Evaluation at Load 16
    if os.path.exists(FAIL_CSV):
        df_f = pd.read_csv(FAIL_CSV)
        w("\n## 4. Link Failure Evaluation at Load 16 (Task 4)\n")
        w("Failure at t=100s under load 16. Evaluated for Toy-6 (links 0-3, 1-2, N=30), Abilene and GEANT (most utilized and random non-bridge, N=20).\n")
        w("| Topology | Edge | Policy | Pre-failure delay (ms) | Post-failure delay (ms) | Whole-run loss (%) | Post-failure loss (%) | Time to loss ≤1% (s) | Steady-state settling (s) |\n|---|---|---|---|---|---|---|---|---|")
        fpols = ["recompute_0.0", "ecmp", "q-v0-online", "q-v2-online", "q-v4-online"]
        for (topo, edge), g in df_f.groupby(["topology", "edge"]):
            for p in fpols:
                sub = g[g.policy == p]
                if not sub.empty:
                    pre_m = sub.pre_delay.mean() * 1000
                    post_m, _, post_ci, _ = tci(sub.post_delay.values * 1000)
                    wh_m, _, wh_ci, _ = tci(sub.whole_loss.values * 100)
                    po_m, _, po_ci, _ = tci(sub.post_loss.values * 100)
                    tl = sub.t_loss.dropna()
                    tls = f"{tl.mean():.1f} ({len(tl)}/{len(sub)})" if len(tl) > 0 else f"never (0/{len(sub)})"
                    td = sub.t_delay.dropna()
                    tds = f"{td.mean():.1f} ({len(td)}/{len(sub)})" if len(td) > 0 else f"never (0/{len(sub)})"
                    w(f"| {topo} | {edge} | {p} | {pre_m:.1f} | {post_m:.1f} ± {post_ci:.1f} | {wh_m:.3f} ± {wh_ci:.3f} | {po_m:.3f} ± {po_ci:.3f} | {tls} | {tds} |")

        w("\n### Statistical Verdicts on Load 16 Link Failure (Holm-corrected across V2 & V4, p<0.05 & >2% effect)\n")
        for (topo, edge), g in df_f.groupby(["topology", "edge"]):
            v_strs = []
            for base_p, base_lbl in [("q-v0-online", "V0"), ("ecmp", "ECMP"), ("recompute_0.0", "Rec0")]:
                b_sub = g[g.policy == base_p].sort_values("rep")
                for metric, mname, scale, unit in [("post_delay", "delay", 1000, "ms"), ("post_loss", "loss", 100, "pp")]:
                    b_vals = b_sub[metric].values
                    raw_pt, raw_pw, diffs = {}, {}, {}
                    for var_p in ["q-v2-online", "q-v4-online"]:
                        v_vals = g[g.policy == var_p].sort_values("rep")[metric].values
                        res = paired(b_vals, v_vals)
                        raw_pt[var_p] = res["p_t"]
                        raw_pw[var_p] = res["p_w"] if not np.isnan(res["p_w"]) else 1.0
                        diffs[var_p] = (np.mean(v_vals) - np.mean(b_vals), np.mean(b_vals))
                    adj_pt = holm(raw_pt)
                    adj_pw = holm(raw_pw)
                    for var_p, var_lbl in [("q-v2-online", "V2"), ("q-v4-online", "V4")]:
                        diff_val = diffs[var_p][0] * scale
                        mean_ref = diffs[var_p][1] * scale
                        rel = abs(diff_val) / max(abs(mean_ref), 1e-6)
                        sig = (adj_pt[var_p] < 0.05) and (adj_pw[var_p] < 0.05) and (rel > 0.02)
                        v_out = "TIE"
                        if sig:
                            v_out = "WIN" if diff_val < 0 else "LOSS"
                        v_strs.append(f"{var_lbl} vs {base_lbl} {mname}: {v_out} (Δ={diff_val:+.2f}{unit})")
            w(f"* **{topo} {edge}:** " + "; ".join(v_strs))

    # 5. Post-Hoc Link Failure Evaluation at Load 8
    FAIL_L8_CSV = os.path.join(RES, "failure_load8_posthoc_raw.csv")
    if os.path.exists(FAIL_L8_CSV):
        df_f8 = pd.read_csv(FAIL_L8_CSV)
        w("\n## 5. Post-Hoc Link Failure Evaluation at Load 8 (Below Saturation)\n")
        w("Marked as post-hoc, added because load-16 failure runs on Abilene/GEANT are saturated (all policies ~25% loss on Abilene). Evaluated on Abilene (links 5-6, 3-6) and GEANT (links 0-4, 2-12), N=20 replicates, for policies V0, V2, ECMP, recompute_0.0.\n")
        w("| Topology | Edge | Policy | Pre-failure delay (ms) | Post-failure delay (ms) | Whole-run loss (%) | Post-failure loss (%) | Time to loss ≤1% (s) | Steady-state settling (s) |\n|---|---|---|---|---|---|---|---|---|")
        fpols8 = ["recompute_0.0", "ecmp", "q-v0-online", "q-v2-online"]
        for (topo, edge), g in df_f8.groupby(["topology", "edge"]):
            for p in fpols8:
                sub = g[g.policy == p]
                if not sub.empty:
                    pre_m = sub.pre_delay.mean() * 1000
                    post_m, _, post_ci, _ = tci(sub.post_delay.values * 1000)
                    wh_m, _, wh_ci, _ = tci(sub.whole_loss.values * 100)
                    po_m, _, po_ci, _ = tci(sub.post_loss.values * 100)
                    tl = sub.t_loss.dropna()
                    tls = f"{tl.mean():.1f} ({len(tl)}/{len(sub)})" if len(tl) > 0 else f"never (0/{len(sub)})"
                    td = sub.t_delay.dropna()
                    tds = f"{td.mean():.1f} ({len(td)}/{len(sub)})" if len(td) > 0 else f"never (0/{len(sub)})"
                    w(f"| {topo} | {edge} | {p} | {pre_m:.1f} | {post_m:.1f} ± {post_ci:.1f} | {wh_m:.3f} ± {wh_ci:.3f} | {po_m:.3f} ± {po_ci:.3f} | {tls} | {tds} |")

        w("\n### Statistical Verdicts on Load 8 Link Failure (p<0.05 & >2% effect, absolute loss diff in pp)\n")
        for (topo, edge), g in df_f8.groupby(["topology", "edge"]):
            v_strs = []
            for base_p, base_lbl in [("q-v0-online", "V0"), ("ecmp", "ECMP"), ("recompute_0.0", "Rec0")]:
                b_sub = g[g.policy == base_p].sort_values("rep")
                for metric, mname, scale, unit in [("post_delay", "delay", 1000, "ms"), ("post_loss", "loss", 100, "pp")]:
                    b_vals = b_sub[metric].values
                    raw_pt, raw_pw, diffs = {}, {}, {}
                    for var_p in ["q-v2-online"]:
                        v_vals = g[g.policy == var_p].sort_values("rep")[metric].values
                        res = paired(b_vals, v_vals)
                        raw_pt[var_p] = res["p_t"]
                        raw_pw[var_p] = res["p_w"] if not np.isnan(res["p_w"]) else 1.0
                        diffs[var_p] = (np.mean(v_vals) - np.mean(b_vals), np.mean(b_vals))
                    adj_pt = holm(raw_pt)
                    adj_pw = holm(raw_pw)
                    for var_p, var_lbl in [("q-v2-online", "V2")]:
                        diff_val = diffs[var_p][0] * scale
                        mean_ref = diffs[var_p][1] * scale
                        rel = abs(diff_val) / max(abs(mean_ref), 1e-6)
                        sig = (adj_pt[var_p] < 0.05) and (adj_pw[var_p] < 0.05) and (rel > 0.02)
                        v_out = "TIE"
                        if sig:
                            v_out = "WIN" if diff_val < 0 else "LOSS"
                        v_strs.append(f"{var_lbl} vs {base_lbl} {mname}: {v_out} (Δ={diff_val:+.2f}{unit})")
            w(f"* **{topo} {edge}:** " + "; ".join(v_strs))


    with open(OUT_MD, "w") as f:
        f.write("\n".join(md) + "\n")
    print(f"Results written to {OUT_MD}")

    # Generate Figure comparing V0 vs variants at 35% utilization
    if os.path.exists(SCAL_CSV):
        df_sc = pd.read_csv(SCAL_CSV)
        fig, ax = plt.subplots(figsize=(10.0, 4.0))
        topos = [t for t in ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"] if t in df_sc.topology.unique()]
        compare_pols = [
            ("ecmp", "ECMP", "#E69F00"),
            ("dyn-1s-a0.1", "Damped Dijkstra", "#D55E00"),
            ("q-v0-online", "V0 Online (original)", "#7f7f7f"),
            ("q-v1-online", "V1 Online (low α)", "#56B4E9"),
            ("q-v2-online", "V2 Online (decay α)", "#0072B2"),
            ("q-v3-online", "V3 Online (softmax)", "#CC79A7"),
            ("q-v4-online", "V4 Online (softmax+α)", "#009E73"),
        ]
        n_pols = len(compare_pols)
        width = 0.8 / n_pols
        x = np.arange(len(topos))

        for i, (pol, label, color) in enumerate(compare_pols):
            means = []
            cis = []
            for t in topos:
                sub = df_sc[(df_sc.topology == t) & (df_sc.policy == pol)]
                if not sub.empty:
                    m, _, c, _ = tci(sub.avg_delay.values * 1000)
                    means.append(m)
                    cis.append(c)
                else:
                    means.append(0)
                    cis.append(0)
            offset = (i - n_pols / 2 + 0.5) * width
            ax.bar(x + offset, means, width, yerr=cis, capsize=2, label=label, color=color, alpha=0.9)

        ax.set_xticks(x)
        ax.set_xticklabels(topos)
        ax.set_ylabel("Mean End-to-End Delay (ms)")
        ax.set_title("Q-Routing Algorithmic Variants (V0..V4) vs. Baselines at 35% Utilisation (N=20)")
        ax.grid(axis="y", ls="--", alpha=0.3)
        ax.legend(ncol=3, fontsize=7.5, loc="upper left")
        fig.tight_layout()

        for ext in ["png", "pdf"]:
            fpath = os.path.join(FIG, f"fig_v4_variants_scalability.{ext}")
            fig.savefig(fpath, dpi=300)
        plt.close(fig)
        print("Figure generated: fig_v4_variants_scalability")


if __name__ == "__main__":
    run_analysis()
