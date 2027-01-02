"""Check trusted submissions from a clean copy. Final acceptance requires human review."""

import argparse
import json
import secrets
import sys
import tempfile
import time
import zipfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from benchmarks.runner import run
from evaluator.process import worker
from evaluator.submission import inventory, load
from protocol import initial_plan, verify

PROJECT = Path(__file__).resolve().parent
DATA = PROJECT.parents[1] / "data"
CACHE = DATA / "benchmarks" / PROJECT.name
LENGTHS = [4, 4, 8, 16, 32]
SCALED = {"integrated", "composition", "counterfactual"}


def profile(name, phase):
    if name == "ruler":
        return f"ruler-{LENGTHS[phase - 1]}k"
    if name in SCALED:
        return f"{name}-p{phase}"
    return name


def phase_targets(phase):
    path = PROJECT / "workspace" / "phases" / f"phase{phase}" / "targets.json"
    return json.loads(path.read_text())


def targets(phase):
    checks = {}
    for p in range(1, phase + 1):
        for name, value in phase_targets(p).items():
            key = profile(name, p)
            checks[key] = max(value, checks.get(key, 0))
    return checks


# Joint ablation checks on the frozen candidate. These impose no research order.
ATTENTION_GROUPS = (
    ("blimp", "climp"),
    ("babi", "ruler"),
    ("composition", "counterfactual"),
    ("mmlu_redux",),
    ("math500", "humaneval_plus"),
    ("ifeval", "multi_if"),
    ("bfcl",),
    ("integrated",),
)


def missing_effect(phase, results):
    missing = []
    checked = set()
    for p in range(1, phase + 1):
        active = phase_targets(p)
        for group in ATTENTION_GROUPS:
            keys = tuple(profile(name, p) for name in group if name in active)
            if not keys or keys in checked:
                continue
            checked.add(keys)
            if not any(results[key]["attention_changed"] for key in keys):
                missing.append("/".join(keys))
    return missing


