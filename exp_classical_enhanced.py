#!/usr/bin/env python3
"""
exp_classical_enhanced.py - Tuning and Evaluation of Enhanced Classical (Non-RL) Routing Policies.

Two clean CLI phases (to match installed Python environments cleanly):
  1. `--run`    (runs in Python 3.14 with simpy + networkx):
                Executes tuning on disjoint tuning seeds (`config/seeds.yaml`), selects winners,
                and executes paired evaluation on official seeds (`eval_base + rep`).
  2. `--report` (runs in Python 3.13 with numpy + pandas + scipy):
                Computes 95% Student-t CIs, paired statistical tests vs v4 baselines & Q-Routing,
                and writes `results/classical_enhanced_report.md`.

Does NOT modify any v4 result CSV, simulator.py, or frozen v4 documentation.
"""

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

TUNE_CSV = os.path.join(RES, "classical_enhanced_tune.csv")
BEST_JSON = os.path.join(RES, "classical_enhanced_best.json")
SCAL_CSV = os.path.join(RES, "classical_enhanced_scalability.csv")
LOAD_CSV = os.path.join(RES, "classical_enhanced_load.csv")
FAIL16_CSV = os.path.join(RES, "classical_enhanced_failure16.csv")
FAIL8_CSV = os.path.join(RES, "classical_enhanced_failure8.csv")
REPORT_MD = os.path.join(RES, "classical_enhanced_report.md")


def load_seeds_yaml():
    """Minimal dependency-free parser for config/seeds.yaml."""
    cfg = {}
    cur_section = None
    with open(os.path.join(PROJ, "config", "seeds.yaml")) as f:
        for raw in f:
            line = raw.split("#", 1)[0].rstrip()
            if not line.strip():
                continue
            if not line.startswith(" "):
                key = line.rstrip(":").strip()
                cfg[key] = {}
                cur_section = key
            else:
                k, v = [x.strip() for x in line.strip().split(":", 1)]
                if v.startswith("[") or v.startswith("{"):
                    cfg[cur_section][k] = v
                else:
                    try:
                        cfg[cur_section][k] = int(v)
                    except ValueError:
                        try:
                            cfg[cur_section][k] = float(v)
                        except ValueError:
                            cfg[cur_section][k] = v
    return cfg


CFG = load_seeds_yaml()
S, REP, EV = CFG["seeds"], CFG["replicates"], CFG["evaluation"]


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
# Enhanced Classical (Non-RL) Policies
# =============================================================================

