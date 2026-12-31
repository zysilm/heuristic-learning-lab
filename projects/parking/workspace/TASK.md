# Autonomous Parallel Parking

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

For `success`, the entire body must be inside the slot, the absolute heading at most 5° and speed exactly zero at five consecutive step ends. Failure to succeed by step 450 yields `timeout`. Invalid commands yield `invalid`. Exceptions and independent evaluation timeouts yield `error`. Count all failures in the denominator.

Compare candidates on the same fresh scenarios. Among candidates within 0.5 percentage points of the highest success rate, minimize the following criteria in order. Exact ties remain tied.

1. Raw byte count of `policy.py`, including all specialized code, data, parameters and decompression logic.
2. Mean `effort` over successes. Each episode averages `(Δv/0.3)² + (Δd/radians(4.5))²` over steps.
3. Mean `shifts` over successes. Count sign changes in nonzero speeds, excluding the initial start.

With no successes, behavioral metrics rank as infinity and appear as JSON null. Mean successful `steps` is diagnostic only. `wilson95` gives the Wilson 95% interval. Freeze before final validation, use unseen seeds, retain failures and draw fresh samples after any tuning. Keep reports outside the submission directory.

## Constraints

Use only the supplied simulator and Python standard library. Follow the research restrictions in the goal. You may inspect the model and derive your own methods. Do not alter official criteria, consult external material or read private seeds.

The deterministic submission may use only standard-library dependencies and embedded data. It must not import the simulator, access files, standard streams, networks or processes, inspect its caller or communicate across episodes. Independent evaluation starts a fresh process per episode with a five-second wall-clock limit including startup. Each action must serialize to a single JSON line of at most 256 bytes. Development tools do not enforce these resource limits. Run only trusted code.
