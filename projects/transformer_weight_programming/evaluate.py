"""Score a trusted frozen submission. Development and independent runs never share scores."""

import argparse
import contextlib
import hashlib
import json
import os
import secrets
import select
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from benchmarks.runner import run

PROJECT = Path(__file__).resolve().parent
DATA = PROJECT.parents[1] / "data"
CACHE = DATA / "benchmarks" / PROJECT.name
LENGTHS = [4, 4, 8, 16, 32]


def targets(phase, level):
    checks = {}
    for p in range(1, phase + 1):
        path = PROJECT / "workspace" / "phases" / f"phase{p}" / "targets.json"
        levels = json.loads(path.read_text())
        if p == phase and level and str(level) not in levels:
            raise ValueError("No such level")
        for k, items in levels.items():
            for name, value in items.items():
                key = f"ruler-{LENGTHS[p - 1]}k" if name == "ruler" else name
                checks[key] = max(value, checks.get(key, 0))
            if p == phase and str(level) == k:
                break
    return checks


@contextlib.contextmanager
def worker(model):
    proc = subprocess.Popen(
        [sys.executable, "-IB", str(PROJECT / "evaluator" / "worker.py")],
        cwd=model,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "OPENBLAS_NUM_THREADS": "1"},
    )
    stats = {"seconds": 0, "calls": 0, "peak_bytes": 0}

    def call(method, value):
        proc.stdin.write(json.dumps([method, value]) + "\n")
        proc.stdin.flush()
        if not select.select([proc.stdout], [], [], 60)[0]:
            raise TimeoutError("60s model timeout")
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError("Model worker exited")
        answer, seconds, rss = json.loads(line)
        stats["seconds"] += seconds
        stats["calls"] += 1
        stats["peak_bytes"] = max(
            stats["peak_bytes"], rss if sys.platform == "darwin" else rss * 1024
        )
        if stats["peak_bytes"] > 4 * 1024**3:
            raise MemoryError("4 GiB model budget exceeded")
        return answer

    try:
        yield call, stats
    finally:
        proc.kill()
        proc.wait()
        proc.stdin.close()
        proc.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=Path.cwd())
    parser.add_argument("--phase", type=int, choices=range(1, 6), default=1)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--benchmark",
        choices=[k for k in targets(5, None) if not k.startswith("ruler")]
        + ["ruler", "bbh"],
    )
    group.add_argument("--level", type=int, choices=range(1, 8))
    group.add_argument("--all", "--regression", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--artifact", type=Path, help="Independent evaluation of a trusted artifact.zip"
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("limit must be positive")
    formal = bool(args.artifact)
    checks = targets(args.phase, args.level)
    if args.benchmark:
        key = args.benchmark
        if key == "ruler":
            key += f"-{LENGTHS[args.phase - 1]}k"
        checks = {key: checks.get(key, 0)}
    eligible = not args.limit and not args.benchmark and (not formal or args.all)
    dest = (
        DATA / "evaluations" / PROJECT.name / args.work.resolve().name
        if formal
        else args.work / ".evaluation"
    )
    dest.mkdir(parents=True, exist_ok=True)
    best_file = dest / "best.json"
    best = json.loads(best_file.read_text()) if best_file.exists() else {}
    seed = secrets.randbits(64) if formal else 9157
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        model = args.work / "freeze" / "nominal"
        if formal:
            model = Path(tmp)
            with zipfile.ZipFile(args.artifact) as z:
                if sum(x.file_size for x in z.infolist()) > 512 << 20:
                    raise ValueError("Archive too large")
                z.extractall(model)
        if not (model / "model.py").is_file():
            parser.error("Missing freeze/nominal/model.py")
        digest = hashlib.sha256()
        size = 0
        for path in sorted(model.rglob("*")):
            if path.is_symlink():
                raise ValueError("Linked submission")
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            size += path.stat().st_size
            if size > 512 << 20:
                raise ValueError("Submission exceeds Playground budget")
            digest.update(str(path.relative_to(model)).encode())
            with path.open("rb") as f:
                digest.update(hashlib.file_digest(f, "sha256").digest())
        with worker(model) as (call, stats):
            for key, threshold in checks.items():
                name, _, length = key.partition("-")
                item = run(
                    CACHE,
                    name,
                    call,
                    formal,
                    args.limit,
                    seed,
                    int(length[:-1] or 4) * 1024,
                )
                target = max(threshold, best.get(key, 0) - 2)
                item.update(target=target, passed=item["score"] >= target)
                results[key] = item
                print(
                    key,
                    round(item["score"], 3),
                    "/",
                    target,
                    item["correct"],
                    "of",
                    item["total"],
                    flush=True,
                )
                if not formal:
                    log = args.work / ".hl-preview" / "scores.jsonl"
                    log.parent.mkdir(exist_ok=True)
                    with log.open("a") as f:
                        print(
                            json.dumps({"benchmark": key, "score": item["score"]}),
                            file=f,
                        )
    passed = eligible and all(v["passed"] for v in results.values())
    report = {
        "phase": args.phase,
        "level": args.level,
        "seed": seed,
        "independent": formal,
        "eligible": eligible,
        "passed": passed,
        "results": results,
        "resources": stats,
        "bytes": size,
        "sha256": digest.hexdigest(),
    }
    (dest / f"{time.time_ns()}.json").write_text(json.dumps(report, indent=2))
    if passed:
        for key, v in results.items():
            best[key] = max(best.get(key, 0), v["score"])
        best_file.write_text(json.dumps(best, indent=2))
    print(("PASS" if passed else "FAIL") if eligible else "DIAGNOSTIC", dest)
    return int(eligible and not passed)


if __name__ == "__main__":
    sys.exit(main())
