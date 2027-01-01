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


def setup_groups():
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    settings = config["tool"]["hl-lab"]
    groups = settings["groups"]
    return {"default": settings["default"], **{g: [g] for g in groups}, "all": list(groups)}, groups


def setup_arguments(parser):
    choices, groups = setup_groups()
    def label(project):
        meta = ROOT / "projects" / project / "project.toml"
        if not meta.is_file():
            return project
        return tomllib.loads(meta.read_text(encoding="utf-8")).get("name", project)

    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.description = "Environment groups\n" + "\n".join(
        f"  {name:12} {', '.join(map(label, groups[name]) if name in groups else members)}"
        for name, members in choices.items()
    )
    parser.add_argument("group", nargs="?", help="Choose a group to install, or omit to list groups")


def resolve_group(name):
    choices, groups = setup_groups()
    if name in choices:
        return list(dict.fromkeys(p for g in choices[name] for p in groups[g]))
    if ID.fullmatch(name) and (PROJECTS / name / "project.toml").is_file():
        return None  # Explicitly selected local project.
    raise ValueError(f"Unknown group {name!r}. Choose from {', '.join(choices)}.")


def prepare(group="default"):
    selected = resolve_group(group)
    project = group if selected is None else None
    trusted = selected if selected is not None else resolve_group("all")
    if INSTALLED:
        if project or group in ("default", "all"):
            install_projects(project)
        else:
            for name in trusted:
                install_projects(name)
    if project:
        entries = [PROJECTS / project]
    else:
        entries = [PROJECTS / name for name in trusted if (PROJECTS / name).exists()]
        # Keep legacy template copies supplied with their original assets.
        entries.extend(
            path.parent for path in PROJECTS.glob("*/project.toml")
            if path.parent.name not in trusted and not (path.parent / "prepare.py").exists()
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
    setup_arguments(parser)
    args = parser.parse_args()
    if not args.group:
        parser.print_help()
        return
    try:
        prepare(args.group)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