class DampedWCMPPolicy(Policy):
    """Damped Queue-Aware Weighted Cost Multi-Path (Loop-Free DAG)."""

    def __init__(self, G, interval=1.0, alpha_smooth=0.1, tau=0.005, convex_k=0.0, seed=0):
        self.G = G
        self.interval = interval
        self.alpha_smooth = alpha_smooth
        self.tau = tau
        self.convex_k = convex_k
        self.rng = random.Random(seed)
        self.net = None
        self._smoothed = {}
        self._cands = {}
        self._compute_static()

    def attach_network(self, net):
        self.net = net
        for edge_key in net.links:
            self._smoothed[edge_key] = 0.0
        net.env.process(self._loop(net.env))

    def _loop(self, env):
        while True:
            yield env.timeout(self.interval)
            self._update_and_compute()

    def _compute_static(self):
        for u, v in self.G.edges():
            prop = self.G[u][v].get("prop_delay", 0.005)
            cap = self.G[u][v].get("capacity", 100.0)
            self.G[u][v]["wcmp_delay"] = prop + 1.0 / cap
        dist = dict(nx.all_pairs_dijkstra_path_length(self.G, weight="wcmp_delay"))
        cands = {}
        nodes = list(self.G.nodes())
        for u in nodes:
            u_dist = dist.get(u, {})
            nbrs = list(self.G[u])
            for dst in nodes:
                if u == dst or dst not in u_dist:
                    continue
                du = u_dist[dst]
                valid_nbrs, costs = [], []
                for y in nbrs:
                    w_uy = self.G[u][y].get("wcmp_delay", 0.005)
                    if y == dst:
                        cd = 0.0
                    elif y in dist and dst in dist[y]:
                        cd = dist[y][dst]
                    else:
                        continue
                    if cd < du:
                        valid_nbrs.append(y)
                        costs.append(w_uy + cd)
                if not valid_nbrs:
                    continue
                c_min = min(costs)
                if self.tau <= 0.0 or len(valid_nbrs) == 1:
                    cands[(u, dst)] = ([valid_nbrs[costs.index(c_min)]], [1.0])
                else:
                    weights = [math.exp(-min(50.0, (c - c_min) / self.tau)) for c in costs]
                    tot = sum(weights)
                    cands[(u, dst)] = (valid_nbrs, [w / tot for w in weights])
        self._cands = cands

    def _update_and_compute(self):
        if not self.net:
            return
        a = self.alpha_smooth
        for (u, v), link in self.net.links.items():
            if self.G.has_edge(u, v):
                qlen = len(link.queue.items)
                s = self._smoothed.get((u, v), 0.0)
                self._smoothed[(u, v)] = (1.0 - a) * s + a * qlen
        self._rebuild_directed_dag()

    def _rebuild_directed_dag(self):
        DG = nx.DiGraph()
        DG.add_nodes_from(self.G.nodes())
        for (u, v), link in self.net.links.items():
            if self.G.has_edge(u, v):
                s = self._smoothed.get((u, v), 0.0)
                qlim = max(getattr(link, "qlimit", 50), 1)
                util = min(1.5, s / qlim)
                d_est = link.prop + ((s + 1.0) / link.rate) * (1.0 + self.convex_k * (util ** 2))
                DG.add_edge(u, v, w=d_est)

        DG_rev = DG.reverse(copy=False)
        dist_to_dst = {}
        for dst in DG.nodes():
            try:
                dist_to_dst[dst] = nx.single_source_dijkstra_path_length(DG_rev, dst, weight="w")
            except Exception:
                dist_to_dst[dst] = {}

        cands = {}
        nodes = list(DG.nodes())
        for dst in nodes:
            dt = dist_to_dst[dst]
            for u in nodes:
                if u == dst or u not in dt:
                    continue
                du = dt[u]
                valid_nbrs, costs = [], []
                for y in DG[u]:
                    if y not in dt:
                        continue
                    cd = dt[y]
                    if cd < du:
                        valid_nbrs.append(y)
                        costs.append(DG[u][y]["w"] + cd)
                if not valid_nbrs:
                    continue
                c_min = min(costs)
                if self.tau <= 0.0 or len(valid_nbrs) == 1:
                    cands[(u, dst)] = ([valid_nbrs[costs.index(c_min)]], [1.0])
                else:
                    weights = [math.exp(-min(50.0, (c - c_min) / self.tau)) for c in costs]
                    tot = sum(weights)
                    cands[(u, dst)] = (valid_nbrs, [w / tot for w in weights])
        self._cands = cands

    def next_hop(self, node, pkt):
        entry = self._cands.get((node, pkt.dst))
        if not entry:
            return None
        nbrs, probs = entry
        if len(nbrs) == 1:
            return nbrs[0]
        return self.rng.choices(nbrs, weights=probs, k=1)[0]

    def on_topology_change(self, G):
        self.G = G
        if self.net:
            self._rebuild_directed_dag()
        else:
            self._compute_static()


