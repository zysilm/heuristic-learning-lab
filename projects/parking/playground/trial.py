"""One drop-in policy and a fresh copy of the development simulator per trial."""

import ctypes
import json
import math
import resource
import sys
from pathlib import Path

# The retired standalone runner used "/" as its working directory.
root = Path(__file__).resolve().parents[1] if Path.cwd() == Path("/") else Path.cwd()
sys.path.insert(0, str(root / "workspace"))
import parking


def main():
    (length, offset, y, degrees), source = json.load(sys.stdin)
    env = parking.Env()
    env.length = length
    env.cars = parking.geometry(length)
    env.state = (length + offset, y, math.radians(degrees), 0.0, 0.0)
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 * 1024, 256 * 1024))
    sandbox = ctypes.CDLL("/usr/lib/libsandbox.dylib")
    if sandbox.sandbox_init(b"(version 1)(deny default)(allow sysctl-read)", 0, None):
        raise SystemExit(90)
    scope = {"__name__": "policy"}
    exec(compile(source, "policy.py", "exec"), scope)  # noqa: S102 - user-approved code in a restricted child
    frames = [[*env.state, env.shifts, env.hold]]
    while env.status == "running":
        env.step(scope["act"](env.observe()))
        if env.status != "invalid":
            frames.append([*env.state, env.shifts, env.hold])
    json.dump({"status": env.status, "frames": frames}, sys.stdout, allow_nan=False)


if __name__ == "__main__":
    main()
