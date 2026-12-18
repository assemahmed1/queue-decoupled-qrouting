"""analyze.py - computes every statistic used in the paper from the raw per-replicate CSVs and writes
results/summary.json, results/tables_ieee.tex. results_section.md is generated from summary.json (build_text.py)."""
import json
import os
import numpy as np
import pandas as pd
from common import *

SUM = {}


def cmp_block(df, key, metric, a, b, sc=1.0, need_wilcoxon=True):
    """paired comparison a vs b over replicates for each value of `key`; Holm across the family."""
    rows = {}
    for k, g in df.groupby(key):
        x = g[g.policy == a].sort_values("rep")[metric].values * sc
        y = g[g.policy == b].sort_values("rep")[metric].values * sc
        r = paired(x, y)
        r["mean_a"], r["mean_b"] = float(np.mean(x)), float(np.mean(y))
        r["boot_a"], r["boot_b"] = boot_ci(x), boot_ci(y)
        rows[str(k)] = r
    adj = holm({k: v["p_t"] for k, v in rows.items()})
    adjw = holm({k: (v["p_w"] if v["p_w"] == v["p_w"] else 1.0) for k, v in rows.items()})
    for k in rows:
        rows[k]["p_t_holm"], rows[k]["p_w_holm"] = adj[k], adjw[k]
        # a 'win' for b requires both tests significant after Holm and b lower
        # also require a practically relevant effect (>2% relative difference) before calling a win/loss
        rel = abs(rows[k]["mean_a"] - rows[k]["mean_b"]) / max(abs(rows[k]["mean_a"]), 1e-9)
        rows[k]["rel_diff"] = rel
        sig = rows[k]["p_t_holm"] < 0.05 and (rows[k]["p_w_holm"] < 0.05 or not need_wilcoxon) and (rel > 0.02 or max(rows[k]["mean_a"], rows[k]["mean_b"]) < 1e-3 and rel > 0.02)
        rows[k]["verdict"] = ("b_lower" if rows[k]["mean_b"] < rows[k]["mean_a"] else "a_lower") if sig else "tie"
    return rows


def load_block():
    d = pd.read_csv(os.path.join(RES, "load_raw.csv"))
    out = {"n_rep": int(d.rep.nunique()), "stats": {}, "cmp": {}}
    for met, sc in (("avg_delay", 1), ("loss", 100), ("throughput", 1)):
        for pol in d.policy.unique():
            for l, g in d[d.policy == pol].groupby("load"):
                m, sd, ci, n = tci(g[met].values * sc)
                out["stats"][f"{met}|{pol}|{l}"] = dict(mean=m, std=sd, ci=ci, n=n, boot=boot_ci(g[met].values * sc))
        for ref in ("dijkstra", "ecmp", "dyn-1s-a0.1"):
            if ref in d.policy.values:
                out["cmp"][f"{met}|q-online_vs_{ref}"] = cmp_block(d, "load", met, ref, "q-online", sc)
    d_dijk = d[d.policy == "dijkstra"]
    for l, g in d_dijk.groupby("load"):
        m_u, sd_u, ci_u, _ = tci(g["avg_util"].values * 100)
        m_mu, sd_mu, ci_mu, _ = tci(g["max_util"].values * 100)
        out["stats"][f"dijkstra_avg_util|{l}"] = dict(mean=m_u, std=sd_u, ci=ci_u)
        out["stats"][f"dijkstra_max_util|{l}"] = dict(mean=m_mu, std=sd_mu, ci=ci_mu)
    # std of per-replicate Q-online delay at load 16: shows how much variance comes from training
    out["conservation_max_inflight"] = int(d.inflight.max())
    out["ttl_drops_q_online"] = int(d[d.policy == "q-online"].drops_ttl.sum())
    out["loops_q_online"] = int(d[d.policy == "q-online"].loop_events.sum())
    out["loops_q_frozen"] = int(d[d.policy == "q-frozen"].loop_events.sum())
    return out


