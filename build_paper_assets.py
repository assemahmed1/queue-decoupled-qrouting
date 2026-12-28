#!/usr/bin/env python3
"""
build_paper_assets.py - Curates and generates all unified paper assets in `paper_assets/`
so that EVERY policy figure and table includes V5 and V6 alongside V0-V4 and baselines
(no V0-only or V0-V4-only figures).

Load Mapping Ground Truth (verified across topologies.py and experiment scripts):
  - On Abilene, GEANT, BA-15, and BA-30, nominal "Load X" maps to target average
    link utilization X / 28 via `rate = topologies.normalized_load(G, X / 28.0)`
    (e.g., Abilene X=16 -> 5.195 pkt/s/pair, X=28 -> 9.091; GEANT X=16 -> 3.516).
  - Only on Toy-6 does nominal Load X equal X pkt/s per pair (`normalized_load(Toy-6, X/28) = X`).

Outputs inside `paper_assets/`:
  1. `figures/` (every figure in PNG 300dpi, vector PDF, and SVG):
       - `fig01_topologies`           : Benchmark topologies (Toy-6, Abilene, GEANT, BA-15, BA-30)
       - `figP1_system_architecture`  : Proposed V5/V6 Router Architecture diagram
       - `figP2_cross_topology_35util`: Online & Frozen comparison across all 5 topologies (35% util, N=20)
       - `figP3_unified_load_sweeps`  : Abilene (N=20) & GEANT (N=10) Delay + Loss sweeps
       - `figP4_unified_link_failures`: Load 16 (6 edges) & Load 8 (4 edges) Delay + Loss comparisons
       - `figP5_gain_summary`         : Delay Reduction Gain (%) heatmap of V5/V6 vs ECMP, V4, Tuned Classical
       - `figP6_unified_tuning`       : Disjoint tuning comparison across ALL variants V0..V6 (Toy-6 & Abilene)
       - `figP7_replicate_variance`   : Replicate-level variance across GEANT, BA-15, BA-30 (V0..V6 + ECMP)
       - `figP8_util_throughput`      : Avg link utilization & throughput vs load (Abilene & GEANT, V0..V6)
       - `figP9_overhead`             : Memory (KB) & lookup latency (us) for Dijkstra, ECMP, V0-V4, V5/V6
       - `figP10_loops_ttl`           : Loop events & drops_buffer/drops_ttl breakdown at 35% util (N=20)
       - `captions_paper.md`          : Ready-to-use captions with exact CSV values and sample sizes N
  2. `tables/` :
       - `all_paper_tables.tex` & `.md` (Tables I-VIII computed directly from CSVs)
  3. `algorithms.tex`, `references.bib`, `README_ASSETS.md`.
"""

import json
import os
import shutil

os.environ["MPLCONFIGDIR"] = "/tmp/mplconfig"
os.makedirs("/tmp/mplconfig", exist_ok=True)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
import pandas as pd
import scipy.stats as sst

PROJ = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(PROJ, "results")
OLD_FIG = os.path.join(PROJ, "figures")

PA = os.path.join(PROJ, "paper_assets")
PA_FIG = os.path.join(PA, "figures")
PA_TAB = os.path.join(PA, "tables")
for d in (PA, PA_FIG, PA_TAB):
    os.makedirs(d, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.5,
    "axes.labelsize": 9.0,
    "axes.titlesize": 9.2,
    "legend.fontsize": 7.5,
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.0,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

OKABE = {
    "black": "#000000",
    "orange": "#E69F00",
    "sky": "#56B4E9",
    "green": "#009E73",
    "yellow": "#F0E442",
    "blue": "#0072B2",
    "vermillion": "#D55E00",
    "reddish_purple": "#CC79A7",
    "purple": "#CC79A7",
    "gray": "#999999",
}

STYLE = {
    "dijkstra":        dict(label="Dijkstra (static)",              color=OKABE["black"],      ls="-",  mk="s", hatch=""),
    "recompute_0.0":   dict(label="Dijkstra + recompute (0s)",      color=OKABE["black"],      ls="-",  mk="s", hatch=""),
    "ecmp":            dict(label="ECMP",                           color=OKABE["orange"],     ls="--", mk="o", hatch="//"),
    "dyn-1s-a0.1":     dict(label="Damped Dijkstra (1s, α=0.1)",    color=OKABE["purple"],     ls="-.", mk="v", hatch=".."),
    "LocalQueueECMP":  dict(label="LocalQueueECMP (classical)",     color=OKABE["gray"],       ls=":",  mk="^", hatch="\\\\"),
    "DampedWCMP":      dict(label="DampedWCMP (classical)",         color=OKABE["purple"],     ls="-.", mk="v", hatch="xx"),
    "q-v0-online":     dict(label="V0 online (original)",           color=OKABE["vermillion"], ls=":",  mk="X", hatch="--"),
    "q-v0-frozen":     dict(label="V0 frozen",                      color=OKABE["vermillion"], ls=":",  mk="X", hatch="--"),
    "q-v1-online":     dict(label="V1 online (low α)",              color=OKABE["gray"],       ls=":",  mk="P", hatch=".."),
    "q-v1-frozen":     dict(label="V1 frozen",                      color=OKABE["gray"],       ls=":",  mk="P", hatch=".."),
    "q-v2-online":     dict(label="V2 online (decay α)",            color=OKABE["sky"],        ls="-.", mk="p", hatch="++"),
    "q-v3-online":     dict(label="V3 online (softmax)",            color=OKABE["purple"],     ls="-.", mk="h", hatch="xx"),
    "q-v4-online":     dict(label="V4 online (softmax+decay)",      color=OKABE["yellow"],     ls="--", mk="^", hatch="oo"),
    "q-v4-frozen":     dict(label="V4 frozen",                      color=OKABE["yellow"],     ls="--", mk="^", hatch="oo"),
    "q-v5-online":     dict(label="V5 online (proposed Q-decoupled)",color=OKABE["green"],     ls="-",  mk="D", hatch=""),
    "q-v5-frozen":     dict(label="V5 frozen",                      color=OKABE["green"],      ls="-",  mk="D", hatch=""),
    "q-v6-online":     dict(label="V6 online (proposed surprise-α)",color=OKABE["blue"],       ls="-",  mk="P", hatch="///"),
    "q-v6-frozen":     dict(label="V6 frozen",                      color=OKABE["blue"],       ls="-",  mk="P", hatch="///"),
}


def tci(arr):
    a = np.asarray(arr, dtype=float)
    a = a[~np.isnan(a)]
    n = len(a)
    if n == 0:
        return float("nan"), 0.0
    if n < 2 or np.all(a == a[0]):
        return float(np.mean(a)), 0.0
    return float(np.mean(a)), float(sst.sem(a) * sst.t.ppf(0.975, df=n - 1))


def save_all_formats(fig, name):
    for ext in ("png", "pdf", "svg"):
        fig.savefig(os.path.join(PA_FIG, f"{name}.{ext}"))
    plt.close(fig)
    print(f"✓ Saved {name}.{{png,pdf,svg}} in paper_assets/figures/")


def cleanup_legacy_paper_figures():
    """Remove any V0-only or V0-V4-only figures from paper_assets/figures/."""
    legacy = [
        "fig08_tuning", "fig09_convergence_toy6", "fig10_hyperparams_toy6",
        "fig11_overhead", "fig12_replicate_variance",
        "figA1_load_toy6_all_baselines", "figA2_load_util_throughput",
    ]
    removed = 0
    for name in legacy:
        for ext in ("png", "pdf", "svg"):
            p = os.path.join(PA_FIG, f"{name}.{ext}")
            if os.path.exists(p):
                os.remove(p)
                removed += 1
    if removed:
        print(f"✓ Removed {removed} legacy V0/V4-only figure files from paper_assets/figures/")

    # Copy topology overview (policy-independent)
    for ext in ("png", "pdf", "svg"):
        src = os.path.join(OLD_FIG, f"fig01_topologies.{ext}")
        dst = os.path.join(PA_FIG, f"fig01_topologies.{ext}")
        if os.path.exists(src):
            shutil.copy2(src, dst)
    print("✓ Kept fig01_topologies.{png,pdf,svg} (policy-independent graph suite)")


# =============================================================================
# New Fig P1: System Model & Proposed V5/V6 Architecture Diagram
# =============================================================================
def draw_box(ax, x, y, w, h, title, body, fc="#F7FAFC", ec="#2D3748", title_col="#1A365D", lw=1.2, title_fs=9.0, body_fs=7.8):
    box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.10",
                         facecolor=fc, edgecolor=ec, linewidth=lw)
    ax.add_patch(box)
    ax.text(x + w / 2, y + h - 0.12, title, ha="center", va="top", fontsize=title_fs,
            fontweight="bold", color=title_col)
    if body:
        ax.text(x + w / 2, y + (h - 0.30) / 2, body, ha="center", va="center", fontsize=body_fs,
                color="#222222", linespacing=1.30)


def draw_arrow(ax, x1, y1, x2, y2, label="", col="#2D3748", ls="-", rad=0.0, lpos=(0, 0), fs=7.6):
    arr = FancyArrowPatch((x1, y1), (x2, y2),
                          connectionstyle=f"arc3,rad={rad}",
                          arrowstyle="-|>,head_length=5,head_width=3",
                          color=col, linestyle=ls, linewidth=1.3)
    ax.add_patch(arr)
    if label:
        mx = (x1 + x2) / 2 + lpos[0]
        my = (y1 + y2) / 2 + lpos[1]
        ax.text(mx, my, label, fontsize=fs, color=col, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.92))


