import random
import networkx as nx
from simulator import Policy


class QRoutingPolicy(Policy):
    def __init__(self, G, alpha=0.5, eps=0.1, drop_penalty=1.0, seed=0):
        self.G, self.alpha, self.eps = G, alpha, eps
        self.drop_penalty = drop_penalty
        self.rng = random.Random(seed)
        self.train = True
        # Q[x][dst][y] = estimated remaining time to dst via neighbor y
        # initial guess: hop-count based, so it starts sensible
        hops = dict(nx.all_pairs_shortest_path_length(G))
        self.Q = {x: {d: {y: 0.015 * (1 + hops[y][d]) if y != d else 0.015
                          for y in G[x]}
                      for d in G if d != x}
                  for x in G}

    def rebind(self, G):
        """Keep the learned Q-table, attach to the fresh graph of a new run."""
        self.G = G
        return self

    def next_hop(self, node, pkt):
        nbrs = list(self.G[node])
        if not nbrs:
            return None
        if self.train and self.rng.random() < self.eps:
            return self.rng.choice(nbrs)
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
        q[v] += self.alpha * (hop_time + t - q[v])

    def observe_drop(self, u, v, pkt):
        if not self.train or v is None:
            return
        q = self.Q[u][pkt.dst]
        if v in q:
            q[v] += self.alpha * (self.drop_penalty - q[v])