def failure_block():
    p = os.path.join(RES, "failure_raw.csv")
    if not os.path.exists(p):
        return None
    d = pd.read_csv(p)
    out = {"n_rep": int(d.rep.nunique()), "stats": {}, "cmp": {}}
    for (pol, edge), g in d.groupby(["policy", "edge"]):
        for met in ("whole_loss", "post_loss", "pre_delay", "post_delay", "t_loss", "t_delay"):
            sc = 100 if met in ("whole_loss", "post_loss") else 1
            v = g[met].values * sc
            m, sd, ci, n = tci(v)
            out["stats"][f"{met}|{pol}|{edge}"] = dict(mean=m, std=sd, ci=ci, n=n, n_nan=int(np.isnan(v).sum()))
    for edge, g in d.groupby("edge"):
        for ref in ("recompute_0.0", "recompute_1.0", "static", "ecmp"):
            for met, sc in (("post_delay", 1), ("post_loss", 100)):
                gg = g.rename(columns={"policy": "policy"}).assign(k=edge)
                x = gg[gg.policy == ref].sort_values("rep")[met].values * sc
                y = gg[gg.policy == "q-online"].sort_values("rep")[met].values * sc
                if len(x) and len(y):
                    out["cmp"][f"{met}|q-online_vs_{ref}|{edge}"] = paired(x, y)
    return out


def scal_block():
    p = os.path.join(RES, "scalability_raw.csv")
    if not os.path.exists(p):
        return None
    d = pd.read_csv(p)
    out = {"n_rep": int(d.rep.nunique()), "stats": {}, "cmp": {}, "graph": {}}
    for t, g in d.groupby("topology"):
        out["graph"][t] = dict(nodes=int(g.nodes.iloc[0]), edges=int(g.edges.iloc[0]), load=float(g.load.iloc[0]))
        for pol, h in g.groupby("policy"):
            for met, sc in (("avg_delay", 1), ("loss", 100), ("loop_events", 1), ("drops_ttl", 1)):
                m, sd, ci, n = tci(h[met].values * sc)
                out["stats"][f"{met}|{pol}|{t}"] = dict(mean=m, std=sd, ci=ci, n=n)
    for ref in ("dijkstra", "ecmp"):
        for pol in ("q-online", "q-frozen"):
            out["cmp"][f"avg_delay|{pol}_vs_{ref}"] = cmp_block(d, "topology", "avg_delay", ref, pol, need_wilcoxon=True)
    ecmp_vs_q = out["cmp"]["avg_delay|q-online_vs_ecmp"]
    out["ecmp_better_or_tied_all"] = all(v["verdict"] in ("a_lower", "tie") for v in ecmp_vs_q.values())
    return out


def load_real_block(topo_name):
    p = os.path.join(RES, f"load_{topo_name}_raw.csv")
    if not os.path.exists(p):
        return None
    d = pd.read_csv(p)
    out = {"n_rep": int(d.rep.nunique()), "stats": {}, "cmp": {}}
    for met, sc in (("avg_delay", 1), ("loss", 100), ("throughput", 1)):
        for pol in d.policy.unique():
            for l, g in d[d.policy == pol].groupby("load"):
                m, sd, ci, n = tci(g[met].values * sc)
                out["stats"][f"{met}|{pol}|{l}"] = dict(mean=m, std=sd, ci=ci, n=n, boot=boot_ci(g[met].values * sc))
        for ref in ("dijkstra", "ecmp", "dyn-1s-a0.1"):
            if ref in d.policy.values:
                out["cmp"][f"{met}|q-online_vs_{ref}"] = cmp_block(d, "load", met, ref, "q-online", sc, need_wilcoxon=True)
    d_dijk = d[d.policy == "dijkstra"]
    for l, g in d_dijk.groupby("load"):
        m_u, sd_u, ci_u, _ = tci(g["avg_util"].values * 100)
        m_mu, sd_mu, ci_mu, _ = tci(g["max_util"].values * 100)
        out["stats"][f"dijkstra_avg_util|{l}"] = dict(mean=m_u, std=sd_u, ci=ci_u)
        out["stats"][f"dijkstra_max_util|{l}"] = dict(mean=m_mu, std=sd_mu, ci=ci_mu)
    out["conservation_max_inflight"] = int(d.inflight.max())
    out["ttl_drops_q_online"] = int(d[d.policy == "q-online"].drops_ttl.sum())
    out["loops_q_online"] = int(d[d.policy == "q-online"].loop_events.sum())
    out["loops_q_frozen"] = int(d[d.policy == "q-frozen"].loop_events.sum())
    return out


