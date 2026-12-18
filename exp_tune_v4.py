"""exp_tune_v4.py - Tuning Q-Routing algorithmic variants (V0 to V4) on tuning seeds.

Stages:
  1. Base variants: V0, V1 (alpha 0.1, 0.2), V2 (decay), V3 (tau 0.002, 0.005, 0.01, 0.02)
  2. V4: Softmax with candidate tau values combined with the winning alpha from V1/V2.
  3. Drop penalty tuning: drop_penalty in {0.5, 1.0, 2.0} on the winning variant.
Disjoint tuning seeds:
  eval_seed = 100 + rep
  train_traffic_base = 20000
  train_rng_base = 6000
Tuning schedule (matches exp_hyperparams.py):
  15 episodes x 60s, eval duration = 100s.
"""
import copy
import csv
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
import numpy as np

import common
from common import RES, metric_row, S, append_rows
import topologies as T
from simulator import run
from qrouting_v4 import train_q_v4, eval_policy_v4

OUT_CSV = os.path.join(RES, "tune_v4.csv")
BEST_JSON = os.path.join(RES, "best_configs_v4.json")

T_EPIS = 15
T_DUR = 60.0
E_DUR = 100.0

BASE_CONFIGS = {
    # V0
    "V0": {"name": "V0", "variant": "V0", "alpha": 0.5, "alpha_decay": False, "softmax": False, "tau": 0.0, "drop_penalty": 1.0},
    # V1
    "V1_a0.1": {"name": "V1_a0.1", "variant": "V1", "alpha": 0.1, "alpha_decay": False, "softmax": False, "tau": 0.0, "drop_penalty": 1.0},
    "V1_a0.2": {"name": "V1_a0.2", "variant": "V1", "alpha": 0.2, "alpha_decay": False, "softmax": False, "tau": 0.0, "drop_penalty": 1.0},
    # V2
    "V2_decay": {"name": "V2_decay", "variant": "V2", "alpha": 0.5, "alpha_decay": True, "softmax": False, "tau": 0.0, "drop_penalty": 1.0},
    # V3
    "V3_t0.002": {"name": "V3_t0.002", "variant": "V3", "alpha": 0.5, "alpha_decay": False, "softmax": True, "tau": 0.002, "drop_penalty": 1.0},
    "V3_t0.005": {"name": "V3_t0.005", "variant": "V3", "alpha": 0.5, "alpha_decay": False, "softmax": True, "tau": 0.005, "drop_penalty": 1.0},
    "V3_t0.01": {"name": "V3_t0.01", "variant": "V3", "alpha": 0.5, "alpha_decay": False, "softmax": True, "tau": 0.01, "drop_penalty": 1.0},
    "V3_t0.02": {"name": "V3_t0.02", "variant": "V3", "alpha": 0.5, "alpha_decay": False, "softmax": True, "tau": 0.02, "drop_penalty": 1.0},
}


def get_topo(name):
    if name == "toy":
        return T.toy_topology
    if name == "abilene":
        return T.abilene_topology
    raise ValueError(name)


def run_job(args):
    topo_name, cfg, l, rep = args
    topo_fn = get_topo(topo_name)
    G = topo_fn()
    rate = l if topo_name == "toy" else T.normalized_load(G, l / 28.0)

    # Train on tuning seeds
    q = train_q_v4(topo_fn, rate, rep, cfg,
                   traffic_base=S["tune_train_traffic_base"],
                   rng_base=S["tune_train_rng_base"],
                   episodes=T_EPIS, ep_dur=T_DUR)

    # Eval on tuning seed (tune_eval_base = 100)
    seed = S["tune_eval_base"] + rep
    pol = eval_policy_v4(G, q.Q, "online", cfg, seed=seed)
    m = run(G, lambda _: pol, rate, duration=E_DUR, seed=seed)
    r = dict(topology=topo_name, config_name=cfg["name"], variant=cfg["variant"],
             alpha=cfg["alpha"], alpha_decay=cfg["alpha_decay"], softmax=cfg["softmax"],
             tau=cfg["tau"], drop_penalty=cfg["drop_penalty"],
             load=l, rep=rep, seed=seed, **metric_row(m))
    return r


def load_completed():
    completed = set()
    if os.path.exists(OUT_CSV):
        try:
            prev = pd.read_csv(OUT_CSV)
            for _, r in prev.iterrows():
                completed.add((r["topology"], r["config_name"], int(r["load"]), int(r["rep"])))
        except Exception:
            pass
    return completed


def execute_jobs(jobs):
    completed = load_completed()
    todo = [j for j in jobs if (j[0], j[1]["name"], j[2], j[3]) not in completed]
    if not todo:
        print("  All jobs in stage already complete.")
        return
    print(f"  Executing {len(todo)} jobs (skipped {len(jobs) - len(todo)} already done)...")
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, row in enumerate(ex.map(run_job, todo), 1):
            append_rows(OUT_CSV, [row])
            if i % 25 == 0 or i == len(todo):
                print(f"    Done {i}/{len(todo)}", flush=True)


