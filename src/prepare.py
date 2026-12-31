"""Install trusted project resources independently of research."""

import argparse, subprocess, sys
from .runtime import PROJECTS, ID, read_project


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project", nargs="?")
    args = parser.parse_args()
    if args.project and not ID.fullmatch(args.project):
        parser.error("Invalid project ID")
    for p in [PROJECTS / args.project] if args.project else sorted(PROJECTS.iterdir()):
        if not args.project and not (p / "project.toml").is_file():
            continue
        meta = read_project(p)
        script = p / "prepare.py"
        if script.is_symlink():
            parser.error("Linked installer")
        if script.is_file():
            if args.project or p.name == "hand":
                subprocess.run([sys.executable, "-B", str(script)], cwd=p, check=True)
            else:
                print(f"Review {script}, then run ./hl setup {p.name}")
        elif meta["template"] == "hand":
            from projects.hand.assets import prepare

            prepare(p / "workspace")


if __name__ == "__main__":
    main()
