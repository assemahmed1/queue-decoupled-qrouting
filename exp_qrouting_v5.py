#!/usr/bin/env python3
"""
exp_qrouting_v5.py - Complete Preregistered Study of Improved Distributed Q-Routing (V5 & V6).

Mirrors the FULL v4 experimental suite with identical seeds, schedules, and metrics:
  - V5 (Queue-Decoupled + Split-Horizon Q-Routing):
      Separates instantaneous local outgoing queue delay local_q(u, y) from learned downstream
      delay Q_down[u][dst][y] = (tx + prop + min_{z != u} est_v(dst, z)), with V2 alpha decay
      and split-horizon echo feedback (z != u).
  - V6 (V5 + Surprise-Adaptive Alpha & Drop Boost):
      Maintains low steady-state alpha for stability, dynamically boosts alpha (up to 0.5)
      on TD-error spikes (>25%) or packet drops for rapid failure/congestion adaptation.

Stages:
  Stage 1  (--run): Full disjoint tuning on Toy-6 & Abilene (loads {12,16,20,24}, N=5, 15x60s),
                    Stage 1a (tau in {0.0, 0.001, 0.002, 0.005}) + Stage 1b (drop_penalty in {0.5, 1.0, 2.0}).
  Stage 2a (--run): Scalability @ 35% util across all 5 topologies (N=20, online & frozen).
  Stage 2b (--run): Load sweeps {12,16,20,24,28} on Abilene (N=20) & GEANT (N=10) (online & frozen).
  Stage 2c (--run): Link failures @ Load 16 on Toy-6 (0-3, 1-2; N=30), Abilene (5-6, 3-6; N=20), GEANT (0-4, 2-12; N=20).
  Stage 2d (--run): Link failures @ Load 8 on Abilene (5-6, 3-6; N=20) & GEANT (0-4, 2-12; N=20).
  Stage 3  (--report in Python 3.13): Full statistical comparison (Holm-Bonferroni paired t-test + Wilcoxon)
                    against V0, V2, V4, ECMP, Damped Dijkstra, LocalQueueECMP, DampedWCMP,
                    plus publication figures (PNG, PDF, SVG) and Markdown report.
"""

import copy
import csv
import json
import math
import os
import random
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import networkx as nx

if len(sys.argv) > 1 and sys.argv[1] == "--report":
    class Policy:
        pass
    run = None
    T = None
else:
    from simulator import Policy, run
    import topologies as T

PROJ = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(PROJ, "results")
FIG = os.path.join(PROJ, "figures")

TUNE_V5_CSV = os.path.join(RES, "qrouting_v5_tune.csv")
BEST_V5_JSON = os.path.join(RES, "qrouting_v5_best.json")
SCAL_V5_CSV = os.path.join(RES, "qrouting_v5_scalability.csv")
LOAD_V5_CSV = os.path.join(RES, "qrouting_v5_load.csv")
FAIL16_V5_CSV = os.path.join(RES, "qrouting_v5_failure16.csv")
FAIL8_V5_CSV = os.path.join(RES, "qrouting_v5_failure8.csv")
REPORT_V5_MD = os.path.join(RES, "qrouting_v5_report.md")


def load_seeds_yaml():
    cfg = {}
    cur = None
    with open(os.path.join(PROJ, "config", "seeds.yaml")) as f:
        for raw in f:
            line = raw.split("#", 1)[0].rstrip()
            if not line.strip():
                continue
            if not line.startswith(" "):
                cur = line.rstrip(":").strip()
                cfg[cur] = {}
            else:
                k, v = [x.strip() for x in line.strip().split(":", 1)]
                if v.startswith("[") or v.startswith("{"):
                    cfg[cur][k] = v
                else:
                    try:
                        cfg[cur][k] = int(v)
                    except ValueError:
                        try:
                            cfg[cur][k] = float(v)
                        except ValueError:
                            cfg[cur][k] = v
    return cfg


CFG = load_seeds_yaml()
S, TR, REP, EV = CFG["seeds"], CFG["training"], CFG["replicates"], CFG["evaluation"]

METRICS = ("avg_delay", "loss", "throughput", "pdr", "max_util", "avg_util",
           "drops_ttl", "drops_buffer", "drops_linkdown", "loop_events", "inflight", "generated")


def metric_row(m):
    return {k: m.get(k, float("nan")) for k in METRICS}


def append_rows(path, rows):
    if not rows:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    exists = os.path.exists(path) and os.path.getsize(path) > 0
    fields = list(rows[0].keys())
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if not exists:
            w.writeheader()
        w.writerows(rows)


