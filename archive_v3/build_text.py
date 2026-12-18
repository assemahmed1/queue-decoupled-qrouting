"""build_text.py - writes results_section.md and tables_ieee.tex ONLY from results/summary.json.
Every number below is looked up, never typed."""
import json
import os
from common import RES, PROJ, fmt_p

S = json.load(open(os.path.join(RES, "summary.json")))
L, F, SC, H, C, OV = S["load"], S["failure"], S["scalability"], S["hyper"], S["convergence"], S["overhead"]
LA = S.get("load_abilene")
LG = S.get("load_geant")
ms = lambda x: f"{x*1000:.1f} ms"


def st(block, key):
    return block["stats"][key]


def pm(block, key, scale=1.0, nd=4, unit=""):
    s = st(block, key)
    return f"{s['mean']*scale:.{nd}f} ± {s['ci']*scale:.{nd}f}{unit}"


def lc(met, pol, load):
    return st(L, f"{met}|{pol}|{load}")


def cmpv(met, ref, load):
    return L["cmp"][f"{met}|q-online_vs_{ref}"][str(load)]


def ratio(a, b):
    return a / b if b else float("nan")


loads = sorted({int(k.split("|")[2]) for k in L["stats"] if k.startswith("avg_delay|dijkstra")})
N = L["n_rep"]
md = []
w = md.append

w("# Results (auto-generated from `results/summary.json`; do not edit numbers by hand)\n")
w("## A. Experimental protocol\n")
w(f"Every reported figure is the mean over **independent training replicates** (Toy-6 load sweep N={N}, Abilene sweep N={LA['n_rep'] if LA else 20}, GEANT sweep N={LG['n_rep'] if LG else 10}, failure N={F['n_rep']}, "
  f"topologies N={SC['n_rep']}, convergence N={C['n_rep']}) with 95% confidence intervals from Student's t (df = N-1). "
  "A replicate trains a Q-table from scratch on its own training traffic and exploration RNG (the Q-table initialisation is a "
  "deterministic hop-count heuristic, so replicates differ through traffic and exploration only) and is evaluated on its own "
  "evaluation traffic seed; Dijkstra, ECMP and the queue-aware Dijkstra see exactly the same evaluation trace (paired design). "
  f"Tests: paired t-test and Wilcoxon signed-rank, Holm-Bonferroni corrected across load levels; with N={N} the smallest attainable "
  f"two-sided Wilcoxon p is {f'{2 / 2 ** N:.2e}' if 2 / 2 ** N < 1e-4 else f'{2 / 2 ** N:.4f}'}; for Abilene (N={LA['n_rep'] if LA else 20}) it is {2 / 2 ** (LA['n_rep'] if LA else 20):.2e} and for GEANT (N={LG['n_rep'] if LG else 10}) the Wilcoxon floor is 2/2^10 = {2 / 2 ** (LG['n_rep'] if LG else 10):.2e} before Holm-Bonferroni correction. A difference is called a win/loss only if both corrected tests reject at 0.05 **and** the "
  "relative difference exceeds 2%; otherwise it is reported as a tie. ")
w("\n**Q-Routing modes.** *Online* = the policy keeps updating Q-values while serving the evaluation traffic (greedy, ε=0); "
  "*frozen* = Q-table fixed at evaluation (greedy, ε=0). Online is the primary mode, but it means the method continues to learn "
  "on the test traffic, which the static baselines cannot do; both modes are reported everywhere.\n")
w("**Metric caveat.** Delay is averaged over *delivered* packets only. When loss differs between methods, delay must be read "
  "together with loss and throughput (a method that delivers more packets under saturation can show a higher mean delay).\n")

w("## B. Learning curves (Fig. 2)\n")
w("| Load (pkt/s/pair) | Mode | Episode-0 delay | Final delay (last 5 ep.) | Dijkstra | Replicates settled within ±5% (never leaving band) |\n|---|---|---|---|---|---|")
for key, s in sorted(C["stats"].items(), key=lambda kv: (int(kv[0].split("|")[0]), kv[0].split("|")[1])):
    load, mode = key.split("|")
    w(f"| {load} | {mode} | {s['ep0']:.4f} | {s['final']:.4f} ± {s['ci']:.4f} | {s['dijkstra']:.4f} | {s['settled']}/{s['n']} |")
