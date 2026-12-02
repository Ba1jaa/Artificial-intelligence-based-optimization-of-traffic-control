# First Progress Report

**Artificial Intelligence Based Optimization of Traffic Control Using Reinforcement Learning**

Damjin Baljinnyam, BSc thesis · University of Debrecen · Supervisor: Dr. Herendi Tamás

## 1. Progress so far

The research methodology, the SUMO simulation, the Python/TraCI interface, a fixed-time baseline and a tabular Q-learning controller are complete. The fixed-time controller and two Q-learning variants were compared on four demand scenarios, using ten random seeds that were never used in training.

The preliminary result is mixed. Q-learning with a waiting-time reward is clearly better than fixed-time under light traffic and slightly better on an unseen shifting-peak scenario. Fixed-time is better under steady heavy traffic.

## 2. Implementation

**Simulation.** A four-way signalised intersection with 300 m approaches and two lanes per approach (lane 0 through and right, lane 1 left), simulated in SUMO and controlled through TraCI. Vehicles arrive as a Poisson process with 15% right, 70% through and 15% left turns. Each run has a 300 s warm-up and 3,600 s of measurement.

**Scenarios** (demand in veh/h per approach, east–west / north–south):

- S1 light: 300 / 300
- S2 balanced: 550 / 550
- S3 heavy main road: 850 / 400
- S4 shifting peak: 550 / 550, then 850 / 400, then 400 / 850, changing every 20 minutes

S4 is never used in training. A mirrored S3 is used in training only.

**Fixed-time baseline.** Webster's method with four phases, 3 s yellow and 2 s all-red. Saturation flow and lost time were measured in SUMO (1,704 and 1,674 veh/h per lane, about 5 s lost per phase). The cycle is lengthened until no phase exceeds a degree of saturation of 0.9.

| Scenario | Cycle (s) | Greens P1 / P2 / P3 / P4 (s) |
|---|---|---|
| S1 | 70 | 15 / 10 / 15 / 10 |
| S2 | 110 | 35 / 10 / 35 / 10 |
| S3 | 150 | 73 / 13 / 34 / 10 |
| S4 | 130 | 45 / 10 / 45 / 10 |

**Q-learning controller.**

- State: the current phase and a binned queue length (0–2, 3–8, 9–20, 21+) for each phase's lanes, 1,024 states in total.
- Action: choose the next green phase (4 actions). Decisions are made every 5 s, with a minimum green of 10 s and a maximum of 60 s.
- Reward R1 (queue): the negative number of stopped vehicles, summed every second over the step.
- Reward R2 (wait): the decrease in the total accumulated waiting time of all vehicles.
- Learning: α = 0.1, γ = 0.9 (applied per 5 s of simulated time), ε-greedy decreasing from 1.0 to 0.05 over the first 70% of the episodes.
- Training: 500 episodes per agent (about 25 minutes) on S1, S2, S3 and the mirrored S3, with training seeds 1 to 500.

**Evaluation.** Both controllers run S1–S4 with seeds 1001–1010, so each seed gives the same traffic for every controller. Q-learning runs its greedy policy with no learning. Waiting time and delay come from SUMO trip data for vehicles that departed after the warm-up. Differences are tested with a paired t-test over the ten seeds at the 5% level. The queue is measured by separate code in the fixed-time and Q-learning programs, so it is a secondary measure.

## 3. Preliminary results

**Table 1.** Mean over ten seeds. Q = Q-learning with the queue reward (R1) or the waiting-time reward (R2). "Seeds better" counts seeds where the controller has the lower waiting time than fixed-time; n.s. marks a difference that is not significant at 5%.

