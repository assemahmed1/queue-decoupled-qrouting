"""simulator.py - packet-level SimPy simulator for routing experiments.

Directed links with finite FIFO queues -> transmission -> propagation.
Any routing method plugs in through the Policy interface (Dijkstra, Q-Routing...).
Units: capacity in packets/sec, delays in seconds.
"""
import random
from dataclasses import dataclass

import networkx as nx
import simpy


@dataclass
class Packet:
    src: int
    dst: int
    created: float
    size: float = 1.0
    hops: int = 0
    enter_time: float = 0.0  # when it entered the current link's queue
    visited: list = None
    loop_count: int = 0

    def __post_init__(self):
        if self.visited is None:
            self.visited = [self.src]


# ----------------------------------------------------------------- policies
class Policy:
    """Interface every routing method implements."""

    def next_hop(self, node, pkt):
        raise NotImplementedError

    def observe(self, u, v, pkt, hop_time):
        """Called when pkt finished hop u->v. hop_time = queue + tx + prop."""

    def observe_drop(self, u, v, pkt):
        """Called when pkt was dropped trying to go u->v."""

    def on_topology_change(self, G):
        """Called right after a link failure."""


class DijkstraPolicy(Policy):
    """weight=None -> hop count; weight='cost' -> OSPF-style cost.
    recompute=True -> recompute paths after a failure (fair baseline)."""

    def __init__(self, G, weight=None, recompute=False):
        self.G, self.weight, self.recompute = G, weight, recompute
        self._compute()

    def _compute(self):
        self.paths = dict(nx.all_pairs_dijkstra_path(self.G, weight=self.weight))

    def next_hop(self, node, pkt):
        try:
            return self.paths[node][pkt.dst][1]
        except (KeyError, IndexError):
            return None

    def on_topology_change(self, G):
        self.G = G
        if self.recompute:
            self._compute()


class ECMPPolicy(Policy):
    """Equal-Cost Multipath (ECMP).
    Spreads packets among all candidate next-hops that achieve the shortest path distance.
    Uses hash((pkt.src, pkt.dst, pkt.hops)) for deterministic multi-path balance.
    """

    def __init__(self, G, weight=None, seed=0):
        self.G = G
        self.weight = weight
        self.rng = random.Random(seed)
        self._compute()

    def _compute(self):
        self.next_hops = {}
        try:
            dist = dict(nx.all_pairs_dijkstra_path_length(self.G, weight=self.weight))
        except Exception:
            dist = dict(nx.all_pairs_shortest_path_length(self.G))

        for s in self.G:
            self.next_hops[s] = {}
            for d in self.G:
                if s == d:
                    continue
                if s not in dist or d not in dist[s]:
                    continue
                min_d = dist[s][d]
                candidates = []
                for nxt in self.G[s]:
                    w = 1.0 if self.weight is None else self.G[s][nxt].get(self.weight, 1.0)
                    if nxt == d and abs(w - min_d) < 1e-9:
                        candidates.append(nxt)
                    elif nxt in dist and d in dist[nxt] and abs((w + dist[nxt][d]) - min_d) < 1e-9:
                        candidates.append(nxt)
                self.next_hops[s][d] = candidates if candidates else list(self.G[s].keys())

    def next_hop(self, node, pkt):
        nbrs = self.next_hops.get(node, {}).get(pkt.dst, [])
        if not nbrs:
            return None
        idx = (hash((pkt.src, pkt.dst)) + pkt.hops) % len(nbrs)
        return nbrs[idx]

    def on_topology_change(self, G):
        self.G = G
        self._compute()


