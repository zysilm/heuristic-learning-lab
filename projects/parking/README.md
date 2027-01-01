# Autonomous Parallel Parking (old)

Park a simulated car between two stationary vehicles from a randomized starting pose. Any contact with the curb or a parked car fails the trial. Stop fully inside the slot for half a second, facing forward within 3° of parallel and with both curb-side body corners within 30 cm of the curb.

Success on unseen scenarios comes first. At similar success rates, the [driving score](workspace/TASK.md) rewards fewer changes of direction (25 points), shorter elapsed time (20), clearance from other cars (20), less outward swing (15), accurate placement (10) and smooth motion (10). File size breaks exact ties. Time is measured continuously in 0.1 s increments. The 1,800-step runaway guard bounds resource use. It provides no scoring bonus.

HL Lab supplies [the research goal](GOAL.md) separately and copies only [workspace](workspace/) into each new session. All scenarios are generated locally. No downloads, demonstrations, reference controllers or preset test seeds are needed. The simulator requires Python 3.10 or later and uses the standard library.

## Start a session

Select **Autonomous Parallel Parking (old)** in HL Lab and choose **New session**. The project uses English for research instructions and reports. The [task specification](workspace/TASK.md) defines observations, actions, constraints, timing and the exact ranking rule. From a session's working directory, check the environment with stationary inputs.

```sh
python3 -B parking.py --seed 7 --count 2
```

Both episodes should time out. Once a controller is available, pass `freeze/nominal/policy.py` before the flags. Development batches use consecutive seeds. The simulator saves the first episode as `replay.json`.

## Evaluate a frozen submission

Run the following from `projects/parking/` with `WORK_DIR` set to the absolute path of the session's working directory. Review the submission and research restrictions before execution.

```sh
MASTER=$(python3 -c 'import secrets; print(secrets.randbits(128))')
python3 -I -B evaluation/check.py "$WORK_DIR/freeze/nominal" --seed "$MASTER" --count 1000
```

Generate the private master seed after freezing candidates. Reuse it for all candidates in the comparison. The evaluator draws successive 64-bit seeds with `random.Random(MASTER).getrandbits(64)`, using one generator per batch. Save the master seed, per-episode JSON lines and final summary outside the research directory. Pass the final summary lines as parsed dictionaries to `parking.best_candidates` for the task's 0.5 percentage point tolerance and quality ranking.

The evaluator advances the original project simulator and sends observations to a fresh policy subprocess per episode. The five-second wall-clock limit includes startup. Use the same computer and Python version across candidates. Python isolated mode and subprocesses alone do not sandbox code. For untrusted submissions, use an offline environment without sensitive files, with read-only evaluation files and limits on CPU, memory and processes.

## Review a replay

HL Lab invokes the renderer during and after research. To render manually, use the lab's Python with Pillow 10.1 or later and FFmpeg with libx264 on PATH. Supply absolute directory paths.

```sh
python3 -I -B visualization/render.py "$WORK_DIR" "$OUTPUT_DIR"
```

The renderer reads only trajectory data and atomically publishes `parking.mp4` at 10 fps. Missing or incomplete input leaves the last video intact. The blue car is the controlled vehicle, white lines show wheel angles, yellow traces the rear axle and green marks the parking space.

## Try a saved policy

Open **Playground** in a session, choose a round and confirm project trust. HL Lab supplies the session's original simulator and the selected submission. The launch button appears after a completed round saves a submission. Only sessions with multiple eligible rounds show a selector.

1. Load a seed from 0 to 4294967295. Try 7 first. **Reset** restores the last loaded scene.
2. Drag the blue car or adjust space length, rear axle position and heading. Manual trials allow headings up to ±90°, offsets from −8 to +12 m relative to the front of the space and curb distances up to 12 m. The minimum distance depends on heading. A warning identifies poses outside the evaluation distribution.
3. Choose **Run parking trial** to execute a reviewed policy in a separate Python process with your local permissions and a five-second timeout. Pause, change speed or scrub through the replay. **Edit start** retains the custom pose. Changing rounds resets the scene.

Trials use the session's `parking.Env` and leave saved trajectories and official scores unchanged.

## Scope

The two-dimensional kinematic bicycle model omits tire dynamics, moving traffic, sensor errors and the outer road boundary. Variation in actual acceleration and steering rate approximates smoothness. Vehicle geometry, actuator limits, sampling ranges, parking tolerances and resource limits are experimental assumptions. Feasibility has not been established for every scenario. Results apply only to this simulator.

## Design references and versions

[IVISTA 2026, Appendix A, Table A.2](https://www.i-vista.org/d/file/p/2026-11-03/a7fac9ec3cc088decbefc18393bf059f.pdf) informed the attention to direction changes, curb distance and orientation. [ParkFlow, section 4.1](https://arxiv.org/abs/2612.23959) motivated separate measures for elapsed time, terminal accuracy and motion quality. This locally designed benchmark uses body corners, speed reversals and simulated time from reset. Its weights and scales are experimental choices. A four-reversal difference halves the change points, 20 additional seconds halve time points and 0.50 m more swing halves width points. The 0.18 m placement target matches the adjacent vehicles.

Start a new session to use version 2. Earlier sessions retain their initial simulator and Playground rules. Use this checkout's evaluator for version 2 only. Scores across versions are not comparable.
