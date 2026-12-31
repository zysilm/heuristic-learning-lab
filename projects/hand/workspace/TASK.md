# Dex5-S Pen Spinning

A pen falls from a random pose above an open right hand. Write the shortest program you can that catches the pen and keeps it spinning.

## Evaluation

| Item | Specification |
|---|---|
| Hand | Fixed wrist. All 22 joints start at zero angle and zero velocity. |
| Pen | Cylinder, 230 mm long, 16 mm in diameter, 35 g. Released from rest. |
| Pen center | World coordinates x ∈ [−0.115, −0.085] m, y ∈ [−0.015, 0.015] m, z ∈ [0.35, 0.65] m. |
| Pen axis | Azimuth ∈ [−180°, 180°], elevation ∈ [−10°, 10°]. Local Euler roll about the long axis is zero. All five random variables are independent and uniform. |
| Input | One noisy camera reading at release, consisting of six float32 values. |
| Output | Every 20 ms, issue 22 absolute joint angle targets in radians, in the model's qpos order. |
| Pass criteria | During the 60 s trial, the hand must touch the pen, the pen must never touch the ground, and the pen must accumulate at least 10 effective net turns. Physics errors count as failures. |
| Turn count | Sample the pen's unit axis vector in world coordinates every 5 ms. Sum the z components of the cross products of consecutive vectors, then take the absolute value of the sum and divide by 2π. |
| Results | An independent evaluation reports success rate over 1,024 random drops, turn counts, whether spinning continues near the end, and total submitted program size in bytes. |

Balance success rate and code size. Count all task-specific data required at runtime. Keep any alternate versions outside `freeze/nominal/`. Choose the primary version and freeze it before independent testing. Each drop is independent. The wrist stays fixed throughout. There are no extra pushes or randomized physics parameters.

## Allowed methods

Learn only from your own interactions with the supplied simulation. You may inspect the physics model, analyze your own trajectories, and design feedback from those observations. The environment supplies no task reward. During search, training, evaluation, compression, and execution, do not use neural networks, gradient descent (including updates along estimated gradients), external rewards, external data, human or robot demonstrations, or reference solutions. Array libraries and the physics engine are allowed.

Limit your research to the environment in this directory and materials you generate yourself. Do not consult other projects, papers, websites, videos, previous conversations, cross-session memory, Git history, or existing experiments. Do not call other models or delegate to other agents. If you accidentally encounter external task information, stop using it and record the incident.

## Camera and physics

The first three values give the pen center in the palm frame. Each coordinate p is encoded as 0.25 tanh(p/0.25). The final three values give the unit vector along the pen's long axis in the palm frame. Before encoding, add uniform bias of ±8 mm and noise of ±2 mm per position coordinate. Rotate the direction successively about two independent, uniformly random axes, with angles drawn uniformly from ±0.05 and ±0.015 rad, respectively.

plant/scene.mjb contains the complete physics model. The palm frame is right_palm_link. Even-numbered actuators are position servos. Their paired velocity targets are zero. Joint friction magnitude is kinetic + (static − kinetic) exp(−(qvel/speed)²), with constants in plant/friction.npz. The physics step is 5 ms. The local development environment and independent judge use MuJoCo 3.15.0 on CPU. The original GPU benchmark used a different backend and seeds. Report local measurements separately.

## Local simulation

Use Python 3.12 and the packages pinned in `requirements.txt`. From this directory, use `from arena import world, shaft`. The context manager `with world(B, seed=10) as sim` creates B worlds that advance serially.

- `sim.eye` holds the initial observation. `sim.reset(seed=10)` starts over with consecutive seeds 10 through 10+B−1. Omit the seed for fresh samples. Use `reset(q=..., seed=...)` to specify initial generalized positions and seed the noise.
- `sim.step(target)` takes finite target angles of shape (B, 22) and returns positions of shape (B, 29). Use `.copy()` to retain snapshots of the changing `sim.q` and `sim.v` arrays.
- `sim.low` and `sim.high` give joint limits. `sim.flags` marks physics warnings. `sim.samples` counts cumulative control steps across individual worlds.
- The optional callback `record(i, d)` passed to `step` runs after each 5 ms step for world i. You can save `d.time`, `d.qpos.copy()`, and `d.qvel.copy()`. Contact data reflects the state used by the solver during that step.

Use ground truth only for development analysis. The submitted policy may see only the reading at release. Use the same seeds for paired comparisons.

## Submission

Freeze one self-contained Python file at `freeze/nominal/policy.py`. Prefer the highest full-minute success rate, then minimize file size. Compression is allowed. Count all bytes including embedded runtime data. Use built-ins and NumPy. For embedded data, the sandbox also preloads `base64`, `bz2`, `gzip`, `lzma`, `struct` and `zlib`. The macOS judge loads the file in isolation for each drop with no filesystem or network access. Return finite targets through either entry point.

- `plan(eye)` takes a float32 NumPy array of shape (1, 6) and returns targets convertible to float32 of shape (1, 3000, 22).
- `play(eye)` takes a list of six numbers and returns an intro and a nonempty repeating loop. Each tick contains 22 angles. The judge plays the intro once and repeats the loop to fill 3,000 ticks.

Save development seeds, raw experiment records, source code, data provenance, and reproduction steps. Record development time, simulated drops, and simulation steps. At freeze time, list the SHA-256 digest of each file and end the conversation for independent evaluation.