class DampedHysteresisPolicy(Policy):
    """EMA-Damped Queue-Aware Directed Dijkstra + Switching Hysteresis + Convex Queue Penalty."""

    def __init__(self, G, interval=1.0, alpha_smooth=0.1, hyst=0.10, convex_k=0.0):
        self.G = G
        self.interval = interval
        self.alpha_smooth = alpha_smooth
        self.hyst = hyst
        self.convex_k = convex_k
        self.net = None
        self._smoothed = {}
        self._next_hop = {}
        self._compute_static()

    def attach_network(self, net):
        self.net = net
        for edge_key in net.links:
            self._smoothed[edge_key] = 0.0
        net.env.process(self._loop(net.env))

    def _loop(self, env):
        while True:
            yield env.timeout(self.interval)
            self._update_and_compute()

    def _compute_static(self):
        paths = dict(nx.all_pairs_dijkstra_path(self.G, weight="cost"))
        nh = {}
        for u, pmap in paths.items():
            for dst, p in pmap.items():
                if len(p) >= 2:
                    nh[(u, dst)] = p[1]
        self._next_hop = nh

    def _update_and_compute(self):
        if not self.net:
            return
        a = self.alpha_smooth
        DG = nx.DiGraph()
        DG.add_nodes_from(self.G.nodes())
        for (u, v), link in self.net.links.items():
            if self.G.has_edge(u, v):
                qlen = len(link.queue.items)
                s = self._smoothed.get((u, v), 0.0)
                s = (1.0 - a) * s + a * qlen
                self._smoothed[(u, v)] = s
                qlim = max(getattr(link, "qlimit", 50), 1)
                util = min(1.5, s / qlim)
                d_est = link.prop + ((s + 1.0) / link.rate) * (1.0 + self.convex_k * (util ** 2))
                DG.add_edge(u, v, w=d_est)

        DG_rev = DG.reverse(copy=False)
        new_nh = {}
        for dst in DG.nodes():
            try:
                dist_map = nx.single_source_dijkstra_path_length(DG_rev, dst, weight="w")
            except Exception:
                continue
            for u in DG.nodes():
                if u == dst or u not in dist_map:
                    continue
                best_y, best_c = None, float("inf")
                cur_y = self._next_hop.get((u, dst))
                cur_c = float("inf")
                for y in DG[u]:
                    if y not in dist_map:
                        continue
                    c = DG[u][y]["w"] + dist_map[y]
                    if c < best_c:
                        best_c = c
                        best_y = y
                    if y == cur_y and dist_map[y] < dist_map[u]:
                        cur_c = c
                if best_y is None:
                    continue
                if cur_y is not None and cur_c < float("inf") and best_c >= (1.0 - self.hyst) * cur_c:
                    new_nh[(u, dst)] = cur_y
                else:
                    new_nh[(u, dst)] = best_y
        self._next_hop = new_nh

    def next_hop(self, node, pkt):
        return self._next_hop.get((node, pkt.dst))

    def on_topology_change(self, G):
        self.G = G
        self._next_hop = {}
        if self.net:
            self._update_and_compute()
        else:
            self._compute_static()


class LocalQueueECMPPolicy(Policy):
    """Zero-Signaling Local Queue-Aware Multipath over Static Shortest-Path Next-Hops."""

    def __init__(self, G, tau=0.005, seed=0):
        self.G = G
        self.tau = tau
        self.rng = random.Random(seed)
        self.net = None
        self.cands = {}
        self._compute()

    def attach_network(self, net):
        self.net = net

    def _compute(self):
        dist = dict(nx.all_pairs_shortest_path_length(self.G))
        cands = {}
        for s in self.G:
            for d in self.G:
                if s == d or s not in dist or d not in dist[s]:
                    continue
                min_d = dist[s][d]
                c_list = [nxt for nxt in self.G[s]
                          if nxt == d or (nxt in dist and d in dist[nxt] and (1 + dist[nxt][d]) == min_d)]
                if not c_list:
                    c_list = [nxt for nxt in self.G[s] if nxt in dist and d in dist[nxt] and dist[nxt][d] < min_d]
                cands[(s, d)] = c_list
        self.cands = cands

    def next_hop(self, node, pkt):
        nbrs = self.cands.get((node, pkt.dst), [])
        if not nbrs:
            return None
        if len(nbrs) == 1 or self.net is None:
            return nbrs[0]
        delays = []
        for y in nbrs:
            link = self.net.links.get((node, y))
            if link is None:
                delays.append(1e6)
            else:
                delays.append(link.prop + (len(link.queue.items) + 1.0) / link.rate)
        d_min = min(delays)
        if self.tau <= 0.0:
            return nbrs[delays.index(d_min)]
        weights = [math.exp(-min(50.0, (d - d_min) / self.tau)) for d in delays]
        return self.rng.choices(nbrs, weights=weights, k=1)[0]

    def on_topology_change(self, G):
        self.G = G
        self._compute()


