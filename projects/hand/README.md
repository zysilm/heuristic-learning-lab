# Dex5-S Pen Spinning

Catch a randomly dropped pen and sustain genuine rotation for one minute with a compact controller. [GOAL.md](GOAL.md) combines the initial request and follow-up. [TASK.md](workspace/TASK.md) defines the local CPU interface, constraints, timing and single-file submission format.

## Setup

Run `./hl setup hand` from the repository root on macOS, then `./hl`. Use Python 3.12 with the [pinned packages](workspace/requirements.txt), curl and FFmpeg with libx264. Rendering also needs an OpenGL context. The blind judge uses the macOS sandbox.

[prepare.py](prepare.py) verifies the pinned [16 mm scene archive](https://github.com/Trinkle23897/beating-neural-nets/tree/0a8b3111993b4d71584fcee4a73641dab42c0d54/unitree) by SHA-256, caches it under `data/cache/` and extracts the model and friction parameters into `workspace/plant/`. Preserve the [Unitree pen spin](workspace/licenses/pen-spin.txt) and [robot](workspace/licenses/robot.txt) licenses.

## Experiment and replay

Start a new session from the project page. HL Lab copies only `workspace/` to the research directory. The goal is supplied separately. The [research archive](../../research/hand/) contains the paper, original GPU workflow, reference downloads and historical experiment tools. Keep these out of research sessions. For strict isolation, mount only the research inputs in a separate account or environment.

The local observer samples numeric poses. [render.py](visualization/render.py) reads those samples and compatible numeric traces, then publishes overhead MP4s without loading submitted code. The colored tips help distinguish full turns from oscillation. The replay shows development samples. Use independent evaluation to measure the submitted controller's success rate.

Copying this environment includes the simulator, installer and replay code. The independent judge, examples, playground and research archive stay with the original project.

Run `.venv/bin/python -B -m unittest discover -s projects/hand/tests` after setup to check the simulator, trajectory handling and judge with neutral fixtures.

## Independent evaluation

Once the policy is final, use the independent Mac judge. It accepts a single self-contained Python file with a plan or play entry point. Each distinct SHA-256 submission can complete evaluation once, with 1,024 trials by default. Official results stay in data/hand/private/ separately from development records. Evaluation and replay do not automatically execute arbitrary generated code.

    id=$(./hl judge freeze /absolute/path/to/policy.py)
    ./hl judge evaluate "$id" --workers 2

The local backend and seeds differ from the original experiment. A two-second catching test cannot establish a full-minute spinning success rate.

## Interactive drop playground

Open **Playground** inside a session with a WebGL-enabled browser on a Mac. Choose the round and confirm you trust the project. HL Lab prepares an isolated copy of the session’s original simulator and the selected submission.

1. Wait for a completed round with a saved, self-contained `policy.py` of up to 1 MiB. The Playground uses that submission directly. A round selector appears only when multiple submissions are available.
2. Set the center coordinates in millimeters, azimuth and elevation in degrees, and the camera noise seed. The sliders stay inside the task limits. **Randomize** changes both pose and seed.
3. Click **Run drop**. Only this action runs the selected policy, using the Mac judge's sandboxed single-file loader and its original CPU scoring routine. A trial simulates 60 seconds. Playback stops at ground contact if the pen falls.
4. Drag to orbit, scroll to zoom, or use the preset views. Scrub or change playback speed to inspect the two colored ends. Keep the same seed and pose when changing controllers to compare them on the same drop.

The preview samples the simulation at 50 Hz. The judge computes metrics at 200 Hz. This experiment runs in memory and never modifies a session or consumes an independent test submission.
