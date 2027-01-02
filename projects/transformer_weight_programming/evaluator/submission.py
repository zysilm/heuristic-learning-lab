"""Evaluate a clean copy of the exact archived files for both development and review."""

import hashlib
import shutil
import stat
import zipfile


def validate(name, size, count):
    parts = name.split("/")
    if len(parts) > 64 or any(
        p in {"", ".", ".."} or ":" in p or "\\" in p for p in parts
    ):
        raise ValueError("Invalid submission path")
    if size > 512 << 20 or count > 10000:
        raise ValueError("Submission exceeds the Playground budget")


def inventory(root):
    digest = hashlib.sha256()
    size = 0
    metadata = 0
    count = 0
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("Unsupported submission entry")
        if (
            not path.is_file()
            or "__pycache__" in path.parts
            or path.name == ".DS_Store"
        ):
            continue
        if path.stat().st_nlink != 1:
            raise ValueError("Linked submission")
        size += path.stat().st_size
        count += 1
        if name != "model.safetensors":
            metadata += path.stat().st_size
        validate(name, metadata, count)
        digest.update(name.encode() + b"\x00")
        with path.open("rb") as f:
            digest.update(hashlib.file_digest(f, "sha256").digest())
    if not (root / "model.safetensors").is_file():
        raise ValueError("Missing freeze/nominal/model.safetensors")
    return {"bytes": size, "files": count, "sha256": digest.hexdigest()}


def load(work, artifact, dest):
    if artifact:
        with zipfile.ZipFile(artifact) as z:
            seen = set()
            size = 0
            for entry in z.infolist():
                name = entry.filename
                if (
                    stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)
                    or name in seen
                ):
                    raise ValueError("Invalid artifact entry")
                seen.add(name)
                if (
                    name != "model.safetensors"
                    or entry.compress_type != zipfile.ZIP_STORED
                ):
                    size += entry.file_size
                validate(name, size, len(seen))
                z.extract(entry, dest)
    else:
        source = work / "freeze" / "nominal"
        if source.is_symlink() or source.parent.is_symlink():
            raise ValueError("Linked submission")
        before = inventory(source)
        shutil.copytree(
            source,
            dest,
            ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"),
            dirs_exist_ok=True,
        )
        if inventory(dest) != before:
            raise ValueError("Submission changed while copying")
    return inventory(dest)
