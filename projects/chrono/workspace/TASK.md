# Autonomous Parallel Parking

Work in this directory. Launch scripts with `python run.py SCRIPT.py` to select the supplied PyChrono 10.0.0 interpreter. No downloads or external materials are needed. Check reset and braking before running longer experiments.

```sh
python run.py -c "from parking import Env; e=Env(7); print(e.step((0,0,1,1)))"
mkdir -p freeze/nominal
# After writing your controller
python run.py parking.py freeze/nominal/policy.py --seed 7 --count 10
```

The CLI takes consecutive seeds, saves the first replay and prints the first result and batch summary. Use this API in your own scripts.

```python
from parking import Env, batch, episode, load

env = Env(7)
obs = env.reset(7)
obs, status = env.step((0, 0, 1, 1))
# rows = batch(lambda: load("freeze/nominal/policy.py"), range(10))
# row = episode(load("freeze/nominal/policy.py"), 7, "replay.json")
```

## Controller interface

Submit only `freeze/nominal/policy.py`. Each episode executes the source in a fresh namespace with `__name__ = "policy"` and calls `act(obs)`. Global state may persist within an episode. Each observation is a dictionary of pre-action values.

| Field | Value |
|---|---|
| `state` | Tuple `(x, y, h, v, d)` giving chassis reference x and y, yaw, signed forward speed and mean actual front-wheel angle |
| `cars` | Six axis-aligned rectangles. Rear car first, then front car. Each group contains body, left mirror, right mirror |
| `parts` | Own (longitudinal offset, lateral offset, half-length, half-width) for body and both mirrors |
| `gear`, `steering` | Current direction (+1 drive, −1 reverse) and normalized rate-limited steering command |
| `slot` | Parking space `(0, 0, L, 2.5)`. All rectangles use `(min_x, min_y, max_x, max_y)` |
| `step` | Completed steps, initially zero |
| `hold` | Consecutive steps meeting all parking conditions, initially zero |

Use meters, radians and seconds. The curb lies at y = 0, with the road on the positive y side. Forward along the curb is positive x. Heading increases counterclockwise from positive x and wraps to [−π, π). Forward speed and left steering are positive.

Return `(steering, throttle, brake, gear)` or append an optional fifth number `finish` (0 or 1, default 1). Use a tuple or list of finite Python numbers. Set finish to 0 to defer the final hold while positioning, including temporary stops. It never moves the vehicle. Use normalized steering in [−1, 1] (positive left), two pedal fractions in [0, 1], and gear +1 or −1. Direction changes are ignored while absolute speed exceeds 0.05 m/s. Each control step moves the normalized steering command toward its target by at most 0.15. Invalid input ends the episode. Reset before stepping again after termination.

## Scenarios and dynamics

Draw independently using `random.Random(seed).uniform` in order. Length L in [5.92, 7.92] m, yaw h in [−10°, 10°], chassis x offset relative to L in [0.5, 5] m, and y in [3.35 + 2.46 |sin h|, 4.4] m. Parked body centers are (−2.46, 1.11) and (L + 2.46, 1.11). The road has no outer edge.

The Chrono Sedan (2.776 m axle spacing) has suspension, TMeasy tires, a mapped engine, automatic transmission and brake locking. Flat terrain friction is 0.9. Each episode begins in drive with 0.6 s of braked suspension settling before the first observation. Position and velocity can vary slightly during settling. Each 0.1 s decision advances 50 dynamics ticks of 2 ms. Use only the exact observation fields above. There are no camera inputs or measurement errors. Never consult engine internals from a submitted policy.

The model approximates idle creep by applying a minimum engine input at each control boundary. With accepted direction g, signed speed v and brake fraction b, the floor is `0.14 × max(0, 1 − max(0, g × v)/1.25) × max(0, 1 − b/0.15)`. The engine gets the larger of that floor and the submitted throttle. Recorded pedal values remain the driver's commands. Brake input of 0.15 or greater cancels idle drive. Speed still follows the vehicle dynamics.

## Outcomes and ranking

Contact with a parked vehicle immediately fails, including mirror strikes. Chrono checks the moving chassis hull and mirrors against fixed boxes. A second planar check uses a conservative 4.92 × 1.86 m rectangle plus 0.24 × 0.16 m mirrors centered at local (0.75, ±1.01) m for each vehicle. Chassis contact with y=0 fails. Elevated mirrors may extend over the curb. The planar check bounds corner displacement between physics samples and treats unresolved close passes as collisions. A contact frame shows the last simulated pose. Painted lines can be crossed during entry.

### Parking conditions

To succeed, meet all of these conditions at five consecutive step ends (0.5 s).

