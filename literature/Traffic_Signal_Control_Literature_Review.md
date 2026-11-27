# Traffic Signal Control: Theory and Literature Review

Traffic signals are controlled in three main ways: by fixed timing plans, by detector-based (actuated) rules, or by policies learned with reinforcement learning (RL). This review explains each approach, compares them, and analyses five peer-reviewed RL studies published between 2013 and 2024.

## 1. Fixed-time traffic control

A fixed-time controller repeats a pre-calculated timing plan regardless of the traffic actually present. The plan is designed offline from historical traffic counts.

Key terms:

- **Phase:** a group of movements that get green at the same time (e.g., north–south through traffic).
- **Cycle length (C):** the time for all phases to be served once, typically 60–120 s.
- **Green split:** the share of the cycle given to each phase, usually in proportion to its demand.
- **Lost time (L):** time per cycle when no traffic moves efficiently (start-up delay, amber, all-red).
- **Offset:** the time difference between the start of green at neighbouring intersections, used to create a "green wave" along a corridor.
- **Time-of-day plans:** different fixed plans for morning peak, off-peak and evening peak.

The classic way to choose the cycle length is Webster's formula (1958), which minimises average delay at an isolated intersection:

$$C_0 = \frac{1.5L + 5}{1 - Y}$$

Here L is the total lost time per cycle in seconds, and Y is the sum of the critical flow ratios (flow ÷ saturation flow) of all phases. Green time is then shared between phases in proportion to their flow ratios.

The effective green time of each phase i then follows from its critical flow ratio $y_i$:

$$g_i = \frac{y_i}{Y}\,(C_0 - L)$$

**Strengths:** cheap, predictable, no detectors needed, and easy to coordinate along corridors.

**Weaknesses:** it cannot react to fluctuations, incidents or events, so it wastes green on empty approaches and builds queues when demand differs from the historical data the plan was based on.

## 2. Actuated traffic control

