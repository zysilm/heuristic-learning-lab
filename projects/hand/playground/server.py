"""One selected Dex5-S controller and the session's original model."""

import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import mujoco as mj
import numpy as np

HERE = Path(__file__).resolve().parent
LIMITS = [(-115, -85), (-15, 15), (350, 650), (-180, 180), (-10, 10)]


def policies():
    path = Path("submission/policy.py")
    if path.is_file() and path.stat().st_size <= 2**20:
        yield "selected", "Saved controller", path.read_bytes()
    yield (
        "rest",
        "Example · relaxed hand",
        (HERE.parent / "examples/rest.py").read_bytes(),
    )


def digest(source):
    return hashlib.sha256(source).hexdigest()


def encode(array):
    return base64.b64encode(np.asarray(array, dtype="<f4").tobytes()).decode()


def scene():
    from workspace.arena import PLANT, World

    # Place each mesh in its parent body's coordinates once, then stream poses.
    sim = World(1, PLANT, None, 0)
    m, d = sim.cpu, sim.data[0]
    meshes = []
    for i, index in enumerate(m.geom_dataid):
        if index < 0:
            continue
        v, f = m.mesh_vertadr[index], m.mesh_faceadr[index]
        vert = m.mesh_vert[v : v + m.mesh_vertnum[index]]
        face = m.mesh_face[f : f + m.mesh_facenum[index]]
        mat = np.empty(9)
        mj.mju_quat2Mat(mat, m.geom_quat[i])
        vertices = vert @ mat.reshape(3, 3).T + m.geom_pos[i]
        meshes.append([int(m.geom_bodyid[i]), encode(vertices[face])])
    return {"meshes": meshes, "bodies": m.nbody, "pose": encode(np.c_[d.xpos, d.xquat])}


def validate(params):
    seed = params["seed"]
    values = params["pose"]
    if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
        raise ValueError("Choose an integer seed from 0 to 4294967295.")
    if (
        not isinstance(values, list)
        or len(values) != 5
        or any(
            type(v) not in (int, float) or not lo <= v <= hi
            for v, (lo, hi) in zip(values, LIMITS)
        )
    ):
        raise ValueError("Release pose outside the task limits.")
    return seed, values


def initial(values):
    x, y, z, yaw, pitch = values
    a, b = np.deg2rad([yaw, -pitch]) / 2
    u, v, w, t = np.cos(a), np.sin(a), np.cos(b), np.sin(b)
    return np.r_[
        np.zeros(22), x / 1000, y / 1000, z / 1000, u * w, -v * t, u * t, v * w
    ]


def simulate(params):
    seed, values = validate(params)
    source = next(
        (
            data
            for sid, _, data in policies()
            if sid == params["session"] and digest(data) == params["sha"]
        ),
        None,
    )
    if source is None:
        raise ValueError("The submission changed or disappeared. Reload the page.")
    from workspace.arena import PLANT, World

    sys.path.append(str(HERE.parents[2]))
    from projects.hand.evaluation.judge import generate, score

    class ReplayWorld(World):
        """Keep 50 Hz display poses without changing the judge's 200 Hz observations."""

        def capture(self):
            d = self.display
            d.qpos[:] = self.data[0].qpos
            mj.mj_kinematics(self.cpu, d)
            self.frames.append(np.c_[d.xpos, d.xquat])

        def step(self, *args, **kwargs):
            result = super().step(*args, **kwargs)
            self.capture()
            return result

    sim = ReplayWorld(1, PLANT, None, seed)
    sim.reset(initial(values)[None], seed=seed)
    sim.display = mj.MjData(sim.cpu)
    sim.frames = []
    sim.capture()
    actions = generate(source, sim.eye[0])
    result = score(sim, actions)
    if result["reason"] == "physics":
        raise ValueError("Physics warning. Try a different drop.")
    length = int(np.ceil(result["survival_s"] * 50)) + 1
    return {"metrics": result, "frames": encode(sim.frames[:length])}


def application(environ, start_response):
    endpoint = (environ["REQUEST_METHOD"], environ["PATH_INFO"])
    status = "200 OK"
    try:
        if endpoint == ("GET", "/scene"):
            data = scene()
        elif endpoint == ("GET", "/policies"):
            data = [
                {"id": sid, "name": name, "sha": digest(source), "size": len(source)}
                for sid, name, source in policies()
            ]
        elif endpoint == ("POST", "/simulate"):
            data = simulate(json.loads(environ["wsgi.input"].read(2049)))
        else:
            status, data = "404 Not Found", {"error": "Unknown endpoint"}
    except (
        KeyError,
        ValueError,
        TypeError,
        RuntimeError,
        subprocess.TimeoutExpired,
        OSError,
    ) as exc:
        status, data = "400 Bad Request", {"error": str(exc)}
    start_response(status, [("Content-Type", "application/json")])
    return [json.dumps(data, allow_nan=False).encode()]
