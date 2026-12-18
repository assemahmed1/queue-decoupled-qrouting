"""exp_load.py - load sweep over independent training replicates.

For every (load, replicate): train a fresh Q-table, then evaluate on the replicate's evaluation seed:
  dijkstra | ecmp | dyn-dijkstra (queue-aware, 2 s) | dyn-1s-a0.1 (damped, 1 s, a=0.1) | q-online | q-frozen
All policies see the identical traffic trace.
Supports topologies: "toy" (default -> results/load_raw.csv), "abilene" (-> results/load_abilene_raw.csv),
"geant" (-> results/load_geant_raw.csv).
For non-toy topologies, loads 8..32 are mapped to normalized Poisson rates via normalized_load(G, load/28.0).
Q-tables at load 16 for Toy are saved for the failure experiment.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
import pandas as pd

from common import *
import topologies as T

POLS = ["dijkstra", "ecmp", "dyn-dijkstra", "dyn-1s-a0.1", "q-online", "q-frozen"]


def get_topo(name):
    if name == "toy":
        return T.toy_topology
    if name == "abilene":
        return T.abilene_topology
    if name == "geant":
        return T.geant_topology
    raise ValueError(f"Unknown topology {name}")


def job(args):
    topo_name, l, rep = args
    topo_fn = get_topo(topo_name)
    if topo_name == "toy":
        rate = l
    else:
        G = topo_fn()
        rate = T.normalized_load(G, l / 28.0)

    q = train_q(topo_fn, rate, rep)
    if topo_name == "toy" and l == 16:
        save_q(f"toy_load16_rep{rep}", q.Q)
    seed = S["eval_base"] + rep
    rows = []
    for p in POLS:
        m = eval_run(topo_fn, p, rate, EV["load_duration"], seed, q_table=q.Q)
        r = dict(load=l, rep=rep, seed=seed, policy=p, **metric_row(m))
        if topo_name != "toy":
            r["topology"] = topo_name
            r["rate"] = round(rate, 4)
        rows.append(r)
    return rows


if __name__ == "__main__":
    topo = sys.argv[2] if len(sys.argv) > 2 else "toy"
    if topo == "toy":
        default_nrep = REP["load"]
        out_file = os.path.join(RES, "load_raw.csv")
        loads = EV["loads"]
    elif topo == "abilene":
        default_nrep = REP.get("load_real_abilene", REP.get("load_real", 20))
        out_file = os.path.join(RES, "load_abilene_raw.csv")
        loads = EV.get("load_real_loads", [8, 12, 16, 20, 24, 28, 32])
    elif topo == "geant":
        default_nrep = REP.get("load_real_geant", 10)
        out_file = os.path.join(RES, "load_geant_raw.csv")
        loads = EV.get("load_real_loads", [8, 12, 16, 20, 24, 28, 32])
    else:
        default_nrep = REP.get("load_real", 20)
        out_file = os.path.join(RES, f"load_{topo}_raw.csv")
        loads = EV.get("load_real_loads", [8, 12, 16, 20, 24, 28, 32])

    nrep = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else default_nrep

    completed_pairs = set()
    if os.path.exists(out_file):
        try:
            df_exist = pd.read_csv(out_file)
            counts = df_exist.groupby(["load", "rep"]).size()
            for (l, r), cnt in counts.items():
                if cnt == len(POLS):
                    completed_pairs.add((int(l), int(r)))
        except Exception as e:
            print(f"Warning reading existing {out_file}: {e}", flush=True)

    all_jobs = [(topo, l, r) for r in range(nrep) for l in loads]
    jobs = [(topo, l, r) for (topo, l, r) in all_jobs if (l, r) not in completed_pairs]
    print(f"load sweep [{topo}]: {len(jobs)} remaining of {len(all_jobs)} jobs ({len(completed_pairs)} already completed)", flush=True)

    if jobs:
        with ProcessPoolExecutor(max_workers=8) as ex:
            for i, rows in enumerate(ex.map(job, jobs), 1):
                append_rows(out_file, rows)
                print(f"  {i}/{len(jobs)} [{topo}] load={rows[0]['load']} rep={rows[0]['rep']}", flush=True)

    if os.path.exists(out_file):
        df_final = pd.read_csv(out_file)
        dup = df_final.duplicated(subset=["load", "rep", "policy"]).sum()
        if dup > 0:
            print(f"Warning: {dup} duplicate rows found in {out_file}! Dropping duplicates...", flush=True)
            df_final = df_final.drop_duplicates(subset=["load", "rep", "policy"], keep="first")
            df_final.to_csv(out_file, index=False)
        print(f"Verified {out_file}: total rows = {len(df_final)} (duplicates = {dup})", flush=True)
