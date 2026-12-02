#!/usr/bin/env python3
"""
Measure the saturation flow of the intersection in SUMO and recalculate the
Webster fixed-time plans for S1-S4 (Research Methodology, section 5.4).

Usage (from the AI-Traffic-Control folder, venv active):
    python simulation/calibrate_webster.py
    python simulation/calibrate_webster.py --net network/intersection.net.xml

Only recompute the plans from given values (no SUMO run):
    python simulation/calibrate_webster.py --sat-thru 1800 --sat-left 1700 --lost 5

Outputs:
    results/webster_plans.json        cycle + greens per scenario
    network/tll_fixed_<S>.xml         one fixed-time program per scenario
"""
import argparse
import json
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEFAULT_NET = os.path.join(ROOT, "network", "intersection.net.xml")

TLS = "C"
YELLOW, ALL_RED = 3, 2
YAR = YELLOW + ALL_RED              # 5 s change interval after every green
MIN_GREEN = 10
CYCLE_MIN, CYCLE_MAX = 60, 150
TARGET_X = 0.90          # grow the cycle until every phase is at or below this degree of saturation

# Turning split (methodology 5.1): lane 0 = through + right, lane 1 = left
SHARE_LANE0 = 0.70 + 0.15
SHARE_LANE1 = 0.15

# Demand per approach in veh/h: (E-W, N-S). S4 is designed for the 600/600 average.
SCENARIOS = {
    "S1": [(300, 300)],
    "S2": [(550, 550)],
    "S3": [(850, 400)],
    "S4": [(600, 600)],
}
S4_PERIODS = [(550, 550), (850, 400), (400, 850)]     # used only to report X per 20-min period

# Plans currently used (methodology table 5.4), for comparison
OLD_PLANS = {
    "S1": (60, [10, 10, 10, 10]),
    "S2": (100, [30, 10, 30, 10]),
    "S3": (120, [54, 10, 26, 10]),
    "S4": (110, [35, 10, 35, 10]),
}

# Link indices (from tll.xml): N 0-2, E 3-5, S 6-8, W 9-11, each right/straight/left
PHASE_LINKS = {
    "P1": [3, 4, 9, 10],    # E-W through + right
    "P2": [5, 11],          # E-W left
    "P3": [0, 1, 6, 7],     # N-S through + right
    "P4": [2, 8],           # N-S left
}
N_LINKS = 12

# Saturation test: only the West approach gets traffic, all its movements green together
TEST_GREEN = 40
TEST_CYCLE = 80             # 40 s green, 3 s yellow, 37 s red
TEST_END = 3600
TEST_WARMUP = 400
MIN_QUEUE_AT_GREEN = 8      # only use greens that start with a real queue
TEST_LANES = ["W_C_0", "W_C_1"]


# ---------------------------------------------------------------------------
# 1. Saturation flow measurement in SUMO
# ---------------------------------------------------------------------------
def write_test_routes(path):
    with open(path, "w") as f:
        f.write("""<routes>
    <vType id="car" vClass="passenger"/>
    <route id="WE" edges="W_C C_E"/>
    <route id="WS" edges="W_C C_S"/>
    <route id="WN" edges="W_C C_N"/>
    <flow id="thru"  type="car" route="WE" begin="0" end="%d" vehsPerHour="1650" departLane="0" departSpeed="max"/>
    <flow id="right" type="car" route="WS" begin="0" end="%d" vehsPerHour="350"  departLane="0" departSpeed="max"/>
    <flow id="left"  type="car" route="WN" begin="0" end="%d" vehsPerHour="2000" departLane="1" departSpeed="max"/>
</routes>
""" % (TEST_END, TEST_END, TEST_END))


