"""Install reviewed project resources independently of research."""

import argparse
import shutil
import subprocess
import sys
import tomllib

from .runtime import ID, PROJECTS, ROOT, check_assets, read_project


def prepare(project=None):
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())
    trusted = config.get("tool", {}).get("hl-lab", {}).get("auto_prepare", [])
    if project:
        entries = [PROJECTS / project]
    else:
        entries = sorted(
            (path.parent for path in PROJECTS.glob("*/project.toml")),
            key=lambda path: (path.name not in trusted, path.name),
        )
    for p in entries:
        meta = read_project(p)
        script = p / "prepare.py"
        if script.is_symlink():
            raise ValueError("Linked installer")
        if script.is_file():
            if not project and p.name not in trusted:
                print(f"Review {script}, then run ./hl setup {p.name}")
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