def find_best_configs():
    df = pd.read_csv(OUT_CSV)
    topos = ["toy", "abilene"]
    best = {}

    for topo in topos:
        sub = df[df.topology == topo]
        perf = sub.groupby(["config_name", "variant"]).agg({"avg_delay": "mean", "loss": "mean"}).reset_index()

        def best_for_var(v):
            rows = perf[perf.variant == v].sort_values(["avg_delay", "loss"])
            return rows.iloc[0].to_dict() if not rows.empty else None

        v0 = best_for_var("V0")
        v1 = best_for_var("V1")
        v2 = best_for_var("V2")
        v3 = best_for_var("V3")
        v4 = best_for_var("V4")

        # Winner between V1 and V2
        alpha_winner = "V1" if v1["avg_delay"] <= v2["avg_delay"] else "V2"
        best[topo] = {
            "best_v0": v0,
            "best_v1": v1,
            "best_v2": v2,
            "best_v3": v3,
            "best_v4": v4,
            "best_alpha_variant": alpha_winner,
            "best_alpha_config": v1["config_name"] if alpha_winner == "V1" else v2["config_name"],
        }
        all_avail = [x for x in (v0, v1, v2, v3, v4) if x is not None]
        overall = sorted(all_avail, key=lambda x: (x["avg_delay"], x["loss"]))[0]
        best[topo]["overall_best"] = overall

    return best


if __name__ == "__main__":
    n_reps = 5
    loads = [12, 16, 20, 24]
    topos = ["toy", "abilene"]

    # STAGE 1: Base variants V0, V1, V2, V3
    print("=== Stage 1: Base Variants (V0, V1, V2, V3) ===")
    stage1_jobs = [
        (topo, cfg, l, rep)
        for topo in topos
        for cfg in BASE_CONFIGS.values()
        for l in loads
        for rep in range(n_reps)
    ]
    execute_jobs(stage1_jobs)

    # Determine best alpha setting from V1/V2 for each topology
    current_best = find_best_configs()
    print("Stage 1 Best alphas:", {t: current_best[t]["best_alpha_config"] for t in topos})

    # STAGE 2: V4 (Softmax + best alpha setting from V1/V2)
    print("=== Stage 2: Variant V4 (Softmax + Best Alpha) ===")
    stage2_jobs = []
    v4_cfgs = {}
    for topo in topos:
        winning_alpha_name = current_best[topo]["best_alpha_config"]
        base_a_cfg = BASE_CONFIGS[winning_alpha_name]
        for tau in [0.002, 0.005, 0.01, 0.02]:
            v4_name = f"V4_{topo}_t{tau}"
            v4_cfg = {
                "name": v4_name,
                "variant": "V4",
                "alpha": base_a_cfg["alpha"],
                "alpha_decay": base_a_cfg["alpha_decay"],
                "softmax": True,
                "tau": tau,
                "drop_penalty": 1.0,
            }
            v4_cfgs[v4_name] = v4_cfg
            for l in loads:
                for rep in range(n_reps):
                    stage2_jobs.append((topo, v4_cfg, l, rep))
    execute_jobs(stage2_jobs)

    # Determine overall best variant per topology
    mid_best = find_best_configs()
    print("Stage 2 Overall Best:", {t: mid_best[t]["overall_best"]["config_name"] for t in topos})

    # STAGE 3: Drop penalty tuning in {0.5, 2.0} for overall best variant
    print("=== Stage 3: Drop Penalty Tuning ===")
    stage3_jobs = []
    # Merge all configs for lookup
    all_known_cfgs = {**BASE_CONFIGS, **v4_cfgs}
    for topo in topos:
        ov_name = mid_best[topo]["overall_best"]["config_name"]
        parent_cfg = all_known_cfgs[ov_name]
        for dp in [0.5, 2.0]:
            dp_name = f"{ov_name}_dp{dp}"
            dp_cfg = copy.deepcopy(parent_cfg)
            dp_cfg["name"] = dp_name
            dp_cfg["drop_penalty"] = dp
            all_known_cfgs[dp_name] = dp_cfg
            for l in loads:
                for rep in range(n_reps):
                    stage3_jobs.append((topo, dp_cfg, l, rep))
    execute_jobs(stage3_jobs)

    # FINAL: Select and save winning configs per variant and topology
    df_final = pd.read_csv(OUT_CSV)
    final_best = {}
    for topo in topos:
        sub = df_final[df_final.topology == topo]
        perf = sub.groupby(["config_name", "variant", "drop_penalty"]).agg({"avg_delay": "mean", "loss": "mean"}).reset_index()

        def get_best(v):
            r = perf[perf.variant == v].sort_values(["avg_delay", "loss"])
            if r.empty:
                return None
            top_r = r.iloc[0].to_dict()
            full_c = copy.deepcopy(all_known_cfgs[top_r["config_name"]])
            full_c["tune_avg_delay"] = float(top_r["avg_delay"])
            full_c["tune_loss"] = float(top_r["loss"])
            return full_c

        v0_b = get_best("V0")
        v1_b = get_best("V1")
        v2_b = get_best("V2")
        v3_b = get_best("V3")
        v4_b = get_best("V4")

        # check if a dp variant beat the base overall
        all_tuned = [v0_b, v1_b, v2_b, v3_b, v4_b]
        # also check dp-tuned variants
        dp_candidates = perf[perf.config_name.str.contains("_dp")].sort_values(["avg_delay", "loss"])
        if not dp_candidates.empty:
            best_dp_row = dp_candidates.iloc[0].to_dict()
            best_dp_cfg = copy.deepcopy(all_known_cfgs[best_dp_row["config_name"]])
            best_dp_cfg["tune_avg_delay"] = float(best_dp_row["avg_delay"])
            best_dp_cfg["tune_loss"] = float(best_dp_row["loss"])
            all_tuned.append(best_dp_cfg)

        overall = sorted(all_tuned, key=lambda x: (x["tune_avg_delay"], x["tune_loss"]))[0]

        final_best[topo] = {
            "V0": v0_b,
            "V1": v1_b,
            "V2": v2_b,
            "V3": v3_b,
            "V4": v4_b,
            "overall_best": overall,
        }

    with open(BEST_JSON, "w") as f:
        json.dump(final_best, f, indent=2)
    print("Final best configs written to", BEST_JSON)
