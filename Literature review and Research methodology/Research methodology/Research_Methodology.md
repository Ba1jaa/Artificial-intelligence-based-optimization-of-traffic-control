# Research Methodology

**Thesis:** Artificial Intelligence Based Optimization of Traffic Control Using Reinforcement Learning\
**Author:** Damjin Baljinnyam · **Supervisor:** Dr. Herendi Tamás\
**Institution:** University of Debrecen, Faculty of Informatics

> This document defines the traffic problem of the thesis, the three research questions, the research objectives, the performance indicators and the single-intersection scenario that will be built in the SUMO simulator (Lopez et al., 2018). It is based on the approved thesis application and the literature review.

## 1. Traffic problem

Most traffic lights use fixed-time control: a timing plan is calculated in advance from historical traffic counts, usually with Webster's (1958) method, and repeated every cycle. The plan cannot react when the real traffic differs from the average. Reinforcement learning (RL) controllers learn from experience which phase to serve and outperformed their baselines in all five studies of the literature review, for example with 19–39% lower delay in studies 1 and 2 (El-Tantawy et al., 2013; Wei et al., 2018).

> **Problem.** At a signalised four-way city intersection with two incoming lanes per approach, traffic arrives randomly, the main road is busier than the side road, and the peak can move from one road to the other within an hour. A fixed-time plan made for average traffic gives every phase the same share of green in every cycle. As a result, green time is wasted on empty approaches, queues grow on the approach with more traffic than planned, and the plan cannot follow a moving peak.
>
> **Aim.** Reduce average waiting time and queue length at this intersection with a controller that learns which phase to serve next, while keeping the same safety timings as a normal traffic light.

**How big the problem is.** A Webster plan made for 600 veh/h per approach (110 s cycle, 35 s green per through phase) works at a degree of saturation of 0.82 when traffic is balanced. When the peak moves to one road (850 veh/h per approach), the through lanes on that road reach **1.26**, while the other road is only at 0.59. This adds about 50 cars to each busy through lane in 20 minutes, more than the 40 cars a 300 m lane can hold, so the queue spills back while the quiet road still gets its full green.

## 2. Research questions

**RQ1. Does Q-learning beat fixed-time control, and when?**
In a SUMO simulation of one four-way intersection, can a tabular Q-learning agent that chooses the next green phase every 5 seconds reduce average waiting time and average queue length compared with a Webster fixed-time plan, and in which demand scenario (low, medium, unbalanced peak, shifting peak) is the improvement largest?

> *Hypothesis:* at least 15% lower average waiting time in the unbalanced-peak and shifting-peak scenarios, and a smaller difference when traffic is balanced.

**RQ2. Which reward teaches the agent best?**
Which reward function gives the lowest average waiting time, the lowest maximum waiting time and the most stable training: negative queue length (R1) or the decrease in total accumulated waiting time (R2)?

> *Hypothesis:* the reward changes average waiting time by more than 10% in at least one scenario (Wei et al., 2020), and R2 gives a lower maximum waiting time, because R1 only counts cars and ignores how long they have waited.

**RQ3. What happens when the network grows?**
When the model is extended from one intersection to a 2×2 grid, at what size does tabular Q-learning stop being practical (memory, training time, convergence), and can a Deep Q-Network keep the improvement over fixed-time control?

> *Hypothesis:* one shared Q-table for the 2×2 grid would need about 1.1 × 10¹² states and cannot be trained, while DQN agents stay at least 15% better than fixed-time control.

## 3. Research objectives

**General objective.** Design, implement and evaluate a reinforcement learning traffic signal controller in SUMO that reduces waiting time and queue length compared with fixed-time control, and analyse how the method scales from Q-learning to a Deep Q-Network.

