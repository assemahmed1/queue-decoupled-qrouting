"""
topologies.py — Network topology factory for routing experiments.

Provides realistic standard and synthetic benchmark topologies:
  - Toy     (6 nodes, 7 links):   ring + chord baseline
  - Abilene (12 nodes, 15 links): SNDlib native file OR hand-coded approximation
  - GEANT   (22 nodes, 36 links): SNDlib native file OR hand-coded approximation
  - BA-15   (15 nodes):          Barabási–Albert scale-free (m=3)
  - BA-30   (30 nodes):          Barabási–Albert scale-free (m=3), stress scalability

All topologies use:
  capacity   = 100 pkt/s per link (bidirectional)
  prop_delay = 5 ms per link
  cost       = 1/capacity (OSPF inverse-capacity metric)
"""

import os
import networkx as nx

_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


# ------------------------------------------------------------------ helpers
def _annotate(G, capacity=100.0, prop_delay=0.005):
    """Attach simulator link attributes to every edge (both directions)."""
    for u, v in G.edges():
        G[u][v]["capacity"]   = capacity
        G[u][v]["prop_delay"] = prop_delay
        G[u][v]["cost"]       = 1.0 / capacity
    return G


def normalized_load(G, target_util=0.30, capacity=100.0):
    """
    Compute per-(src,dst)-pair Poisson rate that yields *target_util*
    average link utilisation on graph G.

    Formula:
        load = target_util * total_link_capacity
               / (n_pairs * avg_shortest_path_length)
    """
    n = G.number_of_nodes()
    pairs = n * (n - 1)
    n_links = G.number_of_edges() * 2          # bidirectional
    total_cap = n_links * capacity

    lengths = dict(nx.all_pairs_shortest_path_length(G))
    avg_path = sum(
        l for src in lengths for l in lengths[src].values() if l > 0
    ) / pairs

    return target_util * total_cap / (pairs * avg_path)


# ------------------------------------------------ SNDlib native format parser
def parse_sndlib_native(path):
    """Parse an SNDlib native-format topology file.

    Reads NODES and LINKS sections.  Links are undirected.
    Returns a nx.Graph with integer node labels 0..n-1 (sorted alphabetically
    by original name) and no edge attributes (caller annotates).
    """
    with open(path) as f:
        lines = f.readlines()

    # strip comments and blank lines
    lines = [l.strip() for l in lines if l.strip() and not l.strip().startswith('#')]

    # find section boundaries
    def section(name):
        """Return lines between '<name> (' and ')' for the given section."""
        start = None
        for i, l in enumerate(lines):
            if l.startswith(name) and '(' in l:
                start = i + 1
                break
        if start is None:
            raise ValueError(f"Section {name} not found in {path}")
        result = []
        for j in range(start, len(lines)):
            if lines[j].strip() == ')':
                break
            result.append(lines[j])
        return result

    # --- NODES ---
    node_lines = section('NODES')
    node_names = []
    for nl in node_lines:
        # format: "name ( x y ) " — take the first token
        parts = nl.split()
        if parts:
            node_names.append(parts[0])
    node_names_sorted = sorted(node_names)
    name_to_id = {name: i for i, name in enumerate(node_names_sorted)}

    # --- LINKS ---
    link_lines = section('LINKS')
    edges = set()
    for ll in link_lines:
        # format: "linkid ( src dst ) rest..."
        parts = ll.split()
        if len(parts) < 4:
            continue
        # find src and dst: they're after the first '('
        try:
            paren_idx = parts.index('(')
            src_name = parts[paren_idx + 1]
            dst_name = parts[paren_idx + 2]
        except (ValueError, IndexError):
            # alternative: "linkid src dst ..."
            src_name = parts[1]
            dst_name = parts[2]
        if src_name in name_to_id and dst_name in name_to_id:
            u, v = name_to_id[src_name], name_to_id[dst_name]
            if u != v:
                edges.add((min(u, v), max(u, v)))

    G = nx.Graph()
    G.add_nodes_from(range(len(node_names_sorted)))
    G.add_edges_from(edges)
    return G


# ---------------------------------------------------------------- topologies
def toy_topology():
    """6-node ring with one chord connecting nodes 0 and 3. Baseline benchmark topology."""
    G = nx.cycle_graph(6)
    G.add_edge(0, 3)
    return _annotate(G)


