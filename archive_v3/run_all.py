"""run_all.py - regenerates everything from scratch (portable; reads seeds/schedule from config/seeds.yaml).
Order matters: the failure experiment reuses the load-16 Q-tables saved by exp_load.py.
Usage: python run_all.py            (full)      python run_all.py --quick   (2 replicates, smoke test)
"""
import os
import subprocess
import sys
import yaml

P = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(P, "config", "seeds.yaml")) as f:
    CFG = yaml.safe_load(f)
REP = CFG["replicates"]

q = "--quick" in sys.argv
n = lambda key, quick=2: str(quick if q else REP[key])

STEPS = [
    ["exp_convergence.py", n("convergence")],
    ["exp_load.py", n("load"), "toy"],
    ["exp_failure.py", n("failure")],
    ["exp_scalability.py", n("scalability")],
    ["exp_load.py", n("load_real"), "abilene"],
    ["exp_load.py", n("load_real"), "geant"],
    ["exp_hyperparams.py"],
    ["exp_overhead.py"],
    ["analyze.py"],
    ["build_text.py"],
    ["plots.py"],
    ["check_text_vs_data.py"],
]

STEP_LOGS = {
    "exp_convergence.py": "convergence.log",
    "failure": "failure.log",
    "scalability": "scalability.log",
    "hyper": "hyper.log",
    "overhead": "overhead.log",
}

for st in STEPS:
    print("\n###", " ".join(st), flush=True)
    cmd_name = st[0]
    if cmd_name == "exp_load.py":
        topo_tag = st[2] if len(st) > 2 else "toy"
        log_name = f"load_{topo_tag}.log" if topo_tag != "toy" else "load.log"
    elif "convergence" in cmd_name:
        log_name = "convergence.log"
    elif "failure" in cmd_name:
        log_name = "failure.log"
    elif "scalability" in cmd_name:
        log_name = "scalability.log"
    elif "hyperparams" in cmd_name:
        log_name = "hyper.log"
    elif "overhead" in cmd_name:
        log_name = "overhead.log"
    else:
        log_name = None

    if log_name:
        log_path = os.path.join(P, "results", log_name)
        with open(log_path, "w") as log_f:
            proc = subprocess.Popen([sys.executable] + st, cwd=P, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                log_f.write(line)
                log_f.flush()
            proc.wait()
            ret = proc.returncode
    else:
        r = subprocess.run([sys.executable] + st, cwd=P)
        ret = r.returncode
    if ret:
        print("FAILED:", st)
        if st[0] != "check_text_vs_data.py":
            sys.exit(ret)
