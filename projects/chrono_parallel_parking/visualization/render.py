"""Publish real-time clips from passive numeric samples using the shared WebGL viewer."""

import base64
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
PLAY = HERE.parent / "playground"
sys.path.insert(0, str(PLAY))
from assets import CACHE, FILES, asset

VIEWER = CACHE / "viewer"
PYTHON = VIEWER / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
VERSION = hashlib.sha256(
    (HERE / "film.html").read_bytes() + (PLAY / "scene.js").read_bytes()
).digest()


def frames_from_browser(data, samples):
    from playwright.sync_api import sync_playwright

    def serve(route):
        url = urlsplit(route.request.url)
        name = url.path[1:]
        if url.netloc != "replay.invalid":
            route.abort()
        elif name == "film.html":
            route.fulfill(path=HERE / name, content_type="text/html")
        elif name == "scene.js":
            route.fulfill(path=PLAY / name, content_type="text/javascript")
        elif name in FILES:
            mime, raw = asset(name)
            route.fulfill(body=raw, content_type=mime)
        else:
            route.abort()

    with sync_playwright() as pw:
        channel = (
            "chromium" if Path(pw.chromium.executable_path).is_file() else "chrome"
        )
        with pw.chromium.launch(channel=channel, headless=True) as browser:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            # All requests are fulfilled from this project's fixed local assets.
            page.route("**/*", serve)
            page.on("pageerror", lambda e: print(e, file=sys.stderr))
            page.goto("https://replay.invalid/film.html")
            page.wait_for_function("() => !!window.boot", timeout=7000)
            page.evaluate(
                "async data=>{await window.boot; window.loadTrace(data)}", data
            )
            session = page.context.new_cdp_session(page)
            for i in samples:
                page.evaluate("i=>window.renderAt(i)", i)
                snap = session.send(
                    "Page.captureScreenshot",
                    {"format": "jpeg", "quality": 94, "optimizeForSpeed": True},
                )
                yield base64.b64decode(snap["data"])


def read(path):
    try:
        if path.is_symlink() or not path.is_file():
            return
        with path.open("rb") as f:
            raw = f.read(1024**2)
        data = json.loads(raw)
        frames = data["frames"]
        if not (
            5.92 <= data["length"] <= 7.92
            and isinstance(frames, list)
            and 2 <= len(frames) <= 1801
            and data["status"]
            in (
                "running",
                "success",
                "collision",
                "overspeed",
                "timeout",
                "error",
                "invalid",
            )
            and all(
                isinstance(row, list)
                and len(row) == 10
                and all(type(n) in (float, int) and abs(n) < 650 for n in row)
                for row in frames
            )
        ):
            return
        return data, hashlib.sha256(VERSION + raw).hexdigest(), path.stat().st_mtime_ns
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return


def publish(out, name, record):
    data, digest, _ = record
    target, stamp = out / (name + ".mp4"), out / ("." + name + ".sha256")
    if target.exists() and stamp.exists() and stamp.read_text() == digest:
        return
    # HL Lab allows 180 seconds for up to three clips per pass. Sample long
    # traces at equal intervals and preserve both endpoints and playback time.
    count = len(data["frames"])
    total = min(451, count)
    samples = [round(i * (count - 1) / (total - 1)) for i in range(total)]
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        movie = Path(tmp) / "video.mp4"
        cmd = [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "image2pipe",
            "-c:v",
            "mjpeg",
            "-r",
            f"{10 * total}/{count}",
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
            str(movie),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            for frame in frames_from_browser(data, samples):
                proc.stdin.write(frame)
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("ffmpeg failed")
        os.replace(movie, target)
        stamp.write_text(digest)


def render(work, out):
    out.mkdir(exist_ok=True, parents=True)
    root = work / ".hl-preview"
    if not root.is_dir():
        root = out.parent / "samples"
    completed = 0
    for key, name in [("success", "01 Parked"), ("failure", "02 Failed attempt")]:
        record = read(root / (key + ".json"))
        if record:
            publish(out, name, record)
            completed = max(completed, record[2])
    live = read(root / "running.json")
    if live and live[2] > completed:
        publish(out, "03 In progress", live)
    elif completed:
        (out / "03 In progress.mp4").unlink(missing_ok=True)
    elif manual := read(work / "replay.json"):
        first = manual[0]["frames"][0]
        if not root.is_dir() or any(
            math.dist(f[:2], first[:2]) > 0.1 for f in manual[0]["frames"]
        ):
            publish(out, "04 Replay", manual)
        return
    if live or completed:
        (out / "04 Replay.mp4").unlink(missing_ok=True)


if __name__ == "__main__":
    if Path(sys.prefix).resolve() != VIEWER:
        if not PYTHON.is_file():
            raise SystemExit("Run ./hl setup chrono_parallel_parking to install the 3D viewer.")
        raise SystemExit(
            subprocess.call(
                [PYTHON, "-IB", str(Path(__file__).resolve()), *sys.argv[1:]]
            )
        )
    render(*map(Path, sys.argv[1:]))