def plot_system_architecture():
    fig, ax = plt.subplots(figsize=(12.2, 5.4))
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 5.55)
    ax.axis("off")

    r_u = FancyBboxPatch((0.15, 0.20), 7.15, 5.15, boxstyle="round,pad=0.06,rounding_size=0.16",
                         facecolor="#F8FAFC", edgecolor="#0072B2", linewidth=1.5)
    ax.add_patch(r_u)
    ax.text(0.32, 5.22,
            "Distributed Router Agent u\n(Local Table and Queue + Neighbour Echo, No Central Controller)",
            fontsize=8.2, fontweight="bold", color="#0072B2", va="top", linespacing=1.22)

    draw_box(ax, 0.28, 3.00, 1.38, 1.18, "Incoming Pkt",
             "Destination d\nPrev hop p\nTTL <= 64", fc="#EDF2F7", ec="#4A5568", title_fs=8.4, body_fs=7.2)

    draw_box(ax, 1.94, 2.90, 2.74, 1.38, "Shared V5/V6 Forwarding Score",
             "est(u,d,y) = local_q(u,y)\n              + Q_down[u][d][y]\ny*: Softmax(tau) / argmin",
             fc="#E6FFFA", ec="#009E73", title_col="#00664B", title_fs=8.1, body_fs=7.1)

    draw_box(ax, 4.98, 3.08, 2.02, 1.18, "Link Queue (u -> y)",
             "FIFO Drop-Tail\nqlimit = 50 pkts\nrate = 100 pkt/s", fc="#FFFBEB", ec="#E69F00", title_col="#975A16", title_fs=8.2, body_fs=7.1)
    draw_box(ax, 4.74, 1.66, 2.38, 1.00, "Buffer / Link Drop",
             "drop_penalty = 0.5\n(Abilene-tuned; Toy-6 V6 uses 1.0)\ninstant drop feedback",
             fc="#FFF5F5", ec="#D55E00", title_col="#9B2C2C", title_fs=8.2, body_fs=6.5)

    draw_box(ax, 0.28, 0.34, 6.84, 1.06, "Shared V5/V6 Bellman Update (Online Training & Evaluation)",
             "Shared V5/V6: target = (tx + prop) + t_echo   |   alpha = max(0.05, 0.5/(1 + visits/50))\n"
             "V6 only: TD surprise (>25%) or Drop boosts alpha -> 0.50  (rel_err = |target - Q_down| / max(Q_down, 15 ms))",
             fc="#EBF8FF", ec="#0072B2", title_col="#004C7A", title_fs=8.1, body_fs=6.5)

    r_v = FancyBboxPatch((7.85, 1.32), 4.60, 4.03, boxstyle="round,pad=0.06,rounding_size=0.16",
                         facecolor="#F8FAFC", edgecolor="#4A5568", linewidth=1.3, linestyle="--")
    ax.add_patch(r_v)
    ax.text(8.02, 5.20, "Downstream Neighbor Agent v", fontsize=8.4, fontweight="bold", color="#2D3748", va="top")

    draw_box(ax, 8.02, 3.08, 2.00, 1.18, "Neighbor v Arrival",
             "Measure hop_time\nCompute Split-Horizon\necho estimate", fc="#EDF2F7", ec="#4A5568", title_fs=8.2, body_fs=7.0)

    draw_box(ax, 10.28, 3.08, 1.98, 1.18, "Next Hop z -> d",
             "Forward toward d\n(deliver if v == d)", fc="#EDF2F7", ec="#4A5568", title_fs=8.2, body_fs=7.1)

    draw_box(ax, 8.02, 1.52, 4.26, 1.06, "Split-Horizon Echo Rule (Shared V5/V6)",
             "t_echo = min_{z in N(v), z != u} [ local_q(v,z) + Q_down[v][d][z] ]\n"
             "(Excludes sender u unless u is the sole neighbor)", fc="#FAF5FF", ec="#CC79A7", title_col="#702459", title_fs=8.0, body_fs=6.4)

    draw_arrow(ax, 1.66, 3.58, 1.94, 3.58, "")
    draw_arrow(ax, 4.68, 3.66, 4.98, 3.66, "")
    draw_arrow(ax, 10.02, 3.66, 10.28, 3.66, "")
    draw_arrow(ax, 5.95, 3.08, 5.95, 2.66, "overflow", col="#D55E00", lpos=(0.42, 0.0), fs=7.2)
    draw_arrow(ax, 4.20, 2.90, 4.74, 2.16, "link\ndown", col="#D55E00", lpos=(-0.22, -0.10), fs=7.2)
    draw_arrow(ax, 7.00, 3.66, 8.02, 3.66, "tx + prop\n(5 ms)", col="#0072B2", lpos=(0.0, 0.34), fs=7.2)
    draw_arrow(ax, 9.02, 3.08, 9.02, 2.58, "")
    draw_arrow(ax, 8.02, 1.84, 7.12, 0.96, "echo t_echo\n(needs piggybacking\nin a real network)",
               col="#CC79A7", ls="--", rad=-0.12, lpos=(1.60, -0.52), fs=7.0)
    draw_arrow(ax, 5.20, 1.66, 4.65, 1.40, "Drop boost\n(V6 only)", col="#D55E00", ls="--", lpos=(0.82, -0.02), fs=6.9)
    draw_arrow(ax, 5.98, 4.26, 3.30, 4.28, "local_q(u,y) [zero overhead]", col="#009E73", ls=":", rad=0.16, lpos=(0.0, 0.34), fs=7.3)

    save_all_formats(fig, "figP1_system_architecture")


# =============================================================================
# New Fig P2: Cross-Topology 35% Utilization (Online & Frozen)
# =============================================================================
def plot_cross_topology_35util():
    scal_v4 = pd.read_csv(os.path.join(RES, "scalability_v4_raw.csv"))
    scal_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_scalability.csv"))
    scal_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_scalability.csv"))

    topos = ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"]
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.3))

    pols_a = [
        ("ecmp", scal_v4),
        ("LocalQueueECMP", scal_cl),
        ("q-v0-online", scal_v4),
        ("q-v4-online", scal_v4),
        ("q-v5-online", scal_v5),
        ("q-v6-online", scal_v5),
    ]
    x = np.arange(len(topos))
    w = 0.135
    for idx, (pn, df) in enumerate(pols_a):
        st = STYLE[pn]
        means, cis = [], []
        for tp in topos:
            sub = df[(df.topology == tp) & (df.policy == pn)].sort_values("rep")
            m, c = tci(sub["avg_delay"] * 1000)
            means.append(m); cis.append(c)
        axes[0].bar(x + (idx - 2.5) * w, means, w, yerr=cis, capsize=1.8,
                    label=st["label"], color=st["color"], hatch=st["hatch"],
                    edgecolor="black", linewidth=0.5, error_kw=dict(lw=0.8))
    axes[0].set_xticks(x); axes[0].set_xticklabels(topos)
    axes[0].set_ylabel("Mean End-to-End Delay (ms)")
    axes[0].set_title("(a) Online Evaluation at 35% Utilization (N=20)")
    axes[0].grid(axis="y", alpha=0.3)
    axes[0].legend(loc="upper left", fontsize=7.0, frameon=True)

    pols_b = [
        ("q-v0-frozen", scal_v4),
        ("q-v1-frozen", scal_v4),
        ("q-v4-frozen", scal_v4),
        ("q-v5-frozen", scal_v5),
        ("q-v6-frozen", scal_v5),
    ]
    w2 = 0.155
    for idx, (pn, df) in enumerate(pols_b):
        st = STYLE[pn]
        means, cis, losses = [], [], []
        for tp in topos:
            sub = df[(df.topology == tp) & (df.policy == pn)].sort_values("rep")
            m, c = tci(sub["avg_delay"] * 1000)
            lm, _ = tci(sub["loss"] * 100)
            means.append(m); cis.append(c); losses.append(lm)
        bars = axes[1].bar(x + (idx - 2.0) * w2, means, w2, yerr=cis, capsize=1.8,
                           label=st["label"], color=st["color"], hatch=st["hatch"],
                           edgecolor="black", linewidth=0.5, error_kw=dict(lw=0.8))
        for b, lm, ci in zip(bars, losses, cis):
            if lm > 0.5:
                axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + ci + 2.0,
                             f"{lm:.1f}%\nloss", ha="center", va="bottom", fontsize=5.6, color="#9B2C2C", fontweight="bold")
    axes[1].set_xticks(x); axes[1].set_xticklabels(topos)
    axes[1].set_ylabel("Mean End-to-End Delay (ms)")
    axes[1].set_title("(b) Frozen-Policy Stability at 35% Utilization (N=20)")
    axes[1].set_ylim(0, 140)
    axes[1].grid(axis="y", alpha=0.3)
    axes[1].legend(loc="upper left", fontsize=7.0, frameon=True)

    fig.tight_layout()
    save_all_formats(fig, "figP2_cross_topology_35util")


# =============================================================================
# New Fig P3: Unified Load Sweeps (Abilene & GEANT)
# =============================================================================
def plot_unified_load_sweeps():
    ab_v4 = pd.read_csv(os.path.join(RES, "load_abilene_v4_raw.csv"))
    ge_v4 = pd.read_csv(os.path.join(RES, "load_geant_v4_raw.csv"))
    ld_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_load.csv"))
    ld_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_load.csv"))

    loads = [12, 16, 20, 24, 28]
    fig, axes = plt.subplots(2, 2, figsize=(6.8, 6.8), sharex=True)
    panels = [
        (0, "Abilene (N=20)", ab_v4, ld_cl[ld_cl.topology == "abilene"], ld_v5[ld_v5.topology == "abilene"]),
        (1, "GEANT (N=10)",   ge_v4, ld_cl[ld_cl.topology == "geant"],   ld_v5[ld_v5.topology == "geant"]),
    ]

    for col_idx, ttitle, df4, dfc, df5 in panels:
        pols = [
            ("ecmp", df4), ("DampedWCMP", dfc), ("LocalQueueECMP", dfc),
            ("q-v0-online", df4), ("q-v4-online", df4),
            ("q-v5-online", df5), ("q-v6-online", df5),
        ]
        for pn, dfsrc in pols:
            st = STYLE[pn]
            d_m, d_c, l_m, l_c = [], [], [], []
            for l in loads:
                sub = dfsrc[(dfsrc.load == l) & (dfsrc.policy == pn)]
                m1, c1 = tci(sub["avg_delay"] * 1000)
                m2, c2 = tci(sub["loss"] * 100)
                d_m.append(m1); d_c.append(c1); l_m.append(m2); l_c.append(c2)
            axes[0, col_idx].errorbar(loads, d_m, yerr=d_c, label=st["label"],
                                      color=st["color"], linestyle=st["ls"], marker=st["mk"],
                                      linewidth=1.5, markersize=4.5, capsize=2.2)
            axes[1, col_idx].errorbar(loads, l_m, yerr=l_c, label=st["label"],
                                      color=st["color"], linestyle=st["ls"], marker=st["mk"],
                                      linewidth=1.5, markersize=4.5, capsize=2.2)

        axes[0, col_idx].set_title(f"{ttitle} — Mean Delay", fontsize=9.0)
        axes[0, col_idx].set_ylabel("Mean Delay (ms)", fontsize=8.5)
        axes[0, col_idx].tick_params(labelsize=8.0)
        axes[0, col_idx].grid(True, alpha=0.3)
        axes[1, col_idx].set_title(f"{ttitle} — Packet Loss", fontsize=9.0)
        axes[1, col_idx].set_ylabel("Packet Loss (%)", fontsize=8.5)
        axes[1, col_idx].set_xlabel("Nominal load level X\n(target utilisation = X/28)", fontsize=8.2)
        axes[1, col_idx].set_xticks(loads)
        axes[1, col_idx].tick_params(labelsize=8.0)
        axes[1, col_idx].grid(True, alpha=0.3)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.145),
               ncol=2, fontsize=7.9, frameon=True)
    fig.tight_layout(rect=[0, 0.145, 1, 1])
    save_all_formats(fig, "figP3_unified_load_sweeps")


