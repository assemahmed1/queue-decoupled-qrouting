"""exp_eval_v4.py - Comprehensive evaluation of Q-Routing variants (V0..V4) vs baselines.

Tasks covered:
  Task 3(a): 35% utilization across all 5 topologies (N=20).
             Policies: Dijkstra, ECMP, Damped Dijkstra, V0..V4 (online & frozen).
  Task 3(b): Load sweeps on Abilene (N=20) and GEANT (N=10) at loads {12, 16, 20, 24}.
             Policies: Dijkstra, ECMP, Damped Dijkstra, V0 (online & frozen), Best Variant (online & frozen).
  Task 4:    Link failure on Abilene and GEANT at load 16 (N=20).
             Failures: (i) most utilized Dijkstra link, (ii) random non-bridge link.
             Policies: Best Variant, V0, ECMP, Recompute-0.0.
Evaluation seeds:
  Traffic base: 1000 + rep
  Training traffic base: 10000 + 100*rep + ep
  Training RNG base: 5000 + rep
"""
import copy
import json
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
import numpy as np
import networkx as nx

import common
from common import RES, S, EV, REP, metric_row, append_rows, eval_policy
import topologies as T
from simulator import run, DijkstraPolicy
from qrouting_v4 import train_q_v4, eval_policy_v4

BEST_JSON = os.path.join(RES, "best_configs_v4.json")
SCAL_CSV = os.path.join(RES, "scalability_v4_raw.csv")
LOAD_AB_CSV = os.path.join(RES, "load_abilene_v4_raw.csv")
LOAD_GE_CSV = os.path.join(RES, "load_geant_v4_raw.csv")
FAIL_CSV = os.path.join(RES, "failure_v4_raw.csv")
FAIL_BINS_CSV = os.path.join(RES, "failure_bins_v4.csv")


class DelayedDijkstra(DijkstraPolicy):
    def __init__(self, G, detect_delay=0.0):
        super().__init__(G, recompute=True)
        self.detect_delay, self.net = detect_delay, None

    def attach_network(self, net):
        self.net = net

    def on_topology_change(self, G):
        if self.detect_delay <= 0 or not self.net:
            self.G = G
            self._compute()
        else:
            self.net.env.process(self._later(G))

    def _later(self, G):
        yield self.net.env.timeout(self.detect_delay)
        self.G = G
        self._compute()


def first_sustained(vals, cond, start, k=3, bin_size=5.0):
    for i in range(start, len(vals) - k + 1):
        if all(cond(v) for v in vals[i:i + k]):
            return (i - start) * bin_size
    return float("nan")


# ------------------------------------------------------------- Task 3(a)
def job_scalability(args):
    topo_name, rep = args
    with open(BEST_JSON) as f:
        best_cfg = json.load(f)

    topo_map = {
        "Toy-6": T.toy_topology,
        "Abilene": T.abilene_topology,
        "GEANT": T.geant_topology,
        "BA-15": T.ba15_topology,
        "BA-30": T.ba30_topology,
    }
    topo_fn = topo_map[topo_name]
    G = topo_fn()
    load = T.normalized_load(G, 0.35)
    seed = S["eval_base"] + rep

    # Choose tuning source: Toy-6 uses toy tuning, others use Abilene tuning
    tune_source = "toy" if topo_name == "Toy-6" else "abilene"
    v_cfgs = {
        "V0": best_cfg[tune_source]["V0"],
        "V1": best_cfg[tune_source]["V1"],
        "V2": best_cfg[tune_source]["V2"],
        "V3": best_cfg[tune_source]["V3"],
        "V4": best_cfg[tune_source]["V4"],
    }

    rows = []
    # 1. Baselines
    for bp in ["dijkstra", "ecmp", "dyn-1s-a0.1"]:
        pol = eval_policy(bp, G)
        m = run(G, lambda _: pol, load, duration=EV["scalability_duration"], seed=seed)
        rows.append(dict(topology=topo_name, nodes=G.number_of_nodes(), edges=G.number_of_edges(),
                         load=round(load, 4), rep=rep, seed=seed, policy=bp, mode="static",
                         variant=bp, config_name=bp, **metric_row(m)))

    # 2. Variants V0..V4 (train once per variant, eval online and frozen)
    for v_name, cfg in v_cfgs.items():
        q = train_q_v4(topo_fn, load, rep, cfg)
        for mode in ["online", "frozen"]:
            pol = eval_policy_v4(G, q.Q, mode, cfg, seed=seed)
            m = run(G, lambda _: pol, load, duration=EV["scalability_duration"], seed=seed)
            pol_label = f"q-{v_name.lower()}-{mode}"
            rows.append(dict(topology=topo_name, nodes=G.number_of_nodes(), edges=G.number_of_edges(),
                             load=round(load, 4), rep=rep, seed=seed, policy=pol_label, mode=mode,
                             variant=v_name, config_name=cfg["name"], **metric_row(m)))
    return rows


