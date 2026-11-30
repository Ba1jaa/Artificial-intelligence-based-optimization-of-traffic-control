import os
import sys

import traci
from sumolib import checkBinary

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "intersection.sumocfg")
TLS = "C"
USE_GUI = True          # set to False to run without a window (faster, errors print in terminal)
SIM_STEPS = 600         # 10 minutes at 1 s per step

# Stop early with a clear message instead of TraCI retrying forever
if not os.path.isfile(CFG):
    sys.exit(f"Config file not found:\n  {CFG}\nCreate it, or change CFG to the correct path.")

# checkBinary finds the real SUMO program (uses SUMO_HOME)
cmd = [checkBinary("sumo-gui" if USE_GUI else "sumo"), "-c", CFG]
if USE_GUI:
    cmd += ["--start", "--quit-on-end", "--delay", "100"]   # GUI-only options

traci.start(cmd)

try:
    for step in range(1, SIM_STEPS + 1):
        traci.simulationStep()

        if step == 120:
            traci.trafficlight.setPhase(TLS, 6)           # index 6 = P3, N-S straight + right green
            print("t=120 s: switched to N-S green (phase 6)")

        if step == 300:
            traci.trafficlight.setPhaseDuration(TLS, 40)  # remaining time of the current phase = 40 s
            print("t=300 s: current phase set to 40 s remaining")

        if traci.simulation.getMinExpectedNumber() == 0:
            print(f"t={step} s: no vehicles left, stopping")
            break
finally:
    traci.close()       # always close, even after an error or Ctrl+C
