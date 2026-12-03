# AI-Traffic-Control

Reinforcement-learning traffic signal control at a four-way intersection, simulated in SUMO.

**Thesis:** Artificial Intelligence Based Optimization of Traffic Control Using Reinforcement Learning
**Author:** Damjin Baljinnyam · **Supervisor:** Dr. Herendi Tamás
**Institution:** University of Debrecen, Faculty of Informatics

---

## Status

*Last updated: 2026-12-03*

Progress against the thesis work plan. ✅ Done · 🔄 In progress · ⏳ Planned

| Month | Planned work | Status |
|---|---|---|
| **September** | Finalise topic and requirements with the supervisor | ✅ Done |
| | Install SUMO, Unity, Python and libraries | ✅ Done |
| | Study reinforcement learning (Q-learning, DQN) and review research on traffic signal control | ✅ Done |
| **October** | Build a single-intersection network in SUMO | ✅ Done |
| | Implement vehicle flows and test scenarios (S1–S4) | ✅ Done |
| | Define the RL framework: state, actions, reward | ✅ Done |
| **November** | Fixed-time baseline (Webster, calibrated in SUMO) | ✅ Done |
| | Q-learning agent with a Q-table, connected to SUMO through TraCI | ✅ Done |
| | Train the agent and compare it with the baseline (seeds 1001–1010, paired t-test) | ✅ Done |
| | First progress report | ✅ Done |
| | Begin transferring and visualising simulation results in Unity | ⏳ Not started |
| **December** | Improve Q-learning for heavy steady traffic | 🔄 In progress |
| | Extend the model to multiple intersections (2×2 grid) | ⏳ Planned |
| | Analyse the limits of Q-learning in larger networks | ⏳ Planned |
| | Implement a DQN in PyTorch and begin training | ⏳ Planned |
| | Improve the Unity visualisation for more complex scenarios | ⏳ Planned |
| **January** | Train and fine-tune the DQN in different traffic conditions | ⏳ Planned |
| | Run experiments for all approaches (fixed-time, Q-learning, DQN) | ⏳ Planned |
| | Collect waiting time, queue length, throughput and congestion; ensure reproducible results | ⏳ Planned |
| **February** | Analyse and compare results; graphs and charts from SUMO and Unity | ⏳ Planned |
| | Start writing methodology, implementation and evaluation chapters | ⏳ Planned |
| **March** | Complete the full thesis draft; refine figures and formatting | ⏳ Planned |
| | Review with the supervisor and correct | ⏳ Planned |
| **April** | Finalise and submit the thesis | ⏳ Planned |

---

## The problem

Most traffic lights run a fixed-time plan calculated in advance from average traffic. The plan cannot react when real traffic differs from the average: green time is wasted on empty approaches, and queues grow when the peak moves from one road to the other.

This project trains a reinforcement-learning agent that chooses the next green phase from the current queues, and compares it with a Webster fixed-time plan under the same safety timings (3 s yellow, 2 s all-red, 10 s minimum green, 60 s maximum green).

**Research questions**

1. **RQ1:** Does Q-learning reduce waiting time and queue length compared with fixed-time control, and in which demand scenario is the improvement largest?
2. **RQ2:** Which reward works better: negative queue length (R1) or decrease in total waiting time (R2)?
3. **RQ3:** When the network grows to a 2×2 grid, when does tabular Q-learning stop being practical, and can a Deep Q-Network keep the improvement?

---

## Project structure

```
AI-Traffic-Control/
├── network/
│   ├── intersection.nod.xml     # nodes: centre C (traffic light) + N, S, E, W
│   ├── intersection.edg.xml     # 8 one-way edges, 2 lanes each, 50 km/h
│   ├── intersection.con.xml     # lane 0 = through + right, lane 1 = left only
│   ├── tll.xml                  # 4-phase signal program and link indices
│   ├── intersection.net.xml     # built network (netconvert output)
│   └── tll_fixed_S1..S4.xml     # calibrated Webster plans per scenario
├── simulation/
│   ├── intersection.sumocfg     # SUMO configuration
│   ├── calibrate_webster.py     # measures saturation flow, recalculates Webster plans
│   ├── run_fixed_time.py        # runs the fixed-time baseline on S1–S4, seeds 1001–1010
│   ├── train_q_learning.py      # trains the Q-learning agent
│   ├── run_simulation.py        # single run, with or without the GUI
│   └── control_demo.py          # small TraCI demo (switching / extending a phase)
├── controllers/
│   ├── __init__.py
│   └── q_learning.py            # tabular Q-learning agent
├── results/                     # CSV results, Q-tables, tripinfo files (not tracked by git)
└── README.md
```

