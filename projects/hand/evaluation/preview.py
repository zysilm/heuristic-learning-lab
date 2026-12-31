"""Render bounded, numeric development samples on demand in a separate process."""

import hashlib
import os
import stat
import tempfile
import threading
from pathlib import Path
import numpy as np
from .runner import video

_lock = threading.Lock()
_rendering = set()
_errors = set()


def sample(d, n):
    archive = d / "turns" / f"{n:04d}" / "preview.bin"
    if archive.exists():
        return archive
    return d / "work" / ".hl-preview" / "preview.bin"


def read(path):
    if path.parent.is_symlink():
        raise ValueError("invalid preview")
    with os.fdopen(
        os.open(path, os.O_NOFOLLOW | os.O_RDONLY | os.O_NONBLOCK), "rb"
    ) as f:
        info = os.fstat(f.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or not 0 < info.st_size <= 2000 * 29 * 4
        ):
            raise ValueError("invalid preview size")
        q = np.frombuffer(f.read(2000 * 29 * 4), dtype="<f4").reshape(-1, 29)
    if not np.isfinite(q).all() or np.max(np.abs(q)) > 100:
        raise ValueError("invalid preview coordinates")
    return q, info.st_mtime


def render(folder, q, key, stamp):
    try:
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            trace = Path(temp) / "frames.npz"
            np.savez(trace, q=q)
            video(trace, Path(temp) / "clip.mp4")
            out = folder / f"{stamp}-{key}.mp4"
            (Path(temp) / "clip.mp4").replace(out)
            for p in sorted(folder.glob("*.mp4"), reverse=True)[3:]:
                p.unlink(missing_ok=True)
    except Exception:
        with _lock:
            _errors.add((folder, key))
    finally:
        with _lock:
            _rendering.discard(folder)


def latest(d, n, live):
    folder = d / "turns" / f"{n:04d}" / "clips"
    path = folder.parent / "preview.bin"
    if live and not path.exists():
        path = sample(d, n)
    try:
        q, stamp = read(path)
    except FileNotFoundError:
        if live:
            for prev in range(n-1,0,-1):
                if (d/"turns"/f"{prev:04d}"/"preview.bin").exists():
                    return latest(d,prev,False)
        return {"state": "waiting"}
    key = hashlib.sha256(q).hexdigest()[:16]
    folder.mkdir(exist_ok=True, parents=True)
    with _lock:
        clips = sorted(folder.glob("*.mp4"))
        clip = clips[-1].stem if clips else ""
        if (folder, key) in _errors:
            state = "error"
        elif not clip.endswith(key):
            state = "rendering"
            if folder not in _rendering:
                _rendering.add(folder)
                threading.Thread(
                    target=render, args=(folder, q, key, int(stamp * 1000)), daemon=True
                ).start()
        else:
            state = "ready"
        return dict(
            state=state,
            clip=clip,
            turn=n,
            reconstructed=not (d / "session.json").exists(),
        )
