"""exp_hyperparams.py - (alpha, eps0) grid at load 16 with proper tuning/test separation.
Stage 1 (tuning): every cell = REP['hyper_tune'] independent replicates (tuning train seeds, tuning eval seeds).
Stage 2 (test): the cell with lowest tuning delay AND the default config (alpha=0.5, eps0=0.4) are re-trained
on REP['hyper_test'] fresh replicates and evaluated on the official evaluation seeds.
Raw: results/hyper_tune_raw.csv, results/hyper_test_raw.csv
"""
import itertools
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from common import *
from topologies import toy_topology

LOAD = 16
ALPHAS = [0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9]
EPS0S = [0.05, 0.1, 0.2, 0.3, 0.5]
T_EPIS, T_DUR, E_DUR = 15, 60.0, 100.0
TUNE, TEST = os.path.join(RES, "hyper_tune_raw.csv"), os.path.join(RES, "hyper_test_raw.csv")


def job(args):
    stage, alpha, eps0, rep = args
    if stage == "tune":
        tb, rb, seed = S["tune_train_traffic_base"], S["tune_train_rng_base"], S["tune_eval_base"] + rep
        q = train_q(toy_topology, LOAD, rep, alpha=alpha, eps0=eps0, episodes=T_EPIS, ep_dur=T_DUR,
                    traffic_base=tb, rng_base=rb)
    else:
        seed = S["eval_base"] + rep
        q = train_q(toy_topology, LOAD, rep, alpha=alpha, eps0=eps0, episodes=T_EPIS, ep_dur=T_DUR)
    G = toy_topology()
    pol = q_eval_policy(G, q.Q, "online", alpha=alpha)
    m = run(G, lambda _: pol, LOAD, duration=E_DUR, seed=seed)
    return dict(stage=stage, alpha=alpha, eps0=eps0, rep=rep, avg_delay=m["avg_delay"], loss=m["loss"])


if __name__ == "__main__":
    for f in (TUNE, TEST):
        if os.path.exists(f):
            os.remove(f)
    with ProcessPoolExecutor(max_workers=8) as ex:
        jobs = [("tune", a, e, r) for r in range(REP["hyper_tune"]) for a, e in itertools.product(ALPHAS, EPS0S)]
        print(f"tuning: {len(jobs)} jobs", flush=True)
        rows = []
        for i, row in enumerate(ex.map(job, jobs), 1):
            rows.append(row)
            append_rows(TUNE, [row])
            if i % 10 == 0:
                print(f"  {i}/{len(jobs)}", flush=True)
        cell = {}
        for r in rows:
            cell.setdefault((r["alpha"], r["eps0"]), []).append(r["avg_delay"])
        best = min(cell, key=lambda k: sum(cell[k]) / len(cell[k]))
        print("best on tuning seeds:", best, flush=True)
        cfgs = [("best_tuned",) + best, ("default", TR["alpha"], TR["eps0"])]
        jobs = [("test", a, e, r) for _, a, e in cfgs for r in range(REP["hyper_test"])]
        for i, row in enumerate(ex.map(job, jobs), 1):
            row["config"] = "best_tuned" if (row["alpha"], row["eps0"]) == best else "default"
            append_rows(TEST, [row])
        print("done", flush=True)