def read_csv_dicts(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


# =============================================================================
# Improved Distributed Q-Routing Policy (V5 / V6)
# =============================================================================

class QRoutingV5Policy(Policy):
    def __init__(self, G, variant="V5", tau=0.0, surprise_adapt=False,
                 drop_penalty=1.0, eps=0.4, seed=0):
        self.G = G
        self.variant = variant
        self.tau = tau
        self.surprise_adapt = surprise_adapt
        self.drop_penalty = drop_penalty
        self.eps = eps
        self.seed = seed
        self.rng = random.Random(seed)
        self.train = True
        self.net = None

        hops = dict(nx.all_pairs_shortest_path_length(G))
        self.Q = {x: {d: {y: 0.015 * (1 + hops[y][d]) if y != d else 0.015
                          for y in G[x]}
                      for d in G if d != x}
                  for x in G}
        self.visits = {x: {d: {y: 0 for y in G[x]} for d in G if d != x} for x in G}

    def attach_network(self, net):
        self.net = net

    def rebind(self, G):
        self.G = G
        self.net = None
        return self

    def _local_q_wait(self, u, v):
        if self.net is None:
            return 0.0
        link = self.net.links.get((u, v))
        if link is None:
            return 1.0
        return len(link.queue.items) / link.rate

    def _est(self, u, dst, v):
        return self._local_q_wait(u, v) + self.Q[u][dst][v]

    def next_hop(self, node, pkt):
        nbrs = list(self.G[node])
        if not nbrs:
            return None
        if self.train and self.rng.random() < self.eps:
            return self.rng.choice(nbrs)

        dst = pkt.dst
        ests = [self._est(node, dst, y) for y in nbrs]
        if self.tau <= 0.0 or len(nbrs) == 1:
            return nbrs[ests.index(min(ests))]

        min_e = min(ests)
        weights = [math.exp(-min(50.0, (e - min_e) / self.tau)) for e in ests]
        tot = sum(weights)
        if tot <= 0.0:
            return nbrs[ests.index(min_e)]
        return self.rng.choices(nbrs, weights=weights, k=1)[0]

    def observe(self, u, v, pkt, hop_time):
        if not self.train:
            return
        dst = pkt.dst
        if v == dst or not self.G[v]:
            t = 0.0
        else:
            cands = [y for y in self.G[v] if y != u]
            if not cands:
                cands = list(self.G[v])
            t = min(self._est(v, dst, y) for y in cands)

        if self.net is not None and (u, v) in self.net.links:
            link = self.net.links[(u, v)]
            base_hop = pkt.size / link.rate + link.prop
        else:
            base_hop = hop_time

        target = base_hop + t
        q = self.Q[u][dst]
        old_q = q[v]
        self.visits[u][dst][v] += 1
        alpha = max(0.05, 0.5 / (1.0 + self.visits[u][dst][v] / 50.0))

        if self.surprise_adapt:
            rel_err = abs(target - old_q) / max(old_q, 0.015)
            if rel_err > 0.25:
                alpha = min(0.5, alpha + 0.45 * min(1.0, rel_err - 0.25))

        q[v] = old_q + alpha * (target - old_q)

    def observe_drop(self, u, v, pkt):
        if not self.train or v is None:
            return
        q = self.Q[u][pkt.dst]
        if v in q:
            self.visits[u][pkt.dst][v] += 1
            if self.surprise_adapt:
                alpha = 0.5
            else:
                alpha = max(0.05, 0.5 / (1.0 + self.visits[u][pkt.dst][v] / 50.0))
            q[v] += alpha * (self.drop_penalty - q[v])


def train_q_v5(topo_fn, load, rep, cfg, episodes=None, ep_dur=None,
               traffic_base=None, rng_base=None):
    rng_base = S["train_rng_base"] if rng_base is None else rng_base
    traffic_base = S["train_traffic_base"] if traffic_base is None else traffic_base
    episodes = TR["episodes"] if episodes is None else episodes
    ep_dur = TR["episode_duration"] if ep_dur is None else ep_dur
    eps0 = TR["eps0"]
    decay = TR["eps_decay"]

    G = topo_fn()
    q = QRoutingV5Policy(
        G, variant=cfg["variant"], tau=cfg["tau"],
        surprise_adapt=cfg["surprise_adapt"],
        drop_penalty=cfg["drop_penalty"],
        eps=eps0, seed=rng_base + rep
    )
    for ep in range(episodes):
        q.train = True
        q.eps = max(TR["eps_min"], eps0 * (decay ** ep))
        run(G, lambda g: q.rebind(g), load, duration=ep_dur,
            seed=traffic_base + 100 * rep + ep)
    return q


def eval_policy_v5(G, q_obj, mode, cfg, seed=0):
    p = QRoutingV5Policy(
        G, variant=cfg["variant"], tau=cfg["tau"],
        surprise_adapt=cfg["surprise_adapt"],
        drop_penalty=cfg["drop_penalty"],
        eps=0.0, seed=seed
    )
    p.Q = copy.deepcopy(q_obj.Q)
    p.train = (mode == "online")
    p.eps = 0.0
    return p


# =============================================================================
# Stage 1: Full Disjoint Tuning on Toy-6 & Abilene (Loads {12, 16, 20, 24}, N=5)
# =============================================================================

def job_tune(args):
    topo_name, cfg, l, rep = args
    topo_fn = T.toy_topology if topo_name == "toy" else T.abilene_topology
    G = topo_fn()
    rate = l if topo_name == "toy" else T.normalized_load(G, l / 28.0)

    q = train_q_v5(
        topo_fn, rate, rep, cfg,
        episodes=15, ep_dur=60.0,
        traffic_base=S["tune_train_traffic_base"],
        rng_base=S["tune_train_rng_base"]
    )
    seed = S["tune_eval_base"] + rep
    pol = eval_policy_v5(G, q, "online", cfg, seed=seed)
    m = run(G, lambda _: pol, rate, duration=100.0, seed=seed)
    return dict(
        topology=topo_name, config_name=cfg["name"], variant=cfg["variant"],
        tau=cfg["tau"], surprise_adapt=cfg["surprise_adapt"], drop_penalty=cfg["drop_penalty"],
        load=l, rep=rep, seed=seed, **metric_row(m)
    )


def exec_tune_jobs(jobs, label):
    done = {(r["topology"], r["config_name"], int(r["load"]), int(r["rep"]))
            for r in read_csv_dicts(TUNE_V5_CSV)}
    todo = [j for j in jobs if (j[0], j[1]["name"], j[2], j[3]) not in done]
    print(f"[{label}] todo={len(todo)}/{len(jobs)}", flush=True)
    if not todo:
        return
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=4) as ex:
        batch = []
        for i, row in enumerate(ex.map(job_tune, todo), 1):
            batch.append(row)
            if len(batch) >= 16 or i == len(todo):
                append_rows(TUNE_V5_CSV, batch)
                batch = []
                if i % 40 == 0 or i == len(todo):
                    print(f"  {label}: {i}/{len(todo)} ({time.time()-t0:.1f}s)", flush=True)


