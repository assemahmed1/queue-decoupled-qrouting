"""exp_failure.py - link failure at t=100 s, load 16, two failure locations, 12 independent Q replicates.

Policies: static Dijkstra, Dijkstra recompute with detection delay {0,0.1,1,5} s, ECMP (static), Q-online.
Metrics are defined explicitly:
  whole_loss  : drops/generated over 0-300 s       post_loss : drops/(drops+delivered) after t=100
  pre_delay   : mean delay of packets delivered in [50,95)   post_delay : [105,300]
  t_loss      : first time after failure from which loss stays <=1% for 3 consecutive 5 s bins
  t_delay     : first time after failure from which binned delay stays within 10% of its own
                final steady state (mean of last 100 s) for 3 consecutive bins
Delay is computed on delivered packets only -> always read it together with loss.
Raw: results/failure_raw.csv (scalars), results/failure_bins.csv (5 s bins)
"""
import os
import sys
import math
from concurrent.futures import ProcessPoolExecutor
import numpy as np

from common import *
from simulator import DijkstraPolicy
from topologies import toy_topology

LOAD, FAIL_AT, DUR, BIN = 16, EV["failure_at"], EV["failure_duration"], 5.0
EDGES = [(0, 3), (1, 2)]
POLS = [("static", 0.0), ("recompute", 0.0), ("recompute", 0.1), ("recompute", 1.0),
        ("recompute", 5.0), ("ecmp", 0.0), ("q-online", 0.0)]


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


def first_sustained(vals, cond, start, k=3):
    for i in range(start, len(vals) - k + 1):
        if all(cond(v) for v in vals[i:i + k]):
            return (i - start) * BIN
    return float("nan")


def job(args):
    kind, param, edge, rep = args
    qt = load_q(f"toy_load16_rep{rep}") if kind == "q-online" else None
    G = toy_topology()
    if kind == "static":
        pol = DijkstraPolicy(G)
    elif kind == "recompute":
        pol = DelayedDijkstra(G, param)
    elif kind == "ecmp":
        pol = eval_policy("ecmp", G)
    else:
        pol = eval_policy("q-online", G, qt)
    seed = S["eval_base"] + rep
    m, net = run(G, lambda g: pol, LOAD, duration=DUR, seed=seed, events=[(FAIL_AT, "fail", edge)], return_net=True)
    nb = int(DUR // BIN)
    dl = [[] for _ in range(nb)]
    dr = [0] * nb
    for t, d in net.delivered_log:
        dl[min(int(t // BIN), nb - 1)].append(d)
    for t in net.drop_log:
        dr[min(int(t // BIN), nb - 1)] += 1
    bd = [float(np.mean(x)) if x else float("nan") for x in dl]
    bl = [dr[i] / (len(dl[i]) + dr[i]) if (len(dl[i]) + dr[i]) else 0.0 for i in range(nb)]
    f0 = int(FAIL_AT // BIN)
    pre = [d for t, d in net.delivered_log if 50 <= t < 95]
    post = [d for t, d in net.delivered_log if t >= 105]
    pdrops = sum(1 for t in net.drop_log if t >= FAIL_AT)
    pdel = sum(1 for t, _ in net.delivered_log if t >= FAIL_AT)
    steady = float(np.nanmean(bd[-20:]))
    label = kind if kind != "recompute" else f"recompute_{param}"
    row = dict(policy=label, edge=f"{edge[0]}-{edge[1]}", rep=rep,
               whole_loss=net.dropped / max(net.generated, 1), post_loss=pdrops / max(pdrops + pdel, 1),
               pre_delay=float(np.mean(pre)), post_delay=float(np.mean(post)),
               t_loss=first_sustained(bl, lambda v: v <= 0.01, f0),
               t_delay=first_sustained(bd, lambda v: v == v and v <= 1.10 * steady, f0))
    bins = [dict(policy=label, edge=row["edge"], rep=rep, t=i * BIN, delay=bd[i], loss=bl[i]) for i in range(nb)]
    return row, bins


if __name__ == "__main__":
    nrep = int(sys.argv[1]) if len(sys.argv) > 1 else REP["failure"]
    for f in ("failure_raw.csv", "failure_bins.csv"):
        if os.path.exists(os.path.join(RES, f)):
            os.remove(os.path.join(RES, f))
    jobs = [(k, p, e, r) for e in EDGES for k, p in POLS for r in range(nrep)]
    print(f"failure: {len(jobs)} jobs", flush=True)
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (row, bins) in enumerate(ex.map(job, jobs), 1):
            append_rows(os.path.join(RES, "failure_raw.csv"), [row])
            append_rows(os.path.join(RES, "failure_bins.csv"), bins)
            if i % 20 == 0:
                print(f"  {i}/{len(jobs)}", flush=True)
