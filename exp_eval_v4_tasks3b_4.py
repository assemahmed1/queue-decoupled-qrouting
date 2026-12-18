"""exp_eval_v4_tasks3b_4.py - Dedicated execution of Task 3b and Task 4 according to user instructions.

Task 3b:
  Loads: {12, 16, 20, 24, 28}
  Topologies: Abilene (N=20), GEANT (N=10)
  Policies: Dijkstra, ECMP, Damped Dijkstra (dyn-1s-a0.1), V0 (online/frozen), V2 (online/frozen), V4 (online/frozen)
  Output: results/load_abilene_v4_raw.csv, results/load_geant_v4_raw.csv

Task 4:
  Load 16 (16/28 of nominal link capacity)
  Topologies & Links:
    - Toy-6: (0, 3) and (1, 2), N=30
    - Abilene: (5, 6) [most utilized] and (3, 6) [random non-bridge], N=20
    - GEANT: (0, 4) [most utilized] and (2, 12) [random non-bridge], N=20
  Policies: recompute_0.0, ecmp, q-v0-online, q-v2-online, q-v4-online
  Output: results/failure_v4_raw.csv, results/failure_bins_v4.csv
"""
import copy
import json
import math
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
import numpy as np

import common
from common import RES, S, EV, REP, metric_row, append_rows, eval_policy
import topologies as T
from simulator import run, DijkstraPolicy
from qrouting_v4 import train_q_v4, eval_policy_v4

BEST_JSON = os.path.join(RES, "best_configs_v4.json")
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


# ------------------------------------------------------------- Task 3(b)
def job_load_sweep(args):
    topo_name, l, rep = args
    with open(BEST_JSON) as f:
        best_cfg = json.load(f)

    topo_fn = T.abilene_topology if topo_name == "abilene" else T.geant_topology
    G = topo_fn()
    rate = T.normalized_load(G, l / 28.0)
    seed = S["eval_base"] + rep

    v_cfgs = {
        "V0": best_cfg["abilene"]["V0"],
        "V2": best_cfg["abilene"]["V2"],
        "V4": best_cfg["abilene"]["V4"],
    }

    rows = []
    # Baselines
    for bp in ["dijkstra", "ecmp", "dyn-1s-a0.1"]:
        pol = eval_policy(bp, G)
        m = run(G, lambda _: pol, rate, duration=EV["load_duration"], seed=seed)
        rows.append(dict(topology=topo_name, load=l, rate=round(rate, 4), rep=rep, seed=seed,
                         policy=bp, mode="static", variant=bp, config_name=bp, **metric_row(m)))

    # Q-routing variants V0, V2, V4
    for v_name, cfg in v_cfgs.items():
        q = train_q_v4(topo_fn, rate, rep, cfg)
        for mode in ["online", "frozen"]:
            pol = eval_policy_v4(G, q.Q, mode, cfg, seed=seed)
            m = run(G, lambda _: pol, rate, duration=EV["load_duration"], seed=seed)
            rows.append(dict(topology=topo_name, load=l, rate=round(rate, 4), rep=rep, seed=seed,
                             policy=f"q-{v_name.lower()}-{mode}", mode=mode, variant=v_name,
                             config_name=cfg["name"], **metric_row(m)))
    return rows


