"""Render bounded HLW2 samples with the trusted model. Never import from work/."""

import hashlib
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "workspace"
FRAME_WIDTH = 31  # time, 7 arm, 16 hand, 7 free pen
MAX_BYTES = 16 + 8 * (1501 * FRAME_WIDTH + 30000 * 4)
VIEWS = ("desk", "top", "pen")


def decode(raw):
    """Plain little-endian arrays only. The playback inputs can be arbitrary files."""
    if not 16 <= len(raw) <= MAX_BYTES:
        raise ValueError("Invalid trace size")
    magic, n, k, lift = struct.unpack_from("<4sHHd", raw)
    if (
        magic != b"HLW2"
        or not 1 <= n <= 1501
        or k > 30000
        or len(raw) != 16 + 8 * (n * FRAME_WIDTH + k * 4)
    ):
        raise ValueError("Invalid trace header")
    data = np.frombuffer(raw, "<f8", offset=16)
    frames, ink = data[: n * FRAME_WIDTH].reshape(n, FRAME_WIDTH), data[n * FRAME_WIDTH :].reshape(k, 4)
    t = frames[:, 0]
    if (
        not np.isfinite(data).all()
        or t[0] != 0
        or t[-1] > 60
        or (np.diff(t) <= 0).any()
        or np.abs(frames[:, 1:]).max() > 100
        or not (lift == -1 or 0 <= lift <= t[-1])
        or np.max(np.abs(np.linalg.norm(frames[:, -4:], axis=1) - 1)) > 0.01
        or (
            k
            and (
                (np.abs(ink[:, 0]) > 0.20001).any()
                or (ink[:, 1] < 0.04999).any() or (ink[:, 1] > 0.35001).any()
                or (ink[:, 2] <= 0).any() or (ink[:, 2] > 5).any()
                or ink[0, 3] < 0
                or ink[-1, 3] > t[-1] + 0.001
                or (np.diff(ink[:, 3]) <= 0).any()
            )
        )
    ):
        raise ValueError("Invalid trajectory")
    return frames, ink, lift


def draw_ink(draw, points, start, end):
    """Incremental equivalent of metrics.ink_mask."""
    previous = None
    for i in range(max(0, start - 1), end):
        x, y, width, t = map(float, points[i])
        u, v = (x + 0.2) * 1000, (0.35 - y) * 1000
        pixel = min(399, int(np.floor(u))), min(299, int(np.floor(v)))
        origin = pixel
        if previous is not None:
            a, b, prev, last = previous
            if 0 < t - prev <= 0.00201 and (a - u) ** 2 + (b - v) ** 2 <= 25.000001:
                origin = last
        previous = u, v, t, pixel
        if i < start:
            continue
        size = min(3, max(1, round(width)))
        if origin == pixel:
            x0, y0 = (k - (size - 1) // 2 for k in pixel)
            draw.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), fill=255)
        else:
            draw.line((origin, pixel), fill=255, width=size)


def stream(model, target, trace, view, count):
    rows, ink, lift = trace
    data = mj.MjData(model)
    model.vis.quality.offsamples = 2
    model.vis.headlight.ambient[:] = (0.35, 0.35, 0.35)
    model.mat_rgba[model.mat("table_mat").id, :3] = [0.37, 0.45, 0.46]
    model.mat_rgba[model.mat("pen_blue").id, :3] = [0.94, 0.31, 0.06]
    model.vis.global_.offwidth = 768
    model.vis.global_.offheight = 576
    cam = mj.MjvCamera()
    mj.mjv_defaultCamera(cam)
    cam.lookat[:] = (0.06, 0.08, 0.28)
    cam.distance, cam.elevation, cam.azimuth = 1.56, -30, 135
    if view == "top":
        cam.lookat[:] = (0.04, 0.20, 0)
        cam.distance, cam.elevation, cam.azimuth = 0.95, -89.99, 90
    if view == "pen":
        cam.distance, cam.elevation, cam.azimuth = 0.48, -42, 135
    texture = model.tex("ink_tex")
    layer = Image.new("L", (400, 300))
    paper = Image.new("RGB", layer.size, "#f9faf7")
    paper.paste("#b3cdc9", (0, 0, *layer.size), Image.fromarray(255 - target))
    stamp = ImageDraw.Draw(layer)
    body = ImageFont.load_default(size=18)
    small = ImageFont.load_default(size=15)
    title = ImageFont.load_default(size=24)
    cursor = 0
    lookup = np.linspace(0, len(rows) - 1, count).round().astype(int)
    options = mj.MjvOption()
    options.geomgroup[3] = 0  # collision proxies are separate from robot visuals
    if view == "top":
        # The arm would block the overhead lens. Hide its visual meshes only
        # on this separate playback model. Physical contacts are unchanged.
        arm_visuals = (model.geom_group == 2) & (model.geom_bodyid < model.body("robot-palm").id)
        model.geom_group[arm_visuals] = 4
        options.geomgroup[4] = 0
    with mj.Renderer(model, height=576, width=768) as renderer:
        for index in lookup:
            t, q = float(rows[index, 0]), rows[index, 1:]
            data.qpos[:] = q
            mj.mj_forward(model, data)
            if view == "pen":
                cam.lookat[:] = data.xpos[model.body("pen").id]
            end = int(ink[:, 3].searchsorted(t + 1e-9, side="right"))
            if end != cursor:
                draw_ink(stamp, ink, cursor, end)
                cursor = end
                im = Image.new("RGB", layer.size, "white")
                im.paste("#162f45", (0, 0, *layer.size), layer)
                pixels = np.asarray(
                    im.resize((int(texture.width[0]), int(texture.height[0])))
                )
                texture.data[:] = pixels.reshape(texture.data.shape)
                mj.mjr_uploadTexture(model, renderer._mjr_context, texture.id)
            renderer.update_scene(data, camera=cam, scene_option=options)
            img = Image.new("RGB", (1216, 576), "#152729")
            img.paste(Image.fromarray(renderer.render()), (0, 0))
            img.paste(paper, (792, 100))
            img.paste("#122330", (792, 100, 1192, 400), layer)
            draw = ImageDraw.Draw(img)
            draw.text((792, 26), "PANDA   /   ALLEGRO HAND", "#8bd5bf", font=small)
            draw.text((792, 52), "Paper view", "white", font=title)
            draw.text((1190, 57), f"{t:.2f} s", "white", font=body, anchor="ra")
            for x, color, label in (
                (792, "#b3cdc9", "Target"),
                (947, "#122330", "Recorded ink"),
            ):
                draw.rectangle((x, 429, x + 12, 441), fill=color, outline="#b3cdc9")
                draw.text((x + 22, 425), label, "#e4ece9", font=small)
            draw.line((792, 474, 1192, 474), fill="#3c5454")
            lifted = 0 <= lift <= t
            stage = (
                "Writing"
                if cursor and t - ink[cursor - 1, 3] <= 0.1
                else ("Pickup recorded" if lifted else "Awaiting pickup")
            )
            draw.text((792, 497), stage, "#8bd5bf" if lifted else "white", font=body)
            draw.line((792, 549, 1192, 549), fill="#3c5454", width=4)
            draw.line(
                (792, 549, 792 + 400 * t / max(0.01, rows[-1, 0]), 549),
                fill="#8bd5bf",
                width=4,
            )
            yield img.tobytes()