# ------------------------------------------------------------- Task 3(b)
def job_load_sweep(args):
    topo_name, l, rep = args
    with open(BEST_JSON) as f:
        best_cfg = json.load(f)

    topo_fn = T.abilene_topology if topo_name == "abilene" else T.geant_topology
    G = topo_fn()
    rate = T.normalized_load(G, l / 28.0)
    seed = S["eval_base"] + rep

    v0_cfg = best_cfg["abilene"]["V0"]
    best_v_cfg = best_cfg["abilene"]["overall_best"]

    rows = []
    # Baselines
    for bp in ["dijkstra", "ecmp", "dyn-1s-a0.1"]:
        pol = eval_policy(bp, G)
        m = run(G, lambda _: pol, rate, duration=EV["load_duration"], seed=seed)
        rows.append(dict(topology=topo_name, load=l, rate=round(rate, 4), rep=rep, seed=seed,
                         policy=bp, mode="static", variant=bp, config_name=bp, **metric_row(m)))

    # V0
    q0 = train_q_v4(topo_fn, rate, rep, v0_cfg)
    for mode in ["online", "frozen"]:
        pol0 = eval_policy_v4(G, q0.Q, mode, v0_cfg, seed=seed)
        m = run(G, lambda _: pol0, rate, duration=EV["load_duration"], seed=seed)
        rows.append(dict(topology=topo_name, load=l, rate=round(rate, 4), rep=rep, seed=seed,
                         policy=f"q-v0-{mode}", mode=mode, variant="V0", config_name="V0", **metric_row(m)))

    # Best variant
    qb = train_q_v4(topo_fn, rate, rep, best_v_cfg)
    for mode in ["online", "frozen"]:
        polb = eval_policy_v4(G, qb.Q, mode, best_v_cfg, seed=seed)
        m = run(G, lambda _: polb, rate, duration=EV["load_duration"], seed=seed)
        rows.append(dict(topology=topo_name, load=l, rate=round(rate, 4), rep=rep, seed=seed,
                         policy=f"q-best-{mode}", mode=mode, variant=best_v_cfg["variant"],
                         config_name=best_v_cfg["name"], **metric_row(m)))
    return rows