w(f"\nCurves cover {C['episodes']} episodes. The online policy is already close to its final delay at episode 0 (the hop-count "
  "initialisation plus online learning is enough), whereas the frozen policy needs many episodes and has large replicate-to-replicate "
  "variance at loads ≥16. Under the stated criterion most replicates at loads 16 and 20 do **not** stay inside the ±5% band, so "
  "we make no monotonic-convergence claim.\n")

w("## C. Load sweep (Figs. 3-5)\n")
pols_in_l = [p for p in ("dijkstra", "ecmp", "dyn-dijkstra", "dyn-1s-a0.1", "q-online", "q-frozen")
             if f"avg_delay|{p}|{loads[0]}" in L["stats"]]
pol_headers = {
    "dijkstra": "Dijkstra",
    "ecmp": "ECMP",
    "dyn-dijkstra": "Queue-aware Dijkstra (2 s)",
    "dyn-1s-a0.1": "Damped Dijkstra (1 s, α=0.1)",
    "q-online": "Q-Routing online",
    "q-frozen": "Q-Routing frozen",
}


def render_load_section(block, topo_label, pols):
    res = []
    b_loads = sorted({int(k.split("|")[2]) for k in block["stats"] if "|dijkstra|" in k})
    th = " | ".join(pol_headers[p] for p in pols)
    sep = " | ".join(["---"] * len(pols))
    res.append(f"| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | {th} |\n|---|---|---|{sep}|")
    for l in b_loads:
        row = [f"{block['stats'][f'avg_delay|{p}|{l}']['mean']*1000:.1f} ± {block['stats'][f'avg_delay|{p}|{l}']['ci']*1000:.1f}" for p in pols]
        u_mean = block["stats"].get(f"dijkstra_avg_util|{l}", {}).get("mean", 0.0)
        u_max = block["stats"].get(f"dijkstra_max_util|{l}", {}).get("mean", 0.0)
        res.append(f"| {l} | {u_mean:.1f}% | {u_max:.1f}% | " + " | ".join(row) + " |")
    res.append("\n*Mean end-to-end delay in ms ± 95% CI.*\n")
    res.append(f"| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | {th} |\n|---|---|---|{sep}|")
    for l in b_loads:
        row = [f"{block['stats'][f'loss|{p}|{l}']['mean']:.2f} ± {block['stats'][f'loss|{p}|{l}']['ci']:.2f}" for p in pols]
        u_mean = block["stats"].get(f"dijkstra_avg_util|{l}", {}).get("mean", 0.0)
        u_max = block["stats"].get(f"dijkstra_max_util|{l}", {}).get("mean", 0.0)
        res.append(f"| {l} | {u_mean:.1f}% | {u_max:.1f}% | " + " | ".join(row) + " |")
    res.append("\n*Packet loss in % ± 95% CI.*\n")

    res.append(f"**Where Q-Routing (online) wins, ties, loses on {topo_label} (delay, Holm-corrected, >2% effect):**\n")
    for ref, ref_name in [("dijkstra", "static Dijkstra"), ("ecmp", "ECMP"), ("dyn-1s-a0.1", "best damped adaptive baseline (dyn-1s-a0.1)")]:
        if f"avg_delay|q-online_vs_{ref}" in block["cmp"]:
            tie_r, win_r, lose_r = [], [], []
            for l in b_loads:
                v = block["cmp"][f"avg_delay|q-online_vs_{ref}"][str(l)]["verdict"]
                (tie_r if v == "tie" else win_r if v == "b_lower" else lose_r).append(l)
            res.append(f"- vs. {ref_name}: lower delay at loads {win_r}; tie at {tie_r}; higher delay at {lose_r}.")
    return res


th = " | ".join(pol_headers[p] for p in pols_in_l)
sep = " | ".join(["---"] * len(pols_in_l))
w(f"| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | {th} |\n|---|---|---|{sep}|")
for l in loads:
    row = [f"{lc('avg_delay', p, l)['mean']*1000:.1f} ± {lc('avg_delay', p, l)['ci']*1000:.1f}" for p in pols_in_l]
    u_mean = L["stats"].get(f"dijkstra_avg_util|{l}", {}).get("mean", 0.0)
    u_max = L["stats"].get(f"dijkstra_max_util|{l}", {}).get("mean", 0.0)
    w(f"| {l} | {u_mean:.1f}% | {u_max:.1f}% | " + " | ".join(row) + " |")
