"""One optional project renderer and MP4 discovery. No research code is imported."""

import hashlib
import os
import signal
import stat
import subprocess
import sys
import threading
from . import runtime


def renderer(project):
    project_dir = runtime.PROJECTS / project
    script = project_dir / "visualization" / "render.py"
    if (
        not any(p.is_symlink() for p in (project_dir, script.parent, script))
        and script.is_file()
    ):
        return script
    return None


def videos(session):
    turns = session / "turns"
    if not turns.is_dir() or turns.is_symlink():
        return []
    items = []
    for turn in sorted(turns.iterdir(), reverse=True):
        folder = turn / "visualization"
        if (
            not turn.name.isdecimal()
            or turn.is_symlink()
            or folder.is_symlink()
            or not folder.is_dir()
        ):
            continue
        for path in sorted(folder.glob("*.mp4")):
            try:
                info = path.lstat()
            except FileNotFoundError:
                continue
            if (
                path.name.startswith(".")
                or not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_size == 0
            ):
                continue
            token = hashlib.sha256(
                os.fsencode(str(path.relative_to(session)))
            ).hexdigest()[:24]
            items.append(
                dict(
                    id=token,
                    turn=int(turn.name),
                    name=path.stem,
                    version=str(info.st_mtime_ns),
                    path=path,
                )
            )
    return items


def listing(session):
    return [{k: v for k, v in row.items() if k != "path"} for row in videos(session)]


def open_video(session, token):
    for entry in videos(session):
        if entry["id"] == token:
            fd = os.open(entry["path"], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            info = os.fstat(fd)
            if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                return os.fdopen(fd, "rb")
            os.close(fd)
    raise FileNotFoundError(token)


def render_once(script, work, turn):
    output = turn / "visualization"
    output.mkdir(exist_ok=True)
    if output.is_symlink() or work.is_symlink():
        return
    env = {
        k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "LANG") if k in os.environ
    }
    with (turn / "render.log").open("wb") as log:
        proc = subprocess.Popen(
            [sys.executable, "-IB", str(script), str(work), str(output)],
            cwd=script.parent,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            return proc.wait(timeout=180)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            log.write(b"Renderer timed out\n")
            return -1


def schedule(session, turn, stop):
    script = renderer(session.parent.name)
    if script is None:
        return

    def worker():
        while not stop.wait(6):
            render_once(script, session / "work", turn)
        render_once(script, session / "work", turn)

    threading.Thread(target=worker, daemon=True).start()