| Scenario | Controller | Avg wait (s) | vs fixed-time | Seeds better | Avg queue (veh) | Throughput (veh/h) | Max wait (s) |
|---|---|---|---|---|---|---|---|
| S1 | Fixed-time | 28.6 | | | 9.8 | 1,191 | 118 |
| | Q (R1) | 26.0 | −9% (n.s.) | 7/10 | 9.1 | 1,193 | 476 |
| | Q (R2) | **18.7** | **−35%** | 10/10 | 6.5 | 1,194 | 273 |
| S2 | Fixed-time | **43.2** | | | 27.1 | 2,214 | 180 |
| | Q (R1) | 77.3 | +79% | 0/10 | 48.5 | 2,182 | 738 |
| | Q (R2) | 56.0 | +30% | 0/10 | 35.1 | 2,197 | 363 |
| S3 | Fixed-time | **53.9** | | | 38.1 | 2,489 | 324 |
| | Q (R1) | 103.4 | +92% | 0/10 | 70.5 | 2,338 | 1,001 |
| | Q (R2) | 88.2 | +64% | 0/10 | 60.0 | 2,360 | 568 |
| S4 (unseen) | Fixed-time | 78.3 | | | 51.0 | 2,255 | 367 |
| | Q (R1) | 93.9 | +20% | 1/10 | 61.3 | 2,240 | 907 |
| | Q (R2) | **73.0** | −7% (n.s.) | 7/10 | 47.9 | 2,270 | 472 |

![Fixed-time and Q-learning compared on S1–S4 (mean ± standard deviation over seeds 1001–1010)](figures/fig1_comparison.png)

![Change in average waiting time relative to fixed-time](figures/fig2_waiting_change.png)

**Findings.**

- **The waiting-time reward is better than the queue reward in every scenario.** For example S2 improves from 77 s to 56 s and the maximum waiting times roughly halve. A reward that counts stopped vehicles does not punish a small queue that waits for a long time.
- **Light traffic (S1).** Q-learning with R2 reduces the average waiting time by 35% and the delay by 29% on every seed, with practically the same throughput.
- **Unseen shifting peak (S4).** R2 is 7% lower than fixed-time on 7 of 10 seeds, but the difference is not significant. This is a first sign of adaptation, not evidence.
- **Steady heavy traffic (S2, S3).** Fixed-time is better on all seeds. R2 is 30% and 64% worse, and S3 throughput is 5% lower.
- **Long waits remain.** With R2 the maximum waiting time is still above fixed-time in S1–S3, so some vehicles are served late.
- **Likely cause.** The agent switches phase 207 and 165 times per hour in S2 and S3, while the fixed plans switch about 131 and 96 times. Each switch costs 5 s of yellow and all-red, and the fixed plans use much longer greens (up to 73 s). This is a hypothesis to be tested.

These results are preliminary: one intersection, a tabular agent and 500 training episodes.

## 4. Problems found and how they were fixed

- **Baseline calibration.** The first Webster plans used textbook saturation flow and lost time, which overestimated capacity in SUMO and left vehicles unserved. The values were measured in SUMO and the plans recomputed.
- **Light-traffic plan.** After calibration the S1 plan was still poor: the 60 s minimum cycle and the 10 s minimum green left the through phases at a degree of saturation of 0.92, worse than S2. The cycle now grows until every phase is at or below 0.9. This reduced the S1 waiting time from 89 s to 29 s (level of service F to D) and also improved S2–S4.
- **Baseline runner.** The fixed-time runner still used the old hard-coded plans after the recalculation. The identical results exposed it, and it now reads the plans from the calibration output.
- **Reward design.** In the first Q-learning runs the agent switched on almost every decision. The reward counted the queue once per step, but a switch lasts 15 s and a hold 5 s, so unequal step lengths distorted the reward. The reward now sums over the whole step and the discount is applied per 5 s of simulated time.

## 5. Remaining work

- Improve Q-learning for heavy steady demand: a longer planning horizon (higher γ), the elapsed green time in the state, and a limit on how long a phase may wait.
- Implement a DQN agent and compare it with Q-learning and fixed-time on the same seeds.
- Unity visualisation of the intersection and the learned policy.
- Update the methodology (Webster plan table) and write the thesis chapters from these results.