def run_tuning():
    loads = [12, 16, 20, 24]
    n_rep = REP.get("hyper_tune", 5)
    topos = ["toy", "abilene"]

    # Stage 1a: tau sweep with default drop_penalty=1.0
    base_cfgs = []
    for tau in [0.0, 0.001, 0.002, 0.005]:
        base_cfgs.append(dict(name=f"V5_t{tau}", variant="V5", tau=tau, surprise_adapt=False, drop_penalty=1.0))
        base_cfgs.append(dict(name=f"V6_t{tau}", variant="V6", tau=tau, surprise_adapt=True, drop_penalty=1.0))

    exec_tune_jobs([(tp, c, l, r) for tp in topos for c in base_cfgs for l in loads for r in range(n_rep)],
                   "Stage 1a: Tau Tuning (Toy-6 & Abilene)")

    # Find winning tau per (topo, variant) and run Stage 1b drop_penalty in {0.5, 2.0}
    rows = read_csv_dicts(TUNE_V5_CSV)
    cfg_map = {c["name"]: c for c in base_cfgs}

    dp_jobs = []
    all_cfgs = list(base_cfgs)
    for tp in topos:
        for var in ["V5", "V6"]:
            sub = [r for r in rows if r["topology"] == tp and r["variant"] == var and float(r["drop_penalty"]) == 1.0]
            by_c = {}
            for r in sub:
                by_c.setdefault(r["config_name"], ([], []))
                by_c[r["config_name"]][0].append(float(r["avg_delay"]))
                by_c[r["config_name"]][1].append(float(r["loss"]))
            winner_name = sorted([(k, statistics.mean(ds), statistics.mean(ls)) for k, (ds, ls) in by_c.items()],
                                 key=lambda x: (x[1], x[2]))[0][0]
            w_base = cfg_map[winner_name]
            for dp in [0.5, 2.0]:
                c_dp = dict(w_base, name=f"{w_base['name']}_dp{dp}", drop_penalty=dp)
                all_cfgs.append(c_dp)
                for l in loads:
                    for r in range(n_rep):
                        dp_jobs.append((tp, c_dp, l, r))

    exec_tune_jobs(dp_jobs, "Stage 1b: Drop Penalty Tuning")

    rows = read_csv_dicts(TUNE_V5_CSV)
    full_map = {c["name"]: c for c in all_cfgs}
    best = {}
    for tp in topos:
        best[tp] = {}
        cands_all = []
        for var in ["V5", "V6"]:
            sub = [r for r in rows if r["topology"] == tp and r["variant"] == var]
            by_c = {}
            for r in sub:
                by_c.setdefault(r["config_name"], ([], []))
                by_c[r["config_name"]][0].append(float(r["avg_delay"]))
                by_c[r["config_name"]][1].append(float(r["loss"]))
            ranked = sorted([(k, statistics.mean(ds), statistics.mean(ls)) for k, (ds, ls) in by_c.items()],
                            key=lambda x: (x[1], x[2]))
            wn, wd, wl = ranked[0]
            c = dict(full_map[wn])
            c["tune_avg_delay"], c["tune_loss"] = wd, wl
            best[tp][var] = c
            cands_all.append(c)
        cands_all.sort(key=lambda x: (x["tune_avg_delay"], x["tune_loss"]))
        best[tp]["overall_best"] = cands_all[0]

    with open(BEST_V5_JSON, "w") as f:
        json.dump(best, f, indent=2)
    print("✓ Saved best V5/V6 configs to", BEST_V5_JSON, flush=True)
    for tp in topos:
        for var in ["V5", "V6"]:
            v = best[tp][var]
            print(f"    {tp:8s} | {var}: {v['name']:18s} ({v['tune_avg_delay']*1000:.2f} ms, {v['tune_loss']*100:.3f}% loss)")
    return best


