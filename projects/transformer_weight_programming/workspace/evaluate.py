"""Local development only. Formal evaluation is an independent operator action."""

import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--phase", type=int, choices=range(1, 6), default=1)
    parser.add_argument("--limit", type=int)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--benchmark")
    mode.add_argument("--level", type=int, choices=range(1, 8))
    mode.add_argument("--all", "--regression", action="store_true")
    args = parser.parse_args()
    work = Path(__file__).resolve().parent
    project = Path((work / "benchmark.ready").read_text().strip())
    python = (
        project.parents[1]
        / ".venv"
        / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    )
    cmd = [
        str(python),
        "-I",
        "-B",
        str(project / "evaluate.py"),
        "--work",
        str(work),
        "--phase",
        str(args.phase),
    ]
    if args.limit is not None:
        cmd.extend(["--limit", str(args.limit)])
    if args.preflight:
        cmd.append("--preflight")
    elif args.level:
        cmd.extend(["--level", str(args.level)])
    elif args.all:
        cmd.append("--all")
    else:
        cmd.append("--benchmark=" + args.benchmark)
    return subprocess.call(cmd, cwd=work)


if __name__ == "__main__":
    raise SystemExit(main())
