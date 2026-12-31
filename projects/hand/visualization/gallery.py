"""Per-turn development replays. Only consume bounded numeric data, never policies."""

import hashlib
import io
import json
import os
import stat
import sys
import tempfile
import threading
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np

if __package__:
    from ..workspace.arena import shaft
else:
    # A standalone renderer imports its own simulator, never the session's copy.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from workspace.arena import shaft

_lock = threading.Lock()
MAX = 12001
LIMIT = 4 * 1024**2
ROLES = ("rotation", "area", "duration", "latest")


def load_bytes(path, limit):
    if path.parent.is_symlink():
        raise ValueError("linked directory")
    if os.name == "nt":
        if path.is_symlink() or path.parent.is_junction():
            raise OSError("linked trace")
        before = path.lstat()
        fd = os.open(path, os.O_RDONLY | os.O_BINARY)
    else:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        if os.name == "nt" and not os.path.samestat(info, before):
            raise ValueError("trace changed")
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or not 0 < info.st_size <= limit
        ):
            raise ValueError("invalid input")
        raw = f.read(limit + 1)
        if len(raw) != info.st_size:
            raise ValueError("incomplete input")
        return raw, info.st_mtime


def positions(path):
    if path.suffix == ".npz":
        raw, stamp = load_bytes(path, LIMIT)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            member = z.getinfo("q.npy")
            if member.file_size > MAX * 29 * 8 + 4096 or member.compress_type not in (
                0,
                8,
            ):
                raise ValueError("unsupported q")
            f = io.BytesIO(z.read(member))
            if np.lib.format.read_magic(f) != (1, 0):
                raise ValueError("unsupported npy")
            shape, order, dtype = np.lib.format.read_array_header_1_0(f)
            if (
                len(shape) != 2
                or shape[1] != 29
                or not 8 <= shape[0] <= MAX
                or dtype not in (np.dtype("<f4"), np.dtype("<f8"))
            ):
                raise ValueError("invalid q")
            q = np.frombuffer(f.read(), dtype).reshape(
                shape, order="F" if order else "C"
            )
    else:
        raw, stamp = load_bytes(path, MAX * 29 * 4)
        q = np.frombuffer(raw, "<f4").reshape(-1, 29)
    if (
        len(q) < 8
        or not np.isfinite(q).all()
        or np.max(np.abs(q)) > 100
        or not np.allclose(np.linalg.norm(q[:, 25:], axis=1), 1, atol=0.005)
    ):
        raise ValueError("invalid positions")
    return np.ascontiguousarray(q, dtype="<f4"), stamp


def describe(q, source, stamp):
    x, y, z = shaft(q.astype(float)).T
    v = x + 1j * y
    angle = np.unwrap(np.angle(v)) / (2 * np.pi)
    reliable = bool(np.min(abs(v)) > 0.08 and np.max(np.abs(np.diff(angle))) < 0.25)
    area = abs((v[:-1].conj() * v[1:]).imag.sum() / (2 * np.pi))
    low = q[:, 24] - 0.115 * abs(z) - 0.008 * np.hypot(x, y)
    span = min(1800, len(q) - 1)
    delta = abs(angle[span:] - angle[:-span])
    i = int(delta.argmax())
    return dict(
        source=source,
        stamp=int(stamp * 1000),
        key=hashlib.sha256(q).hexdigest()[:16],
        duration=min(len(q) / 200, 60),
        area=round(float(area), 3),
        rotation=round(float(abs(angle[-1] - angle[0])), 3) if reliable else None,
        final=round(float(abs(angle[-1] - angle[-1001])), 3)
        if reliable and len(q) >= 1001
        else None,
        peak=i / 200 if reliable and span == 1800 else None,
        peakTurns=round(float(delta[i]), 2) if reliable else None,
        clear=bool(np.min(low) > 0),
    )


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def sources(work, folder, turn, live):
    if work.is_symlink():
        return
    for name in ("longest.bin", "preview.bin"):
        p = folder / name
        if not p.exists() and not (folder / "samples").is_symlink():
            p = folder / "samples" / name
        if live and not p.exists():
            p = work / ".hl-preview" / name
        if p.is_file():
            yield p
    if not turn and not live:
        return
    start = datetime.fromisoformat(turn["started"]).timestamp() if turn else 0
    end = (
        datetime.fromisoformat(turn["ended"]).timestamp() + 1
        if turn and turn.get("ended")
        else float("inf")
    )
    files = []
    for p in work.glob("*.npz"):
        try:
            t = p.lstat().st_mtime
            if start <= t < end:
                files.append((t, p))
        except OSError:
            pass
    for _, p in sorted(files, reverse=True)[:96]:
        yield p


def catalog(work, folder, turn, live):
    with _lock:
        base = folder / "gallery"
        base.mkdir(parents=True, exist_ok=True)
        index = base / "index.json"
        state = (
            json.loads(index.read_text())
            if index.exists()
            else {"views": {}, "seen": {}}
        )
        views = state["views"]
        if state.get("sealed"):
            return views
        seen = {}
        for path in sources(work, folder, turn, live):
            try:
                info = path.lstat()
                tag = [info.st_mtime_ns, info.st_size]
                seen[path.name] = tag
                if state["seen"].get(path.name) == tag:
                    continue
                q, t = positions(path)
                row = describe(q, path.name, t)
            except Exception:
                # A partially written or unrelated archive must not block other replays.
                continue
            for role in ROLES:
                if role == "latest":
                    if path.name != "preview.bin" and (
                        turn or role in views and views[role]["stamp"] >= row["stamp"]
                    ):
                        continue
                elif (
                    not row["clear"]
                    or row[role] is None
                    or row[role] <= 0
                    or role in views
                    and (row[role], row["rotation"] or 0)
                    <= (
                        views[role][role],
                        views[role]["rotation"] or 0,
                    )
                ):
                    continue
                views[role] = row
                target = base / (row["key"] + ".bin")
                if not target.exists():
                    atomic(target, q.tobytes())
        state["seen"] = seen
        if not live and views:
            state["sealed"] = True
        data = json.dumps(state, ensure_ascii=False).encode()
        if not index.exists() or index.read_bytes() != data:
            atomic(index, data)
        keys = {v["key"] for v in views.values()}
        for p in base.glob("*.bin"):
            if p.stem not in keys:
                p.unlink(missing_ok=True)
        return views
