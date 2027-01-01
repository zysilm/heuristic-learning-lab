"""Preview a saved submission in the session's original parking simulator."""

import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

from assets import FILES, asset
from workspace import parking
from workspace.run import interpreter

HERE = Path(__file__).resolve().parent


def submissions():
    path = Path("submission/policy.py")
    if path.is_file() and path.stat().st_size <= 2**20:
        source = path.read_bytes()
        yield {"size": len(source), "sha": hashlib.sha256(source).hexdigest()}, source


def scenario(seed):
    if type(seed) != int or not 0 <= seed <= 2**32 - 1:
        raise ValueError("Enter a valid seed.")
    length, x, y, h = parking.scenario(seed)
    return [length, x, y, math.degrees(h)]


def run(params):
    pose = params["pose"]
    limits = [(5.92, 7.92), (-8, 12), (2.95, 12), (-90, 90)]
    if (
        not isinstance(pose, list)
        or len(pose) != 4
        or any(
            type(v) not in (int, float) or not a <= v <= b
            for v, (a, b) in zip(pose, limits)
        )
    ):
        raise ValueError("Starting pose out of range.")
    length, offset, y, angle = pose
    state = (length + offset, y, math.radians(angle), 0.0, 0.0)
    if parking.metrics(state, parking.geometry(length))[0] <= 0:
        raise ValueError(
            "The car is too close to an obstacle. Increase the distance from the curb."
        )
    source = next((s for row, s in submissions() if row == params["policy"]), None)
    if source is None:
        raise ValueError("Submission unavailable. Refresh the page.")
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        try:
            proc = subprocess.run(
                check=False,
                args=[str(interpreter()), "-IB", str(HERE / "trial.py")],
                input=json.dumps([pose, source.decode()]).encode(),
                stdout=output,
                stderr=errors,
                timeout=50,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Parking trial exceeded 50 seconds.") from exc
        if proc.returncode:
            errors.seek(max(0, errors.tell() - 512))
            lines = errors.read(512).decode(errors="replace").strip().splitlines()
            detail = lines[-1] if lines else f"exit {proc.returncode}"
            raise ValueError(f"Parking trial failed: {detail}")
        if output.tell() > 1024 * 1024:
            raise ValueError("Parking trial output exceeded 1 MiB.")
        output.seek(0)
        return json.loads(output.read(1024 * 1024))


def application(environ, start_response):
    endpoint = (environ["REQUEST_METHOD"], environ["PATH_INFO"])
    status = "200 OK"
    try:
        if endpoint[0] == "GET" and endpoint[1][1:] in FILES:
            mime, raw = asset(endpoint[1][1:])
            start_response(status, [("Content-Type", mime)])
            return [raw]
        if endpoint == ("GET", "/policies"):
            data = {
                "policies": [row for row, _ in submissions()],
                "version": getattr(parking, "SCORE_VERSION", 1),
            }
        elif endpoint == ("POST", "/scene"):
            data = scenario(json.loads(environ["wsgi.input"].read(2049))["seed"])
        elif endpoint == ("POST", "/run"):
            data = run(json.loads(environ["wsgi.input"].read(2049)))
        else:
            status, data = "404 Not Found", {"error": "Unknown endpoint."}
    except (
        KeyError,
        TypeError,
        ValueError,
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
    ) as exc:
        status, data = "400 Bad Request", {"error": str(exc)}
    start_response(status, [("Content-Type", "application/json")])
    return [json.dumps(data, allow_nan=False).encode()]
