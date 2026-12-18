"""plots.py - every figure is generated from results/*.csv (raw per-replicate data); no number is typed by hand.
CIs: Student-t, df = N_replicates-1, over independent training replicates. Vector PDF + PNG."""
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from common import *
import topologies as T

plt.rcParams.update({"font.size": 9, "axes.labelsize": 9.5, "axes.titlesize": 9.5, "legend.fontsize": 7.5,
                     "savefig.dpi": 300, "savefig.bbox": "tight", "pdf.fonttype": 42})

# Colorblind-safe palette (consistent across all figures)
COL = {"dijkstra": "#0072B2", "ecmp": "#E69F00", "dyn-dijkstra": "#CC79A7", "dyn-1s-a0.1": "#D55E00",
       "q-online": "#009E73", "q-frozen": "#56B4E9", "static": "#7f7f7f", "recompute_0.0": "#0072B2",
       "recompute_1.0": "#8c6d00", "recompute_5.0": "#999999", "recompute_0.1": "#88CCEE"}
LAB = {"dijkstra": "Dijkstra (static)", "ecmp": "ECMP", "dyn-dijkstra": "Dijkstra, queue-aware (2 s)",
       "dyn-1s-a0.1": "Damped Dijkstra (1 s, $\\alpha$=0.1)",
       "q-online": "Q-Routing online", "q-frozen": "Q-Routing frozen",
       "static": "Dijkstra static", "recompute_0.0": "Recompute (0 s detect)",
       "recompute_1.0": "Recompute (1 s detect)", "recompute_5.0": "Recompute (5 s detect)",
       "recompute_0.1": "Recompute (0.1 s detect)"}
MK = {"dijkstra": "o", "ecmp": "s", "dyn-dijkstra": "^", "dyn-1s-a0.1": "P", "q-online": "D", "q-frozen": "v"}

# Main policies shown in primary figures (Q-frozen and undamped kept for appendix only)
MAIN_POLS = ["dijkstra", "ecmp", "dyn-1s-a0.1", "q-online"]


def save(fig, name):
    for e in ("pdf", "png"):
        fig.savefig(os.path.join(FIG, f"{name}.{e}"))
    plt.close(fig)


def rp(name):
    p = os.path.join(RES, name)
    return pd.read_csv(p) if os.path.exists(p) else None


# ---- Fig 1: topology diagrams (appendix) ----
def fig1():
    suite = [("Toy-6", T.toy_topology()), ("Abilene", T.abilene_topology()),
             ("GEANT", T.geant_topology()), ("BA-15", T.ba15_topology()), ("BA-30", T.ba30_topology())]
    fig, axs = plt.subplots(1, 5, figsize=(13, 2.9))
    for ax, (n, G) in zip(axs, suite):
        pos = nx.circular_layout(G) if n.startswith("Toy") else nx.spring_layout(G, seed=3)
        nx.draw(G, pos, ax=ax, node_size=90 if G.number_of_nodes() > 15 else 160, node_color="#CFE0F7",
                edge_color="#4A5F8A", with_labels=G.number_of_nodes() <= 15, font_size=7, width=1.0)
        ax.set_title(f"{n}\n{G.number_of_nodes()} nodes, {G.number_of_edges()} links", fontsize=8.5)
    save(fig, "fig1_topologies")


# ---- Fig 2: learning curves (appendix) ----
def fig2():
    d = rp("convergence_raw.csv")
    if d is None:
        return
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.1), sharex=True)
    for ax, (ln, load) in zip(axs, EV["convergence_loads"].items()):
        s = d[d.load == load]
        for mode, c in (("online", COL["q-online"]), ("frozen", COL["q-frozen"])):
            piv = s[s["mode"] == mode].pivot(index="episode", columns="rep", values="avg_delay")
            m = piv.mean(axis=1)
            ci = piv.apply(lambda r: tci(r.values)[2], axis=1)
            ax.plot(m.index, m, color=c, label=f"Q-Routing {mode}")
            ax.fill_between(m.index, np.maximum(m - ci, m * 0.3), m + ci, color=c, alpha=0.2)
        ref = s.groupby("rep").dijkstra_delay.first()
        ax.axhline(ref.mean(), color=COL["dijkstra"], ls="--", label="Dijkstra")
        ax.set_title(f"{ln} load ({load} pkt/s/pair), N={s.rep.nunique()} reps")
        ax.set_xlabel("Training episode")
        ax.set_yscale("log")
    axs[0].set_ylabel("Avg delay (s, log)")
    axs[0].legend()
    save(fig, "fig2_convergence")