def make_classical_policy(cfg, G, seed=0):
    kind = cfg["kind"]
    if kind == "DampedWCMP":
        return DampedWCMPPolicy(
            G, interval=cfg["interval"], alpha_smooth=cfg["alpha_smooth"],
            tau=cfg["tau"], convex_k=cfg["convex_k"], seed=seed
        )
    if kind == "DampedHysteresis":
        return DampedHysteresisPolicy(
            G, interval=cfg["interval"], alpha_smooth=cfg["alpha_smooth"],
            hyst=cfg["hyst"], convex_k=cfg["convex_k"]
        )
    if kind == "LocalQueueECMP":
        return LocalQueueECMPPolicy(G, tau=cfg["tau"], seed=seed)
    raise ValueError(kind)


# =============================================================================
# Stage 1 & 2: Tuning and Evaluation (Python 3.14)
# =============================================================================

def build_tune_grid():
    cfgs = []
    for iv in [0.5, 1.0]:
        for a in [0.1, 0.25]:
            for tau in [0.002, 0.005, 0.01]:
                for ck in [0.0, 2.0]:
                    cfgs.append(dict(
                        name=f"WCMP_iv{iv}_a{a}_t{tau}_k{ck}",
                        kind="DampedWCMP", interval=iv, alpha_smooth=a, tau=tau, convex_k=ck
                    ))
    for iv in [0.5, 1.0]:
        for a in [0.1, 0.25]:
            for hyst in [0.05, 0.15]:
                for ck in [0.0, 2.0]:
                    cfgs.append(dict(
                        name=f"Hyst_iv{iv}_a{a}_h{hyst}_k{ck}",
                        kind="DampedHysteresis", interval=iv, alpha_smooth=a, hyst=hyst, convex_k=ck
                    ))
    for tau in [0.0, 0.002, 0.005, 0.01]:
        cfgs.append(dict(name=f"LocalQECMP_t{tau}", kind="LocalQueueECMP", tau=tau))
    return cfgs


def job_tune(args):
    topo_name, cfg, l, rep = args
    topo_fn = T.toy_topology if topo_name == "toy" else T.abilene_topology
    G = topo_fn()
    rate = l if topo_name == "toy" else T.normalized_load(G, l / 28.0)
    seed = S["tune_eval_base"] + rep
    pol = make_classical_policy(cfg, G, seed=seed)
    m = run(G, lambda _: pol, rate, duration=100.0, seed=seed)
    return dict(topology=topo_name, config_name=cfg["name"], kind=cfg["kind"],
                load=l, rep=rep, seed=seed, **metric_row(m))


