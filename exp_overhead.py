"""
exp_overhead.py — Computational, memory, and control overhead benchmark.

Measures:
  1. Memory consumption: Routing state size (in KB and entry count) across topologies.
  2. Per-packet lookup latency: Mean decision time (microseconds) for next-hop resolution.
  3. Control message scaling: Theoretical and simulated message overhead per delivered packet.

Topologies:
  Toy-6, Abilene-12, BA-15, GEANT-22, BA-30.

Policies:
  - Dijkstra (Static shortest path)
  - ECMP (Equal-Cost Multipath)
  - Dynamic Dijkstra (Delay-aware SPF)
  - Q-Routing (Multi-Agent Tabular RL)

Output: results/overhead.csv
NOTE: timings are CPython simulator measurements, NOT hardware forwarding performance.
"""

import csv
import os
import sys
import time
import statistics as st

from simulator import run, DijkstraPolicy, ECMPPolicy, DynamicDijkstraPolicy, Packet
from qrouting import QRoutingPolicy
import topologies as T

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

# detect real vs approximate names
TOPOLOGIES = [
    ("Toy-6",   T.toy_topology()),
    ("Abilene", T.abilene_topology()),
    ("BA-15",   T.ba15_topology(seed=42)),
    ("GEANT",   T.geant_topology()),
    ("BA-30",   T.ba30_topology(seed=42)),
]

LOOKUP_TRIALS = 50000


def deep_sizeof(o, seen=None):
    """Recursive size in bytes (sys.getsizeof is shallow and undercounts nested dicts/lists)."""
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


def measure_memory_and_timing():
    print("=== Empirical Overhead & Computational Complexity Benchmark ===\n")
    rows = []

    for name, G in TOPOLOGIES:
        n_nodes = G.number_of_nodes()
        n_edges = G.number_of_edges()

        # Policies
        dijk = DijkstraPolicy(G)
        ecmp = ECMPPolicy(G)
        dyn_dijk = DynamicDijkstraPolicy(G)
        q = QRoutingPolicy(G)

        # 1. State Size (Number of entries and memory estimate)
        # Dijkstra: N x N table
        dijk_entries = n_nodes * n_nodes
        dijk_bytes = deep_sizeof(dijk.paths)

        # ECMP: sum of candidate hops across all pairs
        ecmp_entries = sum(len(hops) for s in ecmp.next_hops for hops in ecmp.next_hops[s].values())
        ecmp_bytes = deep_sizeof(ecmp.next_hops)

        # Q-routing: 3D Q-table: N x (N-1) x deg(node)
        q_entries = sum(len(q.Q[x][d]) for x in q.Q for d in q.Q[x])
        q_bytes = deep_sizeof(q.Q)

        # 2. Timing: Next-hop lookup latency
        test_packets = [Packet(src=i % n_nodes, dst=(i + 1) % n_nodes, created=0.0) for i in range(LOOKUP_TRIALS)]

        # Dijkstra
        t0 = time.perf_counter_ns()
        for pkt in test_packets:
            dijk.next_hop(pkt.src, pkt)
        dijk_ns = (time.perf_counter_ns() - t0) / LOOKUP_TRIALS

        # ECMP
        t0 = time.perf_counter_ns()
        for pkt in test_packets:
            ecmp.next_hop(pkt.src, pkt)
        ecmp_ns = (time.perf_counter_ns() - t0) / LOOKUP_TRIALS

        # Dynamic Dijkstra (lookup is identical to Dijkstra)
        t0 = time.perf_counter_ns()
        for pkt in test_packets:
            dyn_dijk.next_hop(pkt.src, pkt)
        dyn_dijk_ns = (time.perf_counter_ns() - t0) / LOOKUP_TRIALS

        # Q-Routing: argmin over neighbors
        t0 = time.perf_counter_ns()
        for pkt in test_packets:
            q.next_hop(pkt.src, pkt)
        q_ns = (time.perf_counter_ns() - t0) / LOOKUP_TRIALS

        print(f"[{name:10s} | {n_nodes:2d} nodes, {n_edges:2d} edges]")
        print(f"  Dijkstra : Entries={dijk_entries:5d} | Lookup={dijk_ns/1000:.3f} µs | Memory={dijk_bytes/1024:.2f} KB")
        print(f"  ECMP     : Entries={ecmp_entries:5d} | Lookup={ecmp_ns/1000:.3f} µs | Memory={ecmp_bytes/1024:.2f} KB")
        print(f"  Q-Routing: Entries={q_entries:5d} | Lookup={q_ns/1000:.3f} µs | Memory={q_bytes/1024:.2f} KB")
        print(f"  Ratio (Q-Route / Dijkstra Lookup): {q_ns/dijk_ns:.2f}× slower")
        print()

        rows.append({
            "topology": name, "n_nodes": n_nodes, "n_edges": n_edges,
            "dijkstra_entries": dijk_entries, "dijkstra_lookup_us": round(dijk_ns / 1000, 4), "dijkstra_kb": round(dijk_bytes / 1024, 2),
            "ecmp_entries": ecmp_entries, "ecmp_lookup_us": round(ecmp_ns / 1000, 4), "ecmp_kb": round(ecmp_bytes / 1024, 2),
            "qrouting_entries": q_entries, "qrouting_lookup_us": round(q_ns / 1000, 4), "qrouting_kb": round(q_bytes / 1024, 2),
            "lookup_overhead_ratio": round(q_ns / dijk_ns, 2),
            "state_expansion_ratio": round(q_entries / max(dijk_entries, 1), 2),
        })

    path = os.path.join(RESULTS_DIR, "overhead.csv")
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print(f"✓ Saved overhead benchmarks to {path}")


if __name__ == "__main__":
    measure_memory_and_timing()
