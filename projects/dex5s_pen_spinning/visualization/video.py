"""Render numeric traces in a fresh MuJoCo process. Never execute policies."""

import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import mujoco as mj
import numpy as np

if __package__:
    from ..workspace.arena import PLANT, shaft
else:
    # A standalone renderer imports its own simulator, never the session's copy.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from workspace.arena import PLANT, shaft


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


def video(trace: Path, dest: Path, model=PLANT / "scene.mjb"):
    """Render a saved 200 Hz trace at real time, with GL on a fresh main thread."""
    with _write(Path(dest)) as tmp:
        subprocess.run(
            [sys.executable, "-IB", __file__, str(trace), str(tmp), str(model)],
            check=True,
        )


def _render(trace, dest, model):
    with np.load(trace) as f:
        q = f["q"]
        overview = "overview" in f
    m = mj.MjModel.from_binary_path(model)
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
    _render(*sys.argv[1:])