def run_tuning():
    cfgs = build_tune_grid()
    loads = [12, 16, 20, 24]
    n_rep = REP.get("hyper_tune", 5)

    completed = {(r["topology"], r["config_name"], int(r["load"]), int(r["rep"]))
                 for r in read_csv_dicts(TUNE_CSV)}

    jobs = [(topo, cfg, l, r) for topo in ["toy", "abilene"] for cfg in cfgs for l in loads for r in range(n_rep)
            if (topo, cfg["name"], l, r) not in completed]

    print(f"[Stage 1: Tuning] Total={len(cfgs)*2*len(loads)*n_rep}, todo={len(jobs)}", flush=True)
    if jobs:
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=8) as ex:
            batch = []
            for i, row in enumerate(ex.map(job_tune, jobs), 1):
                batch.append(row)
                if len(batch) >= 50 or i == len(jobs):
                    append_rows(TUNE_CSV, batch)
                    batch = []
                    if i % 200 == 0 or i == len(jobs):
                        print(f"  Tuning {i}/{len(jobs)} ({time.time()-t0:.1f}s)", flush=True)

    rows = read_csv_dicts(TUNE_CSV)
    cfg_map = {c["name"]: c for c in cfgs}
    grouped = {}
    for r in rows:
        key = (r["topology"], r["config_name"], r["kind"])
        grouped.setdefault(key, ([], []))
        grouped[key][0].append(float(r["avg_delay"]))
        grouped[key][1].append(float(r["loss"]))

    best = {}
    for topo in ["toy", "abilene"]:
        best[topo] = {}
        cand_rows = []
        for (t, cname, kind), (ds, ls) in grouped.items():
            if t == topo:
                cand_rows.append((cname, kind, statistics.mean(ds), statistics.mean(ls)))
        for kind in ["DampedWCMP", "DampedHysteresis", "LocalQueueECMP"]:
            subk = [x for x in cand_rows if x[1] == kind]
            subk.sort(key=lambda x: (x[2], x[3]))
            w = subk[0]
            c = dict(cfg_map[w[0]])
            c["tune_avg_delay"], c["tune_loss"] = w[2], w[3]
            best[topo][kind] = c
        cand_rows.sort(key=lambda x: (x[2], x[3]))
        ov = cand_rows[0]
        c_ov = dict(cfg_map[ov[0]])
        c_ov["tune_avg_delay"], c_ov["tune_loss"] = ov[2], ov[3]
        best[topo]["overall_best"] = c_ov

    with open(BEST_JSON, "w") as f:
        json.dump(best, f, indent=2)
    print("✓ Saved best tuned classical configs:", BEST_JSON, flush=True)
    for topo in ["toy", "abilene"]:
        for k, v in best[topo].items():
            print(f"    {topo:8s} | {k:16s} -> {v['name']:30s} ({v['tune_avg_delay']*1000:.2f} ms, {v['tune_loss']*100:.2f}% loss)")
    return best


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
    for kind in ["DampedWCMP", "DampedHysteresis", "LocalQueueECMP"]:
        cfg = best[src][kind]
        pol = make_classical_policy(cfg, G, seed=seed)
        m = run(G, lambda _: pol, load, duration=EV["scalability_duration"], seed=seed)
        rows.append(dict(topology=topo_name, nodes=G.number_of_nodes(), edges=G.number_of_edges(),
                         load=round(load, 4), rep=rep, seed=seed, policy=kind,
                         config_name=cfg["name"], **metric_row(m)))
    return rows


def job_load_sweep(args):
    topo_name, l, rep, best = args
    topo_fn = T.abilene_topology if topo_name == "abilene" else T.geant_topology
    G = topo_fn()
    rate = T.normalized_load(G, l / 28.0)
    seed = S["eval_base"] + rep

    rows = []
    for kind in ["DampedWCMP", "DampedHysteresis", "LocalQueueECMP"]:
        cfg = best["abilene"][kind]
        pol = make_classical_policy(cfg, G, seed=seed)
        m = run(G, lambda _: pol, rate, duration=EV["load_duration"], seed=seed)
        rows.append(dict(topology=topo_name, load=l, rate=round(rate, 4), rep=rep, seed=seed,
                         policy=kind, config_name=cfg["name"], **metric_row(m)))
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
    for kind in ["DampedWCMP", "DampedHysteresis", "LocalQueueECMP"]:
        cfg = best[src][kind]
        pol = make_classical_policy(cfg, G, seed=seed)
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
            topology=topo_name, policy=kind, config_name=cfg["name"], edge=edge_label,
            rep=rep, seed=seed, load=load_lvl,
            whole_loss=round(net.dropped / max(net.generated, 1), 6),
            post_loss=round(pdrops / max(pdrops + pdel, 1), 6),
            pre_delay=round(statistics.mean(pre), 6) if pre else float("nan"),
            post_delay=round(statistics.mean(post), 6) if post else float("nan"),
            t_loss=first_sustained(bl, lambda v: v <= 0.01, f0, bin_size=bin_sz),
            t_delay=first_sustained(bd, lambda v: (not math.isnan(v)) and (not math.isnan(steady)) and v <= 1.10 * steady, f0, bin_size=bin_sz),
        ))
    return rows


