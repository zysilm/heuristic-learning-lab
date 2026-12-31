"""Publish hand replays as ordinary MP4 files. Run with WORK_DIR OUTPUT_DIR."""

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

if __package__:
    from .gallery import atomic, catalog, positions
    from .video import video
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gallery import atomic, catalog, positions
    from video import video


def render(work, output):
    output.mkdir(parents=True, exist_ok=True)
    turn = output.parent
    session = work.parent
    info = None
    meta = session / "session.json"
    standalone = turn.parent != session / "turns"
    if not standalone and turn.name.isdecimal() and meta.is_file():
        turns = json.loads(meta.read_text())["turns"]
        if 1 <= int(turn.name) <= len(turns):
            info = turns[int(turn.name) - 1]
    elif standalone:
        # Standalone invocations keep their cache inside the requested directory.
        turn = output / ".cache"
    live = bool(info and info["status"] in ("running", "pausing"))
    views = catalog(work, turn, info, live or standalone)
    if not views:
        return
    cache = turn / "published.json"
    saved = json.loads(cache.read_text()) if cache.exists() else {}

    def publish(name, row, start=0, length=12000):
        dest = output / (name + ".mp4")
        signature = [row["key"], start, length]
        if saved.get(name) == signature and dest.exists():
            return
        q, _ = positions(turn / "gallery" / (row["key"] + ".bin"))
        with tempfile.TemporaryDirectory(dir=turn) as tmp:
            trace = Path(tmp) / "frames.npz"
            np.savez(trace, q=q[start : start + length], overview=True)
            model = session / "initial/workspace/plant/scene.mjb"
            if info and model.is_file():
                video(trace, dest, model)
            else:
                video(trace, dest)
        saved[name] = signature
        atomic(cache, json.dumps(saved).encode())

    choice = views.get("rotation") or views.get("duration") or views["latest"]
    if not info:
        publish("01 Candidate replay", choice)
        return
    if (
        choice.get("peak") is not None
        and choice["peakTurns"] >= 0.5
        and choice["duration"] > 10
    ):
        publish("01 Spin highlight", choice, round(choice["peak"] * 200), 1800)
    if len(views) > 1 and (not live or choice["duration"] <= 10):
        publish("02 Full replay", choice)
    recent = views.get("latest")
    if recent and (live or len(views) == 1 or recent["key"] != choice["key"]):
        publish(
            "03 Latest sample",
            recent,
            max(0, round(recent["duration"] * 200) - 2000),
            2000,
        )
    elif not live:
        (output / "03 Latest sample.mp4").unlink(missing_ok=True)


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]))