The SUMO environment (`SumoEnv`) wraps TraCI: it resets the simulation for a scenario and seed, applies the agent's phase choice with yellow and all-red, and returns state, reward, done flag and step duration.

---

## Setup (macOS)

```bash
# 1. Virtual environment (from the Thesis folder)
python3 -m venv .venv
source .venv/bin/activate

# 2. SUMO and Python packages
python -m pip install eclipse-sumo traci sumolib numpy pandas scipy matplotlib

# 3. Point SUMO_HOME at the pip-installed SUMO (add to ~/.zshrc)
export SUMO_HOME=$(python -c "import sumo; print(sumo.SUMO_HOME)")
export PATH="$SUMO_HOME/bin:$PATH"
```

For `sumo-gui` and `netedit`, install XQuartz (`brew install --cask xquartz`), then log out and back in.

Check that it works:

```bash
sumo --version
python -c "import traci, sumolib; print('ok')"
```

---

## How to run

Run everything from the `AI-Traffic-Control` folder with the venv active.

**1. Build the network**

```bash
netconvert -n network/intersection.nod.xml -e network/intersection.edg.xml \
           -x network/intersection.con.xml -i network/tll.xml \
           -o network/intersection.net.xml
```

**2. Calibrate the fixed-time plans** (measures saturation flow and lost time in SUMO)

```bash
python simulation/calibrate_webster.py
```

**3. Run the fixed-time baseline**

```bash
python simulation/run_fixed_time.py
```

**4. Train the Q-learning agent**

```bash
python simulation/train_q_learning.py --episodes 20                   # quick test
python simulation/train_q_learning.py --episodes 500 --reward queue   # R1
python simulation/train_q_learning.py --episodes 500 --reward wait    # R2
```

**5. Watch a run in the GUI**

```bash
python simulation/run_simulation.py --gui
```

If a script keeps printing `Retrying in 1 seconds`, SUMO could not load the simulation. Run it without `--gui`, or run `sumo -c simulation/intersection.sumocfg`, to see the real error in the terminal. One retry before each run is normal.

---

## Simulation setup

| Setting | Value |
|---|---|
| Intersection | One signalised four-way intersection, right-hand traffic |
| Approaches | 300 m, 2 incoming lanes (lane 0 through + right, lane 1 left only) |
| Speed limit | 50 km/h (13.89 m/s) |
| Turning split | 15% left, 70% through, 15% right |
| Arrivals | Poisson, fixed seed per run |
| Run length | 300 s warm-up + 3,600 s measurement, step length 1 s |
| Teleporting | Off (`--time-to-teleport -1`) |
| Evaluation seeds | 1001–1010, the same for every controller |

**Demand scenarios** (veh/h per approach, east–west / north–south)

| Scenario | Demand | Used in training |
|---|---|---|
| S1 Light | 300 / 300 | Yes |
| S2 Balanced | 550 / 550 | Yes |
| S3 Heavy main road | 850 / 400 | Yes (plus a mirrored S3m) |
| S4 Shifting peak | 550/550 → 850/400 → 400/850, every 20 min | **No, unseen test** |

**Signal phases** (link indices: N 0–2, E 3–5, S 6–8, W 9–11, each right / straight / left)

| Phase | Movements |
|---|---|
| P1 | East–west through + right |
| P2 | East–west protected left |
| P3 | North–south through + right |
| P4 | North–south protected left |

---

## Controllers

### Fixed-time (Webster)

Saturation flow and lost time were measured in SUMO: 1,704 veh/h (through + right lane) and 1,674 veh/h (left lane), about 5 s lost per phase. The cycle is lengthened until no phase exceeds a degree of saturation of 0.9.

| Scenario | Cycle (s) | Greens P1 / P2 / P3 / P4 (s) |
|---|---|---|
| S1 | 70 | 15 / 10 / 15 / 10 |
| S2 | 110 | 35 / 10 / 35 / 10 |
| S3 | 150 | 73 / 13 / 34 / 10 |
| S4 | 130 | 45 / 10 / 45 / 10 |

### Tabular Q-learning

| Element | Design |
|---|---|
| State | Current phase + binned queue per phase group (0–2, 3–8, 9–20, 21+): 1,024 states |
| Action | Next green phase (4 actions), decided every 5 s after the minimum green |
| Reward R1 | Negative number of stopped vehicles, summed every second over the step |
| Reward R2 | Decrease in total accumulated waiting time |
| Learning | α = 0.1, γ = 0.9 per 5 s of simulated time, ε-greedy 1.0 → 0.05 over the first 70% of episodes |
| Training | 500 episodes on S1, S2, S3, S3m with seeds 1–500 |

