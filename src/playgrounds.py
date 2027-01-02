"""One private working copy per embedded playground. No project imports here."""

import hashlib
import json
import mimetypes
import os
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import zipfile
from dataclasses import dataclass, field
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import unquote

from . import runtime
from .platform_io import invalid_link, open_regular, stop_group

_LIMIT = 512 * 1024**2
MAX_BODY = 8 * 1024**2
_MAX_REPLY = 64 * 1024**2
_IDLE = 30 * 60
_lock = threading.Lock()
_open = {}


def _entry(session):
    root = runtime.PROJECTS / session.parent.name
    if not runtime.read_project(root)["playground"]:
        raise ValueError("No playground for this project")
    return root / "playground"


def choices(sid):
    session = runtime.folder(sid)
    _entry(session)
    if not (session / "initial/workspace").is_dir():
        raise ValueError("This session has no initial workspace snapshot")
    turns = (
        runtime.metadata(session)["turns"]
        if (session / "session.json").exists()
        else []
    )
    return [
        str(n)
        for n in range(len(turns), 0, -1)
        if turns[n - 1]["status"] in ("completed", "achieved")
        and (runtime.turn_dir(session, n) / "artifact.zip").is_file()
    ]


def _copy(src, dest, manifest=None):
    if not src.is_dir() or src.resolve() != src:
        raise ValueError("Missing or linked playground input")
    if os.name == "nt":
        walk = ((root, dirs, files, None) for root, dirs, files in os.walk(src))
    else:
        walk = os.fwalk(src, follow_symlinks=False)
    for folder, dirs, files, fd in walk:
        target = dest / Path(folder).relative_to(src)
        target.mkdir(exist_ok=True)
        for name in dirs:
            if fd is None:
                if invalid_link(Path(folder) / name):
                    raise ValueError("Linked directory in playground input")
                continue
            if not stat.S_ISDIR(
                os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode
            ):
                raise ValueError("Linked directory in playground input")
        for name in files:
            path = target / name
            with os.fdopen(
                open_regular(Path(folder) / name)
                if fd is None
                else os.open(
                    name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd
                ),
                "rb",
            ) as f:
                info = os.fstat(f.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError("Invalid playground input")
                with path.open("xb") as out:
                    shutil.copyfileobj(f, out)
            if manifest is not None:
                key = path.relative_to(dest.parent).as_posix()
                with path.open("rb") as f:
                    if (
                        manifest.pop(key, None)
                        != hashlib.file_digest(f, "sha256").hexdigest()
                    ):
                        raise ValueError("Initial workspace snapshot changed")
            if os.name != "nt":
                path.chmod(0o400)
    if manifest:
        raise ValueError("Incomplete initial workspace snapshot")


def _unpack(archive, dest, unlimited_file=None):
    if (
        archive.resolve() != archive
        or not archive.is_file()
        or archive.stat().st_nlink != 1
    ):
        raise ValueError("Invalid submission archive")
    try:
        with zipfile.ZipFile(archive) as z:
            size = 0
            if not 0 < len(z.filelist) <= 10000:
                raise ValueError("Invalid file count")
            for item in z.filelist:
                parts = item.filename.split("/")
                # Only a named, uncompressed round file can exceed the extraction budget.
                if item.filename != unlimited_file or item.compress_type != zipfile.ZIP_STORED:
                    size += item.file_size
                if (
                    size > _LIMIT
                    or len(parts) > 64
                    or any(
                        name in ("", ".", "..") or "\\" in name or ":" in name
                        for name in parts
                    )
                    or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)
                ):
                    raise ValueError("Unsafe or oversized submission")
                target = dest.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as src, target.open("xb") as out:
                    shutil.copyfileobj(src, out)
                if os.name != "nt":
                    target.chmod(0o400)
    except (zipfile.BadZipFile, RuntimeError, FileExistsError) as exc:
        raise ValueError("Invalid submission archive") from exc


@dataclass
class _View:
    root: Path
    temp: tempfile.TemporaryDirectory
    last: float = field(default_factory=time.monotonic)
    busy: threading.Lock = field(default_factory=threading.Lock)
    timer: threading.Timer | None = None

    @property
    def cwd(self):
        return Path(self.temp.name)


def _expire(token):
    with _lock:
        view = _open.get(token)
        if not view:
            return
        delay = view.last + _IDLE - time.monotonic()
        if delay > 0 or view.busy.locked():
            timer = threading.Timer(max(10, delay), _expire, args=(token,))
            view.timer = timer
            timer.daemon = True
            timer.start()
            return
        del _open[token]
    view.temp.cleanup()


