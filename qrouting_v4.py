"""qrouting_v4.py - Tabular Q-Routing Algorithmic Variants (V0 to V4).

Variants:
  V0: original (alpha=0.5, argmin)
  V1: low alpha (alpha in {0.1, 0.2}, argmin)
  V2: alpha decay (alpha_t = max(0.05, 0.5 / (1 + visits/50)), argmin)
  V3: softmax routing (sample with prob ~ exp(-Q/tau), tau in {0.002, 0.005, 0.01, 0.02}s)
  V4: softmax + best alpha setting from V1/V2
All variants maintain identical forwarding loop and TTL behavior through the Simulator's Policy interface.
"""
import copy
import math
import random
import networkx as nx
from simulator import Policy, run
import yaml
import os

PROJ = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(PROJ, "config", "seeds.yaml")) as _f:
    CFG = yaml.safe_load(_f)
S, TR, REP, EV = CFG["seeds"], CFG["training"], CFG["replicates"], CFG["evaluation"]


class QRoutingV4Policy(Policy):
    def __init__(self, G, variant="V0", alpha=0.5, alpha_decay=False,
                 softmax=False, tau=0.01, drop_penalty=1.0, eps=0.1, seed=0):
        self.G = G
        self.variant = variant
        self.alpha = alpha
        self.alpha_decay = alpha_decay
        self.softmax = softmax
        self.tau = tau
        self.drop_penalty = drop_penalty
        self.eps = eps
        self.seed = seed
        self.rng = random.Random(seed)
        self.train = True

        hops = dict(nx.all_pairs_shortest_path_length(G))
        self.Q = {x: {d: {y: 0.015 * (1 + hops[y][d]) if y != d else 0.015
                          for y in G[x]}
                      for d in G if d != x}
                  for x in G}
        self.visits = {x: {d: {y: 0 for y in G[x]} for d in G if d != x} for x in G}

    def rebind(self, G):
        self.G = G
        return self

    def next_hop(self, node, pkt):
        nbrs = list(self.G[node])
        if not nbrs:
            return None

        # During training, if not softmax, use epsilon-greedy
        if self.train and not self.softmax and self.rng.random() < self.eps:
            return self.rng.choice(nbrs)

        if self.softmax:
            # Softmax routing: sample next hop proportional to exp(-Q/tau)
            # Used also at evaluation (train=False still stochastic via policy's own RNG)
            q_vals = [self.Q[node][pkt.dst][y] for y in nbrs]
            min_q = min(q_vals)
            weights = [math.exp(-min(50.0, (qv - min_q) / self.tau)) for qv in q_vals]
            tot = sum(weights)
            if tot <= 0:
                return min(nbrs, key=lambda y: self.Q[node][pkt.dst][y])
            probs = [w / tot for w in weights]
            return self.rng.choices(nbrs, weights=probs, k=1)[0]
        else:
            # Greedy argmin
            q = self.Q[node][pkt.dst]
            return min(nbrs, key=lambda y: q[y])

    def observe(self, u, v, pkt, hop_time):
        if not self.train:
            return
        if v == pkt.dst or not self.G[v]:
            t = 0.0
        else:
            t = min(self.Q[v][pkt.dst][y] for y in self.G[v])

        q = self.Q[u][pkt.dst]
        if self.alpha_decay:
            self.visits[u][pkt.dst][v] += 1
            curr_alpha = max(0.05, 0.5 / (1.0 + self.visits[u][pkt.dst][v] / 50.0))
        else:
            curr_alpha = self.alpha

        q[v] += curr_alpha * (hop_time + t - q[v])

    def observe_drop(self, u, v, pkt):
        if not self.train or v is None:
            return
        q = self.Q[u][pkt.dst]
        if v in q:
            if self.alpha_decay:
                self.visits[u][pkt.dst][v] += 1
                curr_alpha = max(0.05, 0.5 / (1.0 + self.visits[u][pkt.dst][v] / 50.0))
            else:
                curr_alpha = self.alpha
            q[v] += curr_alpha * (self.drop_penalty - q[v])


def make_policy_from_cfg(G, cfg, seed=0):
    return QRoutingV4Policy(
        G,
        variant=cfg.get("variant", "V0"),
        alpha=cfg.get("alpha", 0.5),
        alpha_decay=cfg.get("alpha_decay", False),
        softmax=cfg.get("softmax", False),
        tau=cfg.get("tau", 0.01),
        drop_penalty=cfg.get("drop_penalty", 1.0),
        eps=cfg.get("eps0", TR["eps0"]),
        seed=seed,
    )


def train_seed(rep, ep, base=None):
    return (S["train_traffic_base"] if base is None else base) + 100 * rep + ep


def train_q_v4(topo_fn, load, rep, cfg, traffic_base=None, rng_base=None, episodes=None, ep_dur=None):
    """Train independent Q-routing replicate from scratch with given config."""
    rng_base = (S["train_rng_base"] if traffic_base is None else S["tune_train_rng_base"]) if rng_base is None else rng_base
    traffic_base = S["train_traffic_base"] if traffic_base is None else traffic_base
    eps0 = cfg.get("eps0", TR["eps0"])
    decay = TR["eps_decay"]
    episodes = TR["episodes"] if episodes is None else episodes
    ep_dur = TR["episode_duration"] if ep_dur is None else ep_dur

    G = topo_fn()
    q = make_policy_from_cfg(G, cfg, seed=rng_base + rep)
    for ep in range(episodes):
        q.train = True
        q.eps = max(TR["eps_min"], eps0 * (decay ** ep))
        run(G, lambda g: q.rebind(g), load, duration=ep_dur, seed=train_seed(rep, ep, traffic_base))
    return q


def eval_policy_v4(G, q_table, mode, cfg, seed=0):
    p = make_policy_from_cfg(G, cfg, seed=seed)
    p.Q = copy.deepcopy(q_table)
    p.train = (mode == "online")
    p.eps = 0.0
    return p