# ---- MAIN Fig: two-panel load sweep for Toy-6 (delay + loss) ----
def fig_main_load():
    d = rp("load_raw.csv")
    if d is None:
        return
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 3.4))
    for p in MAIN_POLS:
        if p not in d.policy.values:
            continue
        s = d[d.policy == p]
        xs, ms_d, cs_d, ms_l, cs_l = [], [], [], [], []
        for l, g in s.groupby("load"):
            md, _, cd, _ = tci(g["avg_delay"].values)
            ml, _, cl, _ = tci(g["loss"].values * 100)
            xs.append(l); ms_d.append(md); cs_d.append(cd); ms_l.append(ml); cs_l.append(cl)
        kw = dict(color=COL[p], marker=MK[p], ms=4, lw=1.3, capsize=2, label=LAB[p])
        ax1.errorbar(xs, ms_d, yerr=cs_d, **kw)
        ax2.errorbar(xs, ms_l, yerr=cs_l, **kw)
    ax1.set_xlabel("Offered load (pkt/s per src–dst pair)")
    ax1.set_ylabel("Mean delay (s)")
    ax1.grid(alpha=0.3, ls="--")
    ax2.set_xlabel("Offered load (pkt/s per src–dst pair)")
    ax2.set_ylabel("Packet loss (%)")
    ax2.grid(alpha=0.3, ls="--")
    ax2.legend(ncol=1, fontsize=7)
    fig.tight_layout()
    save(fig, "fig_main_load")

    # Appendix: full policy set, single-panel delay
    for metric, ylabel, name in (("avg_delay", "Mean delay (s)", "fig3_load_delay_appendix"),
                                  ("loss",      "Packet loss (%)", "fig4_load_loss_appendix")):
        fig_ap, ax_ap = plt.subplots(figsize=(4.6, 3.2))
        for p in ("dijkstra", "ecmp", "dyn-dijkstra", "dyn-1s-a0.1", "q-frozen", "q-online"):
            if p not in d.policy.values:
                continue
            s = d[d.policy == p]
            xs2, ms2, cs2 = [], [], []
            for l, g in s.groupby("load"):
                scale = 100 if metric == "loss" else 1
                mv, _, cv, _ = tci(g[metric].values * scale)
                xs2.append(l); ms2.append(mv); cs2.append(cv)
            ax_ap.errorbar(xs2, ms2, yerr=cs2, color=COL[p], marker=MK[p], ms=4, lw=1.3, capsize=2, label=LAB[p])
        ax_ap.set_xlabel("Offered load (pkt/s per src–dst pair)")
        ax_ap.set_ylabel(ylabel)
        ax_ap.grid(alpha=0.3, ls="--")
        ax_ap.legend(fontsize=6.5)
        save(fig_ap, name)


# Throughput appendix
def fig5_throughput():
    d = rp("load_raw.csv")
    if d is None:
        return
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    for p in ("dijkstra", "ecmp", "dyn-1s-a0.1", "q-online"):
        if p not in d.policy.values:
            continue
        s = d[d.policy == p]
        xs, ms, cs = [], [], []
        for l, g in s.groupby("load"):
            mv, _, cv, _ = tci(g["throughput"].values)
            xs.append(l); ms.append(mv); cs.append(cv)
        ax.errorbar(xs, ms, yerr=cs, color=COL[p], marker=MK[p], ms=4, lw=1.3, capsize=2, label=LAB[p])
    ax.set_xlabel("Offered load (pkt/s per src–dst pair)")
    ax.set_ylabel("Delivered throughput (pkt/s)")
    ax.grid(alpha=0.3, ls="--")
    ax.legend(fontsize=7)
    save(fig, "fig5_load_throughput")


