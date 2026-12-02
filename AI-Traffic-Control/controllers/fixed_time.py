"""Fixed-time (Webster) traffic signal controller."""
import json
import os

import traci

# signal order: N(right,through,left) E(...) S(...) W(...)
GREEN_STATES = [
    "rrrGGrrrrGGr",   # P1 E-W through + right
    "rrrrrGrrrrrG",   # P2 E-W left
    "GGrrrrGGrrrr",   # P3 N-S through + right
    "rrGrrrrrGrrr",   # P4 N-S left
]
ALL_RED = "rrrrrrrrrrrr"

# # Webster green times (s) for P1, P2, P3, P4 (research methodology, section 5.4)
# WEBSTER_PLANS = {
#     "S1": (10, 10, 10, 10),   # cycle  60 s
#     "S2": (30, 10, 30, 10),   # cycle 100 s
#     "S3": (54, 10, 26, 10),   # cycle 120 s
#     "S4": (35, 10, 35, 10),   # cycle 110 s (made for the hourly average)
# }

# Webster green times (s) for P1, P2, P3, P4, written by simulation/calibrate_webster.py
_PLANS_JSON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "results", "webster_plans.json")


def _load_plans():
    try:
        with open(_PLANS_JSON) as f:
            plans = json.load(f)["plans"]
    except (OSError, KeyError, ValueError) as e:
        raise SystemExit(f"Cannot read Webster plans from {_PLANS_JSON} ({e}).\n"
                         "Run: python simulation/calibrate_webster.py")
    return {name: tuple(p["greens"]) for name, p in plans.items()}


WEBSTER_PLANS = _load_plans()


class FixedTimeController:
    def __init__(self, tls_id, greens, yellow=3, all_red=2):
        self.tls_id = tls_id
        self.program = []                      # list of (state, duration)
        for state, green in zip(GREEN_STATES, greens):
            self.program.append((state, green))
            self.program.append((state.replace("G", "y"), yellow))
            self.program.append((ALL_RED, all_red))
        self.index = 0
        self.elapsed = 0
        self.switches = 0

    @property
    def cycle_length(self):
        return sum(d for _, d in self.program)

    def start(self):
        """Call once, before the first simulation step."""
        traci.trafficlight.setRedYellowGreenState(self.tls_id, self.program[0][0])

    def step(self):
        """Call once after every simulation step (1 s)."""
        self.elapsed += 1
        if self.elapsed >= self.program[self.index][1]:
            self.index = (self.index + 1) % len(self.program)
            self.elapsed = 0
            traci.trafficlight.setRedYellowGreenState(self.tls_id, self.program[self.index][0])
            if "G" in self.program[self.index][0]:
                self.switches += 1