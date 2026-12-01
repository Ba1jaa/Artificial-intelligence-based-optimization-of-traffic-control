"""SUMO environment for the RL agent: state, action, reward, safety timings."""
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa: E402
from controllers.fixed_time import GREEN_STATES, ALL_RED  # noqa: E402
from generate_routes import generate  # noqa: E402

CFG = os.path.join(HERE, "intersection.sumocfg")
ROUTE_DIR = os.path.join(ROOT, "routes", "generated")
TLS = "C"

# lanes served by each phase: P1 E-W through, P2 E-W left, P3 N-S through, P4 N-S left
PHASE_LANES = [["E_C_0", "W_C_0"], ["E_C_1", "W_C_1"], ["N_C_0", "S_C_0"], ["N_C_1", "S_C_1"]]
INCOMING = [lane for lanes in PHASE_LANES for lane in lanes]


def queue_bin(q):
    """0-2 cars -> 0, 3-8 -> 1, 9-20 -> 2, 21+ -> 3"""
    return 0 if q <= 2 else 1 if q <= 8 else 2 if q <= 20 else 3


class SumoEnv:
    N_STATES, N_ACTIONS = 4 * 4 ** 4, 4          # 1,024 states, 4 phases

    def __init__(self, reward="queue", gui=False, delta=5, g_min=10, g_max=60,
                 yellow=3, all_red=2, warmup=300, end=3900):
        self.reward_type, self.gui = reward, gui
        self.delta, self.g_min, self.g_max = delta, g_min, g_max
        self.yellow, self.all_red = yellow, all_red
        self.warmup, self.end = warmup, end

    # ---------- episode control ----------
    def reset(self, scenario, seed, tripinfo=None):
        route_file, _ = generate(scenario, seed, ROUTE_DIR)
        cmd = ["sumo-gui" if self.gui else "sumo", "-c", CFG, "-r", route_file,
               "--seed", str(seed), "--time-to-teleport", "-1",
               "--waiting-time-memory", str(self.end), "--no-step-log", "true",
               "--no-warnings", "true", "--start", "--quit-on-end"]
        if tripinfo:
            cmd += ["--tripinfo-output", tripinfo, "--tripinfo-output.write-unfinished", "true"]
        else:
            cmd += ["--tripinfo-output", os.devnull]
        traci.start(cmd)

        self.time, self.phase, self.green_time, self.switches = 0, 0, 0, 0
        self.arrived, self.queue_samples, self.step_queue = 0, [], 0
        traci.trafficlight.setRedYellowGreenState(TLS, GREEN_STATES[0])
        self._run(self.g_min)
        self.green_time = self.g_min
        self.prev_wait = self._total_wait()
        return self.state()

    def close(self):
        traci.close()

    # ---------- RL interface ----------
    def valid_actions(self):
        """All 4 phases, except the current one once it reached maximum green."""
        if self.green_time >= self.g_max:
            return [a for a in range(self.N_ACTIONS) if a != self.phase]
        return list(range(self.N_ACTIONS))

    def step(self, action):
        """Returns (next_state, reward, done, duration in seconds)."""
        start, self.step_queue = self.time, 0
        if action == self.phase:                       # keep green 5 s longer
            self._run(self.delta)
            self.green_time += self.delta
        else:                                          # switch: yellow -> all-red -> new green
            traci.trafficlight.setRedYellowGreenState(TLS, GREEN_STATES[self.phase].replace("G", "y"))
            self._run(self.yellow)
            traci.trafficlight.setRedYellowGreenState(TLS, ALL_RED)
            self._run(self.all_red)
            self.phase = action
            traci.trafficlight.setRedYellowGreenState(TLS, GREEN_STATES[action])
            self._run(self.g_min)
            self.green_time = self.g_min
            self.switches += 1
        return self.state(), self._reward(), self.time >= self.end, self.time - start

    def state(self):
        queues = [sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes) for lanes in PHASE_LANES]
        b = [queue_bin(q) for q in queues]
        return self.phase * 256 + b[0] * 64 + b[1] * 16 + b[2] * 4 + b[3]

    # ---------- helpers ----------
    def _run(self, seconds):
        for _ in range(seconds):
            if self.time >= self.end:
                return
            traci.simulationStep()
            self.time += 1
            q = self._total_queue()
            self.step_queue += q                       # stopped cars, added up every second
            if self.time > self.warmup:
                self.arrived += traci.simulation.getArrivedNumber()
                if self.time % 5 == 0:
                    self.queue_samples.append(q)

    def _total_queue(self):
        return sum(traci.lane.getLastStepHaltingNumber(l) for l in INCOMING)

    def _total_wait(self):
        return sum(traci.vehicle.getAccumulatedWaitingTime(v)
                   for l in INCOMING for v in traci.lane.getLastStepVehicleIDs(l))

    def _reward(self):
        if self.reward_type == "queue":                # R1: stopped cars over the whole step
            return -self.step_queue / self.delta       # (a 15 s step counts 3x a 5 s step)
        wait = self._total_wait()                      # R2: decrease in total waiting time
        r, self.prev_wait = self.prev_wait - wait, wait
        return r

    def metrics(self):
        return {"avg_queue_veh": round(sum(self.queue_samples) / max(len(self.queue_samples), 1), 2),
                "throughput_veh_h": round(self.arrived * 3600 / (self.end - self.warmup)),
                "switches": self.switches}


def waiting_time_from_tripinfo(path, warmup=300):
    trips = [t for t in ET.parse(path).getroot().iter("tripinfo") if float(t.get("depart")) >= warmup]
    wait = [float(t.get("waitingTime")) for t in trips]
    return round(sum(wait) / len(wait), 2), round(max(wait), 1)