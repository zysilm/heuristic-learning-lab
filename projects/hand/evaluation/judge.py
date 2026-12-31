"""Private, one-shot CPU evaluation. Keep this module outside the search workspace."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time

import numpy as np
import mujoco as mj
from projects.hand.workspace.arena import world, shaft, PLANT

ROOT = Path(__file__).resolve().parents[3]
PRIVATE = ROOT / "data/hand/private"
STEPS = 3000
SHAPE = (STEPS, 22)

# Python startup and import happen before this process sees any policy bytes.
# Seatbelt is the same OS sandbox used by sandbox-exec. Deny by default.
CHILD = r"""
import ctypes, sys, resource
# Compact policies decode embedded arrays after filesystem access is denied.
import base64, bz2, gzip, lzma, struct, zlib
import numpy as np
resource.setrlimit(resource.RLIMIT_CPU, (8,9))
resource.setrlimit(resource.RLIMIT_FSIZE, (264000,264000))
sandbox = ctypes.CDLL('/usr/lib/libsandbox.dylib')
if sandbox.sandbox_init(b'(version 1)(deny default)(allow sysctl-read)',0,None):
    raise SystemExit(90)
eye=np.frombuffer(sys.stdin.buffer.read(24),dtype='<f4').copy()
source=sys.stdin.buffer.read()
scope={'__name__':'policy'}
exec(compile(source,'policy.py','exec'),scope)
if 'plan' in scope:
    result=np.asarray(scope['plan'](eye.reshape(1,6)),dtype='<f4')
    if result.shape != (1,3000,22): raise ValueError('bad plan')
else:
    intro, loop=scope['play'](eye.tolist())
    if not len(loop): raise ValueError('empty loop')
    result=np.asarray([intro[i] if i<len(intro) else loop[(i-len(intro))%len(loop)]
                       for i in range(3000)],dtype='<f4')
    if result.shape != (3000,22): raise ValueError('bad play')