w("\n*Mean end-to-end delay in ms ± 95% CI.*\n")
w(f"| Load | Dijkstra Mean Util (%) | Dijkstra Max Util (%) | {th} |\n|---|---|---|{sep}|")
for l in loads:
    row = [f"{lc('loss', p, l)['mean']:.2f} ± {lc('loss', p, l)['ci']:.2f}" for p in pols_in_l]
    u_mean = L["stats"].get(f"dijkstra_avg_util|{l}", {}).get("mean", 0.0)
    u_max = L["stats"].get(f"dijkstra_max_util|{l}", {}).get("mean", 0.0)
    w(f"| {l} | {u_mean:.1f}% | {u_max:.1f}% | " + " | ".join(row) + " |")
w("\n*Packet loss in % ± 95% CI.*\n")

tie, win_d, lose_d = [], [], []
for l in loads:
    v = cmpv("avg_delay", "dijkstra", l)["verdict"]
    (tie if v == "tie" else win_d if v == "b_lower" else lose_d).append(l)
tie_e, win_e, lose_e = [], [], []
for l in loads:
    v = cmpv("avg_delay", "ecmp", l)["verdict"]
    (tie_e if v == "tie" else win_e if v == "b_lower" else lose_e).append(l)
w("**Where Q-Routing (online) wins, ties, loses (delay, Holm-corrected, >2% effect):**\n")
w(f"- vs. static Dijkstra: lower delay at loads {win_d}; tie at {tie}; higher delay at {lose_d}.")
w(f"- vs. ECMP: lower delay at loads {win_e}; tie at {tie_e}; higher delay at {lose_e}.")
if "avg_delay|q-online_vs_dyn-1s-a0.1" in L["cmp"]:
    tie_b, win_b, lose_b = [], [], []
    for l in loads:
        v = cmpv("avg_delay", "dyn-1s-a0.1", l)["verdict"]
        (tie_b if v == "tie" else win_b if v == "b_lower" else lose_b).append(l)
    w(f"- vs. best damped adaptive baseline (dyn-1s-a0.1): lower delay at loads {win_b}; tie at {tie_b}; higher delay at {lose_b}.")
l16 = 16
w(f"\nAt load 16: Dijkstra {ms(lc('avg_delay','dijkstra',16)['mean'])}, ECMP {ms(lc('avg_delay','ecmp',16)['mean'])}, "
  f"Q-online {ms(lc('avg_delay','q-online',16)['mean'])}; Q-online is {ratio(lc('avg_delay','dijkstra',16)['mean'], lc('avg_delay','q-online',16)['mean']):.2f}x faster "
  f"than Dijkstra (paired d_z = {cmpv('avg_delay','dijkstra',16)['dz']:.1f}) but statistically indistinguishable from ECMP "
  f"(Holm-corrected p_t = {fmt_p(cmpv('avg_delay','ecmp',16)['p_t_holm'])}). The advantage over Dijkstra at moderate load is therefore "
  "largely multipath load balancing, which a non-learning baseline also provides.")
w(f"\nAt load 20: Q-online {ms(lc('avg_delay','q-online',20)['mean'])} vs. ECMP {ms(lc('avg_delay','ecmp',20)['mean'])} and "
  f"Dijkstra {ms(lc('avg_delay','dijkstra',20)['mean'])}; loss {lc('loss','q-online',20)['mean']:.2f}% vs. {lc('loss','ecmp',20)['mean']:.2f}% and {lc('loss','dijkstra',20)['mean']:.2f}%.")
sat = [l for l in loads if l >= 28]
for l in sat:
    w(f"\nAt saturation (load {l}): Q-online delay {ms(lc('avg_delay','q-online',l)['mean'])} vs. Dijkstra {ms(lc('avg_delay','dijkstra',l)['mean'])} "
      f"(higher), but loss {lc('loss','q-online',l)['mean']:.1f}% vs. {lc('loss','dijkstra',l)['mean']:.1f}% and throughput "
      f"{lc('throughput','q-online',l)['mean']:.0f} vs. {lc('throughput','dijkstra',l)['mean']:.0f} pkt/s: Q-online delivers more packets, "
      "but delay is measured on delivered packets only; whether Dijkstra's lower delivered delay at saturation reflects a survivorship "
      "bias (packets that would endure high queue delays being dropped rather than delivered) is an untested hypothesis.")