# =============================================================================
# New Fig P4: Unified Link Failures (Load 16 & Load 8)
# =============================================================================
def plot_unified_link_failures():
    f16_v4 = pd.read_csv(os.path.join(RES, "failure_v4_raw.csv"))
    f16_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_failure16.csv"))
    f16_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_failure16.csv"))
    f8_v4 = pd.read_csv(os.path.join(RES, "failure_load8_posthoc_raw.csv"))
    f8_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_failure8.csv"))
    f8_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_failure8.csv"))

    fig, axes = plt.subplots(4, 1, figsize=(6.8, 7.4))
    edges16 = [("Toy-6", "0-3"), ("Toy-6", "1-2"), ("Abilene", "3-6"), ("Abilene", "5-6"), ("GEANT", "0-4"), ("GEANT", "2-12")]
    labels16 = [f"{tp} ({ed})" for tp, ed in edges16]
    pols16 = [
        ("recompute_0.0", f16_v4), ("ecmp", f16_v4), ("DampedWCMP", f16_cl),
        ("LocalQueueECMP", f16_cl), ("q-v4-online", f16_v4),
        ("q-v5-online", f16_v5), ("q-v6-online", f16_v5),
    ]
    x16 = np.arange(len(edges16)); w16 = 0.115
    for idx, (pn, dfsrc) in enumerate(pols16):
        st = STYLE[pn]
        dm, dc, lm, lc = [], [], [], []
        for tp, ed in edges16:
            sub = dfsrc[(dfsrc.topology == tp) & (dfsrc.edge == ed) & (dfsrc.policy == pn)]
            m1, c1 = tci(sub["post_delay"] * 1000); m2, c2 = tci(sub["post_loss"] * 100)
            dm.append(m1); dc.append(c1); lm.append(m2); lc.append(c2)
        axes[0].bar(x16 + (idx - 3.0) * w16, dm, w16, yerr=dc, capsize=1.3,
                    label=st["label"], color=st["color"], hatch=st["hatch"], edgecolor="black", linewidth=0.45, error_kw=dict(lw=0.7))
        axes[1].bar(x16 + (idx - 3.0) * w16, lm, w16, yerr=lc, capsize=1.3,
                    label=st["label"], color=st["color"], hatch=st["hatch"], edgecolor="black", linewidth=0.45, error_kw=dict(lw=0.7))

    axes[0].set_xticks(x16); axes[0].set_xticklabels(labels16, fontsize=8.0)
    axes[0].set_ylabel("Post-Failure Delay (ms)", fontsize=8.5)
    axes[0].set_title("(a) Load 16 Link Failures — Post-Failure Delay (Abilene Saturated)", fontsize=9.0)
    axes[0].set_ylim(0, 565); axes[0].tick_params(labelsize=8.0); axes[0].grid(axis="y", alpha=0.3)

    axes[1].set_xticks(x16); axes[1].set_xticklabels(labels16, fontsize=8.0)
    axes[1].set_ylabel("Post-Failure Loss (%)", fontsize=8.5)
    axes[1].set_title("(b) Load 16 Link Failures — Post-Failure Packet Loss", fontsize=9.0)
    axes[1].set_ylim(0, 29.5); axes[1].tick_params(labelsize=8.0); axes[1].grid(axis="y", alpha=0.3)

    edges8 = [("Abilene", "3-6"), ("Abilene", "5-6"), ("GEANT", "0-4"), ("GEANT", "2-12")]
    labels8 = [f"{tp} ({ed})" for tp, ed in edges8]
    pols8 = [
        ("recompute_0.0", f8_v4), ("ecmp", f8_v4), ("DampedWCMP", f8_cl),
        ("LocalQueueECMP", f8_cl), ("q-v0-online", f8_v4), ("q-v2-online", f8_v4),
        ("q-v5-online", f8_v5), ("q-v6-online", f8_v5),
    ]
    x8 = np.arange(len(edges8)); w8 = 0.102
    for idx, (pn, dfsrc) in enumerate(pols8):
        st = STYLE[pn]
        dm, dc, lm, lc = [], [], [], []
        for tp, ed in edges8:
            sub = dfsrc[(dfsrc.topology == tp) & (dfsrc.edge == ed) & (dfsrc.policy == pn)]
            m1, c1 = tci(sub["post_delay"] * 1000); m2, c2 = tci(sub["post_loss"] * 100)
            dm.append(m1); dc.append(c1); lm.append(m2); lc.append(c2)
        axes[2].bar(x8 + (idx - 3.5) * w8, dm, w8, yerr=dc, capsize=1.2,
                    label=st["label"], color=st["color"], hatch=st["hatch"], edgecolor="black", linewidth=0.45, error_kw=dict(lw=0.7))
        axes[3].bar(x8 + (idx - 3.5) * w8, lm, w8, yerr=lc, capsize=1.2,
                    label=st["label"], color=st["color"], hatch=st["hatch"], edgecolor="black", linewidth=0.45, error_kw=dict(lw=0.7))

    axes[2].set_xticks(x8); axes[2].set_xticklabels(labels8, fontsize=8.0)
    axes[2].set_ylabel("Post-Failure Delay (ms)", fontsize=8.5)
    axes[2].set_title("(c) Load 8 Link Failures (Below Saturation, N=20) — Delay", fontsize=9.0)
    axes[2].set_ylim(0, 118); axes[2].tick_params(labelsize=8.0); axes[2].grid(axis="y", alpha=0.3)

    axes[3].set_xticks(x8); axes[3].set_xticklabels(labels8, fontsize=8.0)
    axes[3].set_ylabel("Post-Failure Loss (%)", fontsize=8.5)
    axes[3].set_title("(d) Load 8 Link Failures (Below Saturation, N=20) — Packet Loss", fontsize=9.0)
    axes[3].set_ylim(0, 0.35); axes[3].tick_params(labelsize=8.0); axes[3].grid(axis="y", alpha=0.3)

    fig.tight_layout(h_pad=0.75)
    axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.22), ncol=2, fontsize=7.8, frameon=True)
    axes[3].legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=2, fontsize=7.8, frameon=True)
    save_all_formats(fig, "figP4_unified_link_failures")


# =============================================================================
# New Fig P5: Quantitative Delay Reduction Gain Heatmap (V5 & V6)
# =============================================================================
def plot_gain_summary():
    scal_v4 = pd.read_csv(os.path.join(RES, "scalability_v4_raw.csv"))
    scal_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_scalability.csv"))
    scal_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_scalability.csv"))
    ab_v4 = pd.read_csv(os.path.join(RES, "load_abilene_v4_raw.csv"))
    ge_v4 = pd.read_csv(os.path.join(RES, "load_geant_v4_raw.csv"))
    ld_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_load.csv"))
    ld_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_load.csv"))
    f16_v4 = pd.read_csv(os.path.join(RES, "failure_v4_raw.csv"))
    f16_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_failure16.csv"))
    f16_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_failure16.csv"))

    scenarios = [
        ("35% Toy-6",     scal_v4[scal_v4.topology=="Toy-6"], scal_cl[scal_cl.topology=="Toy-6"], scal_v5[scal_v5.topology=="Toy-6"], "avg_delay", "LocalQueueECMP"),
        ("35% Abilene",   scal_v4[scal_v4.topology=="Abilene"], scal_cl[scal_cl.topology=="Abilene"], scal_v5[scal_v5.topology=="Abilene"], "avg_delay", "LocalQueueECMP"),
        ("35% GEANT",     scal_v4[scal_v4.topology=="GEANT"], scal_cl[scal_cl.topology=="GEANT"], scal_v5[scal_v5.topology=="GEANT"], "avg_delay", "LocalQueueECMP"),
        ("35% BA-15",     scal_v4[scal_v4.topology=="BA-15"], scal_cl[scal_cl.topology=="BA-15"], scal_v5[scal_v5.topology=="BA-15"], "avg_delay", "LocalQueueECMP"),
        ("35% BA-30",     scal_v4[scal_v4.topology=="BA-30"], scal_cl[scal_cl.topology=="BA-30"], scal_v5[scal_v5.topology=="BA-30"], "avg_delay", "LocalQueueECMP"),
        ("L16 Abilene",   ab_v4[ab_v4.load==16], ld_cl[(ld_cl.topology=="abilene")&(ld_cl.load==16)], ld_v5[(ld_v5.topology=="abilene")&(ld_v5.load==16)], "avg_delay", "DampedWCMP"),
        ("L16 GEANT",     ge_v4[ge_v4.load==16], ld_cl[(ld_cl.topology=="geant")&(ld_cl.load==16)],   ld_v5[(ld_v5.topology=="geant")&(ld_v5.load==16)],   "avg_delay", "DampedWCMP"),
        ("Fail Toy 1-2",  f16_v4[(f16_v4.topology=="Toy-6")&(f16_v4.edge=="1-2")],     f16_cl[(f16_cl.topology=="Toy-6")&(f16_cl.edge=="1-2")],     f16_v5[(f16_v5.topology=="Toy-6")&(f16_v5.edge=="1-2")],     "post_delay", "DampedWCMP"),
        ("Fail GE 2-12",  f16_v4[(f16_v4.topology=="GEANT")&(f16_v4.edge=="2-12")],    f16_cl[(f16_cl.topology=="GEANT")&(f16_cl.edge=="2-12")],    f16_v5[(f16_v5.topology=="GEANT")&(f16_v5.edge=="2-12")],    "post_delay", "DampedWCMP"),
    ]
    row_labels = [
        "V5 vs. ECMP", "V5 vs. V4 (prior RL)", "V5 vs. Tuned Classical",
        "V6 vs. ECMP", "V6 vs. V4 (prior RL)", "V6 vs. Tuned Classical",
    ]
    mat = np.zeros((len(row_labels), len(scenarios)))
    for j, (_, df4, dfc, df5, col, cl_pol) in enumerate(scenarios):
        m_ecmp = df4[df4.policy == "ecmp"][col].mean()
        m_v4   = df4[df4.policy == "q-v4-online"][col].mean()
        m_cl   = dfc[dfc.policy == cl_pol][col].mean()
        m_v5   = df5[df5.policy == "q-v5-online"][col].mean()
        m_v6   = df5[df5.policy == "q-v6-online"][col].mean()
        mat[0, j] = (m_ecmp - m_v5) / m_ecmp * 100.0
        mat[1, j] = (m_v4   - m_v5) / m_v4   * 100.0
        mat[2, j] = (m_cl   - m_v5) / m_cl   * 100.0
        mat[3, j] = (m_ecmp - m_v6) / m_ecmp * 100.0
        mat[4, j] = (m_v4   - m_v6) / m_v4   * 100.0
        mat[5, j] = (m_cl   - m_v6) / m_cl   * 100.0

    fig, ax = plt.subplots(figsize=(10.5, 4.0))
    im = ax.imshow(mat, cmap="YlGn", aspect="auto", vmin=0, vmax=65)
    ax.set_xticks(np.arange(len(scenarios))); ax.set_xticklabels([s[0] for s in scenarios], fontsize=8.0)
    ax.set_yticks(np.arange(len(row_labels))); ax.set_yticklabels(row_labels, fontsize=8.5)
    ax.set_title("End-to-End Delay Reduction Gain (%) of Proposed V5 & V6 Across All Benchmark Regimes")
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            val = mat[i, j]
            ax.text(j, i, f"{val:+.1f}%", ha="center", va="center",
                    color="white" if val > 35 else "black", fontsize=7.6, fontweight="bold")
    cbar = fig.colorbar(im, ax=ax, shrink=0.88)
    cbar.set_label("Delay Reduction Gain (%)")
    fig.tight_layout()
    save_all_formats(fig, "figP5_gain_summary")


# =============================================================================
# New Fig P6: Unified Tuning Across ALL Variants V0..V6 (Toy-6 & Abilene)
# =============================================================================
def plot_unified_tuning():
    tv4 = pd.read_csv(os.path.join(RES, "tune_v4.csv"))
    tv5 = pd.read_csv(os.path.join(RES, "qrouting_v5_tune.csv"))
    with open(os.path.join(RES, "best_configs_v4.json")) as f:
        bv4 = json.load(f)
    with open(os.path.join(RES, "qrouting_v5_best.json")) as f:
        bv5 = json.load(f)

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.2))
    variants = ["V0", "V1", "V2", "V3", "V4", "V5", "V6"]
    colors = [OKABE["vermillion"], OKABE["gray"], OKABE["sky"], OKABE["purple"],
              OKABE["yellow"], OKABE["green"], OKABE["blue"]]
    hatches = ["--", "..", "++", "xx", "oo", "", "///"]

    for ax, tp_key, tp_title in zip(axes, ["toy", "abilene"], ["Toy-6 Tuning (N=5, loads 12-24)", "Abilene Tuning (N=5, loads 12-24)"]):
        means, cis, lbls, cfgs = [], [], [], []
        for var in variants:
            if var in ("V5", "V6"):
                cfg_name = bv5[tp_key][var]["name"]
                sub = tv5[(tv5.topology == tp_key) & (tv5.config_name == cfg_name)]
            else:
                cfg_name = bv4[tp_key][var]["name"]
                sub = tv4[(tv4.topology == tp_key) & (tv4.config_name == cfg_name)]
            # Average per rep across the 4 loads first so N=5 replicates are independent!
            rep_means = sub.groupby("rep")["avg_delay"].mean().values * 1000.0
            m, c = tci(rep_means)
            means.append(m); cis.append(c); lbls.append(var); cfgs.append(cfg_name)

        x = np.arange(len(variants))
        bars = ax.bar(x, means, yerr=cis, capsize=3, color=colors, edgecolor="black", linewidth=0.6)
        for b, h in zip(bars, hatches):
            b.set_hatch(h)

        # Star above the numeric label on the lowest-mean winner
        best_idx = int(np.argmin(means))
        for xi, m, c in zip(x, means, cis):
            ax.text(xi, m + c + (1.0 if tp_key == "toy" else 2.5), f"{m:.1f}", ha="center", va="bottom", fontsize=7.0)
        ax.scatter([x[best_idx]], [means[best_idx] + cis[best_idx] + (10.5 if tp_key == "toy" else 26.0)],
                   marker="*", s=130, color="#D55E00", edgecolor="black", zorder=5, label=f"Best: {variants[best_idx]} ({cfgs[best_idx]})")

        ax.set_xticks(x)
        ax.set_xticklabels([f"{v}\n({c})" for v, c in zip(variants, cfgs)], fontsize=6.5, rotation=15, ha="right")
        ax.set_ylabel("Mean Tuning Delay (ms)")
        ax.set_title(tp_title)
        ax.set_ylim(0, max(m + c for m, c in zip(means, cis)) * 1.18)
        ax.grid(axis="y", alpha=0.3)
        ax.legend(loc="upper right", fontsize=7.5, frameon=True)

    fig.tight_layout()
    save_all_formats(fig, "figP6_unified_tuning")