def run_simulations():
    t_start = time.time()
    best = run_tuning()

    # 1. Scalability 35%
    print("\n[Stage 2a: Scalability @ 35% util (N=20)]", flush=True)
    done = {(r["topology"], int(r["rep"])) for r in read_csv_dicts(SCAL_CSV)}
    scal_jobs = [(topo, r, best) for topo in ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"]
                 for r in range(20) if (topo, r) not in done]
    print(f"  Todo: {len(scal_jobs)}", flush=True)
    if scal_jobs:
        with ProcessPoolExecutor(max_workers=8) as ex:
            batch = []
            for i, rows in enumerate(ex.map(job_scalability, scal_jobs), 1):
                batch.extend(rows)
                if len(batch) >= 30 or i == len(scal_jobs):
                    append_rows(SCAL_CSV, batch)
                    batch = []

    # 2. Load sweeps
    print("\n[Stage 2b: Load Sweeps (Abilene N=20, GEANT N=10)]", flush=True)
    done = {(r["topology"], int(r["load"]), int(r["rep"])) for r in read_csv_dicts(LOAD_CSV)}
    load_jobs = (
        [("abilene", l, r, best) for l in [12, 16, 20, 24, 28] for r in range(20) if ("abilene", l, r) not in done] +
        [("geant", l, r, best) for l in [12, 16, 20, 24, 28] for r in range(10) if ("geant", l, r) not in done]
    )
    print(f"  Todo: {len(load_jobs)}", flush=True)
    if load_jobs:
        with ProcessPoolExecutor(max_workers=8) as ex:
            batch = []
            for i, rows in enumerate(ex.map(job_load_sweep, load_jobs), 1):
                batch.extend(rows)
                if len(batch) >= 30 or i == len(load_jobs):
                    append_rows(LOAD_CSV, batch)
                    batch = []

    # 3. Link Failures @ Load 16
    print("\n[Stage 2c: Link Failures @ Load 16]", flush=True)
    done = {(r["topology"], r["edge"], int(r["rep"])) for r in read_csv_dicts(FAIL16_CSV)}
    specs16 = [("Toy-6", (0, 3), 30), ("Toy-6", (1, 2), 30),
               ("Abilene", (5, 6), 20), ("Abilene", (3, 6), 20),
               ("GEANT", (0, 4), 20), ("GEANT", (2, 12), 20)]
    f16_jobs = [(topo, e, 16, r, best) for topo, e, n in specs16 for r in range(n)
                if (topo, f"{e[0]}-{e[1]}", r) not in done]
    print(f"  Todo: {len(f16_jobs)}", flush=True)
    if f16_jobs:
        with ProcessPoolExecutor(max_workers=8) as ex:
            batch = []
            for i, rows in enumerate(ex.map(job_failure, f16_jobs), 1):
                batch.extend(rows)
                if len(batch) >= 30 or i == len(f16_jobs):
                    append_rows(FAIL16_CSV, batch)
                    batch = []

    # 4. Link Failures @ Load 8
    print("\n[Stage 2d: Link Failures @ Load 8]", flush=True)
    done = {(r["topology"], r["edge"], int(r["rep"])) for r in read_csv_dicts(FAIL8_CSV)}
    specs8 = [("Abilene", (5, 6), 20), ("Abilene", (3, 6), 20),
              ("GEANT", (0, 4), 20), ("GEANT", (2, 12), 20)]
    f8_jobs = [(topo, e, 8, r, best) for topo, e, n in specs8 for r in range(n)
               if (topo, f"{e[0]}-{e[1]}", r) not in done]
    print(f"  Todo: {len(f8_jobs)}", flush=True)
    if f8_jobs:
        with ProcessPoolExecutor(max_workers=8) as ex:
            batch = []
            for i, rows in enumerate(ex.map(job_failure, f8_jobs), 1):
                batch.extend(rows)
                if len(batch) >= 30 or i == len(f8_jobs):
                    append_rows(FAIL8_CSV, batch)
                    batch = []

    print(f"\n✓ All Simulations finished in {time.time() - t_start:.1f}s!", flush=True)


# =============================================================================
# Stage 3: Report Generation (Python 3.13 with numpy + pandas + scipy)
# =============================================================================