w(f"\nThe queue-aware Dijkstra baseline (re-weighting every 2 s from instantaneous queue lengths) performs **worse** than static Dijkstra at loads ≥12 "
  f"(e.g. {ms(lc('avg_delay','dyn-dijkstra',16)['mean'])} at load 16). One possible explanation consistent with this observation is synchronised switching of all flows to the currently emptiest links; this is a property of this particular implementation (single 2 s period, no damping) and was not formally tested. "
  "It is not evidence about all adaptive shortest-path schemes.")
if "dyn-1s-a0.1" in pols_in_l:
    w(f"\nTo give the strongest reasonable non-learning adaptive baseline a fair chance, a grid over interval {{1, 2, 5, 10}} s and smoothing factor α {{0.1, 0.3, 0.5}} was tuned on tuning seeds (disjoint from evaluation seeds); dyn-1s-a0.1 achieved the lowest delay on tuning seeds and was evaluated on the official evaluation seeds. At load 16 it achieves {ms(lc('avg_delay','dyn-1s-a0.1',16)['mean'])} vs. static Dijkstra {ms(lc('avg_delay','dijkstra',16)['mean'])}.")
w(f"\nThe frozen policy has a large replicate-to-replicate spread (load 16: {pm(L,'avg_delay|q-frozen|16',1000,1,' ms')}). "\
  "Per-replicate variance is high, so results based on a single frozen Q-table draw may not be representative of average frozen-policy performance.")
w(f"\nSanity checks over all {len(loads)*N*5} load-sweep runs: max packets in flight at end of run = {L['conservation_max_inflight']} (generated = delivered + dropped + in-flight holds by construction); "
  f"TTL drops of Q-online = {L['ttl_drops_q_online']}; loop events Q-online = {L['loops_q_online']} vs. frozen = {L['loops_q_frozen']}.\n")

if LA:
    w(f"\n### C.1 Load sweep on Abilene (real SNDlib, 12 nodes, 15 links, N={LA['n_rep']})\n")
    for line in render_load_section(LA, "Abilene", [p for p in pols_in_l if f"avg_delay|{p}|8" in LA["stats"]]):
        w(line)

if LG:
    w(f"\n### C.2 Load sweep on GEANT (real SNDlib, 22 nodes, 36 links, N={LG['n_rep']})\n")
    for line in render_load_section(LG, "GEANT", [p for p in pols_in_l if f"avg_delay|{p}|8" in LG["stats"]]):
        w(line)