class PeriodicDijkstraPolicy(Policy):
    """Dijkstra recomputed periodically every interval seconds (e.g., 5.0 s)
    as well as immediately following detected link failures."""

    def __init__(self, G, weight=None, interval=5.0):
        self.G, self.weight, self.interval = G, weight, interval
        self.paths = {}
        self._compute()

    def attach_network(self, net):
        net.env.process(self._loop(net.env))

    def _loop(self, env):
        while True:
            yield env.timeout(self.interval)
            self._compute()

    def _compute(self):
        self.paths = dict(nx.all_pairs_dijkstra_path(self.G, weight=self.weight))

    def next_hop(self, node, pkt):
        try:
            return self.paths[node][pkt.dst][1]
        except (KeyError, IndexError):
            return None

    def on_topology_change(self, G):
        self.G = G
        self._compute()


class DynamicDijkstraPolicy(Policy):
    """Delay-Aware Dynamic Dijkstra (Adaptive Traffic Engineering baseline).
    Periodically (every interval=2.0s) samples link queue lengths:
      weight(u,v) = prop_delay + (queue_len + 1) / capacity
    Recomputes all-pairs shortest paths dynamically based on queue congestion."""

    def __init__(self, G, interval=2.0):
        self.G = G
        self.interval = interval
        self.net = None
        self.paths = {}
        self._compute_static()

    def attach_network(self, net):
        self.net = net
        net.env.process(self._loop(net.env))

    def _loop(self, env):
        while True:
            yield env.timeout(self.interval)
            self._update_and_compute()

    def _compute_static(self):
        self.paths = dict(nx.all_pairs_dijkstra_path(self.G, weight="cost"))

    def _update_and_compute(self):
        if not self.net:
            return
        for (u, v), link in self.net.links.items():
            if self.G.has_edge(u, v):
                qlen = len(link.queue.items)
                d_est = link.prop + (qlen + 1.0) / link.rate
                self.G[u][v]["dynamic_delay"] = d_est
        try:
            self.paths = dict(nx.all_pairs_dijkstra_path(self.G, weight="dynamic_delay"))
        except Exception:
            self._compute_static()

    def next_hop(self, node, pkt):
        try:
            return self.paths[node][pkt.dst][1]
        except (KeyError, IndexError):
            return None

    def on_topology_change(self, G):
        self.G = G
        self._update_and_compute()


class DampedDynamicDijkstraPolicy(Policy):
    """Damped queue-aware Dijkstra: exponentially smoothed queue lengths.
    weight(u,v) = prop_delay + (smoothed_queue + 1) / capacity.
    Recomputed every `interval` seconds.  Alpha controls EMA smoothing:
      smoothed <- (1-alpha) * smoothed + alpha * queue_len
    Lower alpha = more damping = less oscillation.
    """

    def __init__(self, G, interval=5.0, alpha_smooth=0.3):
        self.G = G
        self.interval = interval
        self.alpha_smooth = alpha_smooth
        self.net = None
        self.paths = {}
        self._smoothed = {}   # (u, v) -> smoothed queue length
        self._compute_static()

    def attach_network(self, net):
        self.net = net
        # initialise smoothed queue lengths to 0
        for (u, v) in net.links:
            self._smoothed[(u, v)] = 0.0
        net.env.process(self._loop(net.env))

    def _loop(self, env):
        while True:
            yield env.timeout(self.interval)
            self._update_and_compute()

    def _compute_static(self):
        self.paths = dict(nx.all_pairs_dijkstra_path(self.G, weight="cost"))

    def _update_and_compute(self):
        if not self.net:
            return
        a = self.alpha_smooth
        for (u, v), link in self.net.links.items():
            if self.G.has_edge(u, v):
                qlen = len(link.queue.items)
                s = self._smoothed.get((u, v), 0.0)
                s = (1 - a) * s + a * qlen
                self._smoothed[(u, v)] = s
                d_est = link.prop + (s + 1.0) / link.rate
                self.G[u][v]["damped_delay"] = d_est
        try:
            self.paths = dict(nx.all_pairs_dijkstra_path(self.G, weight="damped_delay"))
        except Exception:
            self._compute_static()

    def next_hop(self, node, pkt):
        try:
            return self.paths[node][pkt.dst][1]
        except (KeyError, IndexError):
            return None

    def on_topology_change(self, G):
        self.G = G
        self._update_and_compute()