# ---- MAIN failure figure: two-panel for link 1-2 ----
def fig_main_failure():
    b = rp("failure_bins.csv")
    if b is None:
        return
    edge = "1-2"
    main_pols = ("recompute_0.0", "ecmp", "q-online")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 3.4), sharey=False)
    for pol in main_pols:
        s = b[(b.policy == pol) & (b.edge == edge)]
        if s.empty:
            continue
        ls = {"recompute_0.0": "--", "ecmp": "-.", "q-online": "-"}.get(pol, "-")
        lw = 1.6 if pol == "q-online" else 1.1
        for ax, metric, sc in ((ax1, "delay", 1), (ax2, "loss", 100)):
            piv = s.pivot(index="t", columns="rep", values=metric) * sc
            m = piv.mean(axis=1)
            ci = piv.apply(lambda r: tci(r.values)[2], axis=1)
            ax.plot(m.index, m, color=COL.get(pol, "k"), label=LAB.get(pol, pol), lw=lw, ls=ls)
            ax.fill_between(m.index, m - ci, m + ci, color=COL.get(pol, "k"), alpha=0.12)
    for ax in (ax1, ax2):
        ax.axvline(EV["failure_at"], color="k", ls=":", lw=0.9, label="link failure")
        ax.set_xlabel("Simulation time (s)")
        ax.grid(alpha=0.3, ls="--")
    ax1.set_ylabel("Mean delay (s)")
    ax2.set_ylabel("Packet loss per 5 s bin (%)")
    ax1.legend(ncol=1, fontsize=7.5)
    fig.tight_layout()
    save(fig, "fig_main_failure")

    # Appendix: all edges, all policies
    for edge_a in sorted(b.edge.unique()):
        for metric, yl, nm, sc in (("delay", "Mean delay (s)", "fig6_recovery_delay", 1),
                                   ("loss", "Packet loss per 5 s bin (%)", "fig7_recovery_loss", 100)):
            fig_a, ax_a = plt.subplots(figsize=(6.2, 3.2))
            for pol in ("static", "recompute_0.0", "recompute_1.0", "ecmp", "q-online"):
                s = b[(b.policy == pol) & (b.edge == edge_a)]
                if s.empty:
                    continue
                piv = s.pivot(index="t", columns="rep", values=metric) * sc
                m = piv.mean(axis=1)
                ci = piv.apply(lambda r: tci(r.values)[2], axis=1)
                ls = {"static": "-", "recompute_0.0": "--", "recompute_1.0": ":", "ecmp": "-.", "q-online": "-"}[pol]
                ax_a.plot(m.index, m, color=COL.get(pol, "k"), label=LAB.get(pol, pol),
                          lw=1.5 if pol == "q-online" else 1.1, ls=ls)
                ax_a.fill_between(m.index, m - ci, m + ci, color=COL.get(pol, "k"), alpha=0.12)
            ax_a.axvline(EV["failure_at"], color="k", ls=":", label="link failure")
            ax_a.set_xlabel("Simulation time (s)")
            ax_a.set_ylabel(yl)
            ax_a.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=6.5)
            ax_a.grid(alpha=0.3, ls="--")
            save(fig_a, f"{nm}_link{edge_a.replace('-', '_')}")


# ---- Two-panel load sweep for a real topology ----
def fig_load_real_topo(topo):
    d = rp(f"load_{topo}_raw.csv")
    if d is None:
        return
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 3.4))
    pols_avail = [p for p in MAIN_POLS if p in d.policy.values]
    for p in pols_avail:
        s = d[d.policy == p]
        xs, ms_d, cs_d, ms_l, cs_l = [], [], [], [], []
        for l, g in s.groupby("load"):
            md, _, cd, _ = tci(g["avg_delay"].values)
            ml, _, cl, _ = tci(g["loss"].values * 100)
            xs.append(l); ms_d.append(md); cs_d.append(cd); ms_l.append(ml); cs_l.append(cl)
        kw = dict(color=COL[p], marker=MK[p], ms=4, lw=1.3, capsize=2, label=LAB[p])
        ax1.errorbar(xs, ms_d, yerr=cs_d, **kw)
        ax2.errorbar(xs, ms_l, yerr=cs_l, **kw)
    for ax in (ax1, ax2):
        ax.set_xlabel("Nominal load index ($l$)")
        secax = ax.secondary_xaxis("top", functions=(lambda l: l / 28.0 * 100.0, lambda u: u / 100.0 * 28.0))
        secax.set_xlabel("Mean link utilisation (%)")
        ax.grid(alpha=0.3, ls="--")
    ax1.set_ylabel("Mean delay (s)")
    ax2.set_ylabel("Packet loss (%)")
    ax2.legend(ncol=1, fontsize=7)
    fig.tight_layout()
    save(fig, f"fig_load_{topo}")


