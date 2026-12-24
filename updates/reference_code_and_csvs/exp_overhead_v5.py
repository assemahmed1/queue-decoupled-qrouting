#!/usr/bin/env python3
"""exp_overhead_v5.py - Measure memory and per-packet lookup latency for Dijkstra, ECMP, V0-V4, and V5/V6.
Writes to results/overhead_v5.csv without modifying results/overhead.csv.
"""
import csv
import os
import sys
import time
import simpy

from simulator import DijkstraPolicy, ECMPPolicy, Network, Packet
from qrouting import QRoutingPolicy
from exp_qrouting_v5 import QRoutingV5Policy
import topologies as T

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
OUT = os.path.join(RES, "overhead_v5.csv")

TOPOLOGIES = [
    ("Toy-6",   T.toy_topology()),
    ("Abilene", T.abilene_topology()),
    ("BA-15",   T.ba15_topology(seed=42)),
    ("GEANT",   T.geant_topology()),
    ("BA-30",   T.ba30_topology(seed=42)),
]

TRIALS = 50000


def deep_sizeof(o, seen=None):
    seen = set() if seen is None else seen
    if id(o) in seen:
        return 0
    seen.add(id(o))
    sz = sys.getsizeof(o)
    if isinstance(o, dict):
        sz += sum(deep_sizeof(k, seen) + deep_sizeof(v, seen) for k, v in o.items())
    elif isinstance(o, (list, tuple, set)):
        sz += sum(deep_sizeof(i, seen) for i in o)
    return sz


def main():
    rows = []
    for name, G in TOPOLOGIES:
        n_nodes = G.number_of_nodes()
        n_edges = G.number_of_edges()

        dijk = DijkstraPolicy(G)
        ecmp = ECMPPolicy(G)
        q0 = QRoutingPolicy(G)
        q5 = QRoutingV5Policy(G, variant="V5", tau=0.001)
        q6 = QRoutingV5Policy(G, variant="V6", tau=0.001, surprise_adapt=True)

        # Attach network to q5/q6 so local_q_wait executes identically to simulation
        env = simpy.Environment()
        net = Network(env, G.copy(), q5)
        q5.attach_network(net)
        q5.train = False
        q6.attach_network(net)
        q6.train = False
        q0.train = False

        dijk_kb = deep_sizeof(dijk.paths) / 1024.0
        ecmp_kb = deep_sizeof(ecmp.next_hops) / 1024.0
        q0_kb = deep_sizeof(q0.Q) / 1024.0
        q5_kb = (deep_sizeof(q5.Q) + deep_sizeof(q5.visits)) / 1024.0

        pkts = [Packet(src=i % n_nodes, dst=(i + 1) % n_nodes, created=0.0) for i in range(TRIALS)]

        def bench(pol):
            t0 = time.perf_counter_ns()
            for p in pkts:
                pol.next_hop(p.src, p)
            return ((time.perf_counter_ns() - t0) / TRIALS) / 1000.0

        dijk_us = bench(dijk)
        ecmp_us = bench(ecmp)
        q0_us = bench(q0)
        q5_us = bench(q5)
        q6_us = bench(q6)

        rows.append(dict(
            topology=name, n_nodes=n_nodes, n_edges=n_edges,
            dijkstra_kb=round(dijk_kb, 2), ecmp_kb=round(ecmp_kb, 2),
            q_v0_v4_kb=round(q0_kb, 2), q_v5_v6_kb=round(q5_kb, 2),
            dijkstra_us=round(dijk_us, 4), ecmp_us=round(ecmp_us, 4),
            q_v0_v4_us=round(q0_us, 4), q_v5_us=round(q5_us, 4), q_v6_us=round(q6_us, 4),
        ))
        print(f"{name:8s}: Dijk={dijk_us:.3f}us ({dijk_kb:.1f}KB) | ECMP={ecmp_us:.3f}us ({ecmp_kb:.1f}KB) | V0={q0_us:.3f}us ({q0_kb:.1f}KB) | V5={q5_us:.3f}us ({q5_kb:.1f}KB)")

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("✓ Saved", OUT)


if __name__ == "__main__":
    main()
