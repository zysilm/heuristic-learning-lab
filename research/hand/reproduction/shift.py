"""Use with unitree/eval.py. Set PEN_DIR to the unitree directory."""
from pathlib import Path
from runpy import run_path
import os
base = run_path(str(Path(os.environ["PEN_DIR"]) / "365b.py"))["play"]
def play(eye):
    intro, loop = base(eye)
    k = int(os.environ["SHIFT"]) % len(loop)
    return intro, loop[k:] + loop[:k]