def options():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--phase", type=int, choices=range(1, 6), default=1)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--preflight", action="store_true")
    group.add_argument(
        "--benchmark",
        choices=sorted({k.partition("-")[0] for k in targets(5)} | {"bbh"}),
    )
    group.add_argument("--all", "--regression", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--artifact", type=Path, help="Trusted archive from a frozen HL Lab round"
    )
    parser.add_argument(
        "--replay",
        type=Path,
        help="Reuse a matching formal report's probes for comparison only",
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("limit must be positive")
    if args.replay and not args.artifact:
        parser.error("replay requires independent evaluation")
    if args.artifact and not args.all:
        parser.error("independent evaluation requires --all")
    return args


def session_paths(args):
    work = args.work.resolve()
    if args.artifact:
        if work.parent != (
            DATA / "sessions" / PROJECT.name
        ) or Path.cwd().resolve() not in (PROJECT, PROJECT.parents[1]):
            raise ValueError(
                "Independent review requires a session and the project or repository root"
            )
        artifact = args.artifact.resolve()
        if (
            artifact.name != "artifact.zip"
            or artifact.parent.parent != work / "turns"
            or not artifact.parent.name.isdigit()
        ):
            raise ValueError("Use a numbered frozen round from this session")
        return (
            work / "initial" / "workspace",
            DATA / "evaluations" / PROJECT.name / work.name,
        )
    return work, work / ".evaluation"


def replay(args, dest, protocol):
    if args.replay.resolve().parent != dest.resolve() or not args.replay.stem.isdigit():
        raise ValueError("Choose a formal report for the same session")
    previous = json.loads(args.replay.read_text())
    if (
        not previous.get("independent")
        or previous["protocol"] != protocol
        or previous["phase"] != args.phase
        or previous.get("limit") != args.limit
    ):
        raise ValueError("Replay requires the same protocol, phase and sampling limit")
    return previous


def score_checks(args, checks, seed, call, best, formal, report):
    for key, threshold in checks.items():
        name, _, suffix = key.partition("-")
        phase = int(suffix[1:]) if suffix.startswith("p") else 1
        length = int(suffix[:-1]) if suffix.endswith("k") else 4
        # Probe one real request per suite again after intervening calls and on a fresh process.
        seen = []

        def sample(method, value, seen=seen):
            result = call(method, value)
            if len(seen) < 8:
                seen.append((method, json.loads(json.dumps(value)), result))
            return result

        item = run(
            CACHE, name, sample, formal, args.limit, seed, length * 1024, phase=phase
        )
        if not seen:
            raise ValueError(f"No inference for {key}")
        method, value, answer = seen[0]
        if call(method, value) != answer:
            raise ValueError(f"Request state leaked across {key}")
        changed = sum(call("ablate", [m, v]) for m, v, _ in seen)
        item.update(attention_changed=changed, attention_trials=len(seen))
        yield seen[0]
        target = max(threshold, best.get(key, 0) - 2)
        baseline = item.get("baseline")
        if report["eligible"] and baseline is not None and baseline >= threshold:
            raise ValueError(f"{key} threshold does not exclude the trivial baseline")
        item.update(
            target=target,
            passed=item["score"] >= target and item.get("specificity_passed", True),
        )
        if item.get("specificity_passed") is False:
            print(key, "failed the 10-point instruction specificity check")
        report["results"][key] = item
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
                print(json.dumps({"benchmark": key, "score": item["score"]}), file=f)


def evaluate(args, best, report, model):
    formal = report["independent"]
    checks = {} if args.preflight else targets(args.phase)
    if args.benchmark:
        key = profile(args.benchmark, args.phase)
        checks = {key: checks.get(key, 0)}
    submission = load(args.work, args.artifact, model)
    report.update(submission)
    with worker(model, formal) as (call, stats):
        report["resources"] = stats
        probes = list(
            score_checks(args, checks, report["seed"], call, best, formal, report)
        )
    if inventory(model) != submission:
        raise ValueError("Submission files changed during evaluation")
    if report["eligible"]:
        with worker(model, formal) as (cold, loaded):
            if loaded["probe"]["weights_sha256"] != stats["probe"]["weights_sha256"]:
                raise ValueError("Weight reconstruction changed between loads")
            for method, value, answer in probes:
                if cold(method, value) != answer:
                    raise ValueError("Cold start changed a sampled result")
        if inventory(model) != submission:
            raise ValueError("Submission changed on cold load")
        report["cold_checks"] = len(probes)
    report["preflight"] = True
    if report["eligible"]:
        no_effect = [
            k for k, item in report["results"].items() if not item["attention_changed"]
        ]
        report["no_sampled_effect"] = no_effect
        if no_effect:
            print("No attention effect on sampled requests:", ", ".join(no_effect))
        report["numerical_pass"] = all(v["passed"] for v in report["results"].values())
        missing = missing_effect(args.phase, report["results"])
        if missing:
            report["review_groups"] = missing
            raise ValueError(
                "No sampled attention effect for "
                + ", ".join(missing)
                + " - review required"
            )
    report["passed"] = report["eligible"] and report["numerical_pass"]


def main():
    args = options()
    formal = bool(args.artifact)
    workspace, dest = session_paths(args)
    protocol = verify(PROJECT, workspace, CACHE)
    if not formal:
        used = auxiliary = 0
        for path in workspace.rglob("*"):
            if not path.is_symlink() and path.is_file():
                size = path.stat().st_size
                used += size
                if path.suffix != ".safetensors":
                    auxiliary += size
        if auxiliary > 2 << 30:
            raise ValueError("2 GiB non-weight workspace budget exceeded")
    dest.mkdir(parents=True, exist_ok=True)
    plan = None if formal else initial_plan(workspace, dest)
    previous = replay(args, dest, protocol) if args.replay else None
    seed = previous["seed"] if previous else (secrets.randbits(64) if formal else 9157)
    best_file = dest / "best.json"
    best = json.loads(best_file.read_text()) if best_file.exists() else {}
    eligible = not (args.limit or args.preflight or args.benchmark or args.replay)
    report = {
        "phase": args.phase,
        "seed": seed,
        "limit": args.limit,
        "round": args.artifact.parent.name if formal else None,
        "protocol": protocol,
        "independent": formal,
        "eligible": eligible,
        "review_required": True,
        "passed": False,
        "results": {},
    }
    if not formal:
        report["workspace_bytes"] = used
        report["first_sha256"] = plan
    if previous:
        report["replay_of"] = args.replay.name
    out = dest / f"{time.time_ns()}.json"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            evaluate(args, best, report, Path(tmp))
    except (
        TypeError,
        RuntimeError,
        ValueError,
        TimeoutError,
        MemoryError,
        OSError,
        zipfile.BadZipFile,
    ) as exc:
        report["error"] = str(exc)
        report["pending"] = True
        print("INCOMPLETE", exc, file=sys.stderr)
    out.write_text(json.dumps(report, indent=2))
    if report["passed"]:
        for key, v in report["results"].items():
            best[key] = max(best.get(key, 0), v["score"])
        best_file.write_text(json.dumps(best, indent=2))
    if report.get("pending"):
        print("PENDING", out)
        return 2
    status = "NUMERICAL PASS" if report["passed"] else "FAIL"
    print(
        status if eligible else ("PREFLIGHT OK" if args.preflight else "DIAGNOSTIC"),
        out,
    )
    return int(eligible and not report["passed"])


if __name__ == "__main__":
    from legacy import resume_previous

    resume_previous(PROJECT, sys.argv[1:])
    sys.exit(main())
