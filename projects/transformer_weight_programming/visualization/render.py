"""Replay recent development checks. Only read data, never import a submission."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def samples(path):
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        return []
    with path.open("rb") as stream:
        stream.seek(max(0, os.fstat(stream.fileno()).st_size - 65536))
        raw = stream.read(65536)
    events = []
    for line in raw.splitlines()[-100:]:
        try:
            row = json.loads(line)
            name, score = row["benchmark"], row["score"]
            if (
                isinstance(name, str)
                and re.fullmatch(r"[a-zA-Z0-9._ -]{1,32}", name)
                and type(score) in (float, int)
                and 0 <= score <= 100
            ):
                events.append((name, score))
        except (ValueError, KeyError, TypeError, RecursionError):
            continue
    return events[-24:]


def frame(events):
    canvas = Image.new("RGB", (1024, 576), "#141d20")
    draw = ImageDraw.Draw(canvas)
    normal = ImageFont.load_default(size=20)
    title = ImageFont.load_default(size=32)
    draw.text((54, 35), "Development scores", font=title, fill="#ecf1f1")
    draw.text((968, 49), "HL LAB    /    %", font=normal, anchor="ra", fill="#9bb6bc")
    for index, (key, value) in enumerate(events[-8:]):
        y = 114 + index * 55
        color = "#6ee6be" if index == min(7, len(events) - 1) else "#81a2ab"
        draw.text((54, y), key, font=normal, fill=color)
        draw.rounded_rectangle((427, y + 6, 867, y + 18), 6, fill="#28373d")
        if value:
            draw.rounded_rectangle(
                (427, y + 6, 427 + 4.4 * value, y + 18), 6, fill=color
            )
        draw.text((968, y), f"{value:.1f}", font=normal, anchor="ra", fill=color)
    return canvas.tobytes()


def render(work, out):
    out.mkdir(parents=True, exist_ok=True)
    root = work / ".hl-preview"
    if not root.is_dir():
        root = out.parent / "samples"
    events = samples(root / "scores.jsonl")
    if not events:
        return
    target = out / "Development scores.mp4"
    stamp = out / ".scores"
    key = hashlib.sha256(json.dumps(events).encode()).hexdigest()
    if target.is_file() and stamp.is_file() and stamp.read_text() == key:
        return
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        movie = Path(tmp) / "scores.mp4"
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-s",
            "1024x576",
            "-pix_fmt",
            "rgb24",
            "-r",
            "1",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "10",
            "-movflags",
            "+faststart",
            str(movie),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            for i in range(1, len(events) + 1):
                proc.stdin.write(frame(events[:i]))
            proc.stdin.write(frame(events))
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("Unable to encode score replay")
        os.replace(movie, target)
        stamp.write_text(key)


if __name__ == "__main__":
    render(*map(Path, sys.argv[1:]))
