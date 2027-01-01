"""Best-effort bounded session samples. No calls to the simulation RNG."""

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent / ".hl-preview"


def sample(env):
    if not env.moved or (env.status == "running" and env.steps % 50):
        return
    kind = env.status if env.status in ("success", "running") else "failure"
    dest = ROOT / (kind + ".json")
    lock = ROOT / (kind + ".lock")
    try:
        if not ROOT.is_dir() or ROOT.is_symlink():
            return
        if dest.exists() and time.time() - dest.stat().st_mtime < 3:
            return
        try:
            lock.mkdir()
        except FileExistsError:
            if time.time() - lock.stat().st_mtime > 90:
                (lock / "sample").unlink(missing_ok=True)
                lock.rmdir()
            return
        try:
            tmp = lock / "sample"
            tmp.write_text(json.dumps(env.trace(), allow_nan=False))
            os.replace(tmp, dest)
        finally:
            (lock / "sample").unlink(missing_ok=True)
            lock.rmdir()
    except (OSError, ValueError, TypeError):
        pass