def hyper_block():
    pt, ps = os.path.join(RES, "hyper_tune_raw.csv"), os.path.join(RES, "hyper_test_raw.csv")
    if not (os.path.exists(pt) and os.path.exists(ps)):
        return None
    t, s = pd.read_csv(pt), pd.read_csv(ps)
    cells = t.groupby(["alpha", "eps0"]).avg_delay.agg(["mean", "std"]).reset_index()
    best = cells.loc[cells["mean"].idxmin()]
    out = {"best": dict(alpha=float(best.alpha), eps0=float(best.eps0), tune_mean=float(best["mean"])),
           "tune_cell_std_median": float(cells["std"].median()), "tune_range": [float(cells["mean"].min()), float(cells["mean"].max())],
           "n_tune_rep": int(t.rep.nunique()), "n_test_rep": int(s.rep.nunique()), "test": {}}
    for c, g in s.groupby("config"):
        m, sd, ci, n = tci(g.avg_delay.values)
        out["test"][c] = dict(mean=m, std=sd, ci=ci, n=n)
    a = s[s.config == "best_tuned"].sort_values("rep").avg_delay.values
    b = s[s.config == "default"].sort_values("rep").avg_delay.values
    out["test_cmp"] = paired(b, a)
    # how many cells are within one pooled std of the best (indistinguishable under tuning noise)
    thr = best["mean"] + cells["std"].median()
    out["cells_within_noise"] = int((cells["mean"] <= thr).sum())
    out["cells_total"] = int(len(cells))
    return out


def conv_block():
    p = os.path.join(RES, "convergence_raw.csv")
    d = pd.read_csv(p)
    out = {"n_rep": int(d.rep.nunique()), "episodes": int(d.episode.max() + 1), "stats": {}}

    def settle(v, tol=0.05):
        ref = np.mean(v[-5:])
        ok = np.abs(np.array(v) - ref) <= tol * ref
        for e in range(len(v)):
            if ok[e:].all():
                return e
        return None

    for (load, mode), g in d.groupby(["load", "mode"]):
        per = {r: settle(h.sort_values("episode").avg_delay.values) for r, h in g.groupby("rep")}
        fin = g[g.episode >= g.episode.max() - 4].groupby("rep").avg_delay.mean()
        m, sd, ci, n = tci(fin.values)
        ref = g.groupby("rep").dijkstra_delay.first().mean()
        e0 = g[g.episode == 0].avg_delay.mean()
        out["stats"][f"{load}|{mode}"] = dict(final=m, ci=ci, std=sd, dijkstra=float(ref), ep0=float(e0),
                                              settled=sum(v is not None for v in per.values()), n=len(per),
                                              settle_eps=[v for v in per.values() if v is not None])
    return out


if __name__ == "__main__":
    SUM["load"] = load_block()
    SUM["load_abilene"] = load_real_block("abilene")
    SUM["load_geant"] = load_real_block("geant")
    SUM["failure"] = failure_block()
    SUM["scalability"] = scal_block()
    SUM["hyper"] = hyper_block()
    SUM["convergence"] = conv_block()
    ov = os.path.join(RES, "overhead.csv")
    SUM["overhead"] = pd.read_csv(ov).to_dict("records") if os.path.exists(ov) else None
    with open(os.path.join(RES, "summary.json"), "w") as f:
        json.dump(SUM, f, indent=1, default=lambda o: o if not isinstance(o, (np.floating, np.integer)) else o.item())
    print("summary.json written")
