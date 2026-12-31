"""Install reviewed project resources independently of research."""

import argparse
import shutil
import subprocess
import sys
import tomllib
import tempfile
from pathlib import Path

from .runtime import ID, INSTALLED, PROJECTS, ROOT, check_assets, read_project


def install_projects(project):
    """Populate only missing built-ins. An upgrade never replaces user files."""
    bundled = ROOT / "projects"
    PROJECTS.mkdir(parents=True, exist_ok=True)
    for source in sorted(bundled.iterdir()):
        if not source.is_dir() or (project and source.name != project):
            continue
        dest = PROJECTS / source.name
        if dest.exists() or dest.is_symlink():
            continue
        with tempfile.TemporaryDirectory(dir=PROJECTS.parent) as tmp:
            stage = Path(tmp) / source.name
            shutil.copytree(source, stage, ignore=shutil.ignore_patterns("__pycache__"))
            stage.rename(dest)
        print(f"Installed {source.name} at {dest}", flush=True)


def prepare(project=None):
    if project and not ID.fullmatch(project):
        raise ValueError("Invalid project ID")
    if INSTALLED:
        install_projects(project)
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    trusted = config.get("tool", {}).get("hl-lab", {}).get("auto_prepare", [])
    if project:
        entries = [PROJECTS / project]
    else:
        entries = sorted(
            (path.parent for path in PROJECTS.glob("*/project.toml")),
            key=lambda path: (path.name not in trusted, path.name),
        )
    for p in entries:
        if p.is_symlink() or not p.is_dir():
            raise ValueError(f"Unknown or linked project: {p.name}")
        meta = read_project(p)
        script = p / "prepare.py"
        if script.is_symlink():
            raise ValueError("Linked installer")
        if script.is_file():
            reviewed = p.name in trusted
            if INSTALLED and reviewed:
                original = ROOT / "projects" / p.name / "prepare.py"
                reviewed = (
                    original.is_file() and script.read_bytes() == original.read_bytes()
                )
            if not project and not reviewed:
                print(
                    f"Review {script}, then run {'hl' if INSTALLED else './hl'} setup {p.name}"
                )
                continue
            subprocess.run([sys.executable, "-B", str(script)], cwd=p, check=True)
        elif meta["template"] in trusted and p.name != meta["template"]:
            # Older environment copies lacked installers and required_files.
            source = PROJECTS / meta["template"]
            if not project and not (source / "project.toml").is_file():
                continue
            original = read_project(source)
            check_assets(source, original)
            for name in original["requiredFiles"]:
                dest = p / "workspace" / name
                if dest.resolve() != p.resolve() / "workspace" / name:
                    raise ValueError("Linked destination")
                if not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source / "workspace" / name, dest)
        if project or p.name in trusted:
            check_assets(p, meta)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project", nargs="?")
    args = parser.parse_args()
    if args.project and not ID.fullmatch(args.project):
        parser.error("Invalid project ID")
    prepare(args.project)


if __name__ == "__main__":
    main()