---

## Results so far

Mean over seeds 1001–1010. Percentages are average waiting time compared with fixed-time. n.s. = not significant (paired t-test, 5%).

| Scenario | Fixed-time | Q-learning R1 (queue) | Q-learning R2 (wait) |
|---|---|---|---|
| S1 Light | 28.6 s | 26.0 s (−9%, n.s.) | **18.7 s (−35%)** |
| S2 Balanced | **43.2 s** | 77.3 s (+79%) | 56.0 s (+30%) |
| S3 Heavy | **53.9 s** | 103.4 s (+92%) | 88.2 s (+64%) |
| S4 Shifting (unseen) | 78.3 s | 93.9 s (+20%) | **73.0 s (−7%, n.s.)** |

**Main findings**

- The waiting-time reward (R2) beats the queue reward (R1) in every scenario.
- Q-learning with R2 is clearly better in light traffic and slightly better on the unseen shifting peak.
- Fixed-time is better under steady heavy traffic (S2, S3).
- Likely cause: the agent switches phase too often (207 and 165 switches per hour in S2 and S3, against about 131 and 96 for fixed-time), and every switch costs 5 s of yellow and all-red.

Full details: *First Progress Report* (2026-12-02).

---

## Problems found and fixed

| Problem | Fix |
|---|---|
| First Webster plans used textbook saturation flow and overestimated capacity in SUMO | Measured saturation flow and lost time in SUMO (`calibrate_webster.py`) |
| S1 plan overloaded (10 s greens, avg wait 89 s, worse than S2) | Cycle grows until every phase is at or below X = 0.9; S1 wait fell to 29 s |
| Fixed-time runner still used old hard-coded plans | Reads plans from the calibration output |
| Agent switched on almost every decision | Reward summed over the whole step; discount applied per 5 s of simulated time (`gamma ** steps`) |
| `sumo` command opened the old SUMO app instead of the pip version | Removed old shell aliases, set `SUMO_HOME` to the venv's SUMO |

---

## Roadmap

Concrete next tasks (the month-by-month plan is in [Status](#status)).

- [ ] Q-learning for heavy traffic: higher γ, elapsed green time in the state, limit on how long a phase may wait
- [ ] Test the switching hypothesis (count switches, compare green lengths)
- [ ] Start the Unity visualisation (catch up from November)
- [ ] Extend to a 2×2 grid and analyse Q-learning limits (RQ3)
- [ ] DQN agent in PyTorch, compared on the same seeds
- [ ] Update the methodology (Webster plan table)

---

## Progress log

Newest entries at the top. Add one entry for each work session.

<!--
Template for a new entry:

### YYYY-MM-DD: short title
**Done**
- ...
**Results**
- ...
**Problems**
- ...
**Next**
- ...
-->

### 2026-12-02: First progress report
**Done**
- Trained Q-learning with R1 and R2 for 500 episodes each
- Evaluated fixed-time, Q (R1) and Q (R2) on S1–S4 with seeds 1001–1010
- Wrote the first progress report

**Results**
- R2 −35% waiting time in S1, −7% (n.s.) on unseen S4; worse than fixed-time in S2 and S3

**Next**
- Improve Q-learning for heavy steady traffic, then start the DQN

### 2026-11-30: Fixed-time baseline and calibration
**Done**
- Built the TraCI scripts (`run_simulation.py`, `control_demo.py`) and fixed-time runner
- Ran the first fixed-time baseline (4 scenarios × 10 seeds)
- Found S1 overloaded; wrote `calibrate_webster.py` and recalculated the plans
- Fixed the R1 reward (sum over the whole step) and discount per simulated time

### 2026-11-27: Setup and network
**Done**
- Installed SUMO (pip `eclipse-sumo`), fixed shell aliases and `SUMO_HOME`
- Built the intersection: nodes, edges, connections, 4-phase signal program
- Checked the network in `netedit` and the link indices in `sumo-gui`

---

## References

- Lopez, P. A., et al. (2018). Microscopic traffic simulation using SUMO. *IEEE ITSC 2018*, 2575–2582.
- Webster, F. V. (1958). *Traffic signal settings*. Road Research Technical Paper No. 39.
- Watkins, C. J. C. H., & Dayan, P. (1992). Q-learning. *Machine Learning, 8*(3–4), 279–292.
- Transportation Research Board. (2016). *Highway Capacity Manual, 6th edition*.
