"""Portable, stopped HL Lab sessions. Never import or execute a session's files."""

import hashlib
import json
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PureWindowsPath

from . import runtime
from .platform_io import invalid_link, open_regular

_LIMIT = 1024**3
_COUNT = 100_000
_ROOT_FILES = {"session.json", "goal.md", "snapshot.json"}
_CACHE = {"__pycache__", ".venv", ".git", ".hl-preview", ".pytest_cache", ".DS_Store"}


def _included(rel, initial):
    parts = rel.split("/")
    if rel in _ROOT_FILES or parts[0] == "initial":
        return True
    if parts[0] == "work":
        if rel[5:] in initial:
            return True
        if _CACHE.intersection(parts) or rel.endswith(".pyc"):
            return False
        return rel.startswith("work/freeze/nominal/") or not rel.endswith(
            (".npy", ".npz")
        )
    return bool(
        re.fullmatch(
            r"turns/[0-9]{4,}/(goal\.md|agent\.jsonl|artifact\.zip|visualization/[^/]+\.mp4)",
            rel,
        )
    )


def _check_path(name):
    parts = name.split("/")
    if len(parts) > 64 or any(
        not part
        or part.endswith((".", " "))
        or PureWindowsPath(part).is_reserved()
        or re.search(r'[\x00-\x1f<>:"\\|?*]', part)
        for part in parts
    ):
        raise ValueError(f"Unsafe session path: {name!r}")


def _metadata(root):
    meta = runtime.metadata(root)
    if (
        not isinstance(meta, dict)
        or not isinstance(meta.get("turns"), list)
        or not meta["turns"]
        or not isinstance(meta.get("name"), str)
        or not isinstance(meta.get("updated"), str)
        or not isinstance(meta.get("archived"), bool)
        or meta.keys()
        & {
            "project",
            "id",
            "status",
            "goal",
            "activity",
            "events",
            "goalLengths",
            "canResume",
        }
    ):
        raise ValueError("Invalid session metadata")
    for n, turn in enumerate(meta["turns"], 1):
        if (
            not isinstance(turn, dict)
            or not isinstance(turn.get("status"), str)
            or turn["status"] in ("running", "pausing")
        ):
            raise ValueError("Only stopped sessions can be packed or restored")
        log = runtime.turn_dir(root, n)
        if not (log / "goal.md").is_file() or not (log / "agent.jsonl").is_file():
            raise ValueError(f"Incomplete round {n}")
        if turn.get("artifact") and not (log / "artifact.zip").is_file():
            raise ValueError(f"Missing submission for round {n}")
        turn.pop("pid", None)
    meta["thread"] = None
    return meta


def _validate(root):
    if not all((root / p).is_file() for p in _ROOT_FILES):
        raise ValueError("Incomplete session")
    if not (root / "work").is_dir() or not (root / "initial/workspace").is_dir():
        raise ValueError("Missing session workspace")
    (root / "goal.md").read_text(encoding="utf-8")
    manifest = json.loads((root / "snapshot.json").read_text(encoding="utf-8"))
    actual = {}
    for file in (root / "initial").rglob("*"):
        if file.is_file():
            with file.open("rb") as stream:
                actual[file.relative_to(root / "initial").as_posix()] = (
                    hashlib.file_digest(stream, "sha256").hexdigest()
                )
    if actual != manifest:
        raise ValueError("Initial snapshot changed")
    return _metadata(root)


def pack(session: Path, dest: Path):
    """Export a working copy, excluding generated arrays and internal render caches."""
    if any(
        invalid_link(p)
        for p in (
            session,
            session.parent,
            session.parent.parent,
            dest,
            dest.parent,
            dest.parent.parent,
        )
    ):
        raise ValueError("Linked session or archive")
    if dest.resolve().is_relative_to(session.resolve()):
        raise ValueError("Choose an archive outside the session")
    paths = {}
    for path in sorted(session.rglob("*")):
        mode = path.lstat()
        if invalid_link(path):
            raise ValueError(f"Linked session entry: {path}")
        if stat.S_ISDIR(mode.st_mode):
            continue
        if not stat.S_ISREG(mode.st_mode) or mode.st_nlink != 1:
            raise ValueError(f"Unsafe session entry: {path}")
        paths[path.relative_to(session).as_posix()] = path

    meta = _validate(session)
    initial = {
        p.removeprefix("initial/workspace/")
        for p in paths
        if p.startswith("initial/workspace/")
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "session.zip"
        with zipfile.ZipFile(stage, "w") as archive:
            size = 0
            for rel, path in paths.items():
                if not _included(rel, initial):
                    continue
                _check_path(rel)
                # Fixed timestamps and mode make identical exports byte reproducible.
                item = zipfile.ZipInfo(rel)
                item.create_system = 3
                item.compress_type = zipfile.ZIP_DEFLATED
                with archive.open(item, "w") as out:
                    if rel == "session.json":
                        out.write(
                            json.dumps(meta, ensure_ascii=False, indent=2).encode()
                        )
                    else:
                        with open(path, "rb", opener=open_regular) as source:
                            shutil.copyfileobj(source, out)
                size += item.file_size
                if size > _LIMIT or len(archive.filelist) > _COUNT:
                    raise ValueError("Session archive too large")
        stage.replace(dest)
    return dest


def _extract(archive, stage):
    with (
        open(archive, "rb", opener=open_regular) as stream,
        zipfile.ZipFile(stream) as z,
    ):
        if len(z.filelist) > _COUNT or sum(i.file_size for i in z.filelist) > _LIMIT:
            raise ValueError("Session archive too large")
        for item in z.filelist:
            name = item.orig_filename
            _check_path(name)
            if (
                item.compress_type not in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED)
                or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)
                or (
                    name not in _ROOT_FILES
                    and not name.startswith(("work/", "initial/", "turns/"))
                )
            ):
                raise ValueError(f"Unsupported session entry: {name}")
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as source, target.open("xb") as out:
                shutil.copyfileobj(source, out)
    meta = _validate(stage)
    # Foreign process and thread identifiers must never control this machine.
    runtime.save(stage, meta)


def restore(archive: Path, data: Path):
    """Install <project>/<sid>.zip once, preserving any local progress."""
    project, sid = archive.parent.name, archive.stem
    if (
        archive.suffix != ".zip"
        or not runtime.ID.fullmatch(project)
        or not re.fullmatch(r"[a-zA-Z0-9_-]+", sid)
    ):
        raise ValueError("Invalid archive location")
    _check_path(f"{project}/{sid}")
    sessions = data / "sessions"
    dest = sessions / project / sid
    if any(
        invalid_link(p)
        for p in (
            archive,
            archive.parent,
            archive.parent.parent,
            data,
            sessions,
            dest.parent,
            dest,
        )
    ):
        raise ValueError("Linked session or archive")
    if any(sessions.glob("*/" + sid)):
        return None
    data.mkdir(parents=True, exist_ok=True)
    # Keep partial sessions out of the dashboard's */*/goal.md discovery glob.
    with tempfile.TemporaryDirectory(dir=data) as tmp:
        stage = Path(tmp) / sid
        stage.mkdir()
        try:
            _extract(archive, stage)
        except (
            zipfile.BadZipFile,
            RuntimeError,
            FileExistsError,
            NotADirectoryError,
        ) as exc:
            raise ValueError(f"Invalid session archive: {archive}") from exc
        dest.parent.mkdir(parents=True, exist_ok=True)
        if any(sessions.glob("*/" + sid)):
            return None
        stage.rename(dest)
    return dest
