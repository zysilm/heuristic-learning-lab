"""Read-only session workspace previews, scoped by directory descriptors."""

import os
import re
import stat
from contextlib import contextmanager, ExitStack
from pathlib import Path
from . import runtime
from .platform_io import invalid_link, open_regular

TEXT = set(
    ".py .md .txt .json .jsonl .yaml .yml .toml .csv .tsv .log .sh .cpp .h .c .js .ts .css .html .xml .rs .tex".split()
)
MAX_BYTES = 512 * 1024
if os.name != "nt":
    DIRECTORY = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW


def child_dir(stack, parent, component):
    if os.name == "nt":
        directory = parent / component
        if invalid_link(directory) or directory.resolve(strict=True) != directory:
            raise OSError("Linked workspace")
        return directory
    fd = os.open(component, DIRECTORY, dir_fd=parent)
    stack.callback(os.close, fd)
    return fd


@contextmanager
def workspace(session):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", session):
        raise ValueError("invalid session")
    with ExitStack() as stack:
        root = (
            child_dir(stack, runtime.DATA, "sessions")
            if os.name == "nt"
            else os.open(runtime.DATA / "sessions", DIRECTORY)
        )
        if os.name != "nt":
            stack.callback(os.close, root)
        matches = []
        for project in os.listdir(root):
            if not runtime.ID.fullmatch(project):
                continue
            try:
                base = child_dir(stack, root, project)
                folder = child_dir(stack, base, session)
                matches.append(child_dir(stack, folder, "work"))
            except OSError:
                continue
        if len(matches) != 1:
            raise FileNotFoundError(session)
        yield matches[0]


def allowed(name):
    return (
        name
        and not name.startswith(".")
        and ":" not in name
        and "\\" not in name
        and name != "__pycache__"
    )


def files(session):
    def collect(fd, prefix="", depth=0):
        for name in sorted(os.listdir(fd)):
            if not allowed(name):
                continue
            try:
                item = (
                    (fd / name).lstat()
                    if os.name == "nt"
                    else os.stat(name, dir_fd=fd, follow_symlinks=False)
                )
                if stat.S_ISDIR(item.st_mode) and depth < 16:
                    with ExitStack() as stack:
                        child = child_dir(stack, fd, name)
                        yield from collect(child, prefix + name + "/", depth + 1)
                elif (
                    stat.S_ISREG(item.st_mode)
                    and item.st_nlink == 1
                    and Path(name).suffix.lower() in TEXT
                ):
                    yield {"path": prefix + name, "size": item.st_size}
            except OSError:
                continue

    with workspace(session) as root:
        return list(collect(root))


def preview(session, rel):
    parts = rel.split("/")
    if (
        not all(map(allowed, parts))
        or len(parts) > 17
        or Path(rel).suffix.lower() not in TEXT
    ):
        raise ValueError("unsupported path")
    with workspace(session) as root, ExitStack() as stack:
        for name in parts[:-1]:
            root = child_dir(stack, root, name)
        fd = (
            open_regular(root / parts[-1])
            if os.name == "nt"
            else os.open(
                parts[-1], os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=root
            )
        )
        stack.callback(os.close, fd)
        item = os.fstat(fd)
        if not stat.S_ISREG(item.st_mode) or item.st_nlink != 1:
            raise ValueError("unsupported file")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(MAX_BYTES + 1)
        if b"\0" in raw:
            raise ValueError("binary file")
        truncated = len(raw) > MAX_BYTES
        import codecs

        text = codecs.getincrementaldecoder("utf-8")().decode(
            raw[:MAX_BYTES], final=not truncated
        )
        return {"text": text, "truncated": truncated}
