"""Source checkout setup, shared by the Unix and Windows launchers."""

import argparse
import shutil
import subprocess
import sys

from .prepare import ROOT, resolve_group, setup_arguments


def main():
    parser = argparse.ArgumentParser(prog="hl setup")
    setup_arguments(parser)
    args = parser.parse_args(sys.argv[2:])
    if not args.group:
        parser.print_help()
        return
    try:
        resolve_group(args.group)
    except ValueError as exc:
        parser.error(str(exc))
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    if not npm:
        parser.error("Install Node.js with npm first.")
    python = ROOT / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    for command in (
        ["uv", "sync", "--locked", "--no-install-project", "--python", "3.12"],
        [npm, "ci", "--no-audit", "--no-fund"],
        [npm, "run", "build"],
        [python, "-m", "src", "setup", args.group],
    ):
        result = subprocess.run(command)
        if result.returncode:
            sys.exit(result.returncode)


if __name__ == "__main__":
    main()
