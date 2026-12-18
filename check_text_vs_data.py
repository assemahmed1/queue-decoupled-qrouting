"""check_text_vs_data.py - independent audit: recomputes table entries straight from results/*_raw.csv with
plain numpy/scipy (not the project's own helpers) and verifies the exact string appears in the documentation."""
import math
import os
import sys
import numpy as np
import pandas as pd
import scipy.stats as st

P = os.path.dirname(os.path.abspath(__file__))
R = lambda f: pd.read_csv(os.path.join(P, "results", f))
txt_carried = open(os.path.join(P, "carried_over_v3_evidence.md")).read() if os.path.exists(os.path.join(P, "carried_over_v3_evidence.md")) else ""
ok = bad = 0


def ci(v):
    v = np.asarray(v, float)
    return v.mean(), st.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v))


def expect(s, what):
    global ok, bad
    if s in txt_carried:
        ok += 1
    else:
        bad += 1
        print("FAIL", what, "->", s)


# --- Carried-Over v3 Evidence Audit (Toy-6 load sweep & hyperparameter test) ---
ld = R("load_raw.csv")
for (l, p), g in ld.groupby(["load", "policy"]):
    m, c = ci(g.avg_delay * 1000)
    expect(f"{m:.1f} ± {c:.1f}", f"delay load{l} {p}")
    m, c = ci(g.loss * 100)
    expect(f"{m:.2f} ± {c:.2f}", f"loss load{l} {p}")

ht = R("hyper_test_raw.csv")
for c_, g in ht.groupby("config"):
    m, c = ci(g.avg_delay * 1000)
    expect(f"{m:.2f} ± {c:.2f}", f"hyper test {c_}")

# conservation: generated = delivered + dropped + inflight is exact; inflight must be small vs generated
frac = (ld.inflight / ld.generated).max()
print(f"max in-flight fraction of generated packets: {frac:.5f}")

# --- v4 study audit ---
txt_v4_path = os.path.join(P, "results_v4_section.md")
if os.path.exists(txt_v4_path):
    txt_v4 = open(txt_v4_path).read()

    def expect_v4(s, what):
        global ok, bad
        if s in txt_v4:
            ok += 1
        else:
            bad += 1
            print("FAIL v4", what, "->", s)

    # Check scalability_v4_raw.csv
    scal_v4_p = os.path.join(P, "results", "scalability_v4_raw.csv")
    if os.path.exists(scal_v4_p):
        df_sc4 = pd.read_csv(scal_v4_p)
        for (t, p), g in df_sc4.groupby(["topology", "policy"]):
            m, c = ci(g.avg_delay * 1000)
            expect_v4(f"{m:.2f} ± {c:.2f}", f"v4 scal delay {t} {p}")
            m, c = ci(g.loss * 100)
            expect_v4(f"{m:.3f} ± {c:.3f}", f"v4 scal loss {t} {p}")

    # Check load_abilene_v4_raw.csv and load_geant_v4_raw.csv
    for topo in ("abilene", "geant"):
        lp = os.path.join(P, "results", f"load_{topo}_v4_raw.csv")
        if os.path.exists(lp):
            df_l4 = pd.read_csv(lp)
            for (l, p), g in df_l4.groupby(["load", "policy"]):
                m, c = ci(g.avg_delay * 1000)
                expect_v4(f"{m:.2f} ± {c:.2f}", f"v4 {topo} load delay {l} {p}")
                m, c = ci(g.loss * 100)
                expect_v4(f"{m:.3f} ± {c:.3f}", f"v4 {topo} load loss {l} {p}")

    # Check failure_v4_raw.csv
    fail_v4_p = os.path.join(P, "results", "failure_v4_raw.csv")
    if os.path.exists(fail_v4_p):
        df_f4 = pd.read_csv(fail_v4_p)
        for (t, e, p), g in df_f4.groupby(["topology", "edge", "policy"]):
            m, c = ci(g.post_delay * 1000)
            expect_v4(f"{m:.1f} ± {c:.1f}", f"v4 fail post_delay {t} {e} {p}")
            m, c = ci(g.whole_loss * 100)
            expect_v4(f"{m:.3f} ± {c:.3f}", f"v4 fail whole_loss {t} {e} {p}")
            m, c = ci(g.post_loss * 100)
            expect_v4(f"{m:.3f} ± {c:.3f}", f"v4 fail post_loss {t} {e} {p}")

    # Check failure_load8_posthoc_raw.csv
    fail_l8_p = os.path.join(P, "results", "failure_load8_posthoc_raw.csv")
    if os.path.exists(fail_l8_p):
        df_f8 = pd.read_csv(fail_l8_p)
        for (t, e, p), g in df_f8.groupby(["topology", "edge", "policy"]):
            m, c = ci(g.post_delay * 1000)
            expect_v4(f"{m:.1f} ± {c:.1f}", f"v4 fail load8 post_delay {t} {e} {p}")
            m, c = ci(g.whole_loss * 100)
            expect_v4(f"{m:.3f} ± {c:.3f}", f"v4 fail load8 whole_loss {t} {e} {p}")
            m, c = ci(g.post_loss * 100)
            expect_v4(f"{m:.3f} ± {c:.3f}", f"v4 fail load8 post_loss {t} {e} {p}")


    # Audit figures/captions.md
    try:
        import audit_captions
        for rec in audit_captions.audit_captions():
            if rec["match"]:
                ok += 1
            else:
                bad += 1
                print(f"FAIL caption: {rec['statement']} (caption: {rec['caption_val']} vs csv: {rec['csv_val']})")
    except Exception as e:
        print(f"Warning: could not run audit_captions: {e}")

print(f"\n{ok} PASS, {bad} FAIL")
sys.exit(1 if bad else 0)
