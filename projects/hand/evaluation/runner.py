"""Development only. Policies are trusted Python. Never point this at private trials."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

import mujoco as mj
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from projects.hand.workspace.arena import PLANT, shaft, world


@contextmanager
def _write(path):
    """Leave no partial final artifacts on a failed or interrupted write."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, suffix=path.suffix)
    os.close(fd)
    tmp = Path(name)
    try:
        yield tmp
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _actions(path, eye, steps):
    if (path.parent / "isolated").exists():
        from projects.hand.evaluation.judge import generate

        return generate(path.read_bytes(), eye[0])[:steps]
    mod = runpy.run_path(str(path))
    if "plan" in mod:
        a = np.asarray(mod["plan"](eye.copy()), dtype=np.float32)
        if a.shape != (1, 3000, 22):
            raise ValueError("plan(eye) must return (1,3000,22) for one observation")
        a = a[0]
    elif "play" in mod:
        intro, loop = mod["play"](eye[0].tolist())
        if not len(loop):
            raise ValueError("play loop cannot be empty")
        a = np.asarray([*intro, *loop], dtype=np.float32)
        if a.shape != (len(intro) + len(loop), 22):
            raise ValueError("play must return sequences of 22 angles")
        if not np.isfinite(a).all():
            raise ValueError("invalid action")
        i = np.arange(steps)
        a = a[np.where(i < len(intro), i, len(intro) + (i - len(intro)) % len(loop))]
    else:
        raise ValueError("expected plan(eye) or play(eye)")
    if not np.isfinite(a).all():
        raise ValueError("invalid action")
    return a[:steps]


def _simulate(sim, policy, seed, steps, trace):
    m = sim.cpu
    eye = sim.reset(seed=seed)
    targets = _actions(policy, eye, steps)
    (pen,) = np.flatnonzero(m.geom_bodyid == m.nbody - 1)
    r, h = m.geom_size[pen, :2]
    q = np.empty((steps * 4 + 1, 29))
    q[0] = sim.q[0]
    if trace is not None:
        v = np.empty((len(q), 28))
        v[0] = sim.v[0]
    contact = None
    hit = False
    count = 0

    def record(_, data):
        nonlocal contact, hit, count
        if hit:
            return
        if contact is None:
            c = data.contact
            hand = (m.geom_bodyid[c.geom] != 0).all(axis=1)
            if (hand & (c.geom == pen).any(axis=1) & (c.dist <= 0)).any():
                # Contacts were solved using the state at the START of this step.
                contact = count * 0.005
        count += 1
        q[count] = data.qpos
        if trace is not None:
            v[count] = data.qvel
        w, x, y, z = q[count, 25:]
        nz = 2 * (x * z - w * y)
        hit = q[count, 24] <= r * np.sqrt(max(0.0, 1 - nz * nz)) + h * abs(nz)

    for tick in range(steps):
        sim.step(targets[tick : tick + 1], record=record)
        if hit or sim.flags[0]:
            break
    q = q[: count + 1]
    warning = bool(sim.flags[0] or not np.isfinite(q).all())
    # No credit for the segment ending at the first floor hit.
    x, y, _ = shaft(q[: count if hit else count + 1]).T
    area = x[:-1] * y[1:] - y[:-1] * x[1:]
    turns = 0.0 if warning else float(abs(area.sum()) / (2 * np.pi))
    speed = 0.0 if warning or not area.size else float(area[-1000:].mean() / 0.005)
    passed = bool(
        not warning
        and not hit
        and count == 12000
        and contact is not None
        and turns >= 10
    )
    if trace is not None:
        with _write(trace) as tmp:
            np.savez_compressed(
                tmp,
                seed=seed,
                eye=eye,
                time=np.arange(count + 1) * 0.005,
                q=q,
                v=v[: count + 1],
                target=targets[: tick + 1],
            )
    return dict(
        seed=seed,
        passed=passed,
        turns=turns,
        survival=count * 0.005,
        contact=contact,
        end_speed=speed,
        steps=tick + 1,
        warning=warning,
    )


def _signature(policy, steps):
    digest = hashlib.sha256(
        repr((steps, sys.version, mj.__version__, np.__version__)).encode()
    )
    for path in [
        Path(__file__),
        ROOT / "projects/hand/workspace/arena.py",
        PLANT / "scene.mjb",
        PLANT / "friction.npz",
        policy,
    ]:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _batch(job):
    policy, out = Path(job["policy"]), Path(job["out"])
    with world(1, seed=0) as sim:
        for seed, keep in job["items"]:
            trace = out / f"{seed}.npz"
            result = _simulate(sim, policy, seed, job["steps"], trace if keep else None)
            if not keep:
                trace.unlink(missing_ok=True)
            with _write(out / f"{seed}.json") as tmp:
                tmp.write_text(
                    json.dumps(dict(key=job["key"], trial=result), allow_nan=False)
                )