# --- Abilene: real SNDlib if available, else approximation ---

def _abilene_sndlib():
    """Load Abilene from SNDlib native file data/abilene.txt."""
    path = os.path.join(_DATA, "abilene.txt")
    G = parse_sndlib_native(path)
    assert G.number_of_nodes() == 12, f"Abilene: expected 12 nodes, got {G.number_of_nodes()}"
    assert G.number_of_edges() == 15, f"Abilene: expected 15 links, got {G.number_of_edges()}"
    assert nx.is_connected(G), "Abilene graph is not connected"
    return _annotate(G)


def abilene_like_topology():
    """
    Abilene Internet2 US backbone network — hand-coded approximation.
    12 nodes, 15 bidirectional links.
    KEPT FOR BACKWARD COMPATIBILITY.  Use abilene_topology() for the real network.
    """
    G = nx.Graph()
    G.add_nodes_from(range(12))
    edges = [
        (0, 1), (0, 3), (1, 2), (1, 3), (2, 6),
        (3, 4), (4, 5), (5, 6), (5, 7), (6, 9),
        (7, 8), (8, 9), (8, 10), (9, 10), (10, 11),
    ]
    G.add_edges_from(edges)
    return _annotate(G)


def abilene_topology():
    """Abilene: load from SNDlib file if available, else fall back to approximation."""
    path = os.path.join(_DATA, "abilene.txt")
    if os.path.exists(path):
        return _abilene_sndlib()
    return abilene_like_topology()


# --- GEANT: real SNDlib if available, else approximation ---

def _geant_sndlib():
    """Load GEANT from SNDlib native file data/geant.txt."""
    path = os.path.join(_DATA, "geant.txt")
    G = parse_sndlib_native(path)
    assert G.number_of_nodes() == 22, f"GEANT: expected 22 nodes, got {G.number_of_nodes()}"
    assert G.number_of_edges() == 36, f"GEANT: expected 36 links, got {G.number_of_edges()}"
    assert nx.is_connected(G), "GEANT graph is not connected"
    return _annotate(G)


def geant_like_topology():
    """
    GÉANT Pan-European research network backbone — synthetic circulant approximation.
    22 nodes, 35 bidirectional links.
    KEPT FOR BACKWARD COMPATIBILITY.  Use geant_topology() for the real network.
    """
    G = nx.Graph()
    G.add_nodes_from(range(22))
    edges = [
        (0, 1), (0, 2), (1, 3), (2, 4), (3, 5), (4, 6), (5, 7), (6, 8),
        (7, 9), (8, 10), (9, 11), (10, 12), (11, 13), (12, 14), (13, 15),
        (14, 16), (15, 17), (16, 18), (17, 19), (18, 20), (19, 21),
        (0, 7), (1, 8), (2, 9), (3, 10), (4, 11), (5, 12), (6, 13),
        (7, 14), (8, 15), (9, 16), (10, 17), (11, 18), (12, 19), (13, 20),
    ]
    G.add_edges_from(edges)
    return _annotate(G)


def geant_topology():
    """GEANT: load from SNDlib file if available, else fall back to approximation."""
    path = os.path.join(_DATA, "geant.txt")
    if os.path.exists(path):
        return _geant_sndlib()
    return geant_like_topology()


def ba15_topology(seed=42):
    """15-node Barabási–Albert scale-free network (m=3)."""
    G = nx.barabasi_albert_graph(15, 3, seed=seed)
    return _annotate(G)


def ba30_topology(seed=42):
    """30-node Barabási–Albert scale-free network (m=3) for stress scalability."""
    G = nx.barabasi_albert_graph(30, 3, seed=seed)
    return _annotate(G)


TOPOLOGIES = {
    "toy":     (toy_topology,     "Toy (6 nodes, 7 links)"),
    "abilene": (abilene_topology, "Abilene Internet2 (12 nodes, 15 links)"),
    "geant":   (geant_topology,   "GÉANT (22 nodes, 36 links)"),
    "ba15":    (ba15_topology,    "Scale-Free BA-15 (15 nodes)"),
    "ba30":    (ba30_topology,    "Scale-Free BA-30 (30 nodes)"),
}