An actuated controller uses vehicle detectors (inductive loops, cameras or radar) to stretch or cut each green phase according to the traffic actually arriving. Its green time is built from three timing parameters ([FHWA](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm), [FHWA signal timing guide](https://ops-dr.fhwa.dot.gov/Publications/signal_timing/04.htm)):

- **Minimum green:** the shortest green a phase can have, so that stopped vehicles (and pedestrians) can start and clear. Typically 5–10 s for vehicles.
- **Passage time (vehicle extension, gap):** each new detection extends the green by this amount, roughly the time a vehicle needs to travel from the detector to the stop line.
- **Maximum green:** the upper limit. Its timer starts when a vehicle is waiting on a conflicting phase.

A phase ends in one of two ways:

- **Gap-out:** no vehicle arrives within the passage time, so the queue is assumed to have cleared and the controller moves to the next phase with demand.
- **Max-out:** vehicles keep arriving, but the maximum green is reached, so the phase ends to serve waiting traffic elsewhere.

Variants:

- **Semi-actuated:** only the minor road has detectors; the main road rests in green until a side-road vehicle calls a phase.
- **Fully actuated:** all approaches have detectors; common at isolated intersections.
- **Coordinated actuated:** actuation within a fixed background cycle, so corridors can still have green waves.
- **Adaptive systems** (e.g., SCOOT, SCATS): go one step further and adjust cycle length, splits and offsets continuously across a whole network using detector data.

**Strengths:** reacts to real demand, reduces wasted green and side-road delay, well understood and widely deployed.

**Weaknesses:** the rules are local and short-sighted (they react to the next gap, not to future demand or neighbouring intersections), performance depends on hand-tuned parameters, and detectors need maintenance.

### 2.1 Actuated control as a baseline in SUMO

Actuated control is the most realistic baseline for an RL controller, because it is what many real intersections use. Beating only fixed-time control is a weak result; beating actuated control is a fairer one.

SUMO supports actuated control directly through the traffic light type `actuated`, which prolongs phases based on time gaps between vehicles ([SUMO documentation](https://sumo.dlr.de/docs/Simulation/Traffic_Lights.html)). The parameters map onto the theory above: minimum green → `minDur`, maximum green → `maxDur`, passage time → `max-gap` (default 3.0 s).

```xml
<tlLogic id="n2" type="actuated" programID="actuated" offset="0">
    <param key="max-gap" value="3.0"/>
    <param key="detector-gap" value="2.0"/>
    <phase duration="39" state="GggrrrGggrrr" minDur="15" maxDur="50"/>
    <phase duration="6"  state="yyyrrryyyrrr"/>
    <phase duration="39" state="rrrGggrrrGgg" minDur="15" maxDur="50"/>
    <phase duration="6"  state="rrryyyrrryyy"/>
</tlLogic>
```

Suggested evaluation setup, with all controllers run on the same network, demand and random seeds:

| Controller | Role |
| --- | --- |
| Fixed-time (Webster timing) | Simplest baseline |
| Actuated (SUMO `type="actuated"`) | Realistic baseline |
| Max-pressure (optional) | Strong rule-based baseline |
| RL agent | Proposed method |

Metrics: average waiting time, queue length, travel time and throughput, under light and heavy demand. The actuated parameters (`minDur`, `maxDur`, `max-gap`) and how they were chosen should be reported, so the baseline cannot be seen as set up to lose.

## 3. Reinforcement learning for signal control

Reinforcement learning (RL) lets a controller learn its own timing policy by trial and error in a traffic simulator, instead of following hand-designed rules. The signal controller is the **agent**; the intersection and its traffic are the **environment**. At every decision step (e.g., every 5–10 s):

1. The agent observes the **state** of the intersection.
2. It chooses an **action** (which phase to show next).
3. The simulator advances and returns a **reward** that scores how good that action was.
4. The agent updates its policy to choose actions with higher long-term reward, then repeats from step 1.

![Figure 1. The reinforcement learning loop for traffic signal control.](rl_loop.svg)

*Figure 1. The reinforcement learning loop for traffic signal control.*

The problem is usually modelled as a Markov decision process for one intersection, and as a multi-agent problem for networks ([Wei et al., survey](https://arxiv.org/abs/1904.08117)). The design choices are:

| Element | Common choices | Note |
| --- | --- | --- |
| State | Queue length, waiting time, vehicle count per lane, current phase; sometimes an image-like matrix of vehicle positions | Image-like states need many training samples and may not improve results |
| Action | Choose the next phase (most flexible); keep or change the current phase; set the phase duration; set the splits for the next cycle | "Choose next phase" is the most common in recent work |
| Reward | Weighted mix of queue length, waiting time, delay, throughput, number of phase changes; or **pressure** (vehicles upstream minus downstream) | Ad-hoc weights are a known weakness: small changes can give very different results |
| Learning algorithm | Tabular Q-learning; deep Q-network (DQN); policy-gradient and actor–critic (A2C, PPO) | DQN handles only discrete actions; actor–critic also handles continuous ones |
| Coordination (networks) | One global agent; independent agents per intersection; agents that share information with neighbours | A single global agent does not scale; independent agents may not converge |

The core value-based update is the Q-learning rule, which moves the estimated value of taking action a in state s towards the reward plus the discounted value of the best next action:

$$Q(s,a) \leftarrow Q(s,a) + \alpha \left[ r + \gamma \max_{a'} Q(s',a') - Q(s,a) \right]$$

Here α is the learning rate and γ the discount factor. A DQN replaces the Q-table with a neural network, so it can handle large state spaces.

**Simulators:** SUMO (with its TraCI Python interface) and CityFlow (designed for large multi-agent networks) are the main open-source options.

**Strengths:** adapts to traffic patterns without a traffic model, can optimise a long-term objective, and can learn behaviour that hand-made rules miss.

**Weaknesses:** training needs many simulated hours; results depend heavily on state and reward design; learning by trial and error on real streets could cause jams or safety risks, so most work stays in simulation; and policies are hard to interpret.

## 4. Comparison of the three approaches

The three approaches differ mainly in how much they react to current traffic and how their behaviour is designed: by an engineer's formula, by local rules, or by learning.

| Aspect | Fixed-time | Actuated | Reinforcement learning |
| --- | --- | --- | --- |
| Reacts to current traffic | No | Yes, locally (next gap) | Yes, can optimise long-term |
| How timing is decided | Offline plan from historical counts (e.g., Webster) | Rules: minimum green, passage time, maximum green | Policy learned from reward in simulation |
| Sensors needed | None | Detectors on approaches | Detectors or cameras for the state |
| Design effort | Traffic counts + timing calculation | Parameter tuning per phase | State, action and reward design + training |
| Predictability and interpretability | High | High | Low (learned policy) |
| Main weakness | Wastes green when demand differs from the plan | Short-sighted, hand-tuned, local only | Training cost, reward sensitivity, safety and real-world transfer |
| Typical role in RL studies | Baseline | Baseline | Proposed method |

In RL research, fixed-time and actuated control are the standard baselines, often together with max-pressure control, a rule-based method that serves the phase with the largest difference between upstream and downstream queues.


## 5. Literature review

Five peer-reviewed studies trace RL signal control from its first city-scale application (2013) to deployment-oriented design (2024). They were selected with the help of two surveys by Wei et al. ([2019](https://arxiv.org/abs/1904.08117); [2020](https://dblp.dagstuhl.de/rec/journals/sigkdd/WeiZGL20.html)) to cover four steps in the field: multi-agent control, deep RL on real data, theory-based rewards, and real-world transfer.

### 5.1 Overview of the studies

| # | Study | Venue | Setting and simulator | Scale | Baselines |
| --- | --- | --- | --- | --- | --- |
| 1 | [El-Tantawy, Abdulhai & Abdelgawad (2013), *MARLIN-ATSC*](https://experts.mcmaster.ca/scholarly-works/167061) | IEEE Trans. Intelligent Transportation Systems 14(3), 1140–1150 | Downtown Toronto, morning peak; microscopic traffic simulation | 59 intersections | Base-case signal control (as reported in the abstract) |
| 2 | [Wei, Zheng, Yao & Li (2018), *IntelliLight*](https://faculty.ist.psu.edu/jessieli/Publications/2018-KDD-IntelliLight.pdf) | ACM KDD 2018, 2496–2505 | Real camera data from Jinan, China (1,704 cameras, Aug 2016) replayed in SUMO; plus synthetic traffic | 1 intersection | Fixed-time, self-organising traffic lights (SOTL), image-only deep Q-network |
| 3 | [Wei, Chen, Zheng et al. (2019), *PressLight*](https://jhc.sjtu.edu.cn/~gjzheng/paper/kdd2019_presslight/kdd2019_presslight_paper.pdf) | ACM KDD 2019, 1290–1298 | Real data from State College (USA), Jinan (China) and Manhattan (USA); CityFlow | Arterials of 3–20 intersections; 3×3 grid | Fixed-time, GreenWave, MaxPressure, IntelliLight, GRL |
| 4 | [Chu, Wang, Codecà & Li (2020), *Multi-agent deep RL for large-scale signal control*](https://arxiv.org/abs/1903.04527) | IEEE Trans. Intelligent Transportation Systems 21(3), 1086–1095 | Synthetic grid and real Monaco network, peak-hour traffic; SUMO | 25 and 30 intersections | Independent A2C, independent Q-learning (linear and neural), greedy controller |
| 5 | [Meess, Gerner, Hein et al. (2024), *First steps towards real-world traffic signal control optimisation by RL*](https://portal.fis.tum.de/en/publications/first-steps-towards-real-world-traffic-signal-control-optimisatio/) | Journal of Simulation 18(6), 957–972 | Training on estimates of real traffic situations; tested in simulation | 1 intersection (first results) | The existing pre-optimised real-world control |

### 5.2 Methods, findings and limitations

| # | Method | Key findings | Limitations |
| --- | --- | --- | --- |
| 1 | Multi-agent RL with one agent per intersection; an independent mode, and an integrated mode in which neighbouring agents coordinate their actions | Average intersection delay fell by 27% (independent) and 39% (integrated); travel time on the busiest routes fell by 15% and 26% | Simulation only; one morning-peak scenario; classic (non-deep) RL |
| 2 | Deep Q-network combining an image of vehicle positions with queue length, waiting time and current phase; action: keep or switch phase; reward: weighted sum of queue, delay, waiting time, switching, throughput and travel time | On real data, 32% better reward, 38% shorter queues and 19% less delay than the best baseline; the learned policy adapts to peak/off-peak and weekday/weekend traffic | One intersection with two phases; hand-weighted reward; simulation only |
| 3 | One deep Q-network agent per intersection; state: phase and vehicle counts on entering-lane segments and exiting lanes; action: one of four phases; reward: negative **pressure**, which links RL to max-pressure theory | Lowest average travel time on every synthetic and real dataset; for example 160 s versus 233 s for IntelliLight (about 31% lower) on a heavily loaded 6-intersection arterial | Ignores drivers changing routes; trial-and-error learning is costly and risky in the field; theory relies on simplifying assumptions |
| 4 | Decentralised multi-agent advantage actor–critic (MA2C); neighbours share their latest policies ("fingerprints") and distant traffic is down-weighted by a spatial discount factor | Best and most stable learning; in Monaco, average intersection delay about 23.5 s/veh versus 65.5 s/veh for the greedy controller | Waiting time removed from state and reward in Monaco; authors state it is not ready for field deployment (sensor noise, latency) |
| 5 | New action definition: the agent tunes the parameters of engineer-designed control programmes instead of switching phases freely, which keeps safety constraints; adds traffic-situation estimation and a feature extractor | More than 20% average improvement in traffic flow over the existing real-world control in first simulation tests | Results still from simulation; multimodal optimisation, scalability and continuous training after deployment are future work |

Across the five studies, the field moves from tabular to deep RL, from single intersections to networks, from hand-weighted to theory-based rewards, and from synthetic traffic towards real data and deployment constraints. None of them reports a controller running on real streets.


## 6. Research gap and takeaways for the project

RL consistently beats fixed-time and rule-based control in simulation, but its results depend strongly on reward design, and no reviewed study has shown a learned controller operating on real streets.

- **Compare against fixed-time, actuated and max-pressure control.** These are the fair reference points; studies 1 and 5 additionally compare against the control that is actually installed, which makes their gains easier to interpret.
- **Reward design matters most.** Hand-weighted rewards make results sensitive (study 2 and the surveys); a pressure-based reward (study 3) is simpler and has a theoretical link to throughput. Testing at least two reward definitions is worthwhile.
- **Start with one intersection, then scale.** A single-intersection deep Q-network (study 2) is a realistic first step; multi-agent coordination (studies 1, 3 and 4) is the natural extension.
- **Report standard metrics** — average waiting time, queue length, travel time and throughput — over several random seeds and both light and heavy demand.
- **Respect real-world constraints.** Restricting the agent to safe, engineer-approved signal programmes (study 5) is a promising way to close the gap between simulation and deployment.

Open question for the project: which simulator and scenario to use; SUMO with a single four-arm intersection is the most common starting point.

## References

1. Chu, T., Wang, J., Codecà, L., & Li, Z. (2020). Multi-agent deep reinforcement learning for large-scale traffic signal control. *IEEE Transactions on Intelligent Transportation Systems, 21*(3), 1086–1095. [arXiv:1903.04527](https://arxiv.org/abs/1903.04527)
2. El-Tantawy, S., Abdulhai, B., & Abdelgawad, H. (2013). Multiagent reinforcement learning for integrated network of adaptive traffic signal controllers (MARLIN-ATSC): Methodology and large-scale application on downtown Toronto. *IEEE Transactions on Intelligent Transportation Systems, 14*(3), 1140–1150. https://doi.org/10.1109/TITS.2013.2255286
3. Federal Highway Administration. *Traffic Signal Timing Manual*, Chapter 5: Vehicle and pedestrian timing parameters. [Link](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm)
4. Meess, H., Gerner, J., Hein, D., Schmidtner, S., Elger, G., & Bogenberger, K. (2024). First steps towards real-world traffic signal control optimisation by reinforcement learning. *Journal of Simulation, 18*(6), 957–972. https://doi.org/10.1080/17477778.2024.2364715
5. SUMO documentation. *Traffic Lights*. Eclipse SUMO. [Link](https://sumo.dlr.de/docs/Simulation/Traffic_Lights.html)
6. Webster, F. V. (1958). *Traffic signal settings* (Road Research Technical Paper No. 39). HMSO. Formula as presented by the [University of Idaho signal timing manual](https://www.webpages.uidaho.edu/niatt_labmanual/Chapters/signaltimingdesign/theoryandconcepts/CycleLengthDetermination.htm).
7. Wei, H., Chen, C., Zheng, G., Wu, K., Gayah, V., Xu, K., & Li, Z. (2019). PressLight: Learning max pressure control to coordinate traffic signals in arterial network. In *Proceedings of the 25th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining* (pp. 1290–1298). ACM. [Link](https://jhc.sjtu.edu.cn/~gjzheng/paper/kdd2019_presslight/kdd2019_presslight_paper.pdf)
8. Wei, H., Zheng, G., Gayah, V., & Li, Z. (2019). A survey on traffic signal control methods. *arXiv:1904.08117*. [Link](https://arxiv.org/abs/1904.08117)
9. Wei, H., Zheng, G., Gayah, V., & Li, Z. (2020). Recent advances in reinforcement learning for traffic signal control: A survey of models and evaluation. *ACM SIGKDD Explorations Newsletter, 22*(2), 12–18. [Link](https://jhc.sjtu.edu.cn/~gjzheng/paper/kddEN2021/kddEN2021_paper.pdf)
10. Wei, H., Zheng, G., Yao, H., & Li, Z. (2018). IntelliLight: A reinforcement learning approach for intelligent traffic light control. In *Proceedings of the 24th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining* (pp. 2496–2505). ACM. https://doi.org/10.1145/3219819.3220096
