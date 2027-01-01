"""One drop-in policy and a fresh copy of the development simulator per trial."""

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "workspace"))
import parking


def main():
    (length, offset, y, degrees), source = json.load(sys.stdin)
    env = parking.Env(pose=(length, offset, y, math.radians(degrees)))
    scope = {"__name__": "policy"}
    exec(compile(source, "policy.py", "exec"), scope)  # noqa: S102 - user-reviewed policy
    # Keep the applied, rate-limited command separate from the shared video trace.
    steering = [env.steering]
    while env.status == "running":
        env.step(scope["act"](env.observe()))
        if len(env.frames) > len(steering):
            steering.append(env.steering)
    json.dump({**env.trace(), "steering": steering}, sys.stdout, allow_nan=False)


if __name__ == "__main__":
    main()
