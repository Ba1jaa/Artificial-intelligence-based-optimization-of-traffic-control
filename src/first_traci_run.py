"""Day 3: run the intersection through TraCI and print the queue every 5 minutes.

Usage (from the repo root):
    python3 src/first_traci_run.py          # headless (fast)
    python3 src/first_traci_run.py --gui    # with sumo-gui
"""
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa: E402

CFG = os.path.join(os.path.dirname(__file__), "..", "sumo", "single_intersection", "intersection.sumocfg")
INCOMING = ["N_C", "E_C", "S_C", "W_C"]

binary = "sumo-gui" if "--gui" in sys.argv else "sumo"
traci.start([binary, "-c", CFG, "--start", "--quit-on-end"])

lanes = [f"{e}_{i}" for e in INCOMING for i in (0, 1)]
total_queue, samples = 0, 0
while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
    t = traci.simulation.getTime()
    if t % 5 == 0:
        q = sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes)
        if t > 300:                       # skip 300 s warm-up
            total_queue += q
            samples += 1
        if t % 300 == 0:
            phase = traci.trafficlight.getPhase("C")
            print(f"t={int(t):5d} s  phase={phase:2d}  halting vehicles={q:3d}")
    if t >= 3900:
        break
traci.close()
print(f"\nAverage queue (after warm-up): {total_queue / max(samples, 1):.1f} vehicles")