# ------------------------------------------------------------------ network
class Link:
    def __init__(self, env, net, u, v, capacity, prop_delay, qlimit):
        self.env, self.net, self.u, self.v = env, net, u, v
        self.rate, self.prop, self.qlimit = capacity, prop_delay, qlimit
        self.queue = simpy.Store(env)
        self.up = True
        self.busy = 0.0  # total transmission time, for utilization
        env.process(self._serve())

    def send(self, pkt):
        if not self.up:
            self.net.drop(pkt, self.u, self.v, reason="linkdown")
            return
        if len(self.queue.items) >= self.qlimit:
            self.net.drop(pkt, self.u, self.v, reason="buffer")
            return
        pkt.enter_time = self.env.now
        self.queue.put(pkt)

    def _serve(self):
        while True:
            pkt = yield self.queue.get()
            tx = pkt.size / self.rate
            yield self.env.timeout(tx)
            self.busy += tx
            self.env.process(self._propagate(pkt))

    def _propagate(self, pkt):
        yield self.env.timeout(self.prop)
        self.net.arrive(pkt, self.u, self.v)


class Network:
    def __init__(self, env, G, policy, capacity=100.0, prop=0.005, qlimit=50, ttl=64):
        self.env, self.G, self.policy, self.ttl = env, G, policy, ttl
        self.links = {}
        for u, v, d in G.edges(data=True):
            for a, b in ((u, v), (v, u)):
                self.links[(a, b)] = Link(
                    env, self, a, b,
                    d.get("capacity", capacity),
                    d.get("prop_delay", prop),
                    d.get("qlimit", qlimit),
                )
        self.delays = []
        self.generated = self.delivered = self.dropped = 0
        self.drops_buffer = self.drops_ttl = self.drops_linkdown = self.total_loop_events = 0
        self.delivered_log = []  # (time, delay)
        self.drop_log = []       # time
        if hasattr(self.policy, "attach_network"):
            self.policy.attach_network(self)

    def inject(self, pkt):
        self.generated += 1
        self.forward(pkt.src, pkt)

    def forward(self, node, pkt):
        nxt = self.policy.next_hop(node, pkt)
        if pkt.hops >= self.ttl:
            self.drop(pkt, node, nxt, reason="ttl")
            return
        link = self.links.get((node, nxt))
        if link is None:
            self.drop(pkt, node, nxt, reason="linkdown")
            return
        if nxt in pkt.visited:
            self.total_loop_events += 1
            pkt.loop_count += 1
        pkt.visited.append(nxt)
        pkt.hops += 1
        link.send(pkt)

    def arrive(self, pkt, u, v):
        self.policy.observe(u, v, pkt, self.env.now - pkt.enter_time)
        if v == pkt.dst:
            self.delivered += 1
            self.delays.append(self.env.now - pkt.created)
            self.delivered_log.append((self.env.now, self.env.now - pkt.created))
        else:
            self.forward(v, pkt)

    def drop(self, pkt, u, v, reason="buffer"):
        self.dropped += 1
        if reason == "buffer":
            self.drops_buffer += 1
        elif reason == "ttl":
            self.drops_ttl += 1
        elif reason == "linkdown":
            self.drops_linkdown += 1
        self.policy.observe_drop(u, v, pkt)
        self.drop_log.append(self.env.now)

    def fail_link(self, u, v):
        for key in ((u, v), (v, u)):
            if key in self.links:
                self.links[key].up = False
        if self.G.has_edge(u, v):
            self.G.remove_edge(u, v)
        self.policy.on_topology_change(self.G)

    def restore_link(self, u, v, capacity=100.0, prop=0.005, qlimit=50):
        for key in ((u, v), (v, u)):
            if key in self.links:
                self.links[key].up = True
            else:
                self.links[key] = Link(self.env, self, key[0], key[1], capacity, prop, qlimit)
        if not self.G.has_edge(u, v):
            self.G.add_edge(u, v, capacity=capacity, prop_delay=prop, cost=1.0/capacity)
        self.policy.on_topology_change(self.G)

    def metrics(self, duration):
        util = [l.busy / duration for l in self.links.values()]
        return {
            "avg_delay": sum(self.delays) / len(self.delays) if self.delays else float("nan"),
            "pdr": self.delivered / max(self.generated, 1),
            "loss": self.dropped / max(self.generated, 1),
            "throughput": self.delivered / duration,
            "max_util": max(util),
            "avg_util": sum(util) / len(util),
            "drops_ttl": self.drops_ttl,
            "drops_buffer": self.drops_buffer,
            "drops_linkdown": self.drops_linkdown,
            "loop_events": self.total_loop_events,
            # packets neither delivered nor dropped when the run ended (conservation check)
            "inflight": self.generated - self.delivered - self.dropped,
            "generated": self.generated,
        }