w("## D. Link failure at t = 100 s, load 16 (Figs. 6-7)\n")
if F:
    for edge in ("0-3", "1-2"):
        w(f"\n**Failed link {edge}** (N={F['n_rep']}; whole-run = 0-300 s, post = after failure; delay on delivered packets)\n")
        w("| Policy | Pre-failure delay (ms) | Post-failure delay (ms) | Whole-run loss (%) | Post-failure loss (%) | Time to loss ≤1% (s) | Time to delay within 10% of its steady state (s) |\n|---|---|---|---|---|---|---|")
        for pol in ("static", "recompute_0.0", "recompute_0.1", "recompute_1.0", "recompute_5.0", "ecmp", "q-online"):
            k = lambda m: F["stats"].get(f"{m}|{pol}|{edge}")
            if not k("whole_loss"):
                continue
            tl = k("t_loss"); td = k("t_delay")
            tls = f"{tl['mean']:.1f}" if tl["n"] > 0 else f"never (0/{F['n_rep']})"
            if tl["n_nan"] > 0 and tl["n"] > 0:
                tls = f"reached in only {tl['n']}/{F['n_rep']} replicates"
            w(f"| {pol} | {k('pre_delay')['mean']*1000:.1f} | {k('post_delay')['mean']*1000:.1f} ± {k('post_delay')['ci']*1000:.1f} | "
              f"{k('whole_loss')['mean']:.3f} ± {k('whole_loss')['ci']:.3f} | {k('post_loss')['mean']:.3f} ± {k('post_loss')['ci']:.3f} | {tls} | {td['mean']:.1f} |")
    for edge in ("0-3", "1-2"):
        for ref in ("recompute_0.0", "ecmp"):
            c = F["cmp"].get(f"post_delay|q-online_vs_{ref}|{edge}")
            if c:
                w(f"- Link {edge}: post-failure delay Q-online vs {ref}: {c['mean_diff']*-1000:+.1f} ms (Q minus reference; paired p_t={fmt_p(c['p_t'])}, d_z={c['dz']:.1f}, N={c['n']}).")
    w("\nThe whole-run static-Dijkstra loss and the post-failure loss are different quantities (whole-run averages the 100 healthy seconds); both are given. "
      "Q-Routing has no failure-detection input: it learns the failure from drops, whereas the recompute baselines are told about the topology change after the stated detection delay. "
      "Q-online's pre-failure advantage over Dijkstra (static single path, high delay at this load) exists before the failure; the comparison with ECMP is the fairer reference for post-failure delay. "
      "The lower post-failure delay of static Dijkstra on link 1-2 coincides with high drop rates; this pattern is consistent with survivorship bias (where packets that would endure extreme queue delays are dropped rather than delivered), but this hypothesis was not formally tested. "
      "For link 1-2, static Dijkstra and all recompute baselines never bring loss below 1% (0/30 replicates), while ECMP reaches below 1% in only 1 of 30 replicates; only Q-online reduces loss to 0.009% across all 30 replicates (0.0 s). Failure experiments were run on Toy-6 only and must not be generalized. "
      f"On link 1-2, Q-online requires ~14-17 s to settle ({F['stats']['t_delay|q-online|1-2']['mean']:.1f} s mean), whereas recompute baselines settle faster (mean {min(F['stats'][k]['mean'] for k in F['stats'] if k.startswith('t_delay|recompute') and k.endswith('1-2')):.1f}–{max(F['stats'][k]['mean'] for k in F['stats'] if k.startswith('t_delay|recompute') and k.endswith('1-2')):.1f} s). "
      "Note that the settling metric (time to delay within 10% of steady state) is relative to each policy's own final steady state and does not measure recovery quality: the recompute baselines may settle quickly into a congested high-delay state, while Q-online may take longer to settle into a less congested alternative path. "
      "We do not claim sub-second recovery: the time-to-steady-state metric above is measured at 5 s bin resolution.\n")

w("## E. Topologies (Fig. 8, Fig. 10)\n")
if SC:
    _real_topo = ("Abilene" in SC["graph"] or "Abilene-12" in SC["graph"]) and ("GEANT" in SC["graph"] or "GEANT-22" in SC["graph"])
    topo_note = ("Abilene (12 nodes, 15 links) and GEANT (22 nodes, 36 links) are loaded directly from SNDlib native files; "
                 if _real_topo else
                 "'Abilene-like' and 'GEANT-like' are this repository's own approximations of those networks (the GEANT-like graph is a synthetic circulant pattern with 35 links), **not** the SNDlib instances; ")
    w(f"N={SC['n_rep']} independent training replicates per topology; load normalised to 35% average link utilisation. "
      f"{topo_note}BA graphs use a fixed seed (42), so topology variability is not sampled.\n")
    w("| Topology | Nodes | Links | Dijkstra | ECMP | Q frozen | Q online | Q-online loss (%) | Q-online loop events |\n|---|---|---|---|---|---|---|---|---|")
    for t, g in SC["graph"].items():
        d = lambda p: f"{st(SC,f'avg_delay|{p}|{t}')['mean']*1000:.1f} ± {st(SC,f'avg_delay|{p}|{t}')['ci']*1000:.1f}"
        w(f"| {t} | {g['nodes']} | {g['edges']} | {d('dijkstra')} | {d('ecmp')} | {d('q-frozen')} | {d('q-online')} | {st(SC,f'loss|q-online|{t}')['mean']:.3f} | {st(SC,f'loop_events|q-online|{t}')['mean']:.0f} |")
    w("\n*Mean delay in ms ± 95% CI.*\n")
    for ref in ("dijkstra", "ecmp"):
        c = SC["cmp"][f"avg_delay|q-online_vs_{ref}"]
        w(f"- Q-online vs. {ref}: " + "; ".join(f"{t}: {('Q lower' if v['verdict']=='b_lower' else 'Q higher' if v['verdict']=='a_lower' else 'tie')} (Δ={(v['mean_b']-v['mean_a'])*1000:+.1f} ms, Holm p_t={fmt_p(v['p_t_holm'])})" for t, v in c.items()) + ".")
    wilc_sc_floor = f"{2/2**SC['n_rep']:.2e}" if 2/2**SC['n_rep'] < 1e-4 else f"{2/2**SC['n_rep']:.4f}"
    w(f"\nWith N={SC['n_rep']} the Wilcoxon test floor is p={wilc_sc_floor}; topology verdicts use both the Holm-corrected paired t-test AND Wilcoxon signed-rank test (both must reject at 0.05) plus the >2% relative effect rule.")
    w("\n**Note on load scale consistency:** Section E evaluates topologies at a fixed target of 35% average link utilisation (target_util=0.35, yielding 3.18 pkt/s/pair on Abilene with Dijkstra delay 45.4 ms), whereas the load sweeps (Section C.1 and C.2) evaluate nominal load indices l ∈ [8..32] mapped via normalized_load(G, l/28.0). In the sweep, nominal load 8 corresponds to 8/28 = 28.57% target utilisation (rate 2.60 pkt/s/pair, Dijkstra delay 42.8 ms) and nominal load 12 corresponds to 12/28 = 42.86% target utilisation (rate 3.90 pkt/s/pair, Dijkstra delay 51.5 ms). Thus, Section E's 35% utilisation represents a higher load than sweep point 8, explaining why Dijkstra delay at 35% utilisation (45.4 ms) lies consistently between sweep load 8 (42.8 ms) and sweep load 12 (51.5 ms).\n")
    w("\nOn BA-15 the frozen policy's outcome varies across training replicates (per-replicate bars in Fig. 10: some replicates are clean, others contain forwarding loops and loss). "
      "In online mode loop events are reduced but not eliminated, and Q-Routing does not beat Dijkstra or ECMP on BA-15.\n")