def build_report():
    import numpy as np
    import pandas as pd
    import scipy.stats as sst

    with open(BEST_JSON) as f:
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

    def paired_verdict(a_vals, b_vals, tol=0.02):
        a = np.asarray(a_vals, dtype=float)
        b = np.asarray(b_vals, dtype=float)
        diff = a - b
        mean_d = float(np.mean(diff))
        rel = abs(mean_d) / max(abs(float(np.mean(b))), 1e-12)
        if np.allclose(diff, 0.0):
            return mean_d, 1.0, 1.0, "TIE"
        _, pt = sst.ttest_rel(a, b)
        try:
            _, pw = sst.wilcoxon(a, b)
        except Exception:
            pw = 1.0
        if pt < 0.05 and pw < 0.05 and rel > tol:
            return mean_d, float(pt), float(pw), ("WIN" if mean_d < 0 else "LOSS")
        return mean_d, float(pt), float(pw), "TIE"

    lines = [
        "# Classical Enhanced Routing (Non-RL) vs. Baselines & Q-Routing (v4)",
        "",
        "Paired evaluation on identical evaluation seeds (`1000+rep`)",
        "",
        "## 1. Selected Configurations (Tuned Strictly on Disjoint Tuning Seeds)",
        "",
        "| Tune Topo | Family | Winning Config | Tune Avg Delay (ms) | Tune Loss (%) |",
        "|---|---|---|---|---|",
    ]
    for topo in ["toy", "abilene"]:
        for k in ["DampedWCMP", "DampedHysteresis", "LocalQueueECMP"]:
            c = best[topo][k]
            lines.append(f"| {topo} | {k} | `{c['name']}` | {c['tune_avg_delay']*1000:.2f} | {c['tune_loss']*100:.2f}% |")

    scal_new = pd.read_csv(SCAL_CSV)
    scal_v4 = pd.read_csv(os.path.join(RES, "scalability_v4_raw.csv"))
    lines += [
        "",
        "## 2. Benchmark Topologies at 35% Utilization (N=20) — Delay (ms ± 95% CI) & Loss (%)",
        "",
        "| Policy | Toy-6 | Abilene | GEANT | BA-15 | BA-30 |",
        "|---|---|---|---|---|---|",
    ]
    topos = ["Toy-6", "Abilene", "GEANT", "BA-15", "BA-30"]
    for pname, df in [
        ("ecmp", scal_v4), ("dyn-1s-a0.1", scal_v4), ("q-v2-online", scal_v4), ("q-v4-online", scal_v4),
        ("DampedWCMP", scal_new), ("DampedHysteresis", scal_new), ("LocalQueueECMP", scal_new),
    ]:
        cells = []
        for t in topos:
            sub = df[(df.topology == t) & (df.policy == pname)].sort_values("rep")
            dm, dc = tci(sub["avg_delay"] * 1000)
            lm, _ = tci(sub["loss"] * 100)
            cells.append(f"{dm:.2f}±{dc:.2f} ({lm:.3f}%)")
        lines.append(f"| **{pname}** | " + " | ".join(cells) + " |")

    lines += ["", "### Paired Verdicts: `DampedWCMP` vs. `ECMP`, `dyn-1s-a0.1`, and `q-v4-online` (35% util)", ""]
    for t in topos:
        wcmp = scal_new[(scal_new.topology == t) & (scal_new.policy == "DampedWCMP")].sort_values("rep")["avg_delay"].values * 1000
        parts = []
        for ref_name in ["ecmp", "dyn-1s-a0.1", "q-v4-online"]:
            ref = scal_v4[(scal_v4.topology == t) & (scal_v4.policy == ref_name)].sort_values("rep")["avg_delay"].values * 1000
            md, pt, pw, v = paired_verdict(wcmp, ref)
            parts.append(f"vs `{ref_name}`: **{v}** (Δ={md:+.2f}ms, p_t={pt:.4f}, p_w={pw:.4f})")
        lines.append(f"- **{t}**: " + " | ".join(parts))

    load_new = pd.read_csv(LOAD_CSV)
    load_ab_v4 = pd.read_csv(os.path.join(RES, "load_abilene_v4_raw.csv"))
    load_ge_v4 = pd.read_csv(os.path.join(RES, "load_geant_v4_raw.csv"))

    for tname, df_v4 in [("abilene", load_ab_v4), ("geant", load_ge_v4)]:
        lines += [
            "",
            f"## 3. Load Sweep on {tname.upper()} — Delay (ms) & Loss (%)",
            "",
            "| Load | ecmp | dyn-1s-a0.1 | q-v2-online | q-v4-online | DampedWCMP | DampedHysteresis | LocalQueueECMP |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for l in [12, 16, 20, 24, 28]:
            row_cells = [str(l)]
            for pname, dfsrc in [
                ("ecmp", df_v4), ("dyn-1s-a0.1", df_v4), ("q-v2-online", df_v4), ("q-v4-online", df_v4),
                ("DampedWCMP", load_new[load_new.topology == tname]),
                ("DampedHysteresis", load_new[load_new.topology == tname]),
                ("LocalQueueECMP", load_new[load_new.topology == tname]),
            ]:
                sub = dfsrc[(dfsrc.load == l) & (dfsrc.policy == pname)]
                dm, _ = tci(sub["avg_delay"] * 1000)
                lm, _ = tci(sub["loss"] * 100)
                row_cells.append(f"{dm:.1f} ({lm:.2f}%)")
            lines.append("| " + " | ".join(row_cells) + " |")

    f16_new = pd.read_csv(FAIL16_CSV)
    f16_v4 = pd.read_csv(os.path.join(RES, "failure_v4_raw.csv"))
    lines += [
        "",
        "## 4. Link Failures at Load 16 — Post-Failure Delay (ms) & Post-Failure Loss (%)",
        "",
        "| Edge | recompute_0.0 | ecmp | q-v0-online | q-v2-online | DampedWCMP | DampedHysteresis | LocalQueueECMP |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for topo, edge in [("Toy-6", "0-3"), ("Toy-6", "1-2"), ("Abilene", "3-6"), ("Abilene", "5-6"), ("GEANT", "0-4"), ("GEANT", "2-12")]:
        cells = [f"{topo} {edge}"]
        for pname, dfsrc in [
            ("recompute_0.0", f16_v4), ("ecmp", f16_v4), ("q-v0-online", f16_v4), ("q-v2-online", f16_v4),
            ("DampedWCMP", f16_new), ("DampedHysteresis", f16_new), ("LocalQueueECMP", f16_new),
        ]:
            sub = dfsrc[(dfsrc.topology == topo) & (dfsrc.edge == edge) & (dfsrc.policy == pname)]
            dm, _ = tci(sub["post_delay"] * 1000)
            lm, _ = tci(sub["post_loss"] * 100)
            cells.append(f"{dm:.1f} ({lm:.2f}%)")
        lines.append("| " + " | ".join(cells) + " |")

    f8_new = pd.read_csv(FAIL8_CSV)
    f8_v4 = pd.read_csv(os.path.join(RES, "failure_load8_posthoc_raw.csv"))
    lines += [
        "",
        "## 5. Link Failures at Load 8 (Below Saturation) — Post-Failure Delay (ms) & Loss (%)",
        "",
        "| Edge | recompute_0.0 | ecmp | q-v0-online | q-v2-online | DampedWCMP | DampedHysteresis | LocalQueueECMP |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for topo, edge in [("Abilene", "3-6"), ("Abilene", "5-6"), ("GEANT", "0-4"), ("GEANT", "2-12")]:
        cells = [f"{topo} {edge}"]
        for pname, dfsrc in [
            ("recompute_0.0", f8_v4), ("ecmp", f8_v4), ("q-v0-online", f8_v4), ("q-v2-online", f8_v4),
            ("DampedWCMP", f8_new), ("DampedHysteresis", f8_new), ("LocalQueueECMP", f8_new),
        ]:
            sub = dfsrc[(dfsrc.topology == topo) & (dfsrc.edge == edge) & (dfsrc.policy == pname)]
            dm, _ = tci(sub["post_delay"] * 1000)
            lm, _ = tci(sub["post_loss"] * 100)
            cells.append(f"{dm:.1f} ({lm:.3f}%)")
        lines.append("| " + " | ".join(cells) + " |")

    with open(REPORT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("✓ Saved report to", REPORT_MD)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--run"
    if mode == "--run":
        run_simulations()
    elif mode == "--report":
        build_report()
    else:
        raise ValueError(f"Unknown arg: {mode}")