# ------------------------------------------------------------------ driving
def traffic(env, net, src, dst, rate, rng):
    """Poisson arrivals of packets src -> dst."""
    while True:
        yield env.timeout(rng.expovariate(rate))
        net.inject(Packet(src, dst, env.now))


def run(G, make_policy, load, duration=300.0, seed=0, fail_at=None, fail_edge=None, events=None, return_net=False, **net_kw):
    """load = packets/sec per (src,dst) pair. Same seed -> same traffic for every policy."""
    G = G.copy()  # each run mutates its own graph
    env = simpy.Environment()
    policy = make_policy(G)
    net = Network(env, G, policy, **net_kw)
    for s in G.nodes:
        for d in G.nodes:
            if s != d:
                env.process(traffic(env, net, s, d, load, random.Random(f"{seed}-{s}-{d}")))
    
    # Scheduled topology events (failures / recoveries)
    all_events = list(events) if events else []
    if fail_at is not None and fail_edge is not None:
        all_events.append((fail_at, "fail", fail_edge))
    
    if all_events:
        all_events.sort(key=lambda x: x[0])
        def _event_process():
            for t, action, edge in all_events:
                if t > env.now:
                    yield env.timeout(t - env.now)
                if action == "fail":
                    net.fail_link(*edge)
                elif action == "restore":
                    net.restore_link(*edge)
        env.process(_event_process())

    env.run(until=duration)
    m = net.metrics(duration)
    return (m, net) if return_net else m


def toy_topology():
    """6-node ring with one chord (test topology)."""
    G = nx.cycle_graph(6)
    G.add_edge(0, 3)
    for u, v in G.edges:
        G[u][v]["cost"] = 1.0 / 100.0  # OSPF-style: inverse capacity
    return G


if __name__ == "__main__":
    G = toy_topology()
    variants = {
        "dijkstra_hop": lambda g: DijkstraPolicy(g),
        "dijkstra_static_failure": lambda g: DijkstraPolicy(g, weight="cost"),
        "dijkstra_recompute": lambda g: DijkstraPolicy(g, weight="cost", recompute=True),
    }
    print("== sanity: very low load (delay should be ~ hops*(1/100 + 0.005)) ==")
    print(run(G, variants["dijkstra_hop"], load=0.05, duration=200))

    for load in (0.5, 2.0, 4.0):
        print(f"\n== load={load} pkt/s per pair ==")
        for name in ("dijkstra_hop", "dijkstra_static_failure"):
            print(name, {k: round(v, 3) for k, v in run(G, variants[name], load).items()})

    print("\n== link failure (0-3) at t=100, load=1.0 ==")
    for name in ("dijkstra_static_failure", "dijkstra_recompute"):
        m = run(G, variants[name], 1.0, fail_at=100, fail_edge=(0, 3))
        print(name, {k: round(v, 3) for k, v in m.items()})
