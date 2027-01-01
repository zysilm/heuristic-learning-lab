"""Run reviewed submissions with the project Chrono interpreter."""

import argparse
import json
import random
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workspace"))
from parking import episode, summary

WORKER = """
import json,sys
scope={'__name__':'policy'}
exec(compile(open(sys.argv[1],'rb').read(),'policy.py','exec'),scope)
act=scope['act']
for line in sys.stdin:
    obs=json.loads(line)
    for k in ('cars','parts'):
        obs[k]=tuple(map(tuple,obs[k]))
    for k in ('slot','state'):
        obs[k]=tuple(obs[k])
    a=act(obs)
    if type(a) not in (tuple,list) or len(a) not in (4,5) or any(type(x) not in (float,int) for x in a):
        a=None
    print(json.dumps(a),flush=True)
"""


def evaluate(path, seed):
    with subprocess.Popen(
        [sys.executable, "-I", "-B", "-c", WORKER, str(path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:
        # Windows select() cannot wait on anonymous pipes. A single deadline
        # covers the complete episode, including blocked reads and writes.
        timer = threading.Timer(90, proc.kill)
        timer.start()

        def ask(obs):
            proc.stdin.write((json.dumps(obs) + "\n").encode())
            proc.stdin.flush()
            data = proc.stdout.readline(257)
            if not data.endswith(b"\n") or len(data) > 256:
                raise ValueError
            return json.loads(data)

        try:
            return episode(ask, seed)
        finally:
            timer.cancel()
            proc.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--count", type=int, default=1000)
    args = parser.parse_args()
    folder = args.directory.resolve()
    file = folder / "policy.py"
    if (
        args.count < 1
        or list(folder.iterdir()) != [file]
        or file.is_symlink()
        or not file.is_file()
    ):
        parser.error("expected only policy.py and a positive count")
    size = file.stat().st_size
    rng = random.Random(args.seed)
    rows = []
    for _ in range(args.count):
        row = evaluate(file, rng.getrandbits(64))
        print(json.dumps(row), flush=True)
        rows.append(row)
    print(json.dumps(dict(summary(rows), bytes=size)))
