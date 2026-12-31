#!/bin/bash
set -eu
export PEN_DIR="$(cd "$1" && pwd)"
for k in 0 1 6; do
  SHIFT=$k uv run --no-project --python 3.12 --with numpy==2.2.6 --with mujoco==3.15.0 python "$PEN_DIR/eval.py" shift.py --seed 845230 --trials 32 > "shift-$k.txt" &
done
wait
