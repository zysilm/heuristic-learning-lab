"""Prepare the authorized WikiText-103 raw training excerpt for offline research."""

import gzip
import hashlib
import subprocess
import tempfile
import zlib
from pathlib import Path

SOURCE = (
    "https://huggingface.co/datasets/Salesforce/wikitext/resolve/"
    "b08601e04326c79dfdd32d625aee71d232d685c3/"
    "wikitext-103-raw-v1/train-00000-of-00002.parquet"
)
SHARD = "74da360f23826045b3e6ac6375411fdb15f003030aa74f2596ed08b857cb9212"
TEXT = "7082595b9bac2f4a76db127269fce30033a057269f476be197fb1abb9a7ad635"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def location(project: Path):
    return project / "workspace" / "train.txt.gz"


def extract(shard, target):
    import pyarrow.parquet as pq

    with gzip.GzipFile(
        filename=str(target), mode="wb", mtime=0, compresslevel=5
    ) as stream:
        for batch in pq.ParquetFile(shard).iter_batches(columns=["text"]):
            for line in batch.column(0).to_pylist():
                if line.strip():
                    stream.write(line.encode("utf-8"))
                if stream.tell() >= 200_000_000:
                    return


def verified(path):
    try:
        with gzip.open(path, "rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == TEXT
    except (OSError, EOFError, zlib.error):
        return False


def prepare(project):
    path = location(project)
    if path.resolve() != path:
        raise ValueError("Linked corpus path")
    if path.is_file() and verified(path):
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        shard = Path(tmp) / "train.parquet"
        text = Path(tmp) / "train.txt.gz"
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--proto",
                "=https",
                "--retry",
                "3",
                "--max-time",
                "600",
                "--max-filesize",
                "156987808",
                "-o",
                str(shard),
                SOURCE,
            ],
            check=True,
        )
        if digest(shard) != SHARD:
            raise ValueError("Unexpected WikiText training shard")
        extract(shard, text)
        if not verified(text):
            raise ValueError("Unexpected WikiText training excerpt")
        text.replace(path)
    return path