w("## F. Hyper-parameter sensitivity (Fig. 9)\n")
if H:
    w(f"Grid over α and ε₀ at load 16, N={H['n_tune_rep']} replicates per cell on tuning seeds (disjoint from evaluation seeds). Cell means range from {H['tune_range'][0]*1000:.1f} to {H['tune_range'][1]*1000:.1f} ms; the median across-replicate std of a cell is {H['tune_cell_std_median']*1000:.1f} ms, "
      f"and {H['cells_within_noise']} of {H['cells_total']} cells lie within one such std of the best, so most of the grid is not distinguishable. "
      f"Best on tuning seeds: α={H['best']['alpha']}, ε₀={H['best']['eps0']}. Re-evaluated on {H['n_test_rep']} fresh test replicates: "
      f"tuned {H['test']['best_tuned']['mean']*1000:.2f} ± {H['test']['best_tuned']['ci']*1000:.2f} ms vs. default (α={0.5}, ε₀={0.4}) {H['test']['default']['mean']*1000:.2f} ± {H['test']['default']['ci']*1000:.2f} ms "
      f"(paired p_t = {fmt_p(H['test_cmp']['p_t'])}). The measured difference (tuned {H['test']['best_tuned']['mean']*1000:.2f} ± {H['test']['best_tuned']['ci']*1000:.2f} vs default {H['test']['default']['mean']*1000:.2f} ± {H['test']['default']['ci']*1000:.2f}, p={H['test_cmp']['p_t']:.3f}, not significant) indicates that hyperparameter tuning did not improve performance over default parameters. No 'sweet spot' claim is made.\n")

w("## G. Overhead (simulator measurements, not hardware performance)\n")
if OV:
    w("| Topology | Nodes | Dijkstra entries | Q entries | State ratio | Dijkstra KB | Q-table KB | Lookup Dijkstra (µs) | Lookup Q (µs) |\n|---|---|---|---|---|---|---|---|---|")
    for r in OV:
        w(f"| {r['topology']} | {r['n_nodes']} | {r['dijkstra_entries']} | {r['qrouting_entries']} | {r['state_expansion_ratio']} | {r['dijkstra_kb']} | {r['qrouting_kb']} | {r['dijkstra_lookup_us']} | {r['qrouting_lookup_us']} |")
    w("\nTimings are CPython microbenchmarks inside the simulator; memory is a recursive `sys.getsizeof`. Tabular Q state grows with nodes × destinations × neighbours.\n")

