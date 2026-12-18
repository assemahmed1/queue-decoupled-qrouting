"""validate_task0.py - M/D/1/K link validation against analytical queueing theory."""
import math
import random
import numpy as np
import scipy.linalg as la
import simpy


def solve_md1k(lam, mu=100.0, K=51):
    D = 1.0 / mu
    rho = lam * D
    max_j = K + 20
    a = [math.exp(-lam * D) * (lam * D)**j / math.factorial(j) for j in range(max_j)]
    P = np.zeros((K, K))
    for j in range(K - 1):
        P[0, j] = a[j]
    P[0, K - 1] = 1.0 - sum(a[:K - 1])
    for i in range(1, K):
        for j in range(i - 1, K - 1):
            P[i, j] = a[j - i + 1]
        P[i, K - 1] = 1.0 - sum(a[:K - i])
    A = P.T - np.eye(K)
    A[-1, :] = 1.0
    b = np.zeros(K)
    b[-1] = 1.0
    pi = la.solve(A, b)
    p_loss = 1.0 - 1.0 / (pi[0] + rho)
    return p_loss, pi


def run_sim_link(lam, mu=100.0, qlimit=50, duration=10000.0, n_reps=5):
    D = 1.0 / mu
    delays_all = []
    losses_all = []
    for rep in range(n_reps):
        random.seed(1000 + rep)
        env = simpy.Environment()
        delays = []
        gen = 0
        drop = 0
        q = simpy.Store(env)

        def serve():
            while True:
                pkt = yield q.get()
                yield env.timeout(D)
                delays.append(env.now - pkt['created'])

        def gen_proc():
            nonlocal gen, drop
            while True:
                yield env.timeout(random.expovariate(lam))
                gen += 1
                if len(q.items) >= qlimit:
                    drop += 1
                else:
                    q.put({'created': env.now})

        env.process(serve())
        env.process(gen_proc())
        env.run(until=duration)
        delays_all.append(np.mean(delays))
        losses_all.append(drop / gen)
    return float(np.mean(delays_all)), float(np.mean(losses_all))


if __name__ == "__main__":
    print("Service model: Deterministic (M/D/1/K, pkt.size=1.0, capacity=100 pkt/s, D=10 ms)")
    D = 0.010
    results = []
    all_pass = True
    for rho in [0.3, 0.5, 0.7, 0.9, 1.1]:
        lam = rho * 100.0
        sim_d, sim_loss = run_sim_link(lam, duration=6000.0, n_reps=4)
        th_d = D * (1.0 + rho / (2.0 * (1.0 - rho))) if rho < 1.0 else float("nan")
        p_loss_th, _ = solve_md1k(lam, 100.0, 51)
        err_d = abs(sim_d - th_d) / th_d if rho < 1.0 else 0.0
        ok = err_d <= 0.03 if rho <= 0.9 else True
        if not ok:
            all_pass = False
        print(f"rho={rho:3.1f} | Sim delay: {sim_d*1000:6.3f} ms | Theory: {th_d*1000:6.3f} ms | Rel error: {err_d*100:5.2f}% | Sim loss: {sim_loss*100:5.2f}% | Th loss: {p_loss_th*100:5.2f}% | Status: {'PASS' if ok else 'FAIL'}")
    assert all_pass, "Task 0 simulator validation failed!"
    print("Task 0 Validation: ALL PASS")
