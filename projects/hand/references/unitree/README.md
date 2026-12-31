# Catch a pen and spin it for a minute

The hand gets one look at the falling pen and picks a starting point in a loop of eight poses. [The 365-byte policy](365b.py) includes all 176 joint targets. The simulator and scoring code are separate. In the [video](../figures/pen-spin.mp4), it passed **913 of 1,024 drops (89.2%)**.

## Run the evaluation

From the repository root, use Python 3.12 and a fresh virtual environment. Only the scene needs Git LFS. No GPU or demonstration data is required.

~~~sh
git lfs pull -I unitree/scene.npz
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install numpy==2.2.6 mujoco==3.15.0
python unitree/eval.py
~~~

The CPU evaluator uses a separate set of 128 drops (seeds 845230–845357). It prints each seed, effective turns and pass/fail, then the total. Expect some variation with different drops and small differences in simulated contacts. Watch the first drop or replay a miss (seed 845239). On macOS, use `mjpython` for the viewer.

~~~sh
python unitree/eval.py --view --trials 1
python unitree/eval.py --view --seed 845239 --trials 1
~~~

## Try a 10% thicker pen

The first command below changes only the diameter from 16 to 17.6 mm. The second uses the [adjusted 365-byte program](365b-thick.py) on that same pen. On the 1,024 drops in the video, the original grip passed 869 (84.9%) and the adjusted grip passed 923 (90.1%). The adjustment used eight seconds of simulated motion with the original pen and the new diameter.

~~~sh
python unitree/eval.py --thick
python unitree/eval.py --thick unitree/365b-thick.py
~~~

## Try your own policy

Edit `unitree/mine.py` after copying. Use separate seeds while iterating, then compare the two policies on the same 128 drops.

~~~sh
cp unitree/365b.py unitree/mine.py
python unitree/eval.py unitree/mine.py --seed 0 --trials 8
python unitree/eval.py unitree/mine.py
~~~

The evaluator calls `play(eye)` once per drop. Return `(intro, loop)`, two sequences of ticks. The intro can be empty. The loop repeats after the intro. Each tick is a list of 22 joint target angles in radians, in hand joint order, held for 20 ms. The evaluator sends them to the even-numbered position actuators, starting with actuator 0.

- `eye[:3]` is the pen center in the palm frame, in meters, encoded as `0.25 * tanh(4 * position)`. Before encoding, we add two independent uniform offsets per coordinate, one within ±8 mm and one within ±2 mm.
- `eye[3:]` is the pen's unit axis in the same frame, rotated around two random axes by angles sampled uniformly within ±0.05 and ±0.015 radians.
- In the baseline, each group of eight characters encodes one joint across the eight poses. The angle for character `c` is `((ord(c) + 26) % 226 - 127) * 0.014`.

To change one joint in every pose without editing the string, try this in `unitree/mine.py` and rerun the same seeds.

~~~python
from pathlib import Path
from runpy import run_path

baseline = run_path(str(Path(__file__).with_name("365b.py")))["play"]

def play(eye):
    intro, loop = baseline(eye)
    for angles in loop:
        angles[0] += 0.02
    return intro, loop
~~~

## What counts as a pass?

The wrist is fixed. All joints start at zero. A 230 mm × 16 mm cylindrical pen (35 g) drops from rest. Its center starts uniformly within a 3 cm square over the palm, 35–65 cm above the floor. Yaw is uniform over a full turn and pitch over ±10°. Physics runs at 200 Hz and control at 50 Hz.

The hand must touch the pen, keep it off the floor for 60 seconds and accumulate at least 10 effective turns. For successive unit pen axes `u` and `v`, [the evaluator](eval.py) sums `u.x * v.y - u.y * v.x` every 5 ms, then takes the absolute value and divides by 2π. Reversals cancel and near-vertical spins count very little. Solver warnings count as failures.

This is a free-spin task in simulation. It uses the hand and pen from [Unitree's pen-spinning project](https://github.com/unitreerobotics/unitree_dex5s_pen_spin/tree/c94e1e8496f743f469d14475475166b14923747c) with a separate drop and scoring protocol. [scene.npz](scene.npz) contains both compiled scenes and the joint friction parameters. It has no keyframes. See the [project license](licenses/pen-spin.txt) and [robot license](licenses/robot.txt).