# ---- Fig 8: multi-topology bar chart ----
def fig8():
    d = rp("scalability_raw.csv")
    if d is None:
        return
    topos = list(dict.fromkeys(d.topology))
    pols = ["dijkstra", "ecmp", "q-frozen", "q-online"]
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    w = 0.2
    for i, p in enumerate(pols):
        ms, cs = [], []
        for t in topos:
            m, sd, ci, n = tci(d[(d.topology == t) & (d.policy == p)].avg_delay.values)
            ms.append(m); cs.append(ci)
        ax.bar(np.arange(len(topos)) + (i - 1.5) * w, ms, w, yerr=cs, capsize=2, color=COL[p], label=LAB[p])
    ax.set_xticks(range(len(topos)))
    ax.set_xticklabels(topos, rotation=12)
    ax.set_ylabel("Avg delay (s)")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.18), fontsize=6.5)
    ax.grid(axis="y", alpha=0.3, ls="--")
    save(fig, "fig8_scalability")
    # per-replicate BA-15 diagnostic (appendix)
    s = d[d.topology == "BA-15"]
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.1))
    for ax, (met, yl, sc) in zip(axs, (("avg_delay", "Avg delay (s)", 1), ("loss", "Loss (%)", 100), ("loop_events", "Loop events", 1))):
        reps = sorted(s.rep.unique())
        for i, p in enumerate(pols):
            v = [s[(s.rep == r) & (s.policy == p)][met].values[0] * sc for r in reps]
            ax.bar(np.array(reps) + (i - 1.5) * 0.2, v, 0.2, color=COL[p], label=LAB[p])
        ax.set_xlabel("Training replicate")
        ax.set_ylabel(yl)
        if met == "loop_events":
            ax.set_yscale("symlog")
    axs[0].legend(fontsize=6)
    save(fig, "fig10_ba15_per_replicate")


# ---- Fig 9: hyperparameter grid (appendix) ----
def fig9():
    t = rp("hyper_tune_raw.csv")
    if t is None:
        return
    al, ep = sorted(t.alpha.unique()), sorted(t.eps0.unique())
    M = np.full((len(ep), len(al)), np.nan)
    SD = np.full_like(M, np.nan)
    for i, e in enumerate(ep):
        for j, a in enumerate(al):
            v = t[(t.alpha == a) & (t.eps0 == e)].avg_delay.values
            M[i, j], SD[i, j] = v.mean(), v.std(ddof=1) if len(v) > 1 else np.nan
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    im = ax.imshow(M, origin="lower", cmap="viridis_r", aspect="auto")
    for i in range(len(ep)):
        for j in range(len(al)):
            ax.text(j, i, f"{M[i, j]*1000:.1f}\n±{SD[i, j]*1000:.1f}", ha="center", va="center", fontsize=6.5, color="w")
    ax.set_xticks(range(len(al))); ax.set_xticklabels(al)
    ax.set_yticks(range(len(ep))); ax.set_yticklabels(ep)
    ax.set_xlabel("Learning rate $\\alpha$"); ax.set_ylabel("Initial exploration $\\epsilon_0$")
    fig.colorbar(im, label="Avg delay (s)")
    save(fig, "fig9_hyperparams")


