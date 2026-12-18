"""exp_failure_load8_posthoc.py - Post-hoc failure experiment at load 8 (below saturation).
Evaluates on Abilene (links 5-6 and 3-6) and GEANT (links 0-4 and 2-12), N=20.
Policies: V0, V2, ECMP, recompute_0.0 only.
"""
import copy
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd

import common
from common import (
    PROJ, RES, eval_policy, run, train_q, S,
)
import topologies as T
from simulator import run, DijkstraPolicy
import qrouting_v4
from qrouting_v4 import train_q_v4, eval_policy_v4

FAIL_RAW = os.path.join(RES, "failure_load8_posthoc_raw.csv")
FAIL_BINS = os.path.join(RES, "failure_load8_posthoc_bins.csv")
BEST_JSON = os.path.join(RES, "best_configs_v4.json")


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


def job_failure_load8(args):
    topo_name, edge, rep = args
    with open(BEST_JSON) as f:
        best_cfg = json.load(f)

    topo_map = {
        "Abilene": (T.abilene_topology, "abilene"),
        "GEANT": (T.geant_topology, "abilene"),
    }
    topo_fn, tune_src = topo_map[topo_name]
    G = topo_fn()
    rate = T.normalized_load(G, 8.0 / 28.0)
    seed = S["eval_base"] + rep
    fail_at, dur, bin_sz = 100.0, 300.0, 5.0

    v0_cfg = best_cfg[tune_src]["V0"]
    v2_cfg = best_cfg[tune_src]["V2"]

    q0 = train_q_v4(topo_fn, rate, rep, v0_cfg)
    q2 = train_q_v4(topo_fn, rate, rep, v2_cfg)

    pols_to_test = [
        ("recompute_0.0", lambda g: DelayedDijkstra(g, 0.0)),
        ("ecmp", lambda g: eval_policy("ecmp", g)),
        ("q-v0-online", lambda g: eval_policy_v4(g, q0.Q, "online", v0_cfg, seed=seed)),
        ("q-v2-online", lambda g: eval_policy_v4(g, q2.Q, "online", v2_cfg, seed=seed)),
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
                   load=8,
                   whole_loss=net.dropped / max(net.generated, 1),
                   post_loss=pdrops / max(pdrops + pdel, 1),
                   pre_delay=float(np.mean(pre)) if pre else float("nan"),
                   post_delay=float(np.mean(post)) if post else float("nan"),
                   t_loss=first_sustained(bl, lambda v: v <= 0.01, f0, bin_size=bin_sz),
                   t_delay=first_sustained(bd, lambda v: v == v and v <= 1.10 * steady, f0, bin_size=bin_sz))
        rows.append(row)
        for i in range(nb):
            bins_all.append(dict(topology=topo_name, policy=label, edge=edge_label,
                                 rep=rep, load=8, t=i * bin_sz, delay=bd[i], loss=bl[i]))
    return rows, bins_all


def append_rows(filepath, row_list):
    df_new = pd.DataFrame(row_list)
    if not os.path.exists(filepath):
        df_new.to_csv(filepath, index=False)
    else:
        df_new.to_csv(filepath, mode="a", header=False, index=False)


def run_posthoc():
    t0 = time.time()
    print("=== Post-Hoc Link Failure Evaluation at Load 8 Starting ===", flush=True)
    specs = [
        ("Abilene", (5, 6), 20),
        ("Abilene", (3, 6), 20),
        ("GEANT", (0, 4), 20),
        ("GEANT", (2, 12), 20),
    ]
    jobs = [(topo, e, r) for topo, e, n_rep in specs for r in range(n_rep)]
    completed = set()
    if os.path.exists(FAIL_RAW):
        try:
            prev = pd.read_csv(FAIL_RAW)
            for _, r in prev.iterrows():
                completed.add((r["topology"], r["edge"], int(r["rep"])))
        except Exception:
            pass

    todo = [j for j in jobs if (j[0], f"{j[1][0]}-{j[1][1]}", j[2]) not in completed]
    print(f"Post-hoc Failure Load 8: {len(todo)}/{len(jobs)} jobs to run", flush=True)

    if todo:
        with ProcessPoolExecutor(max_workers=8) as ex:
            for i, (rows, bins) in enumerate(ex.map(job_failure_load8, todo), 1):
                append_rows(FAIL_RAW, rows)
                append_rows(FAIL_BINS, bins)
                if i % 10 == 0 or i == len(todo):
                    print(f"  Load 8 Failure done {i}/{len(todo)}", flush=True)

    print(f"=== Post-Hoc Failure at Load 8 Complete in {time.time()-t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    run_posthoc()