- The whole body rectangle is inside the slot. Absolute forward speed is at most 0.03 m/s to accommodate braked vehicle motion.
- Signal finish, release throttle completely and hold at least 15% brake. Any interruption resets the hold.
- Face forward within 3° of parallel.
- Keep both curb-side body corners within 0.30 m of the curb. The final placement test uses body corners, excluding mirrors.

The first qualifying hold ends the trial. Parking time includes all motion, pauses and the final hold. Every additional step costs time. There is no prescribed finish time. A runaway guard stops unfinished simulations at 1,800 steps (180 simulated seconds) with `timeout`. Exceeding 3.05 m/s in either direction at a control boundary yields `overspeed` (0.05 m/s numerical margin). Invalid commands yield `invalid`. Controller exceptions and independent evaluation process timeouts yield `error`. All unsuccessful trials earn zero points.

### Driving score (version 3)

Each success earns up to 100 points. Sum the following six components without rounding. The notation `2^x` means exponentiation. The constants set tradeoffs for this simulator.

| Component | Points | Measurement |
|---|---|---|
| Changes | 20 × 2^(−(N + max(0, N−2))/4) | N accepted changes between D and R after the chassis has moved at least 0.10 m from its start. Initial selection, ignored requests and brake rebound do not count. Shifts after the first two cost twice as much in the exponent. |
| Time | 15 × 2^(−T/20) | T simulated seconds since reset, including the hold. |
| Clearance | 10 × min(1, G/0.30) + 10 × 2^(−C/0.5) | G minimum parked-car gap in metres. C exposure to gaps below 0.30 m in seconds. |
| Width | 15 × 2^(−W/0.50) | W additional road width in metres beyond the initial outer edge. |
| Placement | 5 × max(0, 1−E/0.18) + 10 × 2^(−max(0, B−0.10)/0.30) | E worst absolute deviation of the two final curb distances from 0.18 m. B absolute difference in metres between front and rear longitudinal gaps, measured from the projected body edges at the final stop only. |
| Smoothness | 5 × (2^(−V/12) + 2^(−max(0, P−1.5)) + 2^(−max(0, Q−2.0))) | V cumulative control variation. P and Q are peak absolute lateral and longitudinal accelerations in m/s². |

At each control step, divide the change in horizontal world velocity of the chassis center of mass by 0.1 s and resolve the vector in the vehicle frame at the midpoint yaw. Retain the largest absolute value on each axis. These comfort targets are simulator-specific. Exceeding them costs points without ending a trial. Centering is scored only at the end and is independent of entry clearance.

For G use the Euclidean gap between the closest pair of vehicle rectangles, including mirrors, excluding the curb. For W track the greatest y of any body or mirror corner and subtract the initial maximum. Sample both at reset and at the midpoint and end of every completed collision-free control interval. C sums `0.1 × max(0, 1 − gap / 0.30)²` using each step's midpoint gap in metres. G includes the assigned start. These samples supplement the swept collision check.

At each step compute actual signed acceleration A = Δspeed / 0.1 and actual steering rate R = Δsteering / 0.1. V sums `|ΔA| / 3 + |ΔR| / radians(45)` between consecutive samples, with zero A and R before and after the trajectory. Waiting cannot dilute accumulated variation. For example, 20 s earns 10 time points and 40 s earns 5, even when both trials use identical controls apart from an initial pause.

### Candidate selection

Compare frozen candidates on the same fresh scenarios. First maximize success rate. Only consider candidates with at least one success and within 0.5 percentage points of the top rate. Among these, maximize mean score across **all** attempts, including zeros for failures. Break exact ties by fewer bytes in `policy.py`, including all specialized code, data and decoding logic. Keep remaining ties.

Use `best_candidates(results)` with a list of batch summaries, each extended with its submission size under `bytes`. Each episode reports `score` and the breakdown under `points` (empty for failures). Batch summaries include the mean score and mean points per component across all attempts, full outcome counts and the Wilson 95% interval. Physical measurements in the summary are means over successes, or null if none succeed. Retain all outcomes, report the test seeds, and use fresh validation samples after tuning. Keep reports outside the submission directory.

## Constraints

Use only the supplied simulator and Python standard library. Follow the research restrictions in the goal. You may inspect the model and derive your own methods. Do not alter official criteria, consult external material or read private seeds.

The deterministic submission may use only standard-library dependencies and embedded data. It must not import the simulator, access files, standard streams, networks or processes, inspect its caller or communicate across episodes. Independent evaluation starts a fresh process per episode with a 90-second wall-clock limit including startup. Each action must serialize to a single JSON line of at most 256 bytes. Development tools do not enforce these resource limits. Run only trusted code.