# ------------------------------------------------------------- Task 4
def job_failure(args):
    topo_name, edge, rep = args
    with open(BEST_JSON) as f:
        best_cfg = json.load(f)

    topo_map = {
        "Toy-6": (T.toy_topology, "toy"),
        "Abilene": (T.abilene_topology, "abilene"),
        "GEANT": (T.geant_topology, "abilene"),
    }
    topo_fn, tune_src = topo_map[topo_name]
    G = topo_fn()
    rate = T.normalized_load(G, 16.0 / 28.0)
    seed = S["eval_base"] + rep
    fail_at, dur, bin_sz = 100.0, 300.0, 5.0

    v0_cfg = best_cfg[tune_src]["V0"]
    v2_cfg = best_cfg[tune_src]["V2"]
    v4_cfg = best_cfg[tune_src]["V4"]

    q0 = train_q_v4(topo_fn, rate, rep, v0_cfg)
    q2 = train_q_v4(topo_fn, rate, rep, v2_cfg)
    q4 = train_q_v4(topo_fn, rate, rep, v4_cfg)

    pols_to_test = [
        ("recompute_0.0", lambda g: DelayedDijkstra(g, 0.0)),
        ("ecmp", lambda g: eval_policy("ecmp", g)),
        ("q-v0-online", lambda g: eval_policy_v4(g, q0.Q, "online", v0_cfg, seed=seed)),
        ("q-v2-online", lambda g: eval_policy_v4(g, q2.Q, "online", v2_cfg, seed=seed)),
        ("q-v4-online", lambda g: eval_policy_v4(g, q4.Q, "online", v4_cfg, seed=seed)),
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


def run_all():
    t0 = time.time()
    print("=== Task 3b & Task 4 Execution Starting ===", flush=True)

    # 1. Task 3(b): Load sweeps {12, 16, 20, 24, 28} on Abilene and GEANT
    loads_3b = [12, 16, 20, 24, 28]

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
    print(f"Task 3(b) Abilene: {len(todo_ab)} jobs to run", flush=True)
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, rows in enumerate(ex.map(job_load_sweep, todo_ab), 1):
            append_rows(LOAD_AB_CSV, rows)
            if i % 10 == 0 or i == len(todo_ab):
                print(f"  Abilene sweep done {i}/{len(todo_ab)}", flush=True)

    # 2. Task 4: Link failure (Executed before GEANT sweep per execution-order schedule)
    # (a) Toy-6: links (0, 3) and (1, 2), N=30
    # (b) Abilene: (5, 6) and (3, 6), N=20
    # (c) GEANT: (0, 4) and (2, 12), N=20
    print("--- Task 4: Link Failure Evaluation ---", flush=True)
    fail_specs = [
        ("Toy-6", (0, 3), 30),
        ("Toy-6", (1, 2), 30),
        ("Abilene", (5, 6), 20),
        ("Abilene", (3, 6), 20),
        ("GEANT", (0, 4), 20),
        ("GEANT", (2, 12), 20),
    ]
    fail_jobs = [(topo, e, r) for topo, e, n_rep in fail_specs for r in range(n_rep)]
    completed_fail = set()
    if os.path.exists(FAIL_CSV):
        try:
            prev = pd.read_csv(FAIL_CSV)
            for _, r in prev.iterrows():
                completed_fail.add((r["topology"], r["edge"], int(r["rep"])))
        except Exception:
            pass
    todo_fail = [j for j in fail_jobs if (j[0], f"{j[1][0]}-{j[1][1]}", j[2]) not in completed_fail]
    print(f"Task 4 Failure: {len(todo_fail)} jobs to run", flush=True)
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (rows, bins) in enumerate(ex.map(job_failure, todo_fail), 1):
            append_rows(FAIL_CSV, rows)
            append_rows(FAIL_BINS_CSV, bins)
            if i % 10 == 0 or i == len(todo_fail):
                print(f"  Failure done {i}/{len(todo_fail)}", flush=True)

    # 3. Task 3(b) GEANT Sweep N=10 (Executed after Task 4)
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
    print(f"Task 3(b) GEANT: {len(todo_ge)} jobs to run", flush=True)
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, rows in enumerate(ex.map(job_load_sweep, todo_ge), 1):
            append_rows(LOAD_GE_CSV, rows)
            if i % 10 == 0 or i == len(todo_ge):
                print(f"  GEANT sweep done {i}/{len(todo_ge)}", flush=True)

    print(f"=== Tasks 3b & 4 Complete in {time.time()-t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    run_all()