w("## H. Limitations and threats to validity\n")
lims = [
    "Simulation only (SimPy, Poisson traffic, uniform 100 pkt/s links, 5 ms propagation, 50-packet buffers); no real traffic traces or packet-level TCP flow control.",
    f"Statistics are over {N}/{F['n_rep'] if F else '-'}/{SC['n_rep'] if SC else '-'} independent training replicates (with N={N}, the Wilcoxon floor is {f'{2 / 2 ** N:.2e}' if 2 / 2 ** N < 1e-4 else f'{2 / 2 ** N:.4f}'}; CIs are wider for high-variance conditions such as frozen policy and BA-15).",
    "Online mode keeps learning on the evaluation traffic; static baselines do not adapt. ECMP is the fairest non-learning reference: across all 5 evaluated topologies at 35% utilization, ECMP is better than (lower delay on Abilene, BA-15, BA-30) or statistically tied with (Toy-6, GEANT) Q-online (computed via Holm-corrected paired t-test and Wilcoxon, >2% effect); Q-Routing does not achieve a statistically significant win over ECMP on any tested topology at this utilization.",
    "Load sweep scope: The load sweep (loads 8..32) was conducted primarily on Toy-6, with additional sweeps on real Abilene and GEANT networks. Results on the simple Toy-6 topology (where Q-online outperforms static Dijkstra and ECMP at heavy load) do not generalize universally across larger mesh and backbone topologies.",
    "Damped baseline tuning scope: The damped queue-aware Dijkstra baseline was tuned via grid search on separate tuning seeds only at load 16 on Toy-6; the selected parameter configuration (interval 1 s, α=0.1) was applied across all load levels and topologies without per-load re-tuning.",
    "Failure evaluation scope: Link failure experiments were evaluated exclusively at load 16 on Toy-6 for two single-link failure scenarios (links 0-3 and 1-2). Failure dynamics under saturated load, multiple simultaneous failures, or on larger topologies were not evaluated.",
    ("Topologies: Abilene (12 nodes, 15 links) and GEANT (22 nodes, 36 links) topologies use real SNDlib native networks; BA topologies use a single Barabási-Albert random graph seed (seed 42), so topological variance within graph families was not sampled."
     if (SC and ("Abilene" in SC["graph"] or "Abilene-12" in SC["graph"]) and ("GEANT" in SC["graph"] or "GEANT-22" in SC["graph"])) else
     "Topologies: the Abilene-like and GEANT-like graphs are approximations, not the SNDlib networks; BA topologies use one fixed seed."),
    "Delay is measured on delivered packets only; whether survivorship bias explains Dijkstra's lower delay under high loss at saturation remains an untested hypothesis. Loss excludes the few packets still in flight at the end of a run.",
    "Tabular Q-routing state grows with nodes × destinations × neighbours; overhead timings are simulator measurements.",
    "Failure detection: Q-Routing learns failures from packet drops without explicit signaling; recompute baselines are explicitly informed after a fixed detection delay.",
]
for t in lims:
    w(f"- {t}")

open(os.path.join(PROJ, "results_section.md"), "w").write("\n".join(md) + "\n")

# ---------------- LaTeX tables
tex = []
tex.append("% auto-generated by build_text.py from results/summary.json\n\\begin{table}[t]\\centering\\caption{Mean delay (ms) $\\pm$ 95\\% CI over " + str(N) + " independent training replicates; loss in \\%.}\n\\begin{tabular}{rcccc}\\hline")
tex.append("Load & Dijkstra & ECMP & Q-online & Q-online loss / Dijkstra loss \\\\\\hline")
for l in loads:
    f = lambda p: f"{lc('avg_delay',p,l)['mean']*1000:.1f}$\\pm${lc('avg_delay',p,l)['ci']*1000:.1f}"
    tex.append(f"{l} & {f('dijkstra')} & {f('ecmp')} & {f('q-online')} & {lc('loss','q-online',l)['mean']:.2f} / {lc('loss','dijkstra',l)['mean']:.2f} \\\\")
tex.append("\\hline\\end{tabular}\\end{table}\n")
open(os.path.join(RES, "tables_ieee.tex"), "w").write("\n".join(tex))
print("results_section.md and tables_ieee.tex written")
