"""Fetch the archived CPU evaluator and optional paper reproduction programs."""

import argparse
import tomllib
from pathlib import Path

from projects.hand.prepare import HERE, UPSTREAM, fetch, prepare

REF = Path(__file__).resolve().parents[1] / "references/unitree"
RAW = "https://raw.githubusercontent.com/"
EVALUATOR = "9130a1f182bdc7e12cc4635c536236ebbe925ad14209e1d6a874ff2af6d86205"
REFERENCES = {
    "365b.py": "03f54aafa3c4c2de609832a572a0e46242929403bbbad74af00d6ce09f8cab3b",
    "365b-thick.py": "856e02999b8ace66e52a9cb970f21fcc03d5f7cbc7e811b0c8d4696e3ff6c19e",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--docs",
        action="store_true",
        help="Also download the reference code for the study",
    )
    args = parser.parse_args()
    prepare(HERE / "workspace", REF / "scene.npz")
    fetch(REF / "eval.py", f"{RAW}{UPSTREAM}/eval.py", EVALUATOR)
    for project in HERE.parent.iterdir():
        config = project / "project.toml"
        workspace = project / "workspace"
        if (
            project == HERE
            or project.is_symlink()
            or workspace.is_symlink()
            or not config.is_file()
        ):
            continue
        if workspace.is_dir() and tomllib.loads(config.read_text()).get("template") in (
            "hand",
            "copy:hand",
        ):
            prepare(workspace, REF / "scene.npz")
    if args.docs:
        for name, digest in REFERENCES.items():
            fetch(REF / name, f"{RAW}{UPSTREAM}/{name}", digest)


if __name__ == "__main__":
    main()