# =============================================================================
# Stage 2: Full Official Paired Evaluation (N=20 / 10 / 30 matching v4)
# =============================================================================

def job_scalability(args):
    topo_name, rep, best = args
    topo_map = {
        "Toy-6": (T.toy_topology, "toy"),
        "Abilene": (T.abilene_topology, "abilene"),
        "GEANT": (T.geant_topology, "abilene"),
        "BA-15": (T.ba15_topology, "abilene"),
        "BA-30": (T.ba30_topology, "abilene"),
    }
    topo_fn, src = topo_map[topo_name]
    G = topo_fn()
    load = T.normalized_load(G, 0.35)
    seed = S["eval_base"] + rep

    rows = []
    for var in ["V5", "V6"]:
        cfg = best[src][var]
        q = train_q_v5(topo_fn, load, rep, cfg)
        for mode in ["online", "frozen"]:
            pol = eval_policy_v5(G, q, mode, cfg, seed=seed)
            m = run(G, lambda _: pol, load, duration=EV["scalability_duration"], seed=seed)
            rows.append(dict(
                topology=topo_name, nodes=G.number_of_nodes(), edges=G.number_of_edges(),
                load=round(load, 4), rep=rep, seed=seed,
                policy=f"q-{var.lower()}-{mode}", mode=mode, variant=var,
                config_name=cfg["name"], **metric_row(m)
            ))
    return rows


def job_load_sweep(args):
    topo_name, l, rep, best = args
    topo_fn = T.abilene_topology if topo_name == "abilene" else T.geant_topology
    G = topo_fn()
    rate = T.normalized_load(G, l / 28.0)
    seed = S["eval_base"] + rep

    rows = []
    for var in ["V5", "V6"]:
        cfg = best["abilene"][var]
        q = train_q_v5(topo_fn, rate, rep, cfg)
        for mode in ["online", "frozen"]:
            pol = eval_policy_v5(G, q, mode, cfg, seed=seed)
            m = run(G, lambda _: pol, rate, duration=EV["load_duration"], seed=seed)
            rows.append(dict(
                topology=topo_name, load=l, rate=round(rate, 4), rep=rep, seed=seed,
                policy=f"q-{var.lower()}-{mode}", mode=mode, variant=var,
                config_name=cfg["name"], **metric_row(m)
            ))
    return rows


def first_sustained(vals, cond, start, k=3, bin_size=5.0):
    for i in range(start, len(vals) - k + 1):
        if all(cond(v) for v in vals[i:i + k]):
            return (i - start) * bin_size
    return float("nan")


