"""Run development checks against the selected local submission."""

from pathlib import Path
import subprocess
import sys

work = Path(__file__).resolve().parent
project = Path((work / "benchmark.ready").read_text().strip())
python = (
    project.parents[1]
    / ".venv"
    / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
)
raise SystemExit(
    subprocess.call(
        [str(python), str(project / "evaluate.py"), "--work", str(work), *sys.argv[1:]],
        cwd=work,
    )
)
