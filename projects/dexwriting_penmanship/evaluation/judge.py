"""Fresh CPU holdouts for a reviewed handwriting submission.

Run from a source checkout. A subprocess can't protect the host from untrusted
code. Use separate OS-level isolation for blind tests.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile

import mujoco
import numpy as np


PROJECT = Path(__file__).resolve().parents[1]
WORKSPACE = PROJECT / "workspace"
PRIVATE = PROJECT.parents[1] / "data" / "handwriting" / "private"
OFFICIAL = 32
sys.path.insert(0, str(WORKSPACE))
from runner import run


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _write(path, record):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _read_submission(folder):
    policy = folder / "policy.py"
    if (
        folder.is_symlink() or not folder.is_dir() or policy.is_symlink()
        or not policy.is_file() or list(folder.iterdir()) != [policy]
    ):
        raise ValueError("nominal must contain only one regular file, policy.py")
    source = policy.read_bytes()
    compile(source, "policy.py", "exec")
    return source


def trial(args):
    source, seed = args
    try:
        result = run(source, seed)
    except (RuntimeError, ValueError, TimeoutError) as exc:
        # Keep malformed or slow submissions in the denominator.
        result = dict(success=False, score=0., reason="invalid", error=str(exc))
    return dict(seed=seed, **result)


def evaluate(folder, trials=OFFICIAL, workers=1):
    if not 1 <= trials <= 2**32 or workers < 1:
        raise ValueError("expected a positive trial and worker count")
    source = _read_submission(folder)
    digest = _digest(source)
    private = PRIVATE / digest
    private.mkdir(parents=True, mode=0o700, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(dir=private))
    (run_dir / "policy.py").write_bytes(source)
    manifest = {
        str(p.relative_to(PROJECT)): _digest(p.read_bytes())
        for p in (WORKSPACE.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }
    manifest["evaluation/judge.py"] = _digest(Path(__file__).read_bytes())
    seeds = secrets.SystemRandom().sample(range(2**32), trials)
    _write(run_dir / "inputs.json", dict(files=manifest, seeds=seeds))
    print(run_dir, file=sys.stderr, flush=True)
    with ProcessPoolExecutor(max_workers=min(trials, workers)) as pool:
        rows = []
        for i, row in enumerate(pool.map(trial, ((source, s) for s in seeds)), 1):
            rows.append(row)
            print(f"{i}/{trials} {row['reason']} {row['score']:.2f}", file=sys.stderr, flush=True)
    successes = sum(r["success"] for r in rows)
    summary = dict(
        protocol="cpu-32" if trials == OFFICIAL else "diagnostic",
        completed=datetime.now(timezone.utc).isoformat(),
        sha256=digest, bytes=len(source), python=sys.version.split()[0],
        mujoco=mujoco.__version__, numpy=np.__version__, trials=trials,
        successes=successes, success_rate=successes/trials,
        mean_score=sum(r["score"] for r in rows) / trials,
        pickups=sum(r.get("lifted", False) for r in rows),
        invalid=sum(r["reason"] == "invalid" for r in rows),
    )
    _write(run_dir / "report.json", dict(summary=summary, results=rows))
    return run_dir / "report.json", summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nominal", type=Path)
    parser.add_argument("--trials", type=int, default=OFFICIAL)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    os.umask(0o077)
    path, summary = evaluate(args.nominal, args.trials, args.workers)
    print(json.dumps(dict(summary, report=str(path)), indent=2))


if __name__ == "__main__":
    main()