sys.stdout.buffer.write(result.tobytes())
"""


def generate(source, eye):
    if sys.platform != "darwin":
        raise RuntimeError("Sandboxed controller execution requires macOS.")
    # No pickle, shared paths, user environment or sibling observations.
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        run = subprocess.run(
            [sys.executable, "-IBc", CHILD],
            cwd="/",
            env={"OPENBLAS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"},
            input=np.asarray(eye, dtype="<f4").tobytes() + source,
            stdout=output,
            stderr=errors,
            timeout=12,
        )
        if run.returncode:
            message = f"policy generation failed (exit {run.returncode})"
            # Report missing imports without forwarding arbitrary policy stderr.
            errors.seek(max(0, errors.tell() - 512))
            last = errors.read(512).rstrip().split(b"\n")[-1]
            missing = re.fullmatch(rb"ModuleNotFoundError: No module named '([\w.]+)'", last)
            if missing:
                message += f" — module '{missing[1].decode('ascii')}' unavailable in sandbox"
            raise RuntimeError(message)
        output.seek(0)
        data = output.read(264001)
    if len(data) != 264000:
        raise ValueError("unexpected action buffer size")
    targets = np.frombuffer(data, dtype="<f4").reshape(SHAPE)
    if not np.isfinite(targets).all():
        raise ValueError("nonfinite targets")
    return targets


def score(sim, actions):
    m, d = sim.cpu, sim.data[0]
    (pen,) = np.flatnonzero(m.geom_bodyid == m.nbody - 1)
    r, half = m.geom_size[pen, :2]
    first = None
    trajectory = np.empty((12001, 29))
    trajectory[0] = d.qpos
    j = 0
    start = time.monotonic()

    def record(_, data):
        nonlocal first, j
        if first is None and data.ncon:
            c = data.contact
            hand = (m.geom_bodyid[c.geom] != 0).all(axis=1)
            if (hand & (c.geom == pen).any(axis=1) & (c.dist <= 0)).any():
                first = j * 0.005
        j += 1
        trajectory[j] = data.qpos

    for target in actions:
        sim.step(target[None, :], record=record)
        if sim.flags[0]:
            break
    valid = j == 12000 and not sim.flags[0] and np.isfinite(trajectory).all()
    result = {
        "simulation_s": time.monotonic() - start,
        "first_contact_s": first,
        "pass": False,
        "reason": "physics",
        "turns": 0.0,
        "survival_s": None,
        "last5_signed_rad_s": None,
    }
    if not valid:
        return result
    x, y, z = shaft(trajectory).T
    bottom = trajectory[:, 24] - r * np.sqrt(np.maximum(0, 1 - z * z)) - half * abs(z)
    hits = np.flatnonzero(bottom <= 0)
    end = int(hits[0]) if hits.size else len(x)
    line = x[:end] + 1j * y[:end]
    areas = (line[:-1].conj() * line[1:]).imag
    turns = float(abs(areas.sum()) / (2 * np.pi))
    reason = (
        "floor"
        if hits.size
        else "no_contact"
        if first is None
        else "under_10"
        if turns < 10
        else "pass"
    )
    result.update(
        {
            "pass": reason == "pass",
            "reason": reason,
            "turns": turns,
            "survival_s": min(end * 0.005, 60.0),
            "last5_signed_rad_s": None if hits.size else float(areas[-1000:].sum() / 5),
        }
    )
    return result


def trial(args):
    source, seed = args
    with world(1, seed=seed) as sim:
        t = time.monotonic()
        actions = generate(source, sim.eye[0])
        elapsed = time.monotonic() - t
        return dict(
            score(sim, actions),
            seed=seed,
            generation_s=elapsed,
            actions_sha256=hashlib.sha256(actions.tobytes()).hexdigest(),
        )


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, record):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def freeze(policy):
    source = Path(policy).read_bytes()
    compile(source, "policy.py", "exec")
    sha = digest(source)
    identifier = sha[:16]
    folder = PRIVATE / identifier
    if not folder.exists():
        folder.mkdir(parents=True, mode=0o700)
        (folder / "policy.py").write_bytes(source)
        (folder / "policy.py").chmod(0o400)
        write(
            folder / "submission.json",
            {
                "id": identifier,
                "sha256": sha,
                "bytes": len(source),
                "frozen": datetime.now(timezone.utc).isoformat(),
            },
        )
    if (folder / "policy.py").read_bytes() != source:
        raise ValueError("frozen submission mismatch")
    return identifier


def evaluate(identifier, trials, workers):
    if not re.fullmatch("[a-f0-9]{16}", identifier) or trials < 1 or workers < 1:
        raise ValueError("invalid ID or count")
    folder = PRIVATE / identifier
    source = (folder / "policy.py").read_bytes()
    meta = json.loads((folder / "submission.json").read_text())
    sha = digest(source)
    if sha != meta["sha256"] or sha[:16] != identifier:
        raise ValueError("submission integrity check failed")
    report = folder / "report.json"
    if report.exists():
        raise ValueError("already evaluated, read existing report.json")
    # Never silently change a submission's holdout after an interrupted run.
    seeds_file = folder / "seeds.json"
    if not seeds_file.exists():
        write(seeds_file, secrets.SystemRandom().sample(range(2**52), trials))
    seeds = json.loads(seeds_file.read_text())
    if len(seeds) != trials:
        raise ValueError("trial count differs from locked holdout")
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for row in pool.map(trial, ((source, s) for s in seeds)):
            rows.append(row)
            if len(rows) % 16 == 0:
                print(f"{len(rows)}/{trials}", file=sys.stderr, flush=True)
    successes = sum(row["pass"] for row in rows)
    summary = {
        **meta,
        "backend": "mujoco-cpu",
        "mujoco": mj.__version__,
        "numpy": np.__version__,
        "model_sha256": digest((PLANT / "scene.mjb").read_bytes()),
        "friction_sha256": digest((PLANT / "friction.npz").read_bytes()),
        "trials": trials,
        "successes": successes,
        "success_rate": successes / trials,
        "mean_turns": float(np.mean([r["turns"] for r in rows])),
        "protocol": "CPU-1024" if trials == 1024 else "diagnostic",
    }
    write(report, dict(summary, results=rows))
    print(json.dumps(summary, indent=2))
    print(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("freeze").add_argument("policy", type=Path)
    p = sub.add_parser("evaluate")
    p.add_argument("id")
    p.add_argument("--trials", type=int, default=1024)
    p.add_argument("--workers", type=int, default=2)
    a = parser.parse_args()
    os.umask(0o077)
    if a.command == "freeze":
        print(freeze(a.policy))
    else:
        evaluate(a.id, a.trials, a.workers)


if __name__ == "__main__":
    main()