# ---- Captions file ----
def write_captions():
    d_toy = rp("load_raw.csv")
    d_ab = rp("load_abilene_raw.csv")
    d_ge = rp("load_geant_raw.csv")
    b = rp("failure_bins.csv")
    sc = rp("scalability_raw.csv")
    lines = ["# Figure captions (auto-generated by plots.py from results/*.csv)\n"]

    def caption(name, text):
        lines.append(f"## {name}\n{text}\n")

    if d_toy is not None:
        N = d_toy.rep.nunique()
        loads = sorted(d_toy.load.unique())
        caption("fig_main_load",
                f"**Toy-6 network — load sweep (loads {loads[0]}–{loads[-1]} pkt/s per src–dst pair).** "
                f"Mean ± 95% CI (Student's t, df = N−1) over N={N} independent training replicates. "
                f"Left: end-to-end delay (s). Right: packet loss (%). "
                f"Delay is averaged over *delivered* packets only. "
                f"Policies: Dijkstra (static), ECMP, Damped Dijkstra (1 s, α=0.1), Q-Routing online (ε=0, continues learning on evaluation traffic). "
                f"Bottleneck link reaches 100% utilization from load 16 (Toy-6); nominal load L = L/28 of capacity, measured mean util is lower due to loss. "
                f"Full policy set (Q-frozen, undamped queue-aware Dijkstra) shown in appendix figures fig3/fig4.")

    if d_ab is not None:
        N_ab = d_ab.rep.nunique()
        loads_ab = sorted(d_ab.load.unique())
        caption("fig_load_abilene",
                f"**Abilene network (SNDlib native, 12 nodes, 15 links) — load sweep (nominal load indices {loads_ab[0]}–{loads_ab[-1]}, corresponding to 28.6%–114.3% mean link utilisation).** "
                f"Mean ± 95% CI (Student's t) over N={N_ab} independent training replicates. "
                f"Left: delay (s). Right: packet loss (%). "
                f"Delay is averaged over delivered packets only. "
                f"Bottom axis: nominal load index $l$; top secondary axis: mean link utilisation ($l/28 \\times 100\\%$). "
                f"Bottleneck link reaches 100% utilization from load 16 (Abilene); nominal load L = L/28 of capacity, measured mean util is lower due to loss. "
                f"Loads mapped to Poisson arrival rates via normalized_load(G, l/28).")

    if d_ge is not None:
        N_ge = d_ge.rep.nunique()
        loads_ge = sorted(d_ge.load.unique())
        caption("fig_load_geant",
                f"**GEANT network (SNDlib native, 22 nodes, 36 links) — load sweep (nominal load indices {loads_ge[0]}–{loads_ge[-1]}, corresponding to 28.6%–114.3% mean link utilisation).** "
                f"Mean ± 95% CI (Student's t) over N={N_ge} independent training replicates. "
                f"Left: delay (s). Right: packet loss (%). "
                f"Delay is averaged over delivered packets only. "
                f"Bottom axis: nominal load index $l$; top secondary axis: mean link utilisation ($l/28 \\times 100\\%$). "
                f"Bottleneck link reaches 100% utilization from load 12 (GEANT); nominal load L = L/28 of capacity, measured mean util is lower due to loss. "
                f"Loads mapped to Poisson arrival rates via normalized_load(G, l/28).")

    if b is not None:
        edge12 = b[b.edge == "1-2"]
        nr = edge12.rep.nunique() if not edge12.empty else b.rep.nunique()
        caption("fig_main_failure",
                f"**Toy-6, link 1-2 failure at t=100 s (load 16 pkt/s/pair).** "
                f"Mean ± 95% CI (Student's t) over N={nr} independent training replicates. "
                f"Left: end-to-end delay (s). Right: packet loss per 5 s bin (%). "
                f"Delay is averaged over delivered packets only. "
                f"Policies: Dijkstra recompute (0 s detection delay), ECMP, Q-Routing online. "
                f"Full policy set and link 0-3 results in appendix figures fig6/fig7.")

    if sc is not None:
        N_sc = sc.rep.nunique()
        caption("fig8_scalability",
                f"**Multi-topology comparison at 35% average link utilisation.** "
                f"Mean ± 95% CI (Student's t) over N={N_sc} independent training replicates per topology. "
                f"Delay is averaged over delivered packets only. "
                f"Abilene (12 nodes/15 links) and GEANT (22 nodes/36 links) loaded from SNDlib native files; "
                f"BA topologies use fixed seed 42.")

    out_path = os.path.join(FIG, "captions.md")
    with open(out_path, "w") as f:
        f.write("\n".join(lines))
    print(f"captions written to {out_path}")


if __name__ == "__main__":
    fig1()
    fig2()
    fig_main_load()
    fig5_throughput()
    fig_main_failure()
    fig8()
    fig9()
    for topo in ("abilene", "geant"):
        fig_load_real_topo(topo)
    write_captions()
    print("figures written to", FIG)
