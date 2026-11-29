"""Day 3: summarise tripinfo.xml (first fixed-time numbers).

Usage (from the repo root):
    python3 src/read_tripinfo.py
"""
import os
import xml.etree.ElementTree as ET

PATH = os.path.join(os.path.dirname(__file__), "..", "sumo", "single_intersection", "output", "tripinfo.xml")
WARMUP = 300

trips = [t for t in ET.parse(PATH).getroot().iter("tripinfo") if float(t.get("depart")) >= WARMUP]
n = len(trips)
wait = [float(t.get("waitingTime")) for t in trips]
loss = [float(t.get("timeLoss")) for t in trips]
dur = [float(t.get("duration")) for t in trips]

print(f"Vehicles (departed after warm-up): {n}")
print(f"Average waiting time : {sum(wait) / n:6.1f} s/veh")
print(f"Maximum waiting time : {max(wait):6.1f} s")
print(f"Average time loss    : {sum(loss) / n:6.1f} s/veh")
print(f"Average travel time  : {sum(dur) / n:6.1f} s/veh")