# =============================================================================
# New Fig P7: Unified Replicate Variance (V0..V6 + ECMP on GEANT, BA-15, BA-30)
# =============================================================================
def plot_unified_replicate_variance():
    scal_v4 = pd.read_csv(os.path.join(RES, "scalability_v4_raw.csv"))
    scal_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_scalability.csv"))

    topos = ["GEANT", "BA-15", "BA-30"]
    pols = [
        ("ecmp", scal_v4, "ECMP", OKABE["orange"]),
        ("q-v0-online", scal_v4, "V0", OKABE["vermillion"]),
        ("q-v1-online", scal_v4, "V1", OKABE["gray"]),
        ("q-v2-online", scal_v4, "V2", OKABE["sky"]),
        ("q-v3-online", scal_v4, "V3", OKABE["purple"]),
        ("q-v4-online", scal_v4, "V4", OKABE["yellow"]),
        ("q-v5-online", scal_v5, "V5", OKABE["green"]),
        ("q-v6-online", scal_v5, "V6", OKABE["blue"]),
    ]

    fig, axes = plt.subplots(3, 1, figsize=(6.8, 7.6), sharex=True)
    rng = np.random.default_rng(42)
    panel_tags = ["(a)", "(b)", "(c)"]

    for ax, tag, tp in zip(axes, panel_tags, topos):
        data = []
        lbls, cols = [], []
        for pn, df, short, col in pols:
            vals = df[(df.topology == tp) & (df.policy == pn)].sort_values("rep")["avg_delay"].values * 1000.0
            data.append(vals); lbls.append(short); cols.append(col)

        bp = ax.boxplot(data, tick_labels=lbls, patch_artist=True, showfliers=False,
                        medianprops=dict(color="black", linewidth=1.3),
                        whiskerprops=dict(linewidth=0.9), capprops=dict(linewidth=0.9))
        for patch, col in zip(bp["boxes"], cols):
            patch.set_facecolor(col)
            patch.set_alpha(0.75)

        for idx, vals in enumerate(data, 1):
            jx = idx + rng.uniform(-0.14, 0.14, size=len(vals))
            ax.scatter(jx, vals, s=12, color="black", alpha=0.45, zorder=4)

        ax.set_title(f"{tag} {tp} (35% util, N=20 replicates)", fontsize=9.2)
        ax.set_ylabel("Per-Rep. Mean Delay (ms)", fontsize=8.6)
        ax.tick_params(axis="both", labelsize=8.4)
        ax.grid(axis="y", alpha=0.3)

    axes[-1].set_xlabel("Routing Policy", fontsize=8.6)
    fig.tight_layout()
    save_all_formats(fig, "figP7_replicate_variance")


# =============================================================================
# New Fig P8: Unified Avg Link Utilization & Throughput vs Load (V0..V6)
# =============================================================================
def plot_unified_util_throughput():
    ab_v4 = pd.read_csv(os.path.join(RES, "load_abilene_v4_raw.csv"))
    ge_v4 = pd.read_csv(os.path.join(RES, "load_geant_v4_raw.csv"))
    ld_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_load.csv"))
    ld_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_load.csv"))

    loads = [12, 16, 20, 24, 28]
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 6.8), sharex=True)
    panels = [
        (0, "Abilene (N=20)", ab_v4, ld_cl[ld_cl.topology == "abilene"], ld_v5[ld_v5.topology == "abilene"]),
        (1, "GEANT (N=10)",   ge_v4, ld_cl[ld_cl.topology == "geant"],   ld_v5[ld_v5.topology == "geant"]),
    ]

    for col_idx, ttitle, df4, dfc, df5 in panels:
        pols = [
            ("ecmp", df4), ("DampedWCMP", dfc),
            ("q-v0-online", df4), ("q-v4-online", df4),
            ("q-v5-online", df5), ("q-v6-online", df5),
        ]
        for pn, dfsrc in pols:
            st = STYLE[pn]
            t_m, t_c, u_m, u_c = [], [], [], []
            for l in loads:
                sub = dfsrc[(dfsrc.load == l) & (dfsrc.policy == pn)]
                m1, c1 = tci(sub["throughput"])
                m2, c2 = tci(sub["avg_util"] * 100.0)
                t_m.append(m1); t_c.append(c1); u_m.append(m2); u_c.append(c2)
            axes[0, col_idx].errorbar(loads, t_m, yerr=t_c, label=st["label"],
                                      color=st["color"], linestyle=st["ls"], marker=st["mk"],
                                      linewidth=1.6, markersize=5, capsize=2.5)
            axes[1, col_idx].errorbar(loads, u_m, yerr=u_c, label=st["label"],
                                      color=st["color"], linestyle=st["ls"], marker=st["mk"],
                                      linewidth=1.6, markersize=5, capsize=2.5)

        axes[0, col_idx].set_title(f"{ttitle} — Delivered Throughput vs. Load")
        axes[0, col_idx].set_ylabel("Throughput (pkt/s)")
        axes[0, col_idx].grid(True, alpha=0.3)
        axes[1, col_idx].set_title(f"{ttitle} — Average Link Utilization vs. Load")
        axes[1, col_idx].set_ylabel("Average Link Utilization (%)")
        axes[1, col_idx].set_xlabel("Nominal load level X (target utilisation = X/28)")
        axes[1, col_idx].set_xticks(loads)
        axes[1, col_idx].grid(True, alpha=0.3)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.02),
               ncol=3, fontsize=8.0, frameon=True)
    fig.tight_layout(rect=[0, 0.06, 1, 1])
    save_all_formats(fig, "figP8_util_throughput")


# =============================================================================
# New Fig P9: Unified Memory & Lookup Overhead (Dijkstra, ECMP, V0-V4, V5/V6)
# =============================================================================
def plot_unified_overhead():
    oh = pd.read_csv(os.path.join(RES, "overhead_v5.csv"))
    topos = oh["topology"].tolist()
    x = np.arange(len(topos))

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.1))

    # Panel (a): Memory Footprint (KB)
    w = 0.20
    mem_specs = [
        ("Dijkstra", oh["dijkstra_kb"].values, OKABE["black"], ""),
        ("ECMP", oh["ecmp_kb"].values, OKABE["orange"], "//"),
        ("V0–V4 (Q-table only)", oh["q_v0_v4_kb"].values, OKABE["vermillion"], "--"),
        ("V5/V6 (Q-table + visits)", oh["q_v5_v6_kb"].values, OKABE["blue"], "///"),
    ]
    for i, (lbl, vals, col, h) in enumerate(mem_specs):
        axes[0].bar(x + (i - 1.5) * w, vals, w, label=lbl, color=col, hatch=h, edgecolor="black", linewidth=0.5)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([f"{r['topology']}\n({int(r['n_nodes'])}n, {int(r['n_edges'])}e)" for _, r in oh.iterrows()], fontsize=7.5)
    axes[0].set_ylabel("Routing State Memory (KB)")
    axes[0].set_title("(a) Routing Table Memory Footprint (< 0.71 MB on 30 nodes)")
    axes[0].grid(axis="y", alpha=0.3)
    axes[0].legend(loc="upper left", fontsize=7.5, frameon=True)

    # Panel (b): Per-packet Next-Hop Lookup Time (us)
    lat_specs = [
        ("Dijkstra", oh["dijkstra_us"].values, OKABE["black"], "s"),
        ("ECMP", oh["ecmp_us"].values, OKABE["orange"], "o"),
        ("V0–V4 (tabular argmin)", oh["q_v0_v4_us"].values, OKABE["vermillion"], "X"),
        ("V5/V6 (queue-decoupled)", oh["q_v5_us"].values, OKABE["blue"], "P"),
    ]
    for lbl, vals, col, mk in lat_specs:
        axes[1].scatter(x, vals, label=lbl, color=col, marker=mk, s=75, edgecolor="black", linewidth=0.6, zorder=4)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([f"{r['topology']}\n({int(r['n_nodes'])}n)" for _, r in oh.iterrows()], fontsize=7.5)
    axes[1].set_ylabel("CPython Lookup Latency (µs / pkt)")
    axes[1].set_title("(b) Next-Hop Decision Time (Sub-3 µs across all topologies)")
    axes[1].set_ylim(0, max(oh["q_v5_us"].max(), 2.8) * 1.15)
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(loc="upper left", fontsize=7.5, frameon=True)

    fig.tight_layout()
    save_all_formats(fig, "figP9_overhead")


# =============================================================================
# New Fig P10: Loop Events & Buffer/TTL Drop Breakdown at 35% Util (N=20)
# =============================================================================
def plot_loops_ttl():
    scal_v4 = pd.read_csv(os.path.join(RES, "scalability_v4_raw.csv"))
    scal_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_scalability.csv"))
    df = pd.concat([scal_v4, scal_v5], ignore_index=True)

    topos = ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"]
    pols = [
        ("ecmp", "ECMP", OKABE["orange"], "//"),
        ("q-v0-frozen", "V0 frozen", "#B22222", "xx"),
        ("q-v0-online", "V0 online", OKABE["vermillion"], "--"),
        ("q-v4-online", "V4 online", OKABE["yellow"], "oo"),
        ("q-v5-frozen", "V5 frozen", "#2B6CB0", ".."),
        ("q-v5-online", "V5 online", OKABE["green"], ""),
        ("q-v6-online", "V6 online", OKABE["blue"], "///"),
    ]

    summary_rows = []
    for tp in topos:
        for pn, lbl, _, _ in pols:
            sub = df[(df.topology == tp) & (df.policy == pn)]
            summary_rows.append({
                "topology": tp,
                "policy": pn,
                "n_reps": int(len(sub)),
                "loop_events": round(float(sub["loop_events"].mean()), 2),
                "drops_buffer_pct": round(float((sub["drops_buffer"] / sub["generated"] * 100.0).mean()), 4),
                "drops_ttl_pct": round(float((sub["drops_ttl"] / sub["generated"] * 100.0).mean()), 4),
                "loss_pct": round(float((sub["loss"] * 100.0).mean()), 4),
            })
    sdf = pd.DataFrame(summary_rows)
    out_csv = os.path.join(RES, "loop_ttl_summary.csv")
    if not os.path.exists(out_csv):
        sdf.to_csv(out_csv, index=False)
        print(f"✓ Saved {out_csv}")

    fig, axes = plt.subplots(2, 1, figsize=(6.8, 6.9), sharex=True)
    x = np.arange(len(topos))
    w = 0.115

    for idx, (pn, lbl, col, hat) in enumerate(pols):
        sub_p = sdf[sdf.policy == pn].set_index("topology").loc[topos]
        offset = (idx - (len(pols) - 1) / 2.0) * w
        loop_vals = sub_p["loop_events"].values
        plot_vals = np.where(loop_vals > 0.0, loop_vals, np.nan)
        axes[0].bar(x + offset, plot_vals, w, label=lbl, color=col, hatch=hat,
                    edgecolor="black", linewidth=0.45)

        buf_vals = sub_p["drops_buffer_pct"].values
        ttl_vals = sub_p["drops_ttl_pct"].values
        axes[1].bar(x + offset, buf_vals, w, label=lbl, color=col, hatch=hat,
                    edgecolor="black", linewidth=0.45)
        axes[1].bar(x + offset, ttl_vals, w, bottom=buf_vals, color="#000000", alpha=0.85,
                    edgecolor="black", linewidth=0.45)

    axes[0].set_yscale("log")
    axes[0].set_ylim(0.3, 1.1e5)
    axes[0].set_ylabel("Mean Loop Events / Run (log)", fontsize=8.6)
    axes[0].set_title("(a) Routing Loop Events at 35% Utilization (N=20; zero bars omitted)", fontsize=9.0)
    axes[0].tick_params(labelsize=8.2)
    axes[0].grid(axis="y", which="both", alpha=0.25)

    axes[1].set_xticks(x); axes[1].set_xticklabels(topos, fontsize=8.4)
    axes[1].set_ylabel("Packet Drops (% of Generated)", fontsize=8.6)
    axes[1].set_title("(b) Drop Breakdown: Buffer Overflow (bar) + TTL Expiry (black cap)", fontsize=9.0)
    axes[1].set_ylim(0, 5.4)
    axes[1].tick_params(labelsize=8.2)
    axes[1].grid(axis="y", alpha=0.3)

    from matplotlib.patches import Patch
    handles, labels = axes[0].get_legend_handles_labels()
    handles.append(Patch(facecolor="#000000", alpha=0.85, edgecolor="black", label="TTL drops (stacked cap)"))
    labels.append("TTL drops (stacked cap)")
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.125),
               ncol=3, fontsize=8.0, frameon=True)
    fig.tight_layout(rect=[0, 0.125, 1, 1])
    save_all_formats(fig, "figP10_loops_ttl")


