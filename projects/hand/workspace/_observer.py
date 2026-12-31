"""Optional, passive recorder for the local viewer. Never render in a simulation."""

import atexit
import os
import time
import tempfile
from collections import deque


class Observer:
    """Forward MuJoCo calls unchanged. Sample one MjData, including direct steps."""

    def __init__(self, module, directory):
        self.module = module
        self.directory = directory
        self.frames = deque(maxlen=12000)
        self.data = None
        atexit.register(self.flush, True)
        self.last = self.checked = self.saved = 0

    def __getattr__(self, name):
        return getattr(self.module, name)

    def mj_step(self, m, d, *args, **kwargs):
        result = self.module.mj_step(m, d, *args, **kwargs)
        try:
            if not args and not kwargs and m.nq == 29 and m.opt.timestep == 0.005:
                self.sample(d)
        except Exception:
            # Preview failures must never take down a research job.
            self.mj_step = self.module.mj_step
        return result

    def sample(self, d):
        if self.data is not d:
            if self.data is not None and time.monotonic() - self.seen < 0.25:
                return
            self.data = d
            self.flush(len(self.frames) * 29 * 4 > self.saved)
            self.frames.clear()
        self.seen = time.monotonic()
        q = d.qpos
        if abs(d.time - self.last - 0.005) > 1e-6 or (
            self.frames
            and (
                abs(q[22] - self.x) > 0.04
                or abs(q[23] - self.y) > 0.04
                or abs(q[24] - self.z) > 0.04
            )
        ):
            self.flush(len(self.frames) * 29 * 4 > self.saved)
            self.frames.clear()
        self.last, self.x, self.y, self.z = d.time, q[22], q[23], q[24]
        self.frames.append(q.astype("<f4").tobytes())
        n = len(self.frames)
        if (
            n not in (96, 400, 1200, 2000, 4000, 8000, 12000)
            or self.seen - self.checked < 0.2
        ):
            return
        self.flush()

    def flush(self, final=False):
        try:
            self.write(final)
        except OSError:
            pass

    def write(self, final):
        if len(self.frames) < 8 or (
            not final and time.monotonic() - self.checked < 0.15
        ):
            return
        # Keep a duration record even if the UI is closed. Writers share one
        # directory lock. Readers see only complete files after atomic rename.
        size = len(self.frames) * 29 * 4
        longest = self.directory / "longest.bin"
        if size > self.saved:
            with (self.directory / "record.lock").open("a") as lock:
                if os.name == "nt":
                    import msvcrt
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock, fcntl.LOCK_EX)
                previous = longest.stat().st_size if longest.exists() else 0
                if size > previous:
                    self.publish(longest)
                self.saved = max(previous, size)
        self.checked = time.monotonic()
        path = self.directory / "preview.bin"
        if (
            not final
            and path.exists()
            and time.time() - path.stat().st_mtime < 2
            and path.stat().st_size >= len(self.frames) * 29 * 4
        ):
            return
        self.publish(path)

    def publish(self, path):
        with tempfile.NamedTemporaryFile(dir=self.directory, delete=False) as f:
            f.write(b"".join(self.frames))
        os.replace(f.name, path)
