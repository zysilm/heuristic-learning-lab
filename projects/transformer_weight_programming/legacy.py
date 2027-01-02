"""Preserve local development feedback for sessions opened before protocol 2."""

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

REVISION = "905402a368201d7901f427f300250f940be7c80b"
LAUNCHER = "2bc5d71dcfb9f58960f6559fc9234a77d53a977fe1a306f8825e42e7459e117e"


def resume_previous(project: Path, argv):
    """Recognize the original launcher by its immutable session snapshot."""
    if len(argv) < 3 or argv[0] != "--work":
        return
    work = Path(argv[1]).resolve()
    root = project.parents[1]
    sessions = root / "data" / "sessions" / project.name
    if work.name != "work" or work.parent.parent != sessions:
        return
    initial = work.parent / "initial" / "workspace"
    launcher = initial / "evaluate.py"
    if (initial / "protocol.json").exists() or not launcher.is_file():
        return
    if hashlib.sha256(launcher.read_bytes()).hexdigest() != LAUNCHER:
        raise SystemExit(
            "Unrecognized historical session. Restore its original checkout."
        )
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--phase", type=int)
    parser.add_argument("--limit", type=int)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--all", "--regression", action="store_true")
    mode.add_argument("--level", type=int)
    mode.add_argument("--benchmark")
    parser.parse_args(argv[2:])
    print(
        "Legacy development scores only. Ineligible for protocol 3 acceptance.",
        flush=True,
    )
    # Execute only the reviewed revision, never scripts taken from the research worktree.
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / project.name
        files = [
            "evaluate.py",
            "benchmarks/__init__.py",
            "benchmarks/generated.py",
            "benchmarks/instructions.py",
            "benchmarks/runner.py",
            "evaluator/code.py",
            "evaluator/worker.py",
        ]
        files.extend(f"workspace/phases/phase{p}/targets.json" for p in range(1, 6))
        for name in files:
            dest = base / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run(
                [
                    "git",
                    "--no-replace-objects",
                    "show",
                    f"{REVISION}:projects/{project.name}/{name}",
                ],
                cwd=root,
                stdout=subprocess.PIPE,
                check=False,
            )
            if result.returncode:
                raise SystemExit(
                    f"Legacy evaluation needs local Git history at {REVISION}."
                )
            dest.write_bytes(result.stdout)
        entry = base / "evaluate.py"
        entry.write_text(
            entry.read_text().replace(
                'DATA = PROJECT.parents[1] / "data"',
                f"DATA = Path({str(root / 'data')!r})",
            )
        )
        raise SystemExit(subprocess.call([sys.executable, "-B", str(entry), *argv]))
