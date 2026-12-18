"""common.py - shared helpers: portable paths, config, independent training replicates, statistics.

Everything an experiment needs to be reproducible lives here, so no script hard-codes a seed,
a path or a training schedule.
"""
import copy
import csv
import math
import os
import pickle

import numpy as np
import scipy.stats as sst
import yaml

from simulator import run, DijkstraPolicy, ECMPPolicy, DynamicDijkstraPolicy, DampedDynamicDijkstraPolicy
from qrouting import QRoutingPolicy

PROJ = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(PROJ, "results")
FIG = os.path.join(PROJ, "figures")
QDIR = os.path.join(RES, "qtables")
for _d in (RES, FIG, QDIR):
    os.makedirs(_d, exist_ok=True)

with open(os.path.join(PROJ, "config", "seeds.yaml")) as _f:
    CFG = yaml.safe_load(_f)
S, TR, REP, EV = CFG["seeds"], CFG["training"], CFG["replicates"], CFG["evaluation"]


# ----------------------------------------------------------------- training
def train_seed(rep, ep, base=None):
    return (S["train_traffic_base"] if base is None else base) + 100 * rep + ep


def train_q(topo_fn, load, rep, alpha=None, eps0=None, episodes=None, ep_dur=None,
            decay=None, traffic_base=None, rng_base=None, callback=None):
    """Train ONE independent Q-routing replicate from scratch.
    callback(ep, q) is invoked after every episode (used by the convergence experiment)."""
    alpha = TR["alpha"] if alpha is None else alpha
    eps0 = TR["eps0"] if eps0 is None else eps0
    episodes = TR["episodes"] if episodes is None else episodes
    ep_dur = TR["episode_duration"] if ep_dur is None else ep_dur
    decay = TR["eps_decay"] if decay is None else decay
    rng_base = S["train_rng_base"] if rng_base is None else rng_base
    G = topo_fn()
    q = QRoutingPolicy(G, alpha=alpha, eps=eps0, drop_penalty=TR["drop_penalty"], seed=rng_base + rep)
    for ep in range(episodes):
        q.train = True
        q.eps = max(TR["eps_min"], eps0 * decay ** ep)
        run(G, lambda g: q.rebind(g), load, duration=ep_dur, seed=train_seed(rep, ep, traffic_base))
        if callback:
            callback(ep, q)
    return q


def q_eval_policy(G, q_table, mode, alpha=None, eps=0.0):
    """mode 'online' : keeps learning while serving traffic, greedy (eps=0)
       mode 'frozen' : Q-table fixed, greedy."""
    p = QRoutingPolicy(G, alpha=TR["alpha"] if alpha is None else alpha, drop_penalty=TR["drop_penalty"])
    p.Q = copy.deepcopy(q_table)
    p.train = (mode == "online")
    p.eps = eps
    return p


def eval_policy(name, G, q_table=None):
    if name == "dijkstra":
        return DijkstraPolicy(G)
    if name == "ecmp":
        return ECMPPolicy(G)
    if name == "dyn-dijkstra":
        return DynamicDijkstraPolicy(G, interval=2.0)
    # Damped queue-aware Dijkstra variants:  "dyn-{interval}s-a{alpha}"
    if name.startswith("dyn-") and "-a" in name:
        # e.g. "dyn-1s-a0.3", "dyn-5s-a0.3", "dyn-5s-a0.1", "dyn-10s-a0.1"
        parts = name[4:]  # strip "dyn-"
        interval_str, alpha_str = parts.split("-a")
        interval = float(interval_str.rstrip("s"))
        alpha = float(alpha_str)
        return DampedDynamicDijkstraPolicy(G, interval=interval, alpha_smooth=alpha)
    if name == "q-online":
        return q_eval_policy(G, q_table, "online")
    if name == "q-frozen":
        return q_eval_policy(G, q_table, "frozen")
    raise ValueError(name)


def eval_run(topo_fn, name, load, duration, seed, q_table=None, **kw):
    G = topo_fn()
    pol = eval_policy(name, G, q_table)
    return run(G, lambda _: pol, load, duration=duration, seed=seed, **kw)


# --------------------------------------------------------------- statistics
def tci(values):
    """mean, sample std, 95% CI half-width using Student's t (df = n-1)."""
    v = np.asarray([x for x in values if x == x], dtype=float)
    n = len(v)
    if n == 0:
        return float("nan"), float("nan"), float("nan"), 0
    m = float(v.mean())
    if n < 2:
        return m, 0.0, float("nan"), n
    sd = float(v.std(ddof=1))
    return m, sd, float(sst.t.ppf(0.975, n - 1) * sd / math.sqrt(n)), n


def boot_ci(values, n_boot=10000, seed=0):
    v = np.asarray([x for x in values if x == x], dtype=float)
    if len(v) < 2:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = rng.choice(v, size=(n_boot, len(v)), replace=True).mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def paired(a, b):
    """a, b: matched samples (same replicate index). Returns dict with t-test, Wilcoxon, Cohen d_z."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = ~(np.isnan(a) | np.isnan(b))
    a, b = a[ok], b[ok]
    d = a - b
    n = len(d)
    out = {"n": n, "mean_diff": float(d.mean()) if n else float("nan")}
    if n < 3 or np.allclose(d, d[0]) and d[0] == 0:
        out.update(p_t=1.0, p_w=1.0, dz=0.0)
        return out
    sd = d.std(ddof=1)
    out["dz"] = float(d.mean() / sd) if sd > 1e-15 else float("inf")
    out["p_t"] = float(sst.ttest_rel(a, b).pvalue) if sd > 1e-15 else 0.0
    try:
        out["p_w"] = float(sst.wilcoxon(a, b, zero_method="pratt").pvalue)
    except Exception:
        out["p_w"] = float("nan")
    return out


def holm(pvals):
    """Holm-Bonferroni. pvals: dict key->p. Returns dict key->adjusted p."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, run_max = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        adj = min(1.0, (m - i) * p)
        run_max = max(run_max, adj)
        out[k] = run_max
    return out


def fmt_p(p):
    if p != p:
        return "n/a"
    return "<0.001" if p < 1e-3 else f"{p:.3f}"


# ------------------------------------------------------------------ csv I/O
def append_rows(path, rows):
    """Append dict rows to csv (header written on first write). Safe for sequential writers."""
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        if new:
            w.writeheader()
        w.writerows(rows)


def save_q(name, q_table):
    with open(os.path.join(QDIR, name + ".pkl"), "wb") as f:
        pickle.dump(q_table, f)


def load_q(name):
    with open(os.path.join(QDIR, name + ".pkl"), "rb") as f:
        return pickle.load(f)


METRICS = ("avg_delay", "loss", "throughput", "pdr", "max_util", "avg_util",
           "drops_ttl", "drops_buffer", "drops_linkdown", "loop_events", "inflight", "generated")


def metric_row(m):
    return {k: m.get(k, float("nan")) for k in METRICS}
