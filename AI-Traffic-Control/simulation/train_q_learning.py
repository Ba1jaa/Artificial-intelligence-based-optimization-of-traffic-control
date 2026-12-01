"""Train the tabular Q-learning agent in SUMO.

    python simulation/train_q_learning.py --episodes 20              # first test
    python simulation/train_q_learning.py --episodes 200             # initial training
    python simulation/train_q_learning.py --episodes 200 --reward wait
"""
import argparse
import csv
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from controllers.q_learning import QLearningAgent  # noqa: E402
from sumo_env import SumoEnv, waiting_time_from_tripinfo  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
TRAIN_SCENARIOS = ["S1", "S2", "S3", "S3m"]        # S4 is kept unseen for testing


def run_episode(env, agent, scenario, seed, learn=True, tripinfo=None):
    state = env.reset(scenario, seed, tripinfo)
    total_reward, done = 0.0, False
    while not done:
        valid = env.valid_actions()
        action = agent.act(state, valid, greedy=not learn)
        next_state, reward, done, duration = env.step(action)   # duration = seconds simulated
        if learn:
            # keep green: 5 s -> 1 step | switch: 3 s yellow + 2 s all-red + 10 s green = 15 s -> 3 steps
            agent.update(state, action, reward, next_state, env.valid_actions(), done,
                         steps=duration / env.delta)
        state, total_reward = next_state, total_reward + reward
    m = env.metrics()
    env.close()
    return total_reward, m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=200)
    ap.add_argument("--reward", choices=["queue", "wait"], default="queue")
    ap.add_argument("--gui", action="store_true")
    args = ap.parse_args()

    os.makedirs(RESULTS, exist_ok=True)
    env = SumoEnv(reward=args.reward, gui=args.gui)
    agent = QLearningAgent(alpha=0.1, gamma=0.9, epsilon=1.0)
    q_path = os.path.join(RESULTS, f"q_table_{args.reward}.npy")
    log_path = os.path.join(RESULTS, f"q_training_{args.reward}.csv")
    rng = random.Random(42)
    decay_episodes = int(0.7 * args.episodes)     # epsilon 1.0 -> 0.05 over first 70 %

    with open(log_path, "w", newline="") as f:
        log = csv.writer(f)
        log.writerow(["episode", "scenario", "seed", "epsilon", "total_reward",
                      "avg_queue_veh", "throughput_veh_h", "switches", "visited_states", "seconds"])
        for ep in range(1, args.episodes + 1):
            agent.epsilon = max(0.05, 1.0 - 0.95 * (ep - 1) / max(decay_episodes, 1))
            scenario, seed = rng.choice(TRAIN_SCENARIOS), ep        # training seeds 1, 2, 3 ...
            t0 = time.time()
            total_reward, m = run_episode(env, agent, scenario, seed, learn=True)
            log.writerow([ep, scenario, seed, round(agent.epsilon, 3), round(total_reward, 1),
                          m["avg_queue_veh"], m["throughput_veh_h"], m["switches"],
                          agent.visited_states(), round(time.time() - t0, 1)])
            f.flush()
            print(f"ep {ep:3d} {scenario:3s} eps={agent.epsilon:.2f} reward={total_reward:9.0f} "
                  f"queue={m['avg_queue_veh']:5.1f} switches={m['switches']:3d} states={agent.visited_states()}")
            if ep % 10 == 0:
                agent.save(q_path)
    agent.save(q_path)
    print(f"\nSaved {os.path.relpath(q_path, ROOT)} and {os.path.relpath(log_path, ROOT)}")

    # quick greedy test on the first evaluation seed (not used in training)
    print("\nGreedy test, seed 1001:")
    for scenario in ["S1", "S2", "S3", "S4"]:
        trip = os.path.join(RESULTS, f"tripinfo_q_{scenario}.xml")
        _, m = run_episode(env, agent, scenario, 1001, learn=False, tripinfo=trip)
        wait, max_wait = waiting_time_from_tripinfo(trip)
        print(f"  {scenario}: avg wait {wait:6.1f} s | max wait {max_wait:6.1f} s | "
              f"queue {m['avg_queue_veh']:5.1f} | throughput {m['throughput_veh_h']} | switches {m['switches']}")


if __name__ == "__main__":
    main()