# ------------------------------------------------------------- Task 4
def job_failure(args):
    topo_name, edge, rep = args
    with open(BEST_JSON) as f:
        best_cfg = json.load(f)

    topo_fn = T.abilene_topology if topo_name == "Abilene" else T.geant_topology
    G = topo_fn()
    rate = T.normalized_load(G, 16.0 / 28.0)
    seed = S["eval_base"] + rep
    fail_at, dur, bin_sz = 100.0, 300.0, 5.0

    v0_cfg = best_cfg["abilene"]["V0"]
    best_v_cfg = best_cfg["abilene"]["overall_best"]

    q0 = train_q_v4(topo_fn, rate, rep, v0_cfg)
    qb = train_q_v4(topo_fn, rate, rep, best_v_cfg)

    pols_to_test = [
        ("recompute_0.0", lambda g: DelayedDijkstra(g, 0.0)),
        ("ecmp", lambda g: eval_policy("ecmp", g)),
        ("q-v0-online", lambda g: eval_policy_v4(g, q0.Q, "online", v0_cfg, seed=seed)),
        ("q-best-online", lambda g: eval_policy_v4(g, qb.Q, "online", best_v_cfg, seed=seed)),
    ]

    edge_label = f"{edge[0]}-{edge[1]}"
    rows = []
    bins_all = []

    for label, pol_fn in pols_to_test:
        pol = pol_fn(G)
        m, net = run(G, lambda _: pol, rate, duration=dur, seed=seed,
                     events=[(fail_at, "fail", edge)], return_net=True)
        nb = int(dur // bin_sz)
        dl = [[] for _ in range(nb)]
        dr = [0] * nb
        for t, d in net.delivered_log:
            dl[min(int(t // bin_sz), nb - 1)].append(d)
        for t in net.drop_log:
            dr[min(int(t // bin_sz), nb - 1)] += 1
        bd = [float(np.mean(x)) if x else float("nan") for x in dl]
        bl = [dr[i] / (len(dl[i]) + dr[i]) if (len(dl[i]) + dr[i]) else 0.0 for i in range(nb)]
        f0 = int(fail_at // bin_sz)
        pre = [d for t, d in net.delivered_log if 50 <= t < 95]
        post = [d for t, d in net.delivered_log if t >= 105]
        pdrops = sum(1 for t in net.drop_log if t >= fail_at)
        pdel = sum(1 for t, _ in net.delivered_log if t >= fail_at)
        steady = float(np.nanmean(bd[-20:]))

        row = dict(topology=topo_name, policy=label, edge=edge_label, rep=rep, seed=seed,
                   whole_loss=net.dropped / max(net.generated, 1),
                   post_loss=pdrops / max(pdrops + pdel, 1),
                   pre_delay=float(np.mean(pre)) if pre else float("nan"),
                   post_delay=float(np.mean(post)) if post else float("nan"),
                   t_loss=first_sustained(bl, lambda v: v <= 0.01, f0, bin_size=bin_sz),
                   t_delay=first_sustained(bd, lambda v: v == v and v <= 1.10 * steady, f0, bin_size=bin_sz))
        rows.append(row)
        for i in range(nb):
            bins_all.append(dict(topology=topo_name, policy=label, edge=edge_label,
                                 rep=rep, t=i * bin_sz, delay=bd[i], loss=bl[i]))
    return rows, bins_all


if __name__ == "__main__":
    import time
    t0 = time.time()
    print("=== Task 3 & 4 Evaluation Starting ===")

    # 1. Task 3(a): 35% utilization across all 5 topologies
    print("--- Task 3(a): 35% Utilization across 5 Topologies ---")
    topos_3a = ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"]
    n_rep_3a = 20
    scal_jobs = [(t, r) for t in topos_3a for r in range(n_rep_3a)]
    
    # check already completed in SCAL_CSV
    completed_scal = set()
    if os.path.exists(SCAL_CSV):
        try:
            prev = pd.read_csv(SCAL_CSV)
            for _, r in prev.iterrows():
                completed_scal.add((r["topology"], int(r["rep"])))
        except Exception:
            pass
    todo_scal = [j for j in scal_jobs if (j[0], j[1]) not in completed_scal]
    print(f"Task 3(a): {len(todo_scal)} jobs to run (skipped {len(scal_jobs)-len(todo_scal)} done)")
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, rows in enumerate(ex.map(job_scalability, todo_scal), 1):
            append_rows(SCAL_CSV, rows)
            if i % 10 == 0 or i == len(todo_scal):
                print(f"  Scalability done {i}/{len(todo_scal)}", flush=True)

    # 2. Task 3(b): Load sweep on Abilene and GEANT
    print("--- Task 3(b): Load Sweeps {12, 16, 20, 24} on Abilene and GEANT ---")
    loads_3b = [12, 16, 20, 24]
    
    # Abilene N=20
    ab_jobs = [("abilene", l, r) for l in loads_3b for r in range(20)]
    completed_ab = set()
    if os.path.exists(LOAD_AB_CSV):
        try:
            prev = pd.read_csv(LOAD_AB_CSV)
            for _, r in prev.iterrows():
                completed_ab.add((int(r["load"]), int(r["rep"])))
        except Exception:
            pass
    todo_ab = [j for j in ab_jobs if (j[1], j[2]) not in completed_ab]
    print(f"Task 3(b) Abilene: {len(todo_ab)} jobs to run")
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, rows in enumerate(ex.map(job_load_sweep, todo_ab), 1):
            append_rows(LOAD_AB_CSV, rows)
            if i % 10 == 0 or i == len(todo_ab):
                print(f"  Abilene sweep done {i}/{len(todo_ab)}", flush=True)

    # GEANT N=10
    ge_jobs = [("geant", l, r) for l in loads_3b for r in range(10)]
    completed_ge = set()
    if os.path.exists(LOAD_GE_CSV):
        try:
            prev = pd.read_csv(LOAD_GE_CSV)
            for _, r in prev.iterrows():
                completed_ge.add((int(r["load"]), int(r["rep"])))
        except Exception:
            pass
    todo_ge = [j for j in ge_jobs if (j[1], j[2]) not in completed_ge]
    print(f"Task 3(b) GEANT: {len(todo_ge)} jobs to run")
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, rows in enumerate(ex.map(job_load_sweep, todo_ge), 1):
            append_rows(LOAD_GE_CSV, rows)
            if i % 10 == 0 or i == len(todo_ge):
                print(f"  GEANT sweep done {i}/{len(todo_ge)}", flush=True)

    # 3. Task 4: Link failure on Abilene and GEANT at load 16 (N=20)
    print("--- Task 4: Link Failure Evaluation (Abilene & GEANT, N=20) ---")
    fail_edges = {
        "Abilene": [(5, 6), (3, 6)],
        "GEANT": [(0, 4), (2, 12)],
    }
    fail_jobs = [(topo, e, r) for topo in ["Abilene", "GEANT"] for e in fail_edges[topo] for r in range(20)]
    completed_fail = set()
    if os.path.exists(FAIL_CSV):
        try:
            prev = pd.read_csv(FAIL_CSV)
            for _, r in prev.iterrows():
                completed_fail.add((r["topology"], r["edge"], int(r["rep"])))
        except Exception:
            pass
    todo_fail = [j for j in fail_jobs if (j[0], f"{j[1][0]}-{j[1][1]}", j[2]) not in completed_fail]
    print(f"Task 4 Failure: {len(todo_fail)} jobs to run")
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (rows, bins) in enumerate(ex.map(job_failure, todo_fail), 1):
            append_rows(FAIL_CSV, rows)
            append_rows(FAIL_BINS_CSV, bins)
            if i % 10 == 0 or i == len(todo_fail):
                print(f"  Failure done {i}/{len(todo_fail)}", flush=True)

    print(f"=== All Evaluations Complete in {time.time()-t0:.1f}s ===")
