import os, sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "intersection.sumocfg")

traci.start(["sumo", "-c", CFG])
print("Connected! TraCI version:", traci.getVersion())

for _ in range(10):
    traci.simulationStep()
    print("time =", traci.simulation.getTime())

traci.close()
print("Connection closed.")