def _cached(path, key):
    try:
        item = json.loads(path.read_text())
        if item["key"] == key:
            return item["trial"]
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return None


def _launch(jobs):
    # Fresh interpreters allow parallel runs from notebooks and unguarded scripts.
    procs = []
    try:
        for job in jobs:
            with (Path(job["out"]) / "workers.log").open("a") as log:
                proc = subprocess.Popen(
                    [sys.executable, __file__, "batch"],
                    stdin=subprocess.PIPE,
                    text=True,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            procs.append(proc)
            with proc.stdin:
                json.dump(job, proc.stdin)
        for proc in procs:
            if proc.wait():
                raise RuntimeError(
                    f"simulation subprocess exited {proc.returncode}, see workers.log"
                )
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
            proc.wait()


def run(
    policy: Path, seeds: list[int], steps: int, workers: int, out: Path, keep: int = 2
):
    """Simulate trusted, deterministic, single-file policies. Preserve input order."""
    policy, out = Path(policy).resolve(), Path(out).resolve()
    if not 1 <= steps <= 3000 or workers < 1 or keep < 0:
        raise ValueError("steps in 1..3000, workers positive, keep nonnegative")
    seeds = [int(s) for s in seeds]
    if any(s < 0 or s >= 2**63 for s in seeds):
        raise ValueError("seed outside 0..2**63-1")
    key = _signature(policy, steps)
    wanted = set(seeds[:keep])
    todo = [
        (s, s in wanted)
        for s in dict.fromkeys(seeds)
        if _cached(out / f"{s}.json", key) is None
        or (s in wanted and not (out / f"{s}.npz").is_file())
    ]
    if todo:
        args = dict(policy=str(policy), out=str(out), steps=steps, key=key)
        _launch(
            [
                dict(**args, items=todo[i::workers])
                for i in range(min(workers, len(todo)))
            ]
        )
    rows = [_cached(out / f"{s}.json", key) for s in seeds]
    if any(row is None for row in rows):
        raise RuntimeError(
            "incomplete trial cache; retry with a dedicated output directory"
        )
    return rows


def video(trace: Path, dest: Path):
    """Render a saved 200 Hz trace at real time, with GL on a fresh main thread."""
    with _write(Path(dest)) as tmp:
        subprocess.run(
            [sys.executable, __file__, "render", str(trace), str(tmp)], check=True
        )


def _render(trace, dest):
    with np.load(trace) as f:
        q = f["q"]
        overview = "overview" in f
    m = mj.MjModel.from_binary_path(str(PLANT / "scene.mjb"))
    m.vis.headlight.ambient[:] = 0.48
    m.vis.headlight.diffuse[:] = 0.84
    m.geom_rgba[m.geom_bodyid == m.nbody - 1] = [1, 0.53, 0.06, 1]
    d = mj.MjData(m)
    cam = mj.MjvCamera()
    mj.mjv_defaultCamera(cam)
    cam.lookat[:] = [-0.095, 0, 0.225]
    cam.distance, cam.azimuth, cam.elevation = 0.75, 27, -48
    if overview:
        cam.lookat[:] = [-0.095, 0, 0.115]
        cam.distance, cam.azimuth, cam.elevation = 0.58, 90, -89.99
    cmd = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "640x480",
        "-r",
        "25",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-f",
        "mp4",
        dest,
    ]
    with mj.Renderer(m, height=480, width=640) as renderer:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            for x in q[::8]:
                d.qpos[:] = x
                mj.mj_forward(m, d)
                renderer.update_scene(d, camera=cam)
                if overview:
                    scene = renderer.scene
                    for sign, color in [
                        (1, [1, 0.04, 0.18, 1]),
                        (-1, [0.02, 0.92, 1, 1]),
                    ]:
                        mj.mjv_initGeom(
                            scene.geoms[scene.ngeom],
                            mj.mjtGeom.mjGEOM_SPHERE,
                            np.full(3, 0.011),
                            x[22:25] + sign * 0.115 * shaft(x),
                            np.eye(3).flatten(),
                            np.array(color, "f"),
                        )
                        scene.ngeom += 1
                proc.stdin.write(renderer.render().tobytes())
        if proc.returncode:
            raise RuntimeError("ffmpeg failed")


if __name__ == "__main__":
    if sys.argv[1] == "batch":
        _batch(json.load(sys.stdin))
    elif sys.argv[1] == "render":
        _render(*sys.argv[2:])
