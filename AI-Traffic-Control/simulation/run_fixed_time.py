"""Run the fixed-time controller on scenarios S1-S4 and save the results as CSV.

    python simulation/run_fixed_time.py            # 4 scenarios x 10 seeds
    python simulation/run_fixed_time.py --quick    # 4 scenarios x 1 seed (test)
    python simulation/run_fixed_time.py --gui --quick
"""
import csv
import os
import statistics
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa: E402
from controllers.fixed_time import FixedTimeController, WEBSTER_PLANS  # noqa: E402
from generate_routes import generate  # noqa: E402

CFG = os.path.join(HERE, "intersection.sumocfg")
ROUTE_DIR = os.path.join(ROOT, "routes", "generated")
RESULTS = os.path.join(ROOT, "results")
TLS = "C"
LANES = [f"{e}_{i}" for e in ("N_C", "E_C", "S_C", "W_C") for i in (0, 1)]
WARMUP, END, SAMPLE = 300, 3900, 5


def level_of_service(delay):
    for grade, limit in (("A", 10), ("B", 20), ("C", 35), ("D", 55), ("E", 80)):
        if delay <= limit:
            return grade
    return "F"


def run_one(scenario, seed, gui=False):
    route_file, _ = generate(scenario, seed, ROUTE_DIR)
    tripinfo = os.path.join(RESULTS, f"tripinfo_{scenario}_{seed}.xml")

    traci.start(["sumo-gui" if gui else "sumo", "-c", CFG,
                 "-r", route_file,
                 "--tripinfo-output", tripinfo,
                 "--tripinfo-output.write-unfinished", "true",
                 "--time-to-teleport", "-1",
                 "--seed", str(seed),
                 "--no-step-log", "true", "--start", "--quit-on-end"])

    controller = FixedTimeController(TLS, WEBSTER_PLANS[scenario])
    controller.start()

    queue_samples, max_queue, arrived = [], 0, 0
    for step in range(1, END + 1):
        traci.simulationStep()
        controller.step()
        if step > WARMUP:
            arrived += traci.simulation.getArrivedNumber()       # throughput
            if step % SAMPLE == 0:
                q = sum(traci.lane.getLastStepHaltingNumber(l) for l in LANES)
                queue_samples.append(q)                         # queue length
                max_queue = max(max_queue, q)
    traci.close()

    # waiting time and delay from tripinfo (cars that entered after warm-up)
    trips = [t for t in ET.parse(tripinfo).getroot().iter("tripinfo")
             if float(t.get("depart")) >= WARMUP]
    wait = [float(t.get("waitingTime")) for t in trips]
    loss = [float(t.get("timeLoss")) for t in trips]
    avg_loss = sum(loss) / len(loss)

    return {
        "controller": "fixed_time",
        "scenario": scenario,
        "seed": seed,
        "cycle_s": controller.cycle_length,
        "vehicles": len(trips),
        "avg_waiting_time_s": round(sum(wait) / len(wait), 2),
        "max_waiting_time_s": round(max(wait), 1),
        "avg_queue_veh": round(sum(queue_samples) / len(queue_samples), 2),
        "max_queue_veh": max_queue,
        "throughput_veh_h": round(arrived * 3600 / (END - WARMUP)),
        "avg_time_loss_s": round(avg_loss, 2),
        "los": level_of_service(avg_loss),
    }


def save_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    quick, gui = "--quick" in sys.argv, "--gui" in sys.argv
    seeds = [1001] if quick else list(range(1001, 1011))
    os.makedirs(RESULTS, exist_ok=True)

    runs = []
    for scenario in WEBSTER_PLANS:
        for seed in seeds:
            r = run_one(scenario, seed, gui)
            runs.append(r)
            print(f"{scenario} seed {seed}: wait {r['avg_waiting_time_s']:6.1f} s | "
                  f"queue {r['avg_queue_veh']:5.1f} | throughput {r['throughput_veh_h']} veh/h | LOS {r['los']}")
    save_csv(os.path.join(RESULTS, "fixed_time_runs.csv"), runs)

    # mean and standard deviation per scenario
    summary = []
    for scenario in WEBSTER_PLANS:
        rs = [r for r in runs if r["scenario"] == scenario]
        row = {"controller": "fixed_time", "scenario": scenario, "runs": len(rs)}
        for key in ("avg_waiting_time_s", "avg_queue_veh", "throughput_veh_h", "avg_time_loss_s"):
            vals = [r[key] for r in rs]
            row[f"{key}_mean"] = round(statistics.mean(vals), 2)
            row[f"{key}_std"] = round(statistics.stdev(vals), 2) if len(vals) > 1 else 0.0
        row["los"] = level_of_service(row["avg_time_loss_s_mean"])
        summary.append(row)
    save_csv(os.path.join(RESULTS, "fixed_time_summary.csv"), summary)

    print("\nSaved results/fixed_time_runs.csv and results/fixed_time_summary.csv")


if __name__ == "__main__":
    main()