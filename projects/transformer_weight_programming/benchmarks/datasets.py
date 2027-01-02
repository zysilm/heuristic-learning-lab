"""Normalize pinned upstream datasets without extracting or executing archives."""

import csv
import gzip
import hashlib
import io
import json
import subprocess
import tarfile
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MMLU = "https://huggingface.co/datasets/edinburgh-dawg/mmlu-redux-2.0/resolve/372ea425445d51e1ba1188c56e5e893f8138621f"
SOURCES = {
    "blimp": "https://codeload.github.com/alexwarstadt/blimp/zip/3e56b06fcabca9b30822fc66435fca6b1aa40bb1",
    "climp": "https://codeload.github.com/beileixiang/CLiMP/zip/094a9e93a4598f23f86eb715d4782b358634c810",
    "bbh": "https://codeload.github.com/suzgunmirac/BIG-Bench-Hard/zip/9ee07bd481feebf959a6b59d61ea57bdcf30964d",
    "babi": "https://s3.amazonaws.com/text-datasets/babi_tasks_1-20_v1-2.tar.gz",
    "math500": "https://huggingface.co/datasets/HuggingFaceH4/MATH-500/resolve/6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be/test.jsonl",
    "humaneval_plus": "https://github.com/evalplus/humanevalplus_release/releases/download/v0.1.10/HumanEvalPlus.jsonl.gz",
}
MANIFEST = Path(__file__).with_name("sources.json")


def fetch(root, name, url, expected):
    target = root / expected
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
        return target
    print(f"Downloading {name}", flush=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        path = Path(tmp) / "download"
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "3",
                "--max-time",
                "180",
                "--max-filesize",
                "50000000",
                "--proto",
                "=https",
                "-o",
                str(path),
                url,
            ],
            check=True,
        )
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"{name} failed SHA-256 verification")
        path.replace(target)
    return target


def blimp(path):
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if "/data/" in name and name.endswith(".jsonl"):
                for r in map(json.loads, archive.open(name)):
                    yield {
                        "group": Path(name).stem,
                        "good": r["sentence_good"],
                        "bad": r["sentence_bad"],
                    }


def climp(path):
    with zipfile.ZipFile(path) as archive:
        (data,) = [
            name for name in archive.namelist() if name.endswith("/CLiMP_corpus.zip")
        ]
        inner = archive.read(data)
    with zipfile.ZipFile(io.BytesIO(inner)) as corpus:
        for name in sorted(corpus.namelist()):
            if not name.startswith("CLiMP_corpus/") or not name.endswith(".csv"):
                continue
            rows = csv.reader(io.TextIOWrapper(corpus.open(name), encoding="utf-8-sig"))
            # The ba construction file contains bare sentences without a header.
            bare = name.endswith("/ba_construction_1000.csv")
            if not bare:
                next(rows)
            for good in rows:
                bad = next(rows)
                if not bare and (good[-1], bad[-1]) != ("1", "0"):
                    raise ValueError(name)
                index = 0 if bare else -2
                yield {"group": Path(name).stem, "good": good[index], "bad": bad[index]}


def babi(path):
    with tarfile.open(path) as archive:
        for name in sorted(archive.getnames()):
            if "/en/" not in name or not name.endswith("_test.txt"):
                continue
            facts = []
            for line in archive.extractfile(name):
                idx, text = line.decode().strip().split(" ", 1)
                if idx == "1":
                    facts.clear()
                if "\t" in text:
                    query, answer, _ = text.split("\t")
                    yield {
                        "group": Path(name).stem,
                        "prompt": "\n".join([*facts, query]),
                        "answer": answer,
                    }
                else:
                    facts.append(text)


def bbh(path):
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if "/bbh/" in name and name.endswith(".json"):
                for row in json.loads(archive.read(name))["examples"]:
                    yield {
                        "group": Path(name).stem,
                        "prompt": row["input"],
                        "answer": row["target"],
                    }


def math500(path):
    with path.open(encoding="utf-8") as src:
        for row in map(json.loads, src):
            yield {
                "group": row["subject"],
                "prompt": row["problem"],
                "answer": row["answer"],
            }


def humaneval_plus(path):
    with gzip.open(path) as src:
        for row in map(json.loads, src):
            yield dict(row, group="python", answer=row["canonical_solution"])


def mmlu_redux(files):
    import pyarrow.ipc

    for subject, path in files:
        with pyarrow.ipc.open_stream(str(path)) as stream:
            for row in stream.read_all().to_pylist():
                key = row["answer"]
                if row["error_type"] == "wrong_groundtruth" and row[
                    "correct_answer"
                ] in ("0", "1", "2", "3"):
                    key = int(row["correct_answer"])
                elif row["error_type"] != "ok":
                    continue
                options = [
                    f"{letter}. {text}"
                    for letter, text in zip("ABCD", row["choices"], strict=True)
                ]
                yield {
                    "group": subject,
                    "prompt": "\n".join([row["question"], *options]),
                    "answer": "ABCD"[key],
                }


def prepare(root):
    hashes = json.loads(MANIFEST.read_text())
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    if raw.is_symlink():
        raise ValueError("Linked raw data directory")

    def get(name):
        url = SOURCES.get(name, f"{MMLU}/{name}/data-00000-of-00001.arrow")
        return name, fetch(raw, name, url, hashes[name])

    with ThreadPoolExecutor(5) as pool:
        files = dict(pool.map(get, hashes))
    tables = {
        fn.__name__: fn(files.pop(fn.__name__))
        for fn in (blimp, climp, babi, bbh, math500, humaneval_plus)
    }
    tables["mmlu_redux"] = mmlu_redux(files.items())
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for name, rows in tables.items():
            dest = Path(tmp) / f"{name}.jsonl"
            count = 0
            with dest.open("w", encoding="utf-8", newline="\n") as out:
                for count, row in enumerate(rows, 1):
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
            if not count:
                raise ValueError(f"Empty {name}")
            print(f"{name}: {count}")
            dest.replace(root / dest.name)
