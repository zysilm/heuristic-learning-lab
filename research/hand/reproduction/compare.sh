#!/bin/bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../../.." && pwd)"
export PEN_DIR="$(cd "${1:-$here/../references/unitree}" && pwd)"
out="$root/data/hand/reproduction"
mkdir -p "$out"
for k in 0 1 6; do
  SHIFT=$k "$root/.venv/bin/python" -B "$PEN_DIR/eval.py" "$here/shift.py" --seed 845230 --trials 32 > "$out/shift-$k.txt"
done
