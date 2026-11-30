import os, sys, csv

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CFG = os.path.join(HERE, "intersection.sumocfg")
OUT = os.path.join(ROOT, "results", "traci_data.csv")

TLS = "C"
APPROACHES = {"N": "N_C", "E": "E_C", "S": "S_C", "W": "W_C"}
WARMUP, END, EVERY = 300, 3900, 5          # seconds


def read_traffic_light():
    phase = traci.trafficlight.getPhase(TLS)
    state = traci.trafficlight.getRedYellowGreenState(TLS)
    time_left = traci.trafficlight.getNextSwitch(TLS) - traci.simulation.getTime()
    return phase, state, time_left


def read_queues():
    """Stopped cars (speed < 0.1 m/s) on both lanes of each approach."""
    return {name: sum(traci.lane.getLastStepHaltingNumber(f"{edge}_{i}") for i in (0, 1))
            for name, edge in APPROACHES.items()}


def read_vehicles():
    ids = traci.vehicle.getIDList()
    total_wait = sum(traci.vehicle.getAccumulatedWaitingTime(v) for v in ids)
    mean_speed = sum(traci.vehicle.getSpeed(v) for v in ids) / len(ids) if ids else 0.0
    return len(ids), total_wait, mean_speed


def main():
    gui = "--gui" in sys.argv
    traci.start(["sumo-gui" if gui else "sumo", "-c", CFG, "--start"])

    rows = []
    for step in range(1, END + 1):
        traci.simulationStep()
        if step % EVERY:
            continue

        phase, state, time_left = read_traffic_light()
        queues = read_queues()
        n_veh, total_wait, mean_speed = read_vehicles()

        rows.append({
            "time": step, "phase": phase, "state": state, "time_left_s": round(time_left, 1),
            **{f"queue_{k}": v for k, v in queues.items()},
            "queue_total": sum(queues.values()),
            "vehicles": n_veh,
            "total_waiting_s": round(total_wait, 1),
            "mean_speed_ms": round(mean_speed, 2),
        })

        if step % 300 == 0:
            print(f"t={step:5d}s  phase={phase:2d} {state}  queue={sum(queues.values()):3d}  vehicles={n_veh}")

    traci.close()

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    data = [r for r in rows if r["time"] > WARMUP]
    print("\n--- Summary (after 5 min warm-up) ---")
    print("Average queue   :", round(sum(r["queue_total"] for r in data) / len(data), 2), "cars")
    print("Maximum queue   :", max(r["queue_total"] for r in data), "cars")
    print("Average vehicles:", round(sum(r["vehicles"] for r in data) / len(data), 1))
    print("Saved:", OUT)


if __name__ == "__main__":
    main()