def measure(net_file):
    import traci
    from sumolib import checkBinary

    tmp = tempfile.mkdtemp(prefix="satflow_")
    routes = os.path.join(tmp, "satflow.rou.xml")
    write_test_routes(routes)

    traci.start([checkBinary("sumo"), "-n", net_file, "-r", routes,
                 "--step-length", "1", "--time-to-teleport", "-1",
                 "--no-step-log", "true", "--no-warnings", "true"])
    try:
        links = traci.trafficlight.getControlledLinks(TLS)
        west_idx = [i for i, l in enumerate(links) if l and l[0][0].startswith("W_C_")]
        if not west_idx:
            sys.exit("Could not find links from W_C at traffic light 'C'. Check the network.")

        def state(ch):
            return "".join(ch if i in west_idx else "r" for i in range(N_LINKS))

        prev = {ln: set() for ln in TEST_LANES}
        cycles = []          # each: {lane: {"queue": n, "green": [t...], "yellow": k}}
        cur = None
        last_state = None

        for _ in range(TEST_END):
            t = traci.simulation.getTime()
            pos = int(t) % TEST_CYCLE
            if pos == 0:
                cur = {ln: {"queue": traci.lane.getLastStepHaltingNumber(ln),
                            "green": [], "yellow": 0} for ln in TEST_LANES}
                cur["start"] = t
                cycles.append(cur)
            s = state("G") if pos < TEST_GREEN else state("y") if pos < TEST_GREEN + YELLOW else state("r")
            if s != last_state:
                traci.trafficlight.setRedYellowGreenState(TLS, s)
                last_state = s

            traci.simulationStep()
            t_end = traci.simulation.getTime()

            for ln in TEST_LANES:
                now = set(traci.lane.getLastStepVehicleIDs(ln))
                if cur is not None:
                    for v in prev[ln] - now:
                        try:
                            road = traci.vehicle.getRoadID(v)
                        except traci.TraCIException:
                            road = ":"                      # already left the network
                        if road == "W_C":
                            continue                        # lane change, not a crossing
                        rel = t_end - cur["start"]
                        if rel <= TEST_GREEN:
                            cur[ln]["green"].append(rel)
                        elif rel <= TEST_GREEN + YELLOW:
                            cur[ln]["yellow"] += 1
                prev[ln] = now
    finally:
        traci.close()

    result = {}
    for ln in TEST_LANES:
        used = [c[ln] for c in cycles
                if c["start"] >= TEST_WARMUP and c[ln]["queue"] >= MIN_QUEUE_AT_GREEN
                and len(c[ln]["green"]) >= 8]
        if len(used) < 5:
            sys.exit(f"Too few saturated greens on {ln} ({len(used)}). Check the test traffic.")
        span = sum(c["green"][-1] - c["green"][3] for c in used)
        count = sum(len(c["green"]) - 4 for c in used)
        h = span / count                                    # saturation headway (s/veh)
        t4 = sum(c["green"][3] for c in used) / len(used)   # time until 4th car crossed
        startup = max(0.0, t4 - 4 * h)                      # start-up lost time
        yellow_used = min(YELLOW, h * sum(c["yellow"] for c in used) / len(used))
        result[ln] = {
            "sat_flow": 3600 / h,
            "headway": h,
            "startup_lost": startup,
            "yellow_used": yellow_used,
            "lost_per_phase": startup + YAR - yellow_used,
            "greens_used": len(used),
        }
    return result


# ---------------------------------------------------------------------------
# 2. Webster plans
# ---------------------------------------------------------------------------
def flow_ratios(ew, ns, s0, s1):
    return [SHARE_LANE0 * ew / s0, SHARE_LANE1 * ew / s1,
            SHARE_LANE0 * ns / s0, SHARE_LANE1 * ns / s1]


