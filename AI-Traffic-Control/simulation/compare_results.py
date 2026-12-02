"""Compare fixed-time with the Q-learning variants; write a summary table and graphs.

    python simulation/compare_results.py
"""
import csv
import math
import os
import statistics as st
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS, GRAPHS = os.path.join(ROOT, "results"), os.path.join(ROOT, "graphs")
os.makedirs(GRAPHS, exist_ok=True)

SCENARIOS = ["S1", "S2", "S3", "S4"]
METRICS = [("avg_waiting_time_s", "Average waiting time (s)", True),
           ("max_waiting_time_s", "Maximum waiting time (s)", True),
           ("avg_queue_veh", "Average queue (vehicles)", True),
           ("avg_time_loss_s", "Average delay (s)", True),
           ("throughput_veh_h", "Throughput (veh/h)", False)]      # False = higher is better
# (name, runs file, training log, colour)
CONTROLLERS = [
    ("Fixed-time", "fixed_time_runs.csv", None, "#0072B2"),
    ("Q-learning, queue reward", "q_v1_runs.csv", "q_training_v1.csv", "#E69F00"),
    ("Q-learning, wait reward", "q_wait_runs.csv", "q_training_wait.csv", "#009E73"),
    ("Q-learning, wait reward, gamma 0.97", "q_wait_g97_runs.csv", "q_training_q_wait_g97.csv", "#CC79A7"),
]
T_CRIT_10 = 2.262          # two-sided 5% critical value, 9 degrees of freedom (10 seeds)


def load(path):
    data = defaultdict(dict)                        # data[scenario][seed] = row
    with open(path) as f:
        for r in csv.DictReader(f):
            data[r["scenario"]][int(r["seed"])] = r
    return data


def main():
    ctrl = []
    for name, runs, log, colour in CONTROLLERS:
        p = os.path.join(RESULTS, runs)
        if os.path.isfile(p):
            ctrl.append({"name": name, "data": load(p), "log": log, "colour": colour})
        else:
            print(f"(skipping {name}: {runs} not found)")
    fixed = ctrl[0]
    for c in ctrl:
        for sc in SCENARIOS:
            n = len(c["data"][sc])
            if n < 10:
                print(f"WARNING: {c['name']} {sc} has only {n} seeds")

    # ---- summary table ----
    rows, stats = [], {}
    for c in ctrl:
        for sc in SCENARIOS:
            for key, _, lower_better in METRICS:
                vals = [float(r[key]) for r in c["data"][sc].values()]
                mean, sd = st.mean(vals), (st.stdev(vals) if len(vals) > 1 else 0.0)
                stats[(c["name"], sc, key)] = (mean, sd)
                change = wins = t_stat = sig = ""
                if c is not fixed:
                    seeds = sorted(set(fixed["data"][sc]) & set(c["data"][sc]))
                    a = [float(fixed["data"][sc][s][key]) for s in seeds]
                    b = [float(c["data"][sc][s][key]) for s in seeds]
                    d = [y - x for x, y in zip(a, b)]
                    change = round(100 * (st.mean(b) - st.mean(a)) / st.mean(a), 1)
                    wins = f"{sum((y < x) if lower_better else (y > x) for x, y in zip(a, b))}/{len(seeds)}"
                    if len(d) > 1 and st.stdev(d) > 0:
                        t_stat = round(st.mean(d) / (st.stdev(d) / math.sqrt(len(d))), 2)
                        sig = ("yes" if abs(t_stat) > T_CRIT_10 else "no") if len(d) == 10 else "n/a"
                rows.append([c["name"], sc, key, round(mean, 2), round(sd, 2), change, wins, t_stat, sig])

    out = os.path.join(RESULTS, "comparison_summary.csv")
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["controller", "scenario", "metric", "mean", "std", "change_pct_vs_fixed",
                    "seeds_better", "paired_t", "significant_5pct"])
        w.writerows(rows)

    print(f"\n{'scenario':8} {'controller':38} {'wait s':>7} {'chg%':>6} {'wins':>5} {'sig':>4} "
          f"{'maxwait':>8} {'queue':>6} {'thr':>6}")
    for sc in SCENARIOS:
        for c in ctrl:
            g = lambda k: stats[(c["name"], sc, k)][0]
            r = next(x for x in rows if x[0] == c["name"] and x[1] == sc and x[2] == "avg_waiting_time_s")
            print(f"{sc:8} {c['name']:38} {g('avg_waiting_time_s'):7.1f} {str(r[5]):>6} {str(r[6]):>5} "
                  f"{str(r[8]):>4} {g('max_waiting_time_s'):8.0f} {g('avg_queue_veh'):6.1f} {g('throughput_veh_h'):6.0f}")
        print()

    # ---- graph 1: grouped bars ----
    fig, axes = plt.subplots(1, 5, figsize=(21, 4.2))
    k, width = len(ctrl), 0.8 / len(ctrl)
    for ax, (key, label, _) in zip(axes, METRICS):
        for i, c in enumerate(ctrl):
            xs = [j - 0.4 + width * (i + 0.5) for j in range(len(SCENARIOS))]
            ax.bar(xs, [stats[(c["name"], s, key)][0] for s in SCENARIOS], width * 0.9,
                   yerr=[stats[(c["name"], s, key)][1] for s in SCENARIOS],
                   color=c["colour"], label=c["name"], capsize=2, error_kw={"lw": 0.8})
        ax.set_xticks(range(len(SCENARIOS)))
        ax.set_xticklabels(SCENARIOS)
        ax.set_title(label, fontsize=10)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Fixed-time and Q-learning (mean ± std over seeds 1001–1010)")
    fig.tight_layout()
    fig.savefig(os.path.join(GRAPHS, "comparison.png"), dpi=200)

    # ---- graph 2: learning curves (queue per training episode, moving average) ----
    fig, axes = plt.subplots(1, 3, figsize=(15, 4), sharey=False)
    for ax, sc in zip(axes, ["S1", "S2", "S3"]):
        for c in ctrl[1:]:
            p = os.path.join(RESULTS, c["log"]) if c["log"] else None
            if not p or not os.path.isfile(p):
                continue
            pts = [(int(r["episode"]), float(r["avg_queue_veh"]))
                   for r in csv.DictReader(open(p)) if r["scenario"] == sc]
            sm = [(pts[i][0], st.mean(q for _, q in pts[max(0, i - 9):i + 1])) for i in range(len(pts))]
            ax.plot(*zip(*sm), color=c["colour"], lw=1.6, label=c["name"])
        ax.axhline(stats[("Fixed-time", sc, "avg_queue_veh")][0], color=fixed["colour"], ls="--", lw=1.4,
                   label="Fixed-time (evaluation)")
        ax.set_title(f"{sc}: average queue during training")
        ax.set_xlabel("Training episode")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_ylabel("Average queue (vehicles)")
    axes[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(GRAPHS, "learning_curves.png"), dpi=200)
    print("Saved results/comparison_summary.csv, graphs/comparison.png, graphs/learning_curves.png")


if __name__ == "__main__":
    main()