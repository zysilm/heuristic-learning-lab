"""Small numeric traces for HL Lab. Capturing never calls a policy or advances physics."""

import os
import struct
import tempfile
import time
from pathlib import Path

import numpy as np


class Trace:
    """Each frame is simulated seconds followed by 30 positions (Panda 7, Allegro 16, free pen 7)."""

    def __init__(self):
        self.frames = []
        self.lift = -1.0
        self.last = None
        self.ink = []

    def record(self, world):
        if self.lift < 0 and world.lifted:
            self.lift = world.tick * world.dt
        self.ink = world.ink_points
        self.last = self.frame(world)
        if world.tick % 4 == 0:
            self.frames.append(self.last)

    @staticmethod
    def frame(world):
        row = np.empty(31, dtype="<f8")
        row[0] = world.tick * world.dt
        row[1:] = world.data.qpos
        return row

    def encode(self):
        rows = list(self.frames)
        if rows[-1] is not self.last:
            rows.append(self.last)
        # Keep contacts in float64. Rounding to float32 shifts pixel boundaries.
        return (
            struct.pack("<4sHHd", b"HLW2", len(rows), len(self.ink), self.lift)
            + np.asarray(rows, dtype="<f8").tobytes()
            + np.asarray(self.ink, dtype="<f8").tobytes()
        )


def _publish(path, data):
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        temp = Path(tmp) / "sample"
        temp.write_bytes(data)
        temp.replace(path)


class Preview:
    def __init__(self, world, record=False):
        self.enabled = False
        self.directory = Path(__file__).parent / ".hl-preview"
        self.auto = self.directory.is_dir() and not self.directory.is_symlink()
        if self.auto or record:
            self.trace = Trace()
            self.trace.record(world)
            self.enabled = True

    def save(self, path="replay.bin"):
        if not hasattr(self, "trace"):
            raise ValueError("Create World(record=True) before saving a replay.")
        _publish(Path(path), self.trace.encode())

    def step(self, world):
        if not self.enabled:
            return
        self.trace.record(world)
        if self.auto and world.active:
            if world.tick >= 6000 or world.failed:
                self.finish(world)
            elif world.tick == 25 or world.tick % 200 == 0:
                self._offer("progress")

    def finish(self, world):
        if not self.enabled or not self.auto:
            return
        self.enabled = False
        if world.tick >= 4 and world.active:
            from metrics import score

            self._offer("success" if score(world)["success"] else "failure")

    def _offer(self, slot):
        # Serialize only the short publish operation, never simulation. A busy
        # publisher wins this sample and a crashed writer loses its file lock.
        path = self.directory / (slot + ".bin")
        with (self.directory / "preview.lock").open("a+b") as lock:
            if os.name == "nt":
                import msvcrt

                lock.seek(0)
                try:
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                except OSError:
                    return
            else:
                import fcntl

                try:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return
            if path.exists() and time.time() - path.stat().st_mtime < 2:
                return
            self.save(path)