def webster_for_cycle(ew, ns, s0, s1, tl0, tl1, cycle=None):
    y = flow_ratios(ew, ns, s0, s1)
    tl = [tl0, tl1, tl0, tl1]
    L = sum(tl)
    Y = sum(y)
    c0 = (1.5 * L + 5) / (1 - Y) if Y < 1 else float("inf")
    if cycle is None:
        cycle = int(min(CYCLE_MAX, max(CYCLE_MIN, math.ceil(c0 / 10) * 10))) if Y < 1 else CYCLE_MAX

    # displayed green = effective green + lost time - change interval
    total_green = cycle - 4 * YAR
    eff_total = cycle - L
    disp = [y[i] / Y * eff_total + tl[i] - YAR for i in range(4)]

    fixed = {}
    while True:
        low = [i for i in range(4) if i not in fixed and disp[i] < MIN_GREEN]
        if not low:
            break
        for i in low:
            fixed[i] = MIN_GREEN
        rest = [i for i in range(4) if i not in fixed]
        # share the remaining effective green in proportion to y, then convert back
        eff_left = eff_total - sum(MIN_GREEN + YAR - tl[i] for i in fixed)
        ysum = sum(y[i] for i in rest)
        for i in rest:
            disp[i] = y[i] / ysum * eff_left + tl[i] - YAR
        for i, v in fixed.items():
            disp[i] = v

    greens = [int(round(g)) for g in disp]
    greens[greens.index(max(greens))] += total_green - sum(greens)
    return {"C0": c0, "cycle": cycle, "greens": greens, "Y": Y, "L": L}

def webster(ew, ns, s0, s1, tl0, tl1):
    """Webster plan, then lengthen the cycle until no phase is over TARGET_X."""
    plan = webster_for_cycle(ew, ns, s0, s1, tl0, tl1)
    while plan["cycle"] + 10 <= CYCLE_MAX:
        x = saturation_degree(ew, ns, plan["cycle"], plan["greens"], s0, s1, tl0, tl1)
        if max(x) <= TARGET_X:
            break
        plan = webster_for_cycle(ew, ns, s0, s1, tl0, tl1, plan["cycle"] + 10)
    return plan


def saturation_degree(ew, ns, cycle, greens, s0, s1, tl0, tl1):
    y = flow_ratios(ew, ns, s0, s1)
    tl = [tl0, tl1, tl0, tl1]
    return [y[i] * cycle / max(0.1, greens[i] + YAR - tl[i]) for i in range(4)]


# ---------------------------------------------------------------------------
# 3. Output
# ---------------------------------------------------------------------------
def phase_state(phase, ch):
    on = PHASE_LINKS[phase]
    return "".join(ch if i in on else "r" for i in range(N_LINKS))


def write_tll(path, name, cycle, greens):
    labels = {"P1": "E-W straight+right", "P2": "E-W left",
              "P3": "N-S straight+right", "P4": "N-S left"}
    lines = ['<additional>',
             f'    <!-- Webster plan {name}: cycle {cycle} s, generated by calibrate_webster.py -->',
             f'    <tlLogic id="{TLS}" type="static" programID="fixed_{name}" offset="0">']
    for p, g in zip(["P1", "P2", "P3", "P4"], greens):
        lines.append(f'        <phase duration="{g}" state="{phase_state(p, "G")}"/>  <!-- {p} {labels[p]} -->')
        lines.append(f'        <phase duration="{YELLOW}"  state="{phase_state(p, "y")}"/>')
        lines.append(f'        <phase duration="{ALL_RED}"  state="{"r" * N_LINKS}"/>')
    lines += ['    </tlLogic>', '</additional>', '']
    with open(path, "w") as f:
        f.write("\n".join(lines))