def video(raw, dest, view="desk", workspace=PROJECT, target=None):
    """Playground passes its own initial workspace. Dashboard always uses PROJECT."""
    if view not in VIEWS:
        raise ValueError("Unknown camera")
    trace = decode(raw)
    sys.path.insert(0, str(workspace))
    try:
        from dexcraft.scene import build_model

        model = build_model(grip=None, tool="pen")
    finally:
        sys.path.pop(0)
    if model.nq + 1 != FRAME_WIDTH or model.jnt_qposadr[-1] != 23:
        raise ValueError("This replay needs the Panda + Allegro model with a free pen.")
    if target is None:
        with Image.open(workspace / "target.png") as image:
            target = np.array(image.convert("L"))
    if target.shape != (300, 400) or target.dtype != np.uint8:
        raise ValueError("Expected a 400 × 300 grayscale target")
    rows = trace[0]
    duration = max(0.25, float(rows[-1, 0]))
    count = min(600, len(rows))
    cmd = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1216x576",
        "-r",
        f"{count / duration:.6f}",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
    ]
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        movie = Path(tmp) / "clip.mp4"
        with subprocess.Popen(cmd + [str(movie)], stdin=subprocess.PIPE) as proc:
            for frame in stream(model, target, trace, view, count):
                proc.stdin.write(frame)
        if proc.returncode:
            raise RuntimeError("Could not encode the video with ffmpeg and libx264.")
        os.replace(movie, dest)


def render(work, out):
    out.mkdir(exist_ok=True, parents=True)
    live = work / ".hl-preview"
    archived = out.parent / "samples"
    automatic = archived.is_dir() or live.is_dir()
    root = archived if archived.is_dir() else live if automatic else work
    if root.is_symlink():
        return
    slots = {
        "success": "01 Passed",
        "failure": "02 Attempt",
        "progress": "03 In progress",
    }
    if not automatic:
        slots = {"replay": "01 Replay"}
    latest = 0
    for slot, title in slots.items():
        dest, stamp = out / (title + ".mp4"), out / ("." + slot + ".sha256")
        source = root / (slot + ".bin")
        if (
            slot == "progress"
            and latest
            and (not source.is_file() or source.stat().st_mtime_ns <= latest)
        ):
            dest.unlink(missing_ok=True)
            continue
        try:
            if source.is_symlink() or not source.is_file():
                continue
            with source.open("rb") as f:
                modified = os.fstat(f.fileno()).st_mtime_ns
                raw = f.read(MAX_BYTES + 1)
            rows, _, _ = decode(raw)
            if automatic and len(rows) < 2:
                continue
        except (ValueError, OSError):
            # A partial replacement must not resurrect an older progress clip.
            if dest.exists() and slot in ("failure", "success"):
                latest = max(latest, dest.stat().st_mtime_ns)
            continue
        latest = max(latest, modified)
        digest = hashlib.sha256(raw).digest()
        if dest.exists() and stamp.exists() and stamp.read_bytes() == digest:
            continue
        video(raw, dest)
        stamp.write_bytes(digest)


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]))
