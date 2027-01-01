# Autonomous Parallel Parking (old)

Run Python 3.10 or later from this directory. The simulator uses only the standard library. Check the environment with the stationary input first.

```sh
python3 -B parking.py --seed 7 --count 2
mkdir -p freeze/nominal
# After writing the controller
python3 -B parking.py freeze/nominal/policy.py --seed 7 --count 10
```

Each batch uses consecutive integer seeds starting at the specified seed. The command prints the first episode and the batch summary. It atomically replaces `replay.json` with the first episode's initial state and trajectory for HL Lab's overhead video. Repeat a single seed to inspect a case.

```python
from parking import Env, batch, episode, load
env = Env(7)
obs = env.reset(7)  # Restore the same initial conditions and clear all counters.
obs, status = env.step((0, 0))
# Once the policy exists, load a fresh controller for each episode.
# rows = batch(lambda: load("freeze/nominal/policy.py"), range(10))
# row = episode(load("freeze/nominal/policy.py"), 7, "replay.json")
```

## Controller interface

Submit only `freeze/nominal/policy.py`. Each episode executes the source in a fresh namespace with `__name__ = "policy"` and calls `act(obs)`. Global state may persist within an episode. Each observation is a dictionary of pre-action values.

| Field | Value |
|---|---|
| `state` | Tuple `(x, y, h, v, d)` giving rear axle center, heading, signed speed and actual front-wheel angle |
| `cars` | Tuple of two axis-aligned rectangles, rear car first |
| `slot` | Parking space `(0, 0, L, 2.5)`. All rectangles use `(min_x, min_y, max_x, max_y)` |
| `step` | Completed steps, initially zero |
| `hold` | Consecutive steps meeting all parking conditions, initially zero |

Use meters, radians and seconds. The curb lies at y = 0, with the road on the positive y side. Forward along the curb is positive x. Heading increases counterclockwise from positive x and wraps to [−π, π). Forward speed and left steering are positive.

Return a two-element tuple or list of finite Python integers or floats. The first value is the target front-wheel angle within ±35° in radians. The second is longitudinal acceleration in [−3, 3] m/s². Invalid actions end the episode immediately. Calling `step` after termination raises `RuntimeError` until reset.

## Scenarios and dynamics

Using `random.Random(seed)`, draw uniformly in this order.

1. Slot length L in [5.6, 7.6] m.
2. Heading h in [−10°, 10°].
3. Rear axle x equal to L plus an offset in [0.5, 5] m.
4. Rear axle y in [3.1 + max(0, −3.65 sin h), 4.2] m. The lower bound allows clearance at the sampled heading.

Initial speed and steering are zero. The parked cars span [−4.6, 0] and [L, L + 4.6] along x. Both span [0.18, 2.02] along y. The road has no outer edge.

The rigid car measures 4.6 by 1.84 m with a 2.7 m wheelbase and 0.95 m overhangs. Each 0.1 s step first moves steering toward the target at up to 45°/s. Acceleration is limited to 2 m/s² and braking to 3 m/s². Speed is capped at ±3 m/s. Crossing zero or reaching a magnitude below 1e−12 sets speed to zero. Reversing is possible on the following step. Travel distance equals mean signed speed over the step times its duration. The car follows an arc of curvature tan(d)/2.7 using the updated steering. There is no slip, noise or sensing delay.

## Outcomes and ranking

The simulator checks the full body along each arc. Touching a car or curb produces `collision` even if the final pose would qualify. Recursive checks bound corner displacement against separating-axis gaps. Unresolved intervals with a displacement bound below 0.00001 m count as collisions. A collision frame shows the predicted end of that step. Crossing painted lines is allowed.

### Parking conditions

To succeed, meet all of these conditions at five consecutive step ends (0.5 s).

- The whole body is inside the slot and the vehicle is stationary (zero speed).
- It faces forward within 3° of parallel.
- The front and rear corners on the curb side of the body are each at most 0.30 m from the curb. Touching the curb is always a collision. Distances use the rectangular body, without tire or mirror geometry.

The first qualifying hold ends the trial. Parking time includes all motion, pauses and the final hold. Every additional step costs time. There is no prescribed finish time. A runaway guard stops unfinished simulations at 1,800 steps (180 simulated seconds) with `timeout`. Invalid commands yield `invalid`. Controller exceptions and independent evaluation process timeouts yield `error`. All unsuccessful trials earn zero points.

### Driving score (version 2)

Each success earns up to 100 points. Sum the following six components without rounding. The notation `2^x` means exponentiation. The constants set tradeoffs for this simulator.

| Component | Points | Measurement |
|---|---|---|
| Changes | 25 × 2^(−N/4) | N sign changes of nonzero speed. Ignore stops and the initial start. |
| Time | 20 × 2^(−T/20) | T simulated seconds since reset, including the hold. |
| Clearance | 10 × min(1, G/0.30) + 10 × 2^(−C/0.5) | G minimum parked-car gap in metres. C exposure to gaps below 0.30 m in seconds. |
| Width | 15 × 2^(−W/0.50) | W additional road width in metres beyond the initial outer edge. |
| Placement | 6 × max(0, 1−E/0.18) + 4 × max(0, 1−D/H) | E worst absolute deviation of the two final curb distances from 0.18 m. D absolute longitudinal displacement of the body center from the slot center. H half the slot length minus half the final projected body length along x. |
| Smoothness | 10 × 2^(−V/12) | V cumulative variation of actual acceleration and steering rate. |

For G use the Euclidean gap between the body rectangle and the closer parked rectangle, excluding the curb. For W track the greatest y of any body corner and subtract the initial maximum. Sample both at reset and at the midpoint and end of every collision-free arc. C sums `0.1 × max(0, 1 − gap / 0.30)²` using each step's midpoint gap in metres. G includes the assigned start. These samples supplement the swept collision check.

At each step compute actual signed acceleration A = Δspeed / 0.1 and actual steering rate R = Δsteering / 0.1. V sums `|ΔA| / 3 + |ΔR| / radians(45)` between consecutive samples, with zero A and R before and after the trajectory. Waiting cannot dilute accumulated variation. For example, 20 s earns 10 time points and 40 s earns 5, even when both trials use identical controls apart from an initial pause.

### Candidate selection

Compare frozen candidates on the same fresh scenarios. First maximize success rate. Only consider candidates with at least one success and within 0.5 percentage points of the top rate. Among these, maximize mean score across **all** attempts, including zeros for failures. Break exact ties by fewer bytes in `policy.py`, including all specialized code, data and decoding logic. Keep remaining ties.

Use `best_candidates(results)` with a list of batch summaries, each extended with its submission size under `bytes`. Each episode reports `score` and the breakdown under `points` (empty for failures). Batch summaries include the mean score and mean points per component across all attempts, full outcome counts and the Wilson 95% interval. Physical measurements in the summary are means over successes, or null if none succeed. Retain all outcomes, report the test seeds, and use fresh validation samples after tuning. Keep reports outside the submission directory.

## Constraints

Use only the supplied simulator and Python standard library. Follow the research restrictions in the goal. You may inspect the model and derive your own methods. Do not alter official criteria, consult external material or read private seeds.

The deterministic submission may use only standard-library dependencies and embedded data. It must not import the simulator, access files, standard streams, networks or processes, inspect its caller or communicate across episodes. Independent evaluation starts a fresh process per episode with a five-second wall-clock limit including startup. Each action must serialize to a single JSON line of at most 256 bytes. Development tools do not enforce these resource limits. Run only trusted code.