def fmt_x(xs):
    return " / ".join(f"{x:.2f}" for x in xs)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--net", default=DEFAULT_NET, help="SUMO network file")
    ap.add_argument("--sat-thru", type=float, help="skip measurement: saturation flow lane 0 (veh/h)")
    ap.add_argument("--sat-left", type=float, help="skip measurement: saturation flow lane 1 (veh/h)")
    ap.add_argument("--lost", type=float, default=5.0, help="lost time per phase if measurement is skipped (s)")
    ap.add_argument("--no-write", action="store_true", help="only print, do not write files")
    args = ap.parse_args()

    if args.sat_thru and args.sat_left:
        s0, s1, tl0, tl1 = args.sat_thru, args.sat_left, args.lost, args.lost
        measured = None
        print(f"Using given values: s(thru)={s0:.0f}, s(left)={s1:.0f} veh/h, lost time {args.lost} s/phase\n")
    else:
        if not os.path.isfile(args.net):
            sys.exit(f"Network not found:\n  {args.net}\nUse --net path/to/intersection.net.xml")
        print("Measuring saturation flow in SUMO (about a minute)...")
        measured = measure(args.net)
        m0, m1 = measured["W_C_0"], measured["W_C_1"]
        s0, s1 = m0["sat_flow"], m1["sat_flow"]
        tl0, tl1 = m0["lost_per_phase"], m1["lost_per_phase"]
        print(f"\n{'Lane':<28}{'sat. flow':>10}{'headway':>9}{'start-up':>10}{'yellow used':>13}{'lost/phase':>12}")
        for ln, lab in [("W_C_0", "lane 0 (through + right)"), ("W_C_1", "lane 1 (left)")]:
            m = measured[ln]
            print(f"{lab:<28}{m['sat_flow']:>7.0f} /h{m['headway']:>8.2f}s{m['startup_lost']:>9.1f}s"
                  f"{m['yellow_used']:>12.1f}s{m['lost_per_phase']:>11.1f}s")
        print(f"\nAssumed in methodology: 1800 / 1700 veh/h, 5.0 s lost per phase.")
        for s_meas, s_ass, lab in [(s0, 1800, "through"), (s1, 1700, "left")]:
            diff = (s_meas - s_ass) / s_ass * 100
            flag = "  -> differs by more than 5%, plans must be recalculated" if abs(diff) > 5 else ""
            print(f"  {lab}: {diff:+.1f}%{flag}")

    print(f"\n{'':<4}{'old plan':<26}{'X old (P1/P2/P3/P4)':<28}{'new plan':<26}{'X new':<26}")
    plans = {}
    for name, (demand,) in SCENARIOS.items():
        ew, ns = demand
        w = webster(ew, ns, s0, s1, tl0, tl1)
        oc, og = OLD_PLANS[name]
        periods = S4_PERIODS if name == "S4" else [demand]
        for k, (pe, pn) in enumerate(periods):
            xo = saturation_degree(pe, pn, oc, og, s0, s1, tl0, tl1)
            xn = saturation_degree(pe, pn, w["cycle"], w["greens"], s0, s1, tl0, tl1)
            label = name if k == 0 else ""
            old_s = f"{oc} s: {'/'.join(map(str, og))}" if k == 0 else ""
            new_s = f"{w['cycle']} s: {'/'.join(map(str, w['greens']))}" if k == 0 else ""
            sub = f"  ({pe}/{pn})" if name == "S4" else ""
            print(f"{label:<4}{old_s:<26}{fmt_x(xo):<28}{new_s:<26}{fmt_x(xn)}{sub}")
        plans[name] = {"cycle": w["cycle"], "greens": w["greens"],
                       "webster_C0": round(w["C0"], 1), "Y": round(w["Y"], 3), "L": round(w["L"], 1)}
    print("\nX = degree of saturation per phase. Above 1.0 the queue grows every cycle.")

    if args.no_write:
        return
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "network"), exist_ok=True)
    out = {"saturation_flow": {"through": round(s0), "left": round(s1)},
           "lost_time_per_phase": {"through": round(tl0, 2), "left": round(tl1, 2)},
           "measured": measured, "plans": plans}
    jpath = os.path.join(ROOT, "results", "webster_plans.json")
    with open(jpath, "w") as f:
        json.dump(out, f, indent=2)
    for name, p in plans.items():
        write_tll(os.path.join(ROOT, "network", f"tll_fixed_{name}.xml"), name, p["cycle"], p["greens"])
    print(f"\nSaved {os.path.relpath(jpath, ROOT)} and network/tll_fixed_S1..S4.xml")


if __name__ == "__main__":
    main()