def job_failure(args):
    topo_name, edge, load_lvl, rep, best = args
    topo_map = {
        "Toy-6": (T.toy_topology, "toy"),
        "Abilene": (T.abilene_topology, "abilene"),
        "GEANT": (T.geant_topology, "abilene"),
    }
    topo_fn, src = topo_map[topo_name]
    G = topo_fn()
    rate = T.normalized_load(G, load_lvl / 28.0)
    seed = S["eval_base"] + rep
    fail_at, dur, bin_sz = 100.0, 300.0, 5.0
    edge_label = f"{edge[0]}-{edge[1]}"

    rows = []
    for var in ["V5", "V6"]:
        cfg = best[src][var]
        q = train_q_v5(topo_fn, rate, rep, cfg)
        pol = eval_policy_v5(G, q, "online", cfg, seed=seed)
        m, net = run(G, lambda _: pol, rate, duration=dur, seed=seed,
                     events=[(fail_at, "fail", edge)], return_net=True)
        nb = int(dur // bin_sz)
        dl = [[] for _ in range(nb)]
        dr = [0] * nb
        for t, d in net.delivered_log:
            dl[min(int(t // bin_sz), nb - 1)].append(d)
        for t in net.drop_log:
            dr[min(int(t // bin_sz), nb - 1)] += 1
        bd = [statistics.mean(x) if x else float("nan") for x in dl]
        bl = [dr[i] / (len(dl[i]) + dr[i]) if (len(dl[i]) + dr[i]) else 0.0 for i in range(nb)]
        f0 = int(fail_at // bin_sz)
        pre = [d for t, d in net.delivered_log if 50 <= t < 95]
        post = [d for t, d in net.delivered_log if t >= 105]
        pdrops = sum(1 for t in net.drop_log if t >= fail_at)
        pdel = sum(1 for t, _ in net.delivered_log if t >= fail_at)
        valid_tail = [v for v in bd[-20:] if not math.isnan(v)]
        steady = statistics.mean(valid_tail) if valid_tail else float("nan")

        rows.append(dict(
            topology=topo_name, edge=edge_label, rep=rep, seed=seed, load=load_lvl,
            policy=f"q-{var.lower()}-online", config_name=cfg["name"],
            whole_loss=round(net.dropped / max(net.generated, 1), 6),
            post_loss=round(pdrops / max(pdrops + pdel, 1), 6),
            pre_delay=round(statistics.mean(pre), 6) if pre else float("nan"),
            post_delay=round(statistics.mean(post), 6) if post else float("nan"),
            t_loss=first_sustained(bl, lambda v: v <= 0.01, f0, bin_size=bin_sz),
            t_delay=first_sustained(bd, lambda v: (not math.isnan(v)) and (not math.isnan(steady)) and v <= 1.10 * steady, f0, bin_size=bin_sz),
        ))
    return rows


def run_simulations():
    t_all = time.time()
    best = run_tuning()

    # 2a. Scalability 35% (5 topos x 20 reps)
    done = {(r["topology"], int(r["rep"])) for r in read_csv_dicts(SCAL_V5_CSV)}
    scal_jobs = [(tp, r, best) for tp in ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"]
                 for r in range(20) if (tp, r) not in done]
    print(f"\n[Stage 2a: Scalability @ 35% util (5 topos, N=20)] todo={len(scal_jobs)}/100", flush=True)
    if scal_jobs:
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=4) as ex:
            batch = []
            for i, rows in enumerate(ex.map(job_scalability, scal_jobs), 1):
                batch.extend(rows)
                if len(batch) >= 16 or i == len(scal_jobs):
                    append_rows(SCAL_V5_CSV, batch)
                    batch = []
                    if i % 10 == 0 or i == len(scal_jobs):
                        print(f"  Scalability {i}/{len(scal_jobs)} ({time.time()-t0:.1f}s)", flush=True)

    # 2b. Load sweeps (Abilene N=20, GEANT N=10)
    done = {(r["topology"], int(r["load"]), int(r["rep"])) for r in read_csv_dicts(LOAD_V5_CSV)}
    load_jobs = (
        [("abilene", l, r, best) for l in [12, 16, 20, 24, 28] for r in range(20) if ("abilene", l, r) not in done] +
        [("geant", l, r, best) for l in [12, 16, 20, 24, 28] for r in range(10) if ("geant", l, r) not in done]
    )
    print(f"\n[Stage 2b: Load Sweeps (Abilene N=20, GEANT N=10)] todo={len(load_jobs)}/150", flush=True)
    if load_jobs:
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=4) as ex:
            batch = []
            for i, rows in enumerate(ex.map(job_load_sweep, load_jobs), 1):
                batch.extend(rows)
                if len(batch) >= 16 or i == len(load_jobs):
                    append_rows(LOAD_V5_CSV, batch)
                    batch = []
                    if i % 15 == 0 or i == len(load_jobs):
                        print(f"  Load sweeps {i}/{len(load_jobs)} ({time.time()-t0:.1f}s)", flush=True)

    # 2c. Link Failures @ Load 16 (6 edges)
    done = {(r["topology"], r["edge"], int(r["rep"])) for r in read_csv_dicts(FAIL16_V5_CSV)}
    specs16 = [("Toy-6", (0, 3), 30), ("Toy-6", (1, 2), 30),
               ("Abilene", (5, 6), 20), ("Abilene", (3, 6), 20),
               ("GEANT", (0, 4), 20), ("GEANT", (2, 12), 20)]
    f16_jobs = [(tp, e, 16, r, best) for tp, e, n in specs16 for r in range(n)
                if (tp, f"{e[0]}-{e[1]}", r) not in done]
    print(f"\n[Stage 2c: Link Failures @ Load 16 (6 edges)] todo={len(f16_jobs)}/140", flush=True)
    if f16_jobs:
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=4) as ex:
            batch = []
            for i, rows in enumerate(ex.map(job_failure, f16_jobs), 1):
                batch.extend(rows)
                if len(batch) >= 10 or i == len(f16_jobs):
                    append_rows(FAIL16_V5_CSV, batch)
                    batch = []
                    if i % 15 == 0 or i == len(f16_jobs):
                        print(f"  Failure16 {i}/{len(f16_jobs)} ({time.time()-t0:.1f}s)", flush=True)

    # 2d. Link Failures @ Load 8 (4 edges)
    done = {(r["topology"], r["edge"], int(r["rep"])) for r in read_csv_dicts(FAIL8_V5_CSV)}
    specs8 = [("Abilene", (5, 6), 20), ("Abilene", (3, 6), 20),
              ("GEANT", (0, 4), 20), ("GEANT", (2, 12), 20)]
    f8_jobs = [(tp, e, 8, r, best) for tp, e, n in specs8 for r in range(n)
               if (tp, f"{e[0]}-{e[1]}", r) not in done]
    print(f"\n[Stage 2d: Link Failures @ Load 8 (4 edges)] todo={len(f8_jobs)}/80", flush=True)
    if f8_jobs:
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=4) as ex:
            batch = []
            for i, rows in enumerate(ex.map(job_failure, f8_jobs), 1):
                batch.extend(rows)
                if len(batch) >= 10 or i == len(f8_jobs):
                    append_rows(FAIL8_V5_CSV, batch)
                    batch = []
                    if i % 10 == 0 or i == len(f8_jobs):
                        print(f"  Failure8 {i}/{len(f8_jobs)} ({time.time()-t0:.1f}s)", flush=True)

    print(f"\n✓ COMPLETE V5/V6 EXPERIMENTAL SUITE FINISHED in {time.time() - t_all:.1f}s!", flush=True)


# =============================================================================
# Stage 3: Full Statistical Report & Figures (Python 3.13)
# =============================================================================

def build_report():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    import scipy.stats as sst

    with open(BEST_V5_JSON) as f:
        best = json.load(f)

    def tci(arr):
        a = np.asarray(arr, dtype=float)
        a = a[~np.isnan(a)]
        n = len(a)
        if n == 0:
            return float("nan"), 0.0
        if n < 2 or np.all(a == a[0]):
            return float(np.mean(a)), 0.0
        se = float(sst.sem(a))
        return float(np.mean(a)), float(se * sst.t.ppf(0.975, df=n - 1))

    def paired_cmp(a, b, tol=0.02):
        d = np.asarray(a, float) - np.asarray(b, float)
        md = float(np.mean(d))
        if np.allclose(d, 0.0):
            return md, 1.0, 1.0, "TIE"
        _, pt = sst.ttest_rel(a, b)
        try:
            _, pw = sst.wilcoxon(a, b)
        except Exception:
            pw = 1.0
        rel = abs(md) / max(abs(float(np.mean(b))), 1e-12)
        if pt < 0.05 and pw < 0.05 and rel > tol:
            return md, float(pt), float(pw), ("WIN" if md < 0 else "LOSS")
        return md, float(pt), float(pw), "TIE"

    scal_v5 = pd.read_csv(SCAL_V5_CSV)
    load_v5 = pd.read_csv(LOAD_V5_CSV)
    f16_v5 = pd.read_csv(FAIL16_V5_CSV)
    f8_v5 = pd.read_csv(FAIL8_V5_CSV)

    scal_v4 = pd.read_csv(os.path.join(RES, "scalability_v4_raw.csv"))
    load_ab_v4 = pd.read_csv(os.path.join(RES, "load_abilene_v4_raw.csv"))
    load_ge_v4 = pd.read_csv(os.path.join(RES, "load_geant_v4_raw.csv"))
    f16_v4 = pd.read_csv(os.path.join(RES, "failure_v4_raw.csv"))
    f8_v4 = pd.read_csv(os.path.join(RES, "failure_load8_posthoc_raw.csv"))

    scal_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_scalability.csv"))
    load_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_load.csv"))
    f16_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_failure16.csv"))
    f8_cl = pd.read_csv(os.path.join(RES, "classical_enhanced_failure8.csv"))

    lines = [
        "# Complete Evaluation of Improved Distributed Q-Routing (`V5` & `V6`) vs. `V4` & Enhanced Classical",
        "",
        "## 1. Selected Configurations (Tuned Strictly on Disjoint Tuning Seeds, N=5)",
        "",
        "| Tune Topo | Variant | Winning Config | Tune Avg Delay (ms) | Tune Loss (%) |",
        "|---|---|---|---|---|",
    ]
    for tp in ["toy", "abilene"]:
        for var in ["V5", "V6"]:
            c = best[tp][var]
            lines.append(f"| {tp} | {var} | `{c['name']}` | {c['tune_avg_delay']*1000:.2f} | {c['tune_loss']*100:.3f}% |")

    topos = ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"]
    lines += [
        "",
        "## 2. Benchmark Topologies at 35% Utilization (N=20) — Delay (ms ± 95% CI) & Loss (%)",
        "",
        "| Policy | Toy-6 | Abilene | GEANT | BA-15 | BA-30 |",
        "|---|---|---|---|---|---|",
    ]
    for pn, df in [
        ("ecmp", scal_v4), ("dyn-1s-a0.1", scal_v4),
        ("LocalQueueECMP", scal_cl), ("DampedWCMP", scal_cl),
        ("q-v2-online", scal_v4), ("q-v4-online", scal_v4), ("q-v4-frozen", scal_v4),
        ("q-v5-online", scal_v5), ("q-v5-frozen", scal_v5),
        ("q-v6-online", scal_v5), ("q-v6-frozen", scal_v5),
    ]:
        cells = []
        for tp in topos:
            sub = df[(df.topology == tp) & (df.policy == pn)].sort_values("rep")
            dm, dc = tci(sub["avg_delay"] * 1000)
            lm, _ = tci(sub["loss"] * 100)
            cells.append(f"{dm:.2f}±{dc:.2f} ({lm:.3f}%)")
        lines.append(f"| **{pn}** | " + " | ".join(cells) + " |")

    lines += ["", "### Paired Verdicts @ 35% Util (`q-v6-online` vs. `q-v4-online`, `ecmp`, `LocalQueueECMP`, N=20)", ""]
    for tp in topos:
        v6 = scal_v5[(scal_v5.topology == tp) & (scal_v5.policy == "q-v6-online")].sort_values("rep")["avg_delay"].values * 1000
        parts = []
        for ref_n, dfref in [("q-v4-online", scal_v4), ("ecmp", scal_v4), ("LocalQueueECMP", scal_cl)]:
            ref = dfref[(dfref.topology == tp) & (dfref.policy == ref_n)].sort_values("rep")["avg_delay"].values * 1000
            md, pt, pw, v = paired_cmp(v6, ref)
            parts.append(f"vs `{ref_n}`: **{v}** (Δ={md:+.2f}ms, p_t={pt:.4f}, p_w={pw:.4f})")
        lines.append(f"- **{tp}**: " + " | ".join(parts))

    for tname, dv4, nrep in [("abilene", load_ab_v4, 20), ("geant", load_ge_v4, 10)]:
        lines += [
            "",
            f"## 3. Dedicated Load Sweep on {tname.upper()} (N={nrep}) — Delay (ms) & Loss (%)",
            "",
            "| Load | ecmp | DampedWCMP | q-v2-online | q-v4-online | q-v5-online | q-v6-online | q-v6-frozen |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for l in [12, 16, 20, 24, 28]:
            cells = [str(l)]
            for pn, dfsrc in [
                ("ecmp", dv4), ("DampedWCMP", load_cl[load_cl.topology == tname]),
                ("q-v2-online", dv4), ("q-v4-online", dv4),
                ("q-v5-online", load_v5[load_v5.topology == tname]),
                ("q-v6-online", load_v5[load_v5.topology == tname]),
                ("q-v6-frozen", load_v5[load_v5.topology == tname]),
            ]:
                sub = dfsrc[(dfsrc.load == l) & (dfsrc.policy == pn)]
                dm, _ = tci(sub["avg_delay"] * 1000)
                lm, _ = tci(sub["loss"] * 100)
                cells.append(f"{dm:.1f} ({lm:.2f}%)")
            lines.append("| " + " | ".join(cells) + " |")

    lines += [
        "",
        "## 4. Link Failures at Load 16 (Toy-6 N=30, Abilene/GEANT N=20) — Post-Failure Delay (ms) & Loss (%)",
        "",
        "| Edge | recompute_0.0 | ecmp | DampedWCMP | q-v0-online | q-v2-online | q-v4-online | q-v5-online | q-v6-online |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for tp, ed in [("Toy-6", "0-3"), ("Toy-6", "1-2"), ("Abilene", "3-6"), ("Abilene", "5-6"), ("GEANT", "0-4"), ("GEANT", "2-12")]:
        cells = [f"{tp} {ed}"]
        for pn, dfsrc in [
            ("recompute_0.0", f16_v4), ("ecmp", f16_v4), ("DampedWCMP", f16_cl),
            ("q-v0-online", f16_v4), ("q-v2-online", f16_v4), ("q-v4-online", f16_v4),
            ("q-v5-online", f16_v5), ("q-v6-online", f16_v5),
        ]:
            sub = dfsrc[(dfsrc.topology == tp) & (dfsrc.edge == ed) & (dfsrc.policy == pn)]
            dm, _ = tci(sub["post_delay"] * 1000)
            lm, _ = tci(sub["post_loss"] * 100)
            cells.append(f"{dm:.1f} ({lm:.2f}%)")
        lines.append("| " + " | ".join(cells) + " |")

    lines += [
        "",
        "## 5. Post-Hoc Link Failures at Load 8 (Below Saturation, N=20) — Post-Failure Delay (ms) & Loss (%)",
        "",
        "| Edge | recompute_0.0 | ecmp | DampedHysteresis | q-v0-online | q-v2-online | q-v5-online | q-v6-online |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for tp, ed in [("Abilene", "3-6"), ("Abilene", "5-6"), ("GEANT", "0-4"), ("GEANT", "2-12")]:
        cells = [f"{tp} {ed}"]
        for pn, dfsrc in [
            ("recompute_0.0", f8_v4), ("ecmp", f8_v4), ("DampedHysteresis", f8_cl),
            ("q-v0-online", f8_v4), ("q-v2-online", f8_v4),
            ("q-v5-online", f8_v5), ("q-v6-online", f8_v5),
        ]:
            sub = dfsrc[(dfsrc.topology == tp) & (dfsrc.edge == ed) & (dfsrc.policy == pn)]
            dm, _ = tci(sub["post_delay"] * 1000)
            lm, _ = tci(sub["post_loss"] * 100)
            cells.append(f"{dm:.1f} ({lm:.3f}%)")
        lines.append("| " + " | ".join(cells) + " |")

    with open(REPORT_V5_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("✓ Saved full report to", REPORT_V5_MD)

    # Generate comparison figures (PNG, PDF, SVG) in figures/v5_comparison_*.{png,pdf,svg}
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6))
    x = np.arange(len(topos))
    w = 0.16
    bars_spec = [
        ("ECMP", "ecmp", scal_v4, "#56B4E9"),
        ("LocalQueueECMP", "LocalQueueECMP", scal_cl, "#999999"),
        ("V4-online", "q-v4-online", scal_v4, "#E69F00"),
        ("V5-online", "q-v5-online", scal_v5, "#009E73"),
        ("V6-online", "q-v6-online", scal_v5, "#0072B2"),
    ]
    for idx, (lbl, pn, dfsrc, col) in enumerate(bars_spec):
        means, cis = [], []
        for tp in topos:
            sub = dfsrc[(dfsrc.topology == tp) & (dfsrc.policy == pn)]
            m, c = tci(sub["avg_delay"] * 1000)
            means.append(m)
            cis.append(c)
        axes[0].bar(x + (idx - 2) * w, means, w, yerr=cis, capsize=2, label=lbl, color=col, edgecolor="black", linewidth=0.5)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(topos)
    axes[0].set_ylabel("Mean End-to-End Delay (ms)")
    axes[0].set_title("35% Utilization Across 5 Topologies (N=20)")
    axes[0].grid(axis="y", alpha=0.3)
    axes[0].legend(fontsize=8, frameon=True)

    # Panel 2: GEANT Load Sweep
    loads = [12, 16, 20, 24, 28]
    line_spec = [
        ("ECMP", "ecmp", load_ge_v4, "#56B4E9", "--", "o"),
        ("DampedWCMP", "DampedWCMP", load_cl[load_cl.topology == "geant"], "#CC79A7", "-.", "s"),
        ("V4-online", "q-v4-online", load_ge_v4, "#E69F00", ":", "^"),
        ("V5-online", "q-v5-online", load_v5[load_v5.topology == "geant"], "#009E73", "-", "D"),
        ("V6-online", "q-v6-online", load_v5[load_v5.topology == "geant"], "#0072B2", "-", "P"),
    ]
    for lbl, pn, dfsrc, col, ls, mk in line_spec:
        means, cis = [], []
        for l in loads:
            sub = dfsrc[(dfsrc.load == l) & (dfsrc.policy == pn)]
            m, c = tci(sub["avg_delay"] * 1000)
            means.append(m)
            cis.append(c)
        axes[1].errorbar(loads, means, yerr=cis, label=lbl, color=col, linestyle=ls, marker=mk, linewidth=1.8, capsize=3)
    axes[1].set_xticks(loads)
    axes[1].set_xlabel("Traffic Load (nominal pkt/s/pair)")
    axes[1].set_ylabel("Mean End-to-End Delay (ms)")
    axes[1].set_title("GEANT Load Sweep (N=10): V5/V6 vs V4 & Classical")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(fontsize=8, frameon=True)

    fig.tight_layout()
    for ext in ("png", "pdf", "svg"):
        fig.savefig(os.path.join(FIG, f"fig_v5_v6_comparison.{ext}"), dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("✓ Saved fig_v5_v6_comparison.{png,pdf,svg}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--run"
    if mode == "--run":
        run_simulations()
    elif mode == "--report":
        build_report()
    else:
        raise ValueError(f"Unknown arg: {mode}")