def launch(sid, turn):
    if turn not in choices(sid):
        raise ValueError("Submission unavailable")
    session = runtime.folder(sid)
    entry = _entry(session)
    base = runtime.DATA / "playgrounds"
    base.mkdir(exist_ok=True, parents=True)
    view = _View(entry, tempfile.TemporaryDirectory(dir=base))
    try:
        hashes = session / "snapshot.json"
        files = None
        if hashes.is_file():
            files = {
                k: v
                for k, v in json.loads(hashes.read_text(encoding="utf-8")).items()
                if k.startswith("workspace/")
            }
        _copy(session / "initial/workspace", view.cwd / "workspace", files)
        dest = view.cwd / "submission"
        dest.mkdir()
        config = tomllib.loads((entry.parent / "project.toml").read_text(encoding="utf-8"))
        _unpack(
            runtime.turn_dir(session, int(turn)) / "artifact.zip",
            dest,
            config.get("playground_unlimited_file"),
        )
    except Exception:
        view.temp.cleanup()
        raise
    token = secrets.token_urlsafe(24)
    with _lock:
        _open[token] = view
    _expire(token)
    return {"token": token}


def close(token):
    with _lock:
        view = _open.pop(token, None)
    if view:
        if view.timer:
            view.timer.cancel()
        with view.busy:
            view.temp.cleanup()


def shutdown():
    with _lock:
        tokens = list(_open)
    for token in tokens:
        close(token)


def _dynamic(view, method, path, query, content_type, body):
    """Run a standard WSGI app in a bounded child. No open project ports."""
    script = view.root / "server.py"
    if not script.is_file() or script.is_symlink():
        raise FileNotFoundError(path)
    cmd = [
        sys.executable,
        "-IB",
        str(Path(__file__).with_name("playground_worker.py")),
        str(script),
        method,
        path,
        query,
        content_type,
        str(len(body)),
    ]
    env = {
        k: os.environ[k]
        for k in ("PATH", "HOME", "TMPDIR", "LANG", "SYSTEMROOT", "TEMP", "TMP")
        if k in os.environ
    }
    with (
        tempfile.TemporaryFile() as output,
        (view.cwd / "server.log").open("ab") as log,
    ):
        proc = subprocess.Popen(
            cmd,
            cwd=view.cwd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=output,
            stderr=log,
            start_new_session=True,
        )
        try:
            proc.communicate(body, timeout=60)
        except subprocess.TimeoutExpired as exc:
            stop_group(proc)
            proc.wait()
            raise ValueError("Playground timed out") from exc
        output.seek(0)
        data = output.read(_MAX_REPLY + 1)
    head, sep, content = data.partition(b"\r\n\r\n")
    if proc.returncode or not sep or len(data) > _MAX_REPLY or len(head) > 16384:
        raise ValueError("Playground worker failed")
    headers = BytesParser().parsebytes(head)
    code = int(headers["Status"].split()[0])
    if not 200 <= code < 600:
        raise ValueError("Invalid playground response")
    return code, headers.get_content_type(), content


def request(token, method, rel, query="", content_type="", body=b""):
    with _lock:
        view = _open.get(token)
        if not view:
            raise FileNotFoundError("Expired playground")
        view.last = time.monotonic()
    rel = unquote(rel) or "index.html"
    parts = rel.split("/")
    if any(
        not p or p.startswith(".") or "\\" in p or ":" in p or "\x00" in p
        for p in parts
    ):
        raise ValueError("Invalid playground path")
    with view.busy:
        if not view.cwd.exists():
            raise FileNotFoundError()
        data_file = parts[0] in ("workspace", "submission")
        path = (view.cwd if data_file else view.root) / rel
        if method == "GET" and path.is_file():
            if (
                path.resolve() != path
                or path.stat().st_nlink != 1
                or path.stat().st_size > _MAX_REPLY
            ):
                raise ValueError("Invalid playground asset")
            if not data_file and path.suffix in (".py", ".pyc"):
                raise FileNotFoundError()
            mime = (
                "application/octet-stream"
                if data_file
                else mimetypes.guess_type(path.name)[0]
            )
            return 200, mime or "application/octet-stream", path.read_bytes()
        if data_file:
            raise FileNotFoundError()
        return _dynamic(view, method, "/" + rel, query, content_type, body)