| ID | Specific objective | RQ | Month |
|-----|----------------------------------------------------------------------|---------|------------|
| O1 | Build the single-intersection SUMO model and demand scenarios S1–S4 | all | Oct–Nov |
| O2 | Implement the Webster fixed-time baseline (and SUMO's actuated controller as a reference) | RQ1 | Nov |
| O3 | Connect Python to SUMO through TraCI and implement the Q-learning agent | RQ1 | Nov |
| O4 | Train and compare the reward functions R1 and R2 | RQ2 | Nov–Dec |
| O5 | Extend the model to a 2×2 grid and implement the DQN in PyTorch | RQ3 | Dec–Jan |
| O6 | Evaluate all controllers on the same seeds and compare them statistically | all | Jan–Feb |
| O7 | Visualise traffic, signal states and agent decisions in Unity | support | Nov–Feb |

## 4. Performance indicators

All indicators are measured over one hour (3,600 s) after a 300 s warm-up, on the same 10 random seeds for every controller.

| ID | Indicator | Definition | Unit | Source in SUMO |
|-----|------------------|------------------------------------------------|----------|-------------------------------|
| K1 | **Average waiting time** | Average time a car spends at speed ≤ 0.1 m/s | s/veh | tripinfo `waitingTime` |
| K2 | **Average queue length** | Average number of stopped cars on all incoming lanes, sampled every 5 s | veh | `traci.lane.getLastStepHaltingNumber` |
| K3 | **Throughput** | Cars that finished their trip during the hour | veh/h | tripinfo |
| K4 | **Travel time and delay** | Average trip time and time lost compared with free-flow speed | s/veh | tripinfo `duration`, `timeLoss` |
| K5 | **Congestion level** | Level of Service from average delay, and share of time with a lane ≥ 75% full | grade, % | K4, lane counts |
| K6 | Maximum waiting time | Longest wait of a single car; shows if a direction is starved | s | tripinfo `waitingTime` |
| K7 | Learning cost | Episodes to convergence, training time, memory | — | training log |

K1–K3 are the primary indicators. The congestion grade uses the Highway Capacity Manual limits for signalised intersections (Transportation Research Board, 2016):

| Level of Service | A | B | C | D | E | F |
|----------------------------|------------|------------|------------|------------|------------|------------|
| Average delay (s/veh) | ≤ 10 | 10–20 | 20–35 | 35–55 | 55–80 | > 80 |

Cars still queued at the end of the simulation are included (`--tripinfo-output.write-unfinished`), so a controller that causes long queues cannot look better than it is.

## 5. Single-intersection scenario

### 5.1 Network

![Figure 1. Layout of the single four-way intersection (schematic, not to scale).](figures/fig1_intersection_layout.png)

| Parameter | Value |
|----------------------------|------------------------------------------------------------------------|
| Type | One signalised four-way intersection, right-hand traffic |
| Roads | Main road east–west (E–W), side road north–south (N–S) |
| Incoming lanes | 2 per approach: lane 0 through + right, lane 1 left only |
| Approach length | 300 m (space for about 40 cars per lane) |
| Speed limit | 50 km/h (13.89 m/s) |
| Vehicles | Passenger cars, SUMO default Krauss model (Krauß, 1998): 5 m long, 2.5 m gap |
| Turning split | 15% left, 70% through, 15% right |

### 5.2 Signal phases and timings

![Figure 2. Four-phase signal plan with protected left turns.](figures/fig2_phase_plan.png)

| Phase | Movements | Timing rule (same for every controller) |
|------------|--------------------------------------|--------------------------------------------------|
| P1 | E–W through + right | Yellow 3 s, all-red 2 s after every green |
| P2 | E–W protected left | Minimum green 10 s |
| P3 | N–S through + right | Maximum green 60 s (RL and actuated) |
| P4 | N–S protected left | No left turns through oncoming traffic |

### 5.3 Traffic demand scenarios

| Scenario | E–W (veh/h per approach) | N–S (veh/h per approach) | Tests |
|-----------------|-------------------|-------------------|--------------------------------|
| S1 Low | 300 | 300 | Wasted green in light traffic |
| S2 Medium | 550 | 550 | Normal balanced traffic |
| S3 Unbalanced peak | 850 | 400 | Main road close to capacity |
| S4 Shifting peak | 550 → 850 → 400 | 550 → 400 → 850 | Adapting when the peak moves (every 20 min) |

![Figure 3. Demand in the shifting-peak scenario S4.](figures/fig3_s4_demand.png)

Cars arrive randomly (Poisson arrivals) from a Python generator with a fixed seed per run, so every controller gets exactly the same cars.

### 5.4 Fixed-time baseline (Webster)

$$
C_0 = \frac{1.5L + 5}{1 - Y} \qquad g_i = \frac{y_i}{Y}\,(C_0 - L)
$$

With a saturation flow of 1,800 veh/h (through + right lane) and 1,700 veh/h (left lane), and 5 s lost time per phase (L = 20 s), the cycle is rounded up to the next 10 s within 60–120 s:

| Scenario | Webster C₀ (s) | Cycle used (s) | Green P1 / P2 / P3 / P4 (s) |
|-------------------|-----------------|-----------------|-----------------------------|
| S1 | 52.7 | 60 | 10 / 10 / 10 / 10 |
| S2 | 91.3 | 100 | 30 / 10 / 30 / 10 |
| S3 | 116.9 | 120 | 54 / 10 / 26 / 10 |
| S4 (made for the 600/600 average) | 106.9 | 110 | 35 / 10 / 35 / 10 |

The saturation flow will be measured in SUMO and the plans recalculated if it differs by more than 5%.

### 5.5 Q-learning agent

| Element | Design |
|----------------------|------------------------------------------------------------------------|
| Decision | Every 5 s after the minimum green, choose one of the four phases; switching adds 3 s yellow + 2 s all-red automatically |
| State | Current phase + number of stopped cars for each phase group, in 4 bins (0–2, 3–8, 9–20, ≥ 21): 1,024 states |
| Reward R1 | $r = -\sum_l h_l$ (negative number of stopped cars) |
| Reward R2 | $r = W_t - W_{t+\Delta t}$ (decrease in total waiting time) |
| Learning | $Q(s,a) \leftarrow Q(s,a) + \alpha[r + \gamma \max_{a'} Q(s',a') - Q(s,a)]$, α = 0.1, γ = 0.9, ε-greedy 1.0 → 0.05 (Watkins & Dayan, 1992) |
| Training | 200 episodes of 3,900 s on S1–S3; S4 is kept unseen for testing |

### 5.6 Simulation settings

| Setting | Value |
|----------------------|------------------------------------------------------------------------|
| Step length | 1 s |
| Episode | 3,900 s (300 s warm-up + 3,600 s measurement) |
| Teleporting | Off (`--time-to-teleport -1`), so stuck cars stay in the queue |
| Waiting-time memory | 3,900 s (`--waiting-time-memory`), needed for reward R2 |
| Evaluation seeds | 1001–1010, the same for every controller |

## References

1. El-Tantawy, S., Abdulhai, B., & Abdelgawad, H. (2013). Multiagent reinforcement learning for integrated network of adaptive traffic signal controllers (MARLIN-ATSC). *IEEE Transactions on Intelligent Transportation Systems, 14*(3), 1140–1150. https://doi.org/10.1109/TITS.2013.2255286
2. Krauß, S. (1998). *Microscopic modeling of traffic flow: Investigation of collision free vehicle dynamics* (Doctoral dissertation). University of Cologne / DLR.
3. Lopez, P. A., et al. (2018). Microscopic traffic simulation using SUMO. In *2018 21st International Conference on Intelligent Transportation Systems (ITSC)* (pp. 2575–2582). IEEE. https://doi.org/10.1109/ITSC.2018.8569938
4. Transportation Research Board. (2016). *Highway Capacity Manual, 6th edition.* National Academies of Sciences, Engineering, and Medicine.
5. Watkins, C. J. C. H., & Dayan, P. (1992). Q-learning. *Machine Learning, 8*(3–4), 279–292. https://doi.org/10.1007/BF00992698
6. Webster, F. V. (1958). *Traffic signal settings* (Road Research Technical Paper No. 39). HMSO.
7. Wei, H., Zheng, G., Gayah, V., & Li, Z. (2020). Recent advances in reinforcement learning for traffic signal control: A survey of models and evaluation. *ACM SIGKDD Explorations Newsletter, 22*(2), 12–18.
8. Wei, H., Zheng, G., Yao, H., & Li, Z. (2018). IntelliLight: A reinforcement learning approach for intelligent traffic light control. In *Proceedings of the 24th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining* (pp. 2496–2505). https://doi.org/10.1145/3219819.3220096