# =============================================================================
# Tables (LaTeX & Markdown)
# =============================================================================
def generate_tables():
    import networkx as nx
    import topologies as tp_mod

    scal_v4 = pd.read_csv(os.path.join(RES, "scalability_v4_raw.csv"))
    scal_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_scalability.csv"))
    scal_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_scalability.csv"))
    ab_v4 = pd.read_csv(os.path.join(RES, "load_abilene_v4_raw.csv"))
    ge_v4 = pd.read_csv(os.path.join(RES, "load_geant_v4_raw.csv"))
    ld_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_load.csv"))
    ld_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_load.csv"))
    f16_v4 = pd.read_csv(os.path.join(RES, "failure_v4_raw.csv"))
    f16_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_failure16.csv"))
    f16_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_failure16.csv"))
    f8_v4 = pd.read_csv(os.path.join(RES, "failure_load8_posthoc_raw.csv"))
    f8_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_failure8.csv"))
    f8_v5 = pd.read_csv(os.path.join(RES, "qrouting_v5_failure8.csv"))
    oh = pd.read_csv(os.path.join(RES, "overhead_v5.csv"))

    # Pure-stdlib parser for config/seeds.yaml scalars
    cfg_yaml = {}
    sec = None
    with open(os.path.join(PROJ, "config", "seeds.yaml")) as f:
        for raw in f:
            line = raw.split("#", 1)[0].rstrip()
            if not line.strip():
                continue
            if not line.startswith(" "):
                sec = line.rstrip(":").strip()
                cfg_yaml[sec] = {}
            elif sec is not None and ":" in line:
                k, v = line.strip().split(":", 1)
                v = v.strip()
                try:
                    val = int(v) if ("." not in v and not v.startswith("[") and not v.startswith("{")) else float(v)
                except ValueError:
                    val = v
                cfg_yaml[sec][k.strip()] = val
    with open(os.path.join(RES, "best_configs_v4.json")) as f:
        bv4 = json.load(f)
    with open(os.path.join(RES, "classical_enhanced_best.json")) as f:
        bcl = json.load(f)
    with open(os.path.join(RES, "qrouting_v5_best.json")) as f:
        bv5 = json.load(f)

    # ------------------------------------------------------------------
    # Table I: Evaluated Network Topologies (computed from topologies.py)
    # ------------------------------------------------------------------
    topo_specs = [
        ("Toy-6",   "toy",     "0-3, 1-2 (L16: N=30)"),
        ("Abilene", "abilene", "3-6, 5-6 (L16, L8: N=20)"),
        ("GEANT",   "geant",   "0-4, 2-12 (L16, L8: N=20)"),
        ("BA-15",   "ba15",    "---"),
        ("BA-30",   "ba30",    "---"),
    ]
    tex = [
        "% Automatically generated by build_paper_assets.py from code & experimental CSVs (zero manual typing).",
        "% Required LaTeX packages: \\usepackage{booktabs, multirow, amssymb}",
        "",
        "% Table I: Benchmark Network Topologies",
        "\\begin{table*}[t]",
        "\\centering",
        "\\caption{Benchmark Network Topologies and Traffic Normalization Parameters.}",
        "\\label{tab:topologies}",
        "\\begin{tabular}{lccccccc}",
        "\\toprule",
        "\\textbf{Topology} & \\textbf{Nodes $|V|$} & \\textbf{Links $|E|$} & \\textbf{Avg. Deg.} & \\textbf{Avg. Path} & \\textbf{Diam.} & \\textbf{35\\% Load} & \\textbf{Failure Edges Tested} \\\\",
        "\\midrule",
    ]
    md = [
        "# Paper Tables (Generated Programmatically from Code & CSVs)",
        "",
        "## Table I: Benchmark Network Topologies",
        "",
        "| Topology | Nodes | Links | Avg Degree | Avg Path Length | Diameter | 35% Util Load (pkt/s/pair) | Failure Edges Tested |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for dname, tkey, ftxt in topo_specs:
        fn, _ = tp_mod.TOPOLOGIES[tkey]
        G = fn()
        n, e = G.number_of_nodes(), G.number_of_edges()
        asp = nx.average_shortest_path_length(G)
        diam = nx.diameter(G)
        l35 = tp_mod.normalized_load(G, cfg_yaml["evaluation"]["target_util"])
        tex.append(f"{dname} & {n} & {e} & {2*e/n:.2f} & {asp:.2f} & {diam} & {l35:.3f} & {ftxt} \\\\")
        md.append(f"| {dname} | {n} | {e} | {2*e/n:.2f} | {asp:.2f} | {diam} | {l35:.3f} | {ftxt} |")
    tex += ["\\bottomrule", "\\end{tabular}", "\\end{table*}", ""]

    # ------------------------------------------------------------------
    # Table II: Simulation Environment & Evaluated Policy Hyperparameters
    # ------------------------------------------------------------------
    tr = cfg_yaml["training"]
    ev = cfg_yaml["evaluation"]
    rep_c = cfg_yaml["replicates"]
    pol_rows = [
        ("Simulator \\& Links", f"SimPy discrete-event; capacity=100 pkt/s, prop=5 ms, FIFO $q_{{\\text{{lim}}}}=50$, TTL=64",
         f"SimPy discrete-event; capacity=100 pkt/s, prop=5 ms, FIFO q_limit=50, TTL=64"),
        ("Training Schedule", f"{tr['episodes']} episodes $\\times$ {int(tr['episode_duration'])} s, $\\epsilon: {tr['eps0']}\\to{tr['eps_min']}$ (decay {tr['eps_decay']}), $P_{{\\text{{drop}}}}={tr['drop_penalty']}$ s",
         f"{tr['episodes']} episodes x {int(tr['episode_duration'])} s, eps: {tr['eps0']}->{tr['eps_min']} (decay {tr['eps_decay']}), P_drop={tr['drop_penalty']} s"),
        ("Eval Durations \\& $N$", f"35\\% util: {int(ev['scalability_duration'])}s ($N={rep_c['scalability']}$); Load: {int(ev['load_duration'])}s (Ab:$N={rep_c['load_real_abilene']}$, GE:$N={rep_c['load_real_geant']}$); Fail: {int(ev['failure_duration'])}s ($t_{{fail}}={int(ev['failure_at'])}$s)",
         f"35% util: {int(ev['scalability_duration'])}s (N={rep_c['scalability']}); Load: {int(ev['load_duration'])}s (Ab:N={rep_c['load_real_abilene']}, GE:N={rep_c['load_real_geant']}); Fail: {int(ev['failure_duration'])}s (t_fail={int(ev['failure_at'])}s)"),
        ("Dijkstra / ECMP", "Static hop/cost shortest path; ECMP flow-hash across equal-cost next-hops",
         "Static hop/cost shortest path; ECMP flow-hash across equal-cost next-hops"),
        ("Damped Dijkstra", "Queue-aware link cost re-computed every 1.0 s with EMA $\\alpha_{\\text{smooth}}=0.1$",
         "Queue-aware link cost re-computed every 1.0 s with EMA alpha_smooth=0.1"),
        ("LocalQueueECMP", f"Tuned classical: shortest-path tie-break via $q_{{\\text{{loc}}}}$ ($\\tau={bcl['abilene']['LocalQueueECMP']['tau']}$ Ab, ${bcl['toy']['LocalQueueECMP']['tau']}$ Toy)",
         f"Tuned classical: shortest-path tie-break via q_loc (tau={bcl['abilene']['LocalQueueECMP']['tau']} Ab, {bcl['toy']['LocalQueueECMP']['tau']} Toy)"),
        ("DampedWCMP", f"Tuned classical: EMA {bcl['abilene']['DampedWCMP']['interval']}s ($\\alpha_s={bcl['abilene']['DampedWCMP']['alpha_smooth']}$), softmax $\\tau={bcl['abilene']['DampedWCMP']['tau']}$",
         f"Tuned classical: EMA {bcl['abilene']['DampedWCMP']['interval']}s (alpha_s={bcl['abilene']['DampedWCMP']['alpha_smooth']}), softmax tau={bcl['abilene']['DampedWCMP']['tau']}"),
        ("V0--V2 (Tabular)", f"Original V0 ($\\alpha={bv4['abilene']['V0']['alpha']}$), Low-$\\alpha$ V1 ($\\alpha={bv4['abilene']['V1']['alpha']}$), Visit-decay V2 ($\\alpha\\ge 0.05$)",
         f"Original V0 (alpha={bv4['abilene']['V0']['alpha']}), Low-alpha V1 (alpha={bv4['abilene']['V1']['alpha']}), Visit-decay V2 (alpha>=0.05)"),
        ("V3--V4 (Softmax Q)", f"V3 ($\\alpha=0.5, \\tau={bv4['abilene']['V3']['tau']}, P_d={bv4['abilene']['V3']['drop_penalty']}$), V4 ($\\tau={bv4['abilene']['V4']['tau']}$ Ab / ${bv4['toy']['V4']['tau']}$ Toy, visit-decay)",
         f"V3 (alpha=0.5, tau={bv4['abilene']['V3']['tau']}, P_drop={bv4['abilene']['V3']['drop_penalty']}), V4 (tau={bv4['abilene']['V4']['tau']} Ab / {bv4['toy']['V4']['tau']} Toy, visit-decay)"),
        ("\\textbf{V5 (Proposed)}", f"Decoupled $q_{{\\text{{loc}}}}+Q_{{\\text{{down}}}}$ + Split-Horizon ($\\tau={bv5['abilene']['V5']['tau']}$ Ab / ${bv5['toy']['V5']['tau']}$ Toy, $P_d={bv5['abilene']['V5']['drop_penalty']}$)",
         f"Decoupled q_loc+Q_down + Split-Horizon (tau={bv5['abilene']['V5']['tau']} Ab / {bv5['toy']['V5']['tau']} Toy, P_drop={bv5['abilene']['V5']['drop_penalty']})"),
        ("\\textbf{V6 (Proposed)}", f"V5 + Surprise-$\\alpha$ ($\\text{{rel\\_err}}>0.25$) + Drop Boost ($\\tau={bv5['abilene']['V6']['tau']}$, $P_d={bv5['abilene']['V6']['drop_penalty']}$)",
         f"V5 + Surprise-alpha (rel_err>0.25) + Drop Boost (tau={bv5['abilene']['V6']['tau']}, P_drop={bv5['abilene']['V6']['drop_penalty']})"),
    ]
    tex += [
        "% Table II: Simulation Parameters and Policy Hyperparameters",
        "\\begin{table*}[t]",
        "\\centering",
        "\\caption{Discrete-Event Simulator Settings and Selected Policy Configurations (Tuned Strictly on Disjoint Seeds, $N=5$).}",
        "\\label{tab:sim_params}",
        "\\begin{tabular}{lp{12.2cm}}",
        "\\toprule",
        "\\textbf{Component / Policy} & \\textbf{Specification / Selected Hyperparameters} \\\\",
        "\\midrule",
    ]
    md += ["", "## Table II: Simulation Settings & Policy Hyperparameters", "",
           "| Component / Policy | Specification / Selected Hyperparameters |",
           "|---|---|"]
    for k, vt, vm in pol_rows:
        tex.append(f"{k} & {vt} \\\\")
        k_md = k.replace("\\textbf{", "**").replace("}", "**").replace("\\&", "&").replace("$N$", "N")
        md.append(f"| {k_md} | {vm} |")
    tex += ["\\bottomrule", "\\end{tabular}", "\\end{table*}", ""]

    # ------------------------------------------------------------------
    # Table III: Related Work Qualitative Comparison Matrix
    # ------------------------------------------------------------------
    rw_rows = [
        ("Boyan \\& Littman (1994)", "Custom / Unbounded", "6$\\times$6 grid, LATA", "Shortest Path", "No", "No", "Yes"),
        ("Choi \\& Yeung (1996, PQ)", "Custom / Unbounded", "6$\\times$6 grid, 15-node", "Q-Routing", "No", "No", "Partial"),
        ("Kumar \\& Miikkulainen (1999)", "Custom / Unbounded", "6$\\times$6 grid", "Q-Routing, SP", "No", "No", "No"),
        ("Tekiner et al. (2004)", "Custom", "6$\\times$6 grid", "Shortest Path", "Yes", "No", "No"),
        ("Bitaillou et al. (2019)", "Qualnet / Finite", "8-node, 6$\\times$6 grid", "Bellman-Ford", "No", "No", "Yes"),
        ("Rovira-Sugranes et al. (2021)", "Custom / FANET", "Dynamic UAV", "Q-Routing", "Mobility", "No", "Yes"),
        ("Alliche et al. (2022, PRISMA)", "ns-3 / Finite", "Abilene, GEANT", "Shortest Path", "Overlay", "No", "Yes"),
        ("Boltres et al. (2024)", "Packet-level DRL", "Synthetic/Real", "ECMP / SP", "Yes", "No", "Partial"),
        ("\\textbf{This Study (V0--V6)}", "\\textbf{SimPy / Finite FIFO}", "\\textbf{Toy-6, Abilene, GEANT, BA-15/30}", "\\textbf{Dijkstra, ECMP, Tuned Classical}", "\\textbf{Load 16 \\& 8}", "\\textbf{Yes (3 variants)}", "\\textbf{Online \\& Frozen}"),
    ]
    tex += [
        "% Table III: Related Work Comparison Matrix",
        "\\begin{table*}[t]",
        "\\centering",
        "\\caption{Qualitative Comparison of Prior Q-Routing / RL-Routing Studies with This Work.}",
        "\\label{tab:related_work}",
        "\\begin{tabular}{lcccccc}",
        "\\toprule",
        "\\textbf{Study} & \\textbf{Simulator / Queues} & \\textbf{Topologies} & \\textbf{Baselines} & \\textbf{Link Failures} & \\textbf{Tuned Classical?} & \\textbf{Frozen Test?} \\\\",
        "\\midrule",
    ]
    md += ["", "## Table III: Qualitative Comparison with Related Work", "",
           "| Study | Simulator / Queues | Topologies | Baselines | Link Failures | Tuned Classical? | Frozen Test? |",
           "|---|---|---|---|---|---|---|"]
    for row in rw_rows:
        tex.append(" & ".join(row) + " \\\\")
        rmd = [c.replace("\\textbf{", "**").replace("}", "**").replace("\\&", "&").replace("$\\times$", "x") for c in row]
        md.append("| " + " | ".join(rmd) + " |")
    tex += ["\\bottomrule", "\\end{tabular}", "\\end{table*}", ""]

    # ------------------------------------------------------------------
    # Table IV: 35% Utilization Cross-Topology Delay (ms +- 95% CI) & Loss (%)
    # ------------------------------------------------------------------
    tex += [
        "% Table IV: 35% Utilization Cross-Topology Delay (ms +- 95% CI) & Loss (%)",
        "\\begin{table*}[t]",
        "\\centering",
        "\\caption{Cross-Topology Mean End-to-End Delay (ms $\\pm$ 95\\% CI) and Packet Loss (\\%) at 35\\% Utilization ($N=20$).}",
        "\\label{tab:scalability_35}",
        "\\begin{tabular}{lccccc}",
        "\\toprule",
        "\\textbf{Policy} & \\textbf{Toy-6} & \\textbf{Abilene} & \\textbf{GEANT} & \\textbf{BA-15} & \\textbf{BA-30} \\\\",
        "\\midrule",
    ]
    md += [
        "",
        "## Table IV: Cross-Topology Delay (ms ± 95% CI) and Packet Loss (%) at 35% Utilization (N=20)",
        "",
        "| Policy | Toy-6 | Abilene | GEANT | BA-15 | BA-30 |",
        "|---|---|---|---|---|---|",
    ]
    topos = ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"]
    t4_pols = [
        ("Dijkstra (static)", "dijkstra", scal_v4),
        ("ECMP", "ecmp", scal_v4),
        ("Damped Dijkstra (1s, $\\alpha=0.1$)", "dyn-1s-a0.1", scal_v4),
        ("LocalQueueECMP (classical)", "LocalQueueECMP", scal_cl),
        ("DampedWCMP (classical)", "DampedWCMP", scal_cl),
        ("V0 online (original)", "q-v0-online", scal_v4),
        ("V0 frozen", "q-v0-frozen", scal_v4),
        ("V1 online (low $\\alpha$)", "q-v1-online", scal_v4),
        ("V2 online (decay $\\alpha$)", "q-v2-online", scal_v4),
        ("V3 online (softmax)", "q-v3-online", scal_v4),
        ("V4 online (softmax+decay)", "q-v4-online", scal_v4),
        ("V4 frozen", "q-v4-frozen", scal_v4),
        ("\\textbf{V5 online (proposed)}", "q-v5-online", scal_v5),
        ("\\textbf{V5 frozen (proposed)}", "q-v5-frozen", scal_v5),
        ("\\textbf{V6 online (proposed)}", "q-v6-online", scal_v5),
        ("\\textbf{V6 frozen (proposed)}", "q-v6-frozen", scal_v5),
    ]
    for lbl, pn, df in t4_pols:
        ct, cm = [], []
        for tp in topos:
            sub = df[(df.topology == tp) & (df.policy == pn)]
            dm, dc = tci(sub["avg_delay"] * 1000); lm, _ = tci(sub["loss"] * 100)
            if lm > 0.0005:
                ct.append(f"{dm:.2f}$\\pm${dc:.2f} ({lm:.2f}\\%)")
                cm.append(f"{dm:.2f}±{dc:.2f} ({lm:.2f}%)")
            else:
                ct.append(f"{dm:.2f}$\\pm${dc:.2f}")
                cm.append(f"{dm:.2f}±{dc:.2f}")
        tex.append(f"{lbl} & " + " & ".join(ct) + " \\\\")
        md.append(f"| {lbl.replace(chr(92)+'textbf{', '**').replace('}', '**').replace('$\\alpha=0.1$', 'α=0.1').replace('$\\alpha$', 'α')} | " + " | ".join(cm) + " |")

    # ------------------------------------------------------------------
    # Table V: Paired Statistical Significance at 35% Utilization (N=20)
    # ------------------------------------------------------------------
    tex += [
        "\\bottomrule", "\\end{tabular}", "\\end{table*}", "",
        "% Table V: Paired Statistical Significance Tests (N=20 replicates)",
        "\\begin{table*}[t]", "\\centering",
        "\\caption{Paired Statistical Comparison of Proposed \\textbf{V5} and \\textbf{V6} against Baselines at 35\\% Utilization ($N=20$ Matched Replicates; $\\Delta < 0$ Favors V5/V6).}",
        "\\label{tab:paired_stats}",
        "\\begin{tabular}{llcccc}", "\\toprule",
        "\\textbf{Topology} & \\textbf{Proposed} & \\textbf{vs. ECMP ($\\Delta$ / $p_t$ / $p_w$)} & \\textbf{vs. LocalQueueECMP ($\\Delta$ / $p_t$ / $p_w$)} & \\textbf{vs. V4 online ($\\Delta$ / $p_t$ / $p_w$)} \\\\",
        "\\midrule",
    ]
    md += [
        "",
        "## Table V: Paired Statistical Significance at 35% Utilization (N=20 Matched Replicates, Δ < 0 favors Proposed)",
        "",
        "| Topology | Proposed | vs. ECMP (Δ ms / p_t / p_w / d_z) | vs. LocalQueueECMP (Δ ms / p_t / p_w / d_z) | vs. V4 online (Δ ms / p_t / p_w / d_z) |",
        "|---|---|---|---|---|",
    ]
    def paired_str(a_vals, b_vals):
        diff = a_vals - b_vals
        dm = float(diff.mean())
        _, pt = sst.ttest_rel(a_vals, b_vals)
        try:
            _, pw = sst.wilcoxon(diff)
        except ValueError:
            pw = 1.0
        sd = float(diff.std(ddof=1))
        dz = dm / sd if sd > 1e-12 else 0.0
        pt_s = "<0.0001" if pt < 1e-4 else f"{pt:.4f}"
        pw_s = "<0.0001" if pw < 1e-4 else f"{pw:.4f}"
        return f"{dm:+.2f} ms ({pt_s} / {pw_s})", f"{dm:+.2f} ms (p_t={pt_s}, p_w={pw_s}, d_z={dz:.2f})"

    for tp in topos:
        ec = scal_v4[(scal_v4.topology == tp) & (scal_v4.policy == "ecmp")].sort_values("rep")["avg_delay"].values * 1000.0
        lq = scal_cl[(scal_cl.topology == tp) & (scal_cl.policy == "LocalQueueECMP")].sort_values("rep")["avg_delay"].values * 1000.0
        v4 = scal_v4[(scal_v4.topology == tp) & (scal_v4.policy == "q-v4-online")].sort_values("rep")["avg_delay"].values * 1000.0
        for pcol, plbl in [("q-v5-online", "V5 online"), ("q-v6-online", "V6 online")]:
            pr = scal_v5[(scal_v5.topology == tp) & (scal_v5.policy == pcol)].sort_values("rep")["avg_delay"].values * 1000.0
            s1t, s1m = paired_str(pr, ec)
            s2t, s2m = paired_str(pr, lq)
            s3t, s3m = paired_str(pr, v4)
            tex.append(f"{tp} & {plbl} & {s1t} & {s2t} & {s3t} \\\\")
            md.append(f"| {tp} | {plbl} | {s1m} | {s2m} | {s3m} |")
        if tp != topos[-1]:
            tex.append("\\midrule")

    # ------------------------------------------------------------------
    # Table VI: Abilene (N=20) & GEANT (N=10) Load Sweep Summary
    # ------------------------------------------------------------------
    tex += [
        "\\bottomrule", "\\end{tabular}", "\\end{table*}", "",
        "% Table VI: Abilene & GEANT Load Sweep Summary",
        "\\begin{table*}[t]", "\\centering",
        "\\caption{Load Sweep Performance on Abilene ($N=20$) and GEANT ($N=10$): Mean Delay in ms (Packet Loss in \\%).}",
        "\\label{tab:load_sweeps}",
        "\\begin{tabular}{llcccccc}", "\\toprule",
        "\\textbf{Topo} & \\textbf{Load} & \\textbf{ECMP} & \\textbf{DampedWCMP} & \\textbf{V0 online} & \\textbf{V4 online} & \\textbf{V5 online} & \\textbf{V6 online} \\\\",
        "\\midrule",
    ]
    md += ["", "## Table VI: Abilene (N=20) & GEANT (N=10) Load Sweeps", "",
           "| Topo | Load | ECMP | DampedWCMP | V0 online | V4 online | V5 online | V6 online |",
           "|---|---|---|---|---|---|---|---|"]
    for tlabel, tlow, dv4 in [("Abilene", "abilene", ab_v4), ("GEANT", "geant", ge_v4)]:
        for l in [12, 16, 20, 24, 28]:
            ct, cm = [], []
            for pn, dfsrc in [
                ("ecmp", dv4), ("DampedWCMP", ld_cl[ld_cl.topology == tlow]),
                ("q-v0-online", dv4), ("q-v4-online", dv4),
                ("q-v5-online", ld_v5[ld_v5.topology == tlow]),
                ("q-v6-online", ld_v5[ld_v5.topology == tlow]),
            ]:
                sub = dfsrc[(dfsrc.load == l) & (dfsrc.policy == pn)]
                dm, _ = tci(sub["avg_delay"] * 1000); lm, _ = tci(sub["loss"] * 100)
                ct.append(f"{dm:.1f} ({lm:.2f}\\%)"); cm.append(f"{dm:.1f} ({lm:.2f}%)")
            tex.append(f"{tlabel} & {l} & " + " & ".join(ct) + " \\\\")
            md.append(f"| {tlabel} | {l} | " + " | ".join(cm) + " |")
        if tlabel == "Abilene":
            tex.append("\\midrule")

    # ------------------------------------------------------------------
    # Table VII: Link Failures at Load 16 (6 edges) & Load 8 (4 edges)
    # ------------------------------------------------------------------
    tex += [
        "\\bottomrule", "\\end{tabular}", "\\end{table*}", "",
        "% Table VII: Link Failures at Load 16 & Post-Hoc Load 8",
        "\\begin{table*}[t]", "\\centering",
        "\\caption{Link Failure Recovery at Load 16 ($N=30$ Toy-6, $N=20$ Abilene/GEANT) and Load 8 ($N=20$): Post-Failure Delay in ms (Loss in \\%).}",
        "\\label{tab:failures}",
        "\\begin{tabular}{llccccccc}", "\\toprule",
        "\\textbf{Regime} & \\textbf{Edge} & \\textbf{Recomp. 0s} & \\textbf{ECMP} & \\textbf{DampedWCMP} & \\textbf{V0/V2*} & \\textbf{V4 online} & \\textbf{V5 online} & \\textbf{V6 online} \\\\",
        "\\midrule",
    ]
    md += ["", "## Table VII: Link Failures at Load 16 & Load 8", "",
           "| Regime | Edge | Recompute 0s | ECMP | DampedWCMP | V0/V2 | V4 online | V5 online | V6 online |",
           "|---|---|---|---|---|---|---|---|---|"]
    for tp, ed in [("Toy-6", "0-3"), ("Toy-6", "1-2"), ("Abilene", "3-6"), ("Abilene", "5-6"), ("GEANT", "0-4"), ("GEANT", "2-12")]:
        ct, cm = [], []
        for pn, dfsrc in [
            ("recompute_0.0", f16_v4), ("ecmp", f16_v4), ("DampedWCMP", f16_cl),
            ("q-v0-online", f16_v4), ("q-v4-online", f16_v4),
            ("q-v5-online", f16_v5), ("q-v6-online", f16_v5),
        ]:
            sub = dfsrc[(dfsrc.topology == tp) & (dfsrc.edge == ed) & (dfsrc.policy == pn)]
            dm, _ = tci(sub["post_delay"] * 1000); lm, _ = tci(sub["post_loss"] * 100)
            ct.append(f"{dm:.1f} ({lm:.2f}\\%)"); cm.append(f"{dm:.1f} ({lm:.2f}%)")
        tex.append(f"Load 16 & {tp} ({ed}) & " + " & ".join(ct) + " \\\\")
        md.append(f"| Load 16 | {tp} ({ed}) | " + " | ".join(cm) + " |")
    tex.append("\\midrule")
    for tp, ed in [("Abilene", "3-6"), ("Abilene", "5-6"), ("GEANT", "0-4"), ("GEANT", "2-12")]:
        ct, cm = [], []
        for pn, dfsrc in [
            ("recompute_0.0", f8_v4), ("ecmp", f8_v4), ("DampedWCMP", f8_cl),
            ("q-v2-online", f8_v4), (None, None),
            ("q-v5-online", f8_v5), ("q-v6-online", f8_v5),
        ]:
            if pn is None:
                ct.append("---"); cm.append("---")
                continue
            sub = dfsrc[(dfsrc.topology == tp) & (dfsrc.edge == ed) & (dfsrc.policy == pn)]
            dm, _ = tci(sub["post_delay"] * 1000); lm, _ = tci(sub["post_loss"] * 100)
            ct.append(f"{dm:.1f} ({lm:.3f}\\%)"); cm.append(f"{dm:.1f} ({lm:.3f}%)")
        tex.append(f"Load 8* & {tp} ({ed}) & " + " & ".join(ct) + " \\\\")
        md.append(f"| Load 8 (post-hoc) | {tp} ({ed}) | " + " | ".join(cm) + " |")

    # ------------------------------------------------------------------
    # Table VIII: Memory & Lookup Overhead Across All Topologies (V0-V6)
    # ------------------------------------------------------------------
    tex += [
        "\\bottomrule", "\\end{tabular}", "\\end{table*}", "",
        "% Table VIII: Memory & Lookup Overhead Across All Topologies (V0-V6)",
        "\\begin{table*}[t]", "\\centering",
        "\\caption{Per-Topology Routing State Memory (KB) and CPython Next-Hop Lookup Latency ($\\mu$s).}",
        "\\label{tab:overhead}",
        "\\begin{tabular}{lcccc}", "\\toprule",
        "\\textbf{Topology} & \\textbf{Dijkstra (KB / $\\mu$s)} & \\textbf{ECMP (KB / $\\mu$s)} & \\textbf{V0--V4 (KB / $\\mu$s)} & \\textbf{V5/V6 (KB / $\\mu$s)} \\\\",
        "\\midrule",
    ]
    md += ["", "## Table VIII: Overhead Across Topologies (Dijkstra, ECMP, V0-V4, V5/V6)", "",
           "| Topology | Dijkstra (KB / us) | ECMP (KB / us) | V0-V4 (KB / us) | V5/V6 (KB / us) |",
           "|---|---|---|---|---|"]
    for _, r in oh.iterrows():
        tex.append(
            f"{r['topology']} & {r['dijkstra_kb']:.1f} / {r['dijkstra_us']:.3f} & "
            f"{r['ecmp_kb']:.1f} / {r['ecmp_us']:.3f} & "
            f"{r['q_v0_v4_kb']:.1f} / {r['q_v0_v4_us']:.3f} & "
            f"{r['q_v5_v6_kb']:.1f} / {r['q_v5_us']:.3f} \\\\"
        )
        md.append(
            f"| {r['topology']} | {r['dijkstra_kb']:.1f} / {r['dijkstra_us']:.3f} | "
            f"{r['ecmp_kb']:.1f} / {r['ecmp_us']:.3f} | "
            f"{r['q_v0_v4_kb']:.1f} / {r['q_v0_v4_us']:.3f} | "
            f"{r['q_v5_v6_kb']:.1f} / {r['q_v5_us']:.3f} |"
        )
    tex += ["\\bottomrule", "\\end{tabular}", "\\end{table*}", ""]

    with open(os.path.join(PA_TAB, "all_paper_tables.tex"), "w") as f:
        f.write("\n".join(tex))
    with open(os.path.join(PA_TAB, "all_paper_tables.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print("✓ Generated updated paper_assets/tables/all_paper_tables.{tex,md} (Tables I-VIII)")


def generate_tex_helpers():
    algos_tex = r"""% Required packages in preamble: \usepackage[ruled,vlined]{algorithm2e} \usepackage{amsmath,amssymb}

\begin{algorithm}[t]
\caption{Proposed Queue-Decoupled Split-Horizon Q-Routing (V5) \& Surprise-Adaptive Alpha (V6)}
\label{alg:qrouting_v5_v6}
\KwIn{Graph $G=(V,E)$, softmax temperature $\tau \ge 0$, drop penalty $P_{\text{drop}}$, surprise flag $\texttt{adapt} \in \{\text{False (V5)}, \text{True (V6)}\}$}
\BlankLine
\textbf{Initialization:} $\forall u \in V, d \neq u, y \in \mathcal{N}(u): Q_{\text{down}}[u][d][y] \leftarrow 0.015\cdot(1 + \text{hops}(y,d))$, $\text{visits}[u][d][y] \leftarrow 0$\;
\BlankLine
\SetKwFunction{FFwd}{NextHop}
\SetKwProg{Fn}{Function}{:}{}
\Fn{\FFwd{$u, \text{pkt}$}}{
    $d \leftarrow \text{pkt.dst}$\;
    \If{$\text{train}$ \textbf{and} $\text{rand}() < \epsilon$}{
        \Return uniform random $y \in \mathcal{N}(u)$\;
    }
    \ForEach{$y \in \mathcal{N}(u)$}{
        $q_{\text{loc}}(u,y) \leftarrow |\text{queue}(u,y)| / \text{rate}(u,y)$ \tcp*[r]{Instantaneous local queue wait (0 overhead)}
        $\text{est}(u,d,y) \leftarrow q_{\text{loc}}(u,y) + Q_{\text{down}}[u][d][y]$\;
    }
    \If{$\tau = 0$ \textbf{or} $|\mathcal{N}(u)| = 1$}{
        \Return $\arg\min_{y \in \mathcal{N}(u)} \text{est}(u,d,y)$\;
    }
    Sample $y \in \mathcal{N}(u)$ with probability $P(y) \propto \exp\!\big(-(\text{est}(u,d,y) - \min_{y'} \text{est}(u,d,y')) / \tau\big)$\;
}
\BlankLine
\SetKwFunction{FObs}{ObserveArrival}
\Fn{\FObs{$u, v, \text{pkt}$}}{
    \If{\textbf{not} $\text{train}$}{\Return\;}
    $d \leftarrow \text{pkt.dst}$\;
    \lIf{$v = d$}{$t_{\text{echo}} \leftarrow 0$}
    \Else{
        $\mathcal{C} \leftarrow \{z \in \mathcal{N}(v) : z \neq u\}$ \tcp*[r]{Split-Horizon excludes sender $u$}
        \lIf{$\mathcal{C} = \emptyset$}{$\mathcal{C} \leftarrow \mathcal{N}(v)$}
        $t_{\text{echo}} \leftarrow \min_{z \in \mathcal{C}} \big(q_{\text{loc}}(v,z) + Q_{\text{down}}[v][d][z]\big)$\;
    }
    $\text{target} \leftarrow (\text{tx}_{uv} + \text{prop}_{uv}) + t_{\text{echo}}$\;
    $\text{visits}[u][d][v] \leftarrow \text{visits}[u][d][v] + 1$\;
    $\alpha \leftarrow \max\!\big(0.05,\; 0.5 / (1 + \text{visits}[u][d][v]/50)\big)$ \tcp*[r]{Per-tuple decay}
    \If{\texttt{adapt} \textbf{and} $|\text{target} - Q_{\text{down}}[u][d][v]| / \max(Q_{\text{down}}[u][d][v], 0.015) > 0.25$}{
        $\alpha \leftarrow \min\!\big(0.5,\; \alpha + 0.45 \cdot \min(1.0,\; \text{rel\_err} - 0.25)\big)$ \tcp*[r]{V6 Surprise Boost}
    }
    $Q_{\text{down}}[u][d][v] \leftarrow Q_{\text{down}}[u][d][v] + \alpha \cdot (\text{target} - Q_{\text{down}}[u][d][v])$\;
}
\BlankLine
\SetKwFunction{FDrop}{ObserveDrop}
\Fn{\FDrop{$u, v, \text{pkt}$}}{
    \If{\textbf{not} $\text{train}$ \textbf{or} $v = \text{None}$}{\Return\;}
    $\text{visits}[u][\text{pkt.dst}][v] \leftarrow \text{visits}[u][\text{pkt.dst}][v] + 1$\;
    $\alpha \leftarrow 0.5$ \textbf{if} \texttt{adapt} \textbf{else} $\max(0.05, 0.5/(1 + \text{visits}[u][\text{pkt.dst}][v]/50))$\;
    $Q_{\text{down}}[u][\text{pkt.dst}][v] \leftarrow Q_{\text{down}}[u][\text{pkt.dst}][v] + \alpha \cdot (P_{\text{drop}} - Q_{\text{down}}[u][\text{pkt.dst}][v])$\;
}
\end{algorithm}
"""
    with open(os.path.join(PA, "algorithms.tex"), "w") as f:
        f.write(algos_tex)

    bib = r"""@inproceedings{boyan1994packet,
  author    = {Boyan, Justin A. and Littman, Michael L.},
  title     = {Packet Routing in Dynamically Changing Networks: A Reinforcement Learning Approach},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS)},
  volume    = {6},
  pages     = {671--678},
  year      = {1994}
}
@article{watkins1992qlearning,
  author  = {Watkins, Christopher J. C. H. and Dayan, Peter},
  title   = {Q-learning},
  journal = {Machine Learning},
  volume  = {8},
  number  = {3--4},
  pages   = {279--292},
  year    = {1992}
}
@inproceedings{choi1996predictive,
  author    = {Choi, Samuel P. M. and Yeung, Dit-Yan},
  title     = {Predictive Q-Routing: A Memory-Based Reinforcement Learning Approach to Adaptive Traffic Control},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS)},
  volume    = {8},
  pages     = {945--951},
  year      = {1996}
}
@inproceedings{kumar1999confidence,
  author    = {Kumar, Shailesh and Miikkulainen, Risto},
  title     = {Confidence Based Dual Reinforcement Q-Routing: An Adaptive Online Network Routing Algorithm},
  booktitle = {Proc. International Joint Conference on Artificial Intelligence (IJCAI)},
  pages     = {758--763},
  year      = {1999}
}
@inproceedings{subramanian1997ants,
  author    = {Subramanian, Devika and Druschel, Peter and Chen, Johnny},
  title     = {Ants and Reinforcement Learning: A Case Study in Routing in Dynamic Networks},
  booktitle = {Proc. International Joint Conference on Artificial Intelligence (IJCAI)},
  pages     = {832--839},
  year      = {1997}
}
@inproceedings{tekiner2004comparison,
  author    = {Tekiner, Firat and Ghassemlooy, Zabih and Srikanth, T. R.},
  title     = {Comparison of the Q-Routing and Shortest Path Routing Algorithms},
  booktitle = {Proc. 5th Annual Postgraduate Symposium on the Convergence of Telecommunications, Networking and Broadcasting (PGNet)},
  year      = {2004}
}
@inproceedings{bitaillou2019qrouting,
  author    = {Bitaillou, Alexis and Parrein, Beno{\^\i}t and Andrieux, Guillaume},
  title     = {Q-routing: from the algorithm to the routing protocol},
  booktitle = {Second IFIP International Conference on Machine Learning for Networking (MLN)},
  pages     = {66--78},
  year      = {2019},
  doi       = {10.1007/978-3-030-45778-5_5}
}
@article{rovira2021fully,
  author  = {Rovira-Sugranes, Arnau and Afghah, Fatemeh and Qu, Junsuo and Razi, Abolfazl},
  title   = {Fully-echoed Q-routing with Simulated Annealing Inference for Flying Adhoc Networks},
  journal = {arXiv preprint arXiv:2103.12870},
  year    = {2021}
}
@inproceedings{alliche2022prisma,
  author    = {Alliche, Redha A. and da Silva Barros, Tiago and Aparicio-Pardo, Ramon and Sassatelli, Lucile},
  title     = {{PRISMA}: A Packet Routing Simulator for Multi-Agent Reinforcement Learning},
  booktitle = {IFIP Networking Conference Workshops},
  year      = {2022},
  doi       = {10.23919/IFIPNetworking55013.2022.9829797}
}
@article{bertsekas1982dynamic,
  author  = {Bertsekas, Dimitri P.},
  title   = {Dynamic Behavior of Shortest Path Routing Algorithms for Communication Networks},
  journal = {IEEE Transactions on Automatic Control},
  volume  = {27},
  number  = {1},
  pages   = {60--74},
  year    = {1982}
}
@misc{hopps2000ecmp,
  author       = {Hopps, C.},
  title        = {Analysis of an Equal-Cost Multi-Path Algorithm},
  howpublished = {IETF RFC 2992},
  year         = {2000}
}
@article{boltres2024learning,
  author  = {Boltres, Andreas and Freymuth, Niklas and Jahnke, Patrick and Karl, Holger and Neumann, Gerhard},
  title   = {Learning Sub-Second Routing Optimization in Computer Networks requires Packet-Level Dynamics},
  journal = {arXiv preprint arXiv:2410.10377},
  year    = {2024}
}
"""
    with open(os.path.join(PA, "references.bib"), "w") as f:
        f.write(bib)

    captions_md = """# Unified Paper Figure Captions (`paper_assets/figures/`)

Every policy-evaluation figure below presents the complete algorithmic spectrum (`V0` through `V6`) alongside static, multipath, and tuned classical baselines.

1. **fig01_topologies**: Evaluated network topology suite: `Toy-6` (6n, 7e), `Abilene` (12n, 15e), `GEANT` (22n, 36e), and synthetic Barabasi-Albert scale-free graphs `BA-15` (15n, 36e) and `BA-30` (30n, 81e).
2. **figP1_system_architecture**: Decentralized architecture of proposed `V5` (Queue-Decoupled + Split-Horizon Q-Routing) and `V6` (Surprise-Adaptive Learning Rate & Drop Boost). Local outgoing queue delay `local_q(u,y)` is observed locally at zero signaling overhead and added to learned downstream `Q_down[u][d][y]`, whereas the split-horizon echo `t_echo` (excluding sender `u` unless `u` is the sole neighbor) is computed by next-hop `v` and requires feedback signaling/piggybacking in a real network (read directly in simulation). Drop feedback uses Abilene-tuned `drop_penalty = 0.5` (`Toy-6 V6` uses `1.0`).
3. **figP2_cross_topology_35util**: Cross-topology delay and stability at 35% utilization (`N=20`, 95% Student-t CIs). (a) Online evaluation comparing `ECMP`, `LocalQueueECMP`, `V0`, `V4`, `V5`, and `V6`. (b) Frozen-policy stability comparing `V0`, `V1`, `V4`, `V5`, and `V6`: `V5` and `V6` eliminate frozen-mode packet drops (`0.000%` loss across all 5 topologies).
4. **figP3_unified_load_sweeps**: Mean delay (top) and packet loss (bottom) vs. nominal load level `X in {12, 16, 20, 24, 28}` (mapped on Abilene and GEANT via `topologies.normalized_load(G, X/28)` to target average link utilization `X/28`, corresponding to `3.896–9.091 pkt/s/pair` on Abilene and `2.637–6.154 pkt/s/pair` on GEANT; measured Abilene `max_util` reaches `100%` for `X >= 20`) on **Abilene** (`N=20`) and **GEANT** (`N=10`) across `ECMP`, `DampedWCMP`, `V0`, `V4`, `V5`, and `V6`.
5. **figP4_unified_link_failures**: Link-failure recovery across Load 16 (`rate = normalized_load(G, 16/28)`, i.e., `16 pkt/s/pair` on `Toy-6`, `5.195` on `Abilene`, `3.516` on `GEANT`; panels a–b, all 6 edges; `Toy-6 N=30`, `Abilene/GEANT N=20`) and below-saturation Load 8 (`8/28`; panels c–d, all 4 edges, `N=20`). Panels (a–b) compare `Dijkstra + recompute (0s)`, `ECMP`, `DampedWCMP`, `V4`, `V5`, and `V6`; panels (c–d) compare `Dijkstra + recompute (0s)`, `ECMP`, `DampedWCMP (classical)`, `V0`, `V2`, `V5`, and `V6` (all existing bars retained).
6. **figP5_gain_summary**: End-to-end delay reduction gain (`%`) of proposed `V5` and `V6` over `ECMP`, `V4`, and tuned classical baselines across all benchmark regimes.
7. **figP6_unified_tuning**: Disjoint tuning-seed comparison across all algorithmic variants `V0` through `V6` on `Toy-6` and `Abilene` (`N=5`, averaged over nominal load levels `X in {12, 16, 20, 24}`, mapped via `X/28` on Abilene).
8. **figP7_replicate_variance**: Per-replicate delay distributions (`N=20`, 35% util) across `ECMP`, `V0`, `V1`, `V2`, `V3`, `V4`, `V5`, and `V6` on `GEANT`, `BA-15`, and `BA-30`, showing the collapse of tail variance in `V5` and `V6`.
9. **figP8_util_throughput**: Delivered throughput (top) and average link utilization (bottom) vs. load on **Abilene** (`N=20`) and **GEANT** (`N=10`) across `ECMP`, `DampedWCMP`, `V0`, `V4`, `V5`, and `V6`.
10. **figP9_overhead**: Routing state memory (`KB`, panel a) and CPython per-packet lookup latency (`µs`, panel b) across all 5 topologies for `Dijkstra`, `ECMP`, `V0–V4 (tabular)`, and `V5/V6 (queue-decoupled)`.
11. **figP10_loops_ttl**: Packet-level routing loop events (`log` scale, panel a) and drop decomposition into FIFO buffer drops vs. TTL expiry drops (`%` of generated packets, panel b) at 35% utilization (`N=20` replicates, mean across runs) for `ECMP`, `V0 frozen`, `V0 online`, `V4 online`, `V5 frozen`, `V5 online`, and `V6 online` (source: `results/loop_ttl_summary.csv`).
"""
    with open(os.path.join(PA_FIG, "captions_paper.md"), "w") as f:
        f.write(captions_md)

    latex_setup = r"""% Copy-paste LaTeX preamble & inclusion wiring for IEEEtran / Springer LNCS (no paper prose)
% \documentclass[conference]{IEEEtran}
% \usepackage{amsmath,amssymb,graphicx,booktabs,multirow}
% \usepackage[ruled,vlined]{algorithm2e}
% \usepackage{cite}
%
% --- Include Algorithm 1 in Section IV (Proposed Method) ---
% \input{algorithms.tex}
%
% --- Include All Tables (Tables I-VIII) ---
% \input{tables/all_paper_tables.tex}
%
% --- Figure Inclusion Snippets (use .pdf for pdflatex, .svg for web/Inkscape, .png 300dpi) ---
% \includegraphics[width=\columnwidth]{figures/fig01_topologies.pdf}
% \includegraphics[width=\textwidth]{figures/figP1_system_architecture.pdf}
% \includegraphics[width=\textwidth]{figures/figP2_cross_topology_35util.pdf}
% \includegraphics[width=\textwidth]{figures/figP3_unified_load_sweeps.pdf}
% \includegraphics[width=\textwidth]{figures/figP4_unified_link_failures.pdf}
% \includegraphics[width=\columnwidth]{figures/figP5_gain_summary.pdf}
% \includegraphics[width=\textwidth]{figures/figP6_unified_tuning.pdf}
% \includegraphics[width=\textwidth]{figures/figP7_replicate_variance.pdf}
% \includegraphics[width=\textwidth]{figures/figP8_util_throughput.pdf}
% \includegraphics[width=\textwidth]{figures/figP9_overhead.pdf}
% \includegraphics[width=\textwidth]{figures/figP10_loops_ttl.pdf}
%
% --- Bibliography ---
% \bibliographystyle{IEEEtran}
% \bibliography{references}
"""
    with open(os.path.join(PA, "latex_setup_snippet.tex"), "w") as f:
        f.write(latex_setup)

    readme = """# Unified Paper Assets Folder (`paper_assets/`)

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
- **`latex_setup_snippet.tex`**: Ready-to-use LaTeX package imports and `\\includegraphics` / `\\input` wiring hints (without paper prose).
"""
    with open(os.path.join(PA, "README_ASSETS.md"), "w") as f:
        f.write(readme)

    print("✓ Generated updated captions_paper.md, latex_setup_snippet.tex & README_ASSETS.md")


if __name__ == "__main__":
    cleanup_legacy_paper_figures()
    plot_system_architecture()
    plot_cross_topology_35util()
    plot_unified_load_sweeps()
    plot_unified_link_failures()
    plot_gain_summary()
    plot_unified_tuning()
    plot_unified_replicate_variance()
    plot_unified_util_throughput()
    plot_unified_overhead()
    plot_loops_ttl()
    generate_tables()
    generate_tex_helpers()
    print("\n✅ All unified V0-V6 paper assets ready in paper_assets/")
