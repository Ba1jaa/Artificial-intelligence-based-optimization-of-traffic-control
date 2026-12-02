"""Greedy evaluation of a trained Q-table on S1-S4, seeds 1001-1010 (same traffic as fixed-time).

    python simulation/evaluate_q_learning.py --quick
    python simulation/evaluate_q_learning.py --qtable results/q_table_v1.npy --tag q_v1
"""
import argparse
import csv
import os
import statistics as st
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from controllers.q_learning import QLearningAgent  # noqa: E402
from sumo_env import SumoEnv  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
SCENARIOS = ["S1", "S2", "S3", "S4"]
SEEDS = list(range(1001, 1011))
WARMUP = 300


def los(delay):
    for limit, grade in [(10, "A"), (20, "B"), (35, "C"), (55, "D"), (80, "E")]:
        if delay <= limit:
            return grade
    return "F"


def trip_stats(path):
    """Same filter as run_fixed_time.py: only vehicles that departed after the warm-up."""
    trips = [t for t in ET.parse(path).getroot().iter("tripinfo") if float(t.get("depart")) >= WARMUP]
    wait = [float(t.get("waitingTime")) for t in trips]
    loss = [float(t.get("timeLoss")) for t in trips]
    return len(trips), sum(wait) / len(wait), max(wait), sum(loss) / len(loss)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qtable", default=os.path.join(RESULTS, "q_table_queue.npy"))
    ap.add_argument("--tag", default="q_learning")
    ap.add_argument("--quick", action="store_true", help="2 seeds only")
    ap.add_argument("--gui", action="store_true")
    args = ap.parse_args()

    seeds = SEEDS[:2] if args.quick else SEEDS
    agent = QLearningAgent(epsilon=0.0)
    agent.load(args.qtable)
    env = SumoEnv(reward="queue", gui=args.gui)
    out = os.path.join(RESULTS, f"{args.tag}_runs.csv")
    summary = {}

    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["controller", "scenario", "seed", "cycle_s", "vehicles", "avg_waiting_time_s",
                    "max_waiting_time_s", "avg_queue_veh", "max_queue_veh", "throughput_veh_h",
                    "avg_time_loss_s", "los", "switches"])
        for sc in SCENARIOS:
            rows = []
            for seed in seeds:
                trip = os.path.join(RESULTS, "tripinfo_eval.xml")
                state, done = env.reset(sc, seed, trip), False
                while not done:
                    action = agent.act(state, env.valid_actions(), greedy=True)
                    state, _, done, _ = env.step(action)
                m = env.metrics()
                env.close()
                n, wait, max_wait, loss = trip_stats(trip)
                row = [args.tag, sc, seed, "", n, round(wait, 2), round(max_wait, 1), m["avg_queue_veh"],
                       m.get("max_queue_veh", ""), m["throughput_veh_h"], round(loss, 2), los(loss), m["switches"]]
                w.writerow(row)
                f.flush()
                rows.append(row)
                print(f"{sc} seed {seed}: wait {wait:6.1f}s  queue {m['avg_queue_veh']:5.1f}  "
                      f"thr {m['throughput_veh_h']}  switches {m['switches']}")
            summary[sc] = rows

    print(f"\nSaved {os.path.relpath(out, ROOT)}\n")
    print(f"{'scen':4} {'wait (s)':>9} {'max wait':>9} {'queue':>7} {'thr veh/h':>10} {'delay (s)':>10} {'switches':>9}")
    for sc, rows in summary.items():
        col = lambda i: st.mean(float(r[i]) for r in rows)
        print(f"{sc:4} {col(5):9.1f} {col(6):9.1f} {col(7):7.1f} {col(9):10.0f} {col(10):10.1f} {col(12):9.0f}")


if __name__ == "__main__":
    main()
    