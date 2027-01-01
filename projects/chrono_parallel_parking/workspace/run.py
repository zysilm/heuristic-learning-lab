"""Use the separate Chrono installation, leaving HL Lab's Python unchanged."""

import os
import subprocess
import sys
from pathlib import Path


def interpreter():
    # Project, session and playground copies share the lab's data directory.
    for parent in Path(__file__).resolve().parents:
        if parent.name in ("projects", "data"):
            data = parent if parent.name == "data" else parent.parent / "data"
            candidate = (
                data
                / "chrono/env"
                / ("python.exe" if os.name == "nt" else "bin/python")
            )
            if candidate.is_file():
                return candidate
    raise RuntimeError("Run ./hl setup chrono_parallel_parking from the lab root first.")


if __name__ == "__main__":
    raise SystemExit(subprocess.call([str(interpreter()), "-B", *sys.argv[1:]]))
