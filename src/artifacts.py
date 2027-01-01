"""Read-only round snapshots. Never execute submitted code."""

import stat, tempfile, zipfile, shutil
from pathlib import Path
from . import runtime
from .platform_io import invalid_link, open_regular


def snapshot(work, log):
    src = work / "freeze" / "nominal"
    for p in (work, src.parent, src):
        if invalid_link(p):
            raise ValueError("Linked submission path")
    if not src.is_dir():
        return None
    size = count = 0
    with tempfile.TemporaryDirectory(dir=log) as tmp:
        path = Path(tmp) / "artifact.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for file in sorted(src.rglob("*")):
                mode = file.lstat()
                if invalid_link(file):
                    raise ValueError("Linked submission path")
                if stat.S_ISDIR(mode.st_mode):
                    continue
                rel = file.relative_to(src)
                if (
                    not stat.S_ISREG(mode.st_mode)
                    or mode.st_nlink != 1
                    or "\\" in rel.as_posix()
                ):
                    raise ValueError("Unsafe submission entry")
                if "__pycache__" in rel.parts or file.name == ".DS_Store":
                    continue
                with (
                    open(
                        file,
                        "rb",
                        opener=open_regular,
                    ) as f,
                    archive.open(rel.as_posix(), "w", force_zip64=True) as out,
                ):
                    shutil.copyfileobj(f, out)
                size += archive.getinfo(rel.as_posix()).file_size
                count += 1
        if count:
            path.replace(log / "artifact.zip")
            return dict(size=size, count=count)


def archive_path(sid, n):
    d = runtime.folder(sid)
    if not 1 <= n <= len(runtime.metadata(d)["turns"]):
        raise ValueError("Invalid round")
    path = runtime.turn_dir(d, n) / "artifact.zip"
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError()
    return path


def preview(path, index):
    with zipfile.ZipFile(path) as z:
        if index is None:
            return [dict(name=i.filename, size=i.file_size) for i in z.infolist()]
        if not 0 <= index < len(z.filelist):
            raise ValueError("Invalid file")
        with z.open(z.filelist[index]) as f:
            data = f.read(65537)
        try:
            text = None if b"\0" in data else data[:65536].decode()
        except UnicodeDecodeError:
            text = None
        return dict(text=text, truncated=len(data) > 65536)
