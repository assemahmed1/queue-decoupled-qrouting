"""exp_convergence.py - learning curves over independent training replicates.

After EVERY training episode the snapshot is evaluated (a) ONLINE-greedy and (b) FROZEN-greedy
(eps = 0 in both) on the replicate's own evaluation seed. Dijkstra on the same trace is the reference.
Raw output: results/convergence_raw.csv  (one row per load x replicate x episode x mode)
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from common import *
from topologies import toy_topology

LOADS = EV["convergence_loads"]
EPIS = EV["convergence_episodes"]
DUR = EV["convergence_duration"]
OUT = os.path.join(RES, "convergence_raw.csv")


def job(args):
    lname, load, rep = args
    seed = S["eval_base"] + rep
    ref = eval_run(toy_topology, "dijkstra", load, DUR, seed)
    rows = []

    def cb(ep, q):
        for mode in ("online", "frozen"):
            m = eval_run(toy_topology, "q-" + mode, load, DUR, seed, q_table=q.Q)
            rows.append(dict(load_name=lname, load=load, rep=rep, episode=ep, mode=mode,
                             eps=round(q.eps, 5), avg_delay=m["avg_delay"], loss=m["loss"],
                             dijkstra_delay=ref["avg_delay"], dijkstra_loss=ref["loss"]))

    train_q(toy_topology, load, rep, episodes=EPIS, callback=cb)
    return rows


if __name__ == "__main__":
    nrep = int(sys.argv[1]) if len(sys.argv) > 1 else REP["convergence"]
    if os.path.exists(OUT):
        os.remove(OUT)
    jobs = [(n, l, r) for r in range(nrep) for n, l in LOADS.items()]
    print(f"convergence: {len(jobs)} jobs ({nrep} replicates x {len(LOADS)} loads x {EPIS} episodes)", flush=True)
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, rows in enumerate(ex.map(job, jobs), 1):
            append_rows(OUT, rows)
            print(f"  done {i}/{len(jobs)}: load={rows[0]['load']} rep={rows[0]['rep']}", flush=True)
