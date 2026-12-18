"""exp_scalability.py - 5 topologies x independent training replicates.
Policies: dijkstra, ecmp, q-frozen, q-online (same trace per replicate). Node/edge counts are read from
the graph objects. If SNDlib files are present in data/, 'Abilene' and 'GEANT' use the real topologies;
otherwise the repository approximations are used and labelled with '-like'.
Raw: results/scalability_raw.csv
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from common import *
import topologies as T

# Build suite: detect whether SNDlib files are present
SUITE = [("Toy-6", T.toy_topology), ("Abilene", T.abilene_topology), ("BA-15", T.ba15_topology),
         ("GEANT", T.geant_topology), ("BA-30", T.ba30_topology)]
POLS = ["dijkstra", "ecmp", "q-frozen", "q-online"]
OUT = os.path.join(RES, "scalability_raw.csv")


def job(args):
    ti, rep = args
    name, fn = SUITE[ti]
    G = fn()
    load = T.normalized_load(G, EV["target_util"])
    q = train_q(fn, load, rep)
    seed = S["eval_base"] + rep
    rows = []
    for p in POLS:
        m = eval_run(fn, p, load, EV["scalability_duration"], seed, q_table=q.Q)
        rows.append(dict(topology=name, nodes=G.number_of_nodes(), edges=G.number_of_edges(),
                         load=round(load, 4), rep=rep, seed=seed, policy=p, **metric_row(m)))
    return rows


if __name__ == "__main__":
    nrep = int(sys.argv[1]) if len(sys.argv) > 1 else REP["scalability"]
    if os.path.exists(OUT):
        os.remove(OUT)
    jobs = [(t, r) for r in range(nrep) for t in range(len(SUITE))]
    print(f"scalability: {len(jobs)} jobs", flush=True)
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, rows in enumerate(ex.map(job, jobs), 1):
            append_rows(OUT, rows)
            print(f"  {i}/{len(jobs)} {rows[0]['topology']} rep={rows[0]['rep']}", flush=True)
