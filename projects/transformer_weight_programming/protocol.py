"""Bind a session to its research inputs, scoring code, and normalized data."""

import hashlib
import json
import re
from pathlib import Path


def _digest(path: Path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(project: Path, cache: Path):
    paths = [
        project / name
        for name in ("GOAL.md", "evaluate.py", "protocol.py", "prepare.py")
    ]
    for directory in ("benchmarks", "evaluator", "workspace"):
        paths.extend(
            p
            for p in (project / directory).rglob("*")
            if p.suffix in {".py", ".md", ".json"} and p.name != "protocol.json"
        )
    files = {str(p.relative_to(project)): _digest(p) for p in paths}
    data = {
        str(p.relative_to(cache)): _digest(p)
        for p in cache.rglob("*")
        if p.suffix in {".csv", ".jsonl"}
    }
    if not data:
        raise ValueError("Missing benchmark cache. Run setup first.")
    # Only the version fingerprint enters the workspace, never evaluation data.
    packed = json.dumps([files, data], sort_keys=True).encode()
    return (
        json.dumps({"version": 3, "sha256": hashlib.sha256(packed).hexdigest()}) + "\n"
    )


def verify(project: Path, work: Path, cache: Path) -> str:
    expected = manifest(project, cache)
    marker = work / "protocol.json"
    if not marker.is_file() or marker.read_text() != expected:
        raise ValueError(
            "Protocol mismatch. Restore the original checkout and cache to resume. "
            "For a new experiment run setup and start a fresh session."
        )
    for source in (project / "workspace").rglob("*"):
        if source.suffix not in {".py", ".md", ".json"}:
            continue
        copy = work / source.relative_to(project / "workspace")
        if copy.is_symlink() or not copy.is_file() or _digest(source) != _digest(copy):
            raise ValueError(f"Research input changed: {copy.name}")
    return _digest(marker)


PLAN = (
    "Architecture",
    "Parameter estimate",
    "Tokenizer",
    "Attention",
    "Weight construction",
    "Memory",
    "Decoding",
    "Rationale",
)


def initial_plan(work: Path, dest: Path):
    """Check that the initial decisions were recorded. Their merits need review."""
    plan = work / "FIRST.md"
    if plan.is_symlink() or not plan.is_file():
        raise ValueError("Record FIRST.md as described in TASK.md before evaluation.")
    sections = re.split(
        r"^##[ \t]+(.+)$", plan.read_text(encoding="utf-8"), flags=re.MULTILINE
    )
    entries = {
        name.strip(): text.strip()
        for name, text in zip(sections[1::2], sections[2::2], strict=True)
    }
    missing = [
        k
        for k in PLAN
        if not re.search(r"\w", entries.get(k, ""))
        or entries[k].casefold() in {"tbd", "todo", "n/a"}
    ]
    if missing:
        raise ValueError("Complete these FIRST.md sections: " + ", ".join(missing))
    if not re.search(r"[1-9]", entries["Parameter estimate"]):
        raise ValueError("Provide a numeric parameter estimate in FIRST.md.")
    stamp = dest / "first.sha256"
    digest = _digest(plan)
    if not stamp.exists():
        with stamp.open("x") as out:
            out.write(digest)
    if stamp.read_text() != digest:
        raise ValueError(
            "Restore the original FIRST.md and document changes in PROGRESS.md."
        )
    return digest
