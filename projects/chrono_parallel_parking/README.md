# Chrono Parallel Parking

Research ground-truth, closed-loop parking with a Project Chrono Sedan on a flat road. The V3 score rewards fewer accepted shifts, prompt parking, clearance, limited road use, even final gaps and smooth motion. A simulated idle input produces creep in both directions. An optional finish flag allows temporary stops before the final braked hold. Use fresh sessions for this revision. Earlier scores are not comparable.

## Setup

Run `./hl setup chrono_parallel_parking` from the repository root to install Chrono. Only explicitly requested setup installs this optional environment. On Apple Silicon the installer verifies the micromamba 2.10.0 executable and selects the tested PyChrono 10.0.0 Python 3.12 build. Allow several GB for installation and package caches. Other platforms require micromamba and a matching conda package, and have not been tested. Python, Chrono and assets live in data/chrono/env. The physics run on CPU. The 3D viewer requires WebGL 2 and FFmpeg with libx264 on PATH. Setup verifies the Three.js 0.179.1 package and retains its MIT license under `data/chrono/three-0.179.1/`. It installs Playwright in a separate `data/chrono/viewer/` environment. Background rendering uses local Chrome or Playwright Chromium, downloading Chromium during setup if needed. No external service is required for replay.

The [Sedan](https://github.com/projectchrono/chrono/tree/10.0.0/src/chrono_models/vehicle/sedan) provides the dynamics, [TMeasy](https://api.projectchrono.org/10.0.0/wheeled_tire.html) models tire response, and the [collision asset](https://github.com/projectchrono/chrono/blob/10.0.0/data/vehicle/sedan/sedan_chassis_col.obj) supplies a convex hull. Vehicle dimensions are rounded conservatively. The dimensions of fixed mirror boxes and parking tolerances are experimental assumptions. Positions use the chassis reference. Initial y leaves room for mirrors. Body and mirror clearances affect driving scores. Project Chrono is distributed separately under its [own license](https://github.com/projectchrono/chrono/blob/10.0.0/LICENSE).

## Research

Start a new session in **Chrono Parallel Parking**. The [goal](GOAL.md) and [task](workspace/TASK.md) specify research constraints, normalized steering and pedal commands, direction selection and scoring. Run `python run.py my_script.py` from the session workspace. Verify the installation with `python workspace/run.py tests/test_chrono.py` from the project directory. Use a source checkout for the tests. Review generated code before running it.

## Evaluate a frozen submission

Run the following from `projects/chrono_parallel_parking/` with `WORK_DIR` set to the absolute path of the session's working directory. Review the submission and research restrictions before execution.

```sh
MASTER=$(python3 -c 'import secrets; print(secrets.randbits(128))')
python3 workspace/run.py -I -B evaluation/check.py "$WORK_DIR/freeze/nominal" --seed "$MASTER" --count 1000
```

Generate the private master seed after freezing candidates. Reuse it for all candidates in the comparison. The evaluator draws successive 64-bit seeds with `random.Random(MASTER).getrandbits(64)`, using one generator per batch. Save the master seed, per-episode JSON lines and final summary outside the research directory. Pass the final summary lines as parsed dictionaries to `parking.best_candidates` for the task's 0.5 percentage point tolerance and quality ranking.

The evaluator advances the original project simulator and sends observations to a fresh policy subprocess per episode. The 90-second wall-clock limit includes startup. Use the same computer and Python version across candidates. Python isolated mode and subprocesses alone do not sandbox code. For untrusted submissions, use an offline environment without sensitive files, with read-only evaluation files and limits on CPU, memory and processes.

## Review a replay

HL Lab invokes the renderer during and after research. After setup, supply absolute directory paths to render manually.

```sh
python3 -I -B visualization/render.py "$WORK_DIR" "$OUTPUT_DIR"
```

Video and Playground share a local [Three.js](https://threejs.org/) scene. Both use the installed [Project Chrono Sedan meshes](https://github.com/projectchrono/chrono/tree/10.0.0/data/vehicle/sedan) for the chassis, rims and tires, plus Chrono road, vegetation and sky textures. A headless browser renders video without opening a native window. The blue car is controlled, yellow traces its chassis reference and mint marks the slot. Front and rear views are virtual cameras used only for review. The visible mirror boxes match the simulation additions. Wheel rotation is estimated from speed, front steering uses the measured mean angle, and vertical suspension movement is omitted. Collision and score always come from the simulator.

The renderer reads numeric traces only. It samples `.hl-preview/` or the archived round samples, and supports a manual `replay.json`. It atomically publishes separate success, failure and progress clips. Missing or partial input preserves the last useful clip. Videos use 10 fps up to 451 frames. Longer clips sample the full duration at a lower frame rate to bound rendering time. Playground retains every simulation frame.

## Try a saved policy

Open **Playground** in a session, choose a round and confirm project trust. HL Lab supplies the session's original simulator and the selected submission. The launch button appears after a completed round saves a submission. Only sessions with multiple eligible rounds show a selector.

1. Load a seed from 0 to 4294967295. Try 7 first. **Reset** restores the last loaded scene.
2. Drag the blue car or adjust space length, chassis reference position and heading. Manual trials allow headings up to ±90°, offsets from −8 to +12 m relative to the front of the space and curb distances up to 12 m. The minimum distance depends on heading. A warning identifies poses outside the evaluation distribution.
3. Drag the road to orbit and scroll or use **+** and **−** to zoom. Select **Top** for an overhead view or switch to **Front** or **Rear** to inspect clearances. Select **Orbit** to restore the default camera.
4. Choose **Run parking trial** to execute a reviewed policy in a separate Python process with your local permissions and a 50-second wall-clock timeout. Pause, change speed or scrub through the replay. **Edit start** retains the custom pose. Changing rounds resets the scene.

The steering dial shows the rate-limited input as a percentage. Its rotation follows the [Chrono Sedan pinion angle](https://github.com/projectchrono/chrono/blob/10.0.0/src/chrono_models/vehicle/sedan/Sedan_RackPinion.cpp) with interpolation between replay samples. **Front wheel angle** shows the mean of the two measured front wheel angles. The pedal bars show driver commands, excluding simulated idle drive. Results include final front and rear gaps and peak acceleration on each axis. Trials use the session's `parking.Env` and leave saved trajectories and official scores unchanged.

## Scope

This is a low-speed simulation, with exact poses and stationary obstacles. No physical curb impact, mirror folding, sensor uncertainty, tire-sidewall damage or moving traffic is modeled. Contact terminates trials without assessing damage. The envelope check is conservative and discretized. The engine is not calibrated to a specific real car. No real-world safety or parking success is established.
