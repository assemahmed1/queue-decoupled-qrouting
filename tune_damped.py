"""tune_damped.py - tune DampedDynamicDijkstraPolicy on tuning seeds only.

Runs a small grid of (interval, alpha_smooth) on the TUNING seeds to pick
the best variant, then prints the winner.  The winner is used in the main
experiments on official evaluation seeds.  No Q-Routing is involved here.
"""
import os, sys, itertools
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from common import *
from topologies import toy_topology

LOAD = 16
VARIANTS = [
    ("dyn-1s-a0.3",  1.0, 0.3),
    ("dyn-5s-a0.3",  5.0, 0.3),
    ("dyn-5s-a0.1",  5.0, 0.1),
    ("dyn-10s-a0.1", 10.0, 0.1),
    ("dyn-1s-a0.1",  1.0, 0.1),
    ("dyn-2s-a0.3",  2.0, 0.3),
    ("dyn-2s-a0.1",  2.0, 0.1),
    ("dyn-5s-a0.5",  5.0, 0.5),
]

N_TUNE = REP.get("hyper_tune", 3)


def job(args):
    name, interval, alpha, rep = args
    seed = S["tune_eval_base"] + rep
    G = toy_topology()
    pol = DampedDynamicDijkstraPolicy(G, interval=interval, alpha_smooth=alpha)
    m = run(G, lambda g: pol, LOAD, duration=EV["load_duration"], seed=seed)
    return dict(name=name, interval=interval, alpha=alpha, rep=rep,
                avg_delay=m["avg_delay"], loss=m["loss"])


if __name__ == "__main__":
    jobs = [(n, iv, a, r) for n, iv, a in VARIANTS for r in range(N_TUNE)]
    print(f"Tuning {len(VARIANTS)} damped variants x {N_TUNE} reps = {len(jobs)} jobs")
    results = []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for row in ex.map(job, jobs):
            results.append(row)

    # pick best by mean delay on tuning seeds
    by_name = {}
    for r in results:
        by_name.setdefault(r["name"], []).append(r["avg_delay"])
    print("\n--- Tuning results (delay in ms) ---")
    best_name, best_delay = None, float("inf")
    for name, delays in sorted(by_name.items()):
        m = np.mean(delays) * 1000
        s = np.std(delays, ddof=1) * 1000 if len(delays) > 1 else 0
        print(f"  {name:20s}: {m:.1f} ± {s:.1f} ms")
        if np.mean(delays) < best_delay:
            best_delay = np.mean(delays)
            best_name = name
    print(f"\nBest on tuning seeds: {best_name} ({best_delay*1000:.1f} ms)")
    # Save result
    with open(os.path.join(RES, "damped_tune_result.txt"), "w") as f:
        f.write(best_name + "\n")
    print(f"Saved to results/damped_tune_result.txt")
