"""One reviewed policy per subprocess. Process separation is not a security sandbox."""

import json
import math
import os
import subprocess
import sys
import tempfile
import threading

import numpy as np

from metrics import load_target, score, validate_target


# The child sees only the source, static target and public observations. No
# simulator object, seed, paths to results, scores or development events.
_CHILD = r"""
import json
import sys
import numpy as np

reader = sys.stdin.buffer
writer = sys.stdout
sys.stdout = sys.stderr
code = reader.read(int(reader.readline()))
target = np.frombuffer(reader.read(400 * 300), dtype=np.uint8).reshape(300, 400).copy()
scope = {"__name__": "policy"}
try:
    exec(compile(code, "policy.py", "exec"), scope)
    act = scope["act"]
    scope["reset"](target)
except BaseException:
    print("init_error", file=writer, flush=True)
    raise

for line in reader:
    try:
        action = act(json.loads(line))
        if action is None:
            print("null", file=writer, flush=True)
            break
        a = np.asarray(action)
        if a.shape != (23,) or a.dtype.kind not in "iuf":
            raise ValueError
        out = json.dumps(a.astype(float).tolist(), allow_nan=False)
    except BaseException:
        print("act_error", file=writer, flush=True)
        raise
    print(out, file=writer, flush=True)
"""


def _action(proc, obs):
    try:
        proc.stdin.write((json.dumps(obs, allow_nan=False) + "\n").encode())
        proc.stdin.flush()
    except BrokenPipeError:
        # A failed reset may already have written its error marker.
        pass
    line = proc.stdout.readline(4097)
    if line == b"init_error\n":
        raise RuntimeError("policy load or reset(target) failed; check imports, reset and act")
    if line == b"act_error\n":
        raise RuntimeError("act(obs) failed or returned an invalid action")
    if len(line) > 4096 or not line.endswith(b"\n"):
        raise RuntimeError("policy terminated or returned an oversized response")
    if line == b"null\n":
        return None
    try:
        values = json.loads(line)
        if (type(values) is list and len(values) == 23
                and all(type(v) in (float, int) and math.isfinite(v) for v in values)):
            return values
    except (ValueError, RecursionError, OverflowError):
        pass
    raise ValueError("act(obs) must return 23 finite joint angles (rad) or None")


def run(source, seed, pose=None, *, record=None, timeout=90, target=None, cells=None):
    """Advance a trusted World using policy.py bytes. record(world) is read-only."""
    from arena import MAX_TICKS, World

    if target is None:
        target = load_target()
    validate_target(target, cells)
    world = World(seed=seed, pose=pose)
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
    env.update(OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", OMP_NUM_THREADS="1")
    with tempfile.TemporaryDirectory() as cwd, subprocess.Popen(
        [sys.executable, "-IBc", _CHILD],
        cwd=cwd,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:
        expired = threading.Event()

        def stop():
            expired.set()
            proc.kill()

        # Works on Windows too, including a stalled startup or blocked pipe.
        timer = threading.Timer(timeout, stop)
        timer.start()
        try:
            proc.stdin.write(str(len(source)).encode() + b"\n" + source + target.tobytes())
            proc.stdin.flush()
            obs = world.observe()
            if record:
                record(world)
            while world.tick < MAX_TICKS and not world.failed:
                action = _action(proc, obs)
                if action is None:
                    break
                obs = world.step(action)
                if record:
                    record(world)
        except BrokenPipeError as exc:
            raise RuntimeError("policy stopped before initialization") from exc
        finally:
            timer.cancel()
            timer.join()
            proc.kill()
            if expired.is_set():
                raise TimeoutError("policy trial exceeded wall-clock limit")
    world.finish()
    return score(world, target, cells)
