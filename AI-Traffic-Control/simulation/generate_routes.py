"""Generate random traffic (Poisson arrivals) for scenarios S1-S4."""
import os
import random

# (start s, end s, E-W veh/h per approach, N-S veh/h per approach)
SCENARIOS = {
    "S1": [(0, 3900, 300, 300)],                      # low
    "S2": [(0, 3900, 550, 550)],                      # medium
    "S3": [(0, 3900, 850, 400)],                      # unbalanced peak
    "S3m": [(0, 3900, 400, 850)],  # mirrored S3 (training only)
    "S4": [(0, 1500, 550, 550),                       # shifting peak:
           (1500, 2700, 850, 400),                    #   E-W peak
           (2700, 3900, 400, 850)],                   #   N-S peak
}

# route for each approach: (right, through, left)
ROUTES = {
    "N": ("N_C C_W", "N_C C_S", "N_C C_E"),
    "E": ("E_C C_N", "E_C C_W", "E_C C_S"),
    "S": ("S_C C_E", "S_C C_N", "S_C C_W"),
    "W": ("W_C C_S", "W_C C_E", "W_C C_N"),
}
TURN_SPLIT = (0.15, 0.70, 0.15)   # right, through, left


def generate(scenario, seed, out_dir):
    rng = random.Random(seed)
    vehicles = []
    for start, end, ew, ns in SCENARIOS[scenario]:
        for approach in ROUTES:
            rate = (ew if approach in "EW" else ns) / 3600.0   # vehicles per second
            t = start + rng.expovariate(rate)
            while t < end:
                move = rng.choices((0, 1, 2), weights=TURN_SPLIT)[0]
                vehicles.append((t, approach, move))
                t += rng.expovariate(rate)
    vehicles.sort()

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{scenario}_seed{seed}.rou.xml")
    with open(path, "w") as f:
        f.write("<routes>\n")
        f.write('    <vType id="car" length="5" minGap="2.5" accel="2.6" decel="4.5" sigma="0.5" maxSpeed="13.89"/>\n')
        for a, routes in ROUTES.items():
            for i, edges in enumerate(routes):
                f.write(f'    <route id="{a}{i}" edges="{edges}"/>\n')
        for n, (t, a, m) in enumerate(vehicles):
            f.write(f'    <vehicle id="v{n}" type="car" route="{a}{m}" depart="{t:.2f}" '
                    f'departLane="best" departSpeed="max"/>\n')
        f.write("</routes>\n")
    return path, len(vehicles)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "..", "routes", "generated")
    for s in SCENARIOS:
        path, n = generate(s, 1001, out)
        print(f"{s}: {n} vehicles -> {os.path.relpath(path)}")