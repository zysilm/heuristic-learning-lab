"""Fetch the pinned Dex5-S scene and rebuild the CPU simulator inputs."""

import hashlib
import subprocess
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REV = "0a8b3111993b4d71584fcee4a73641dab42c0d54"
UPSTREAM = f"Trinkle23897/beating-neural-nets/{REV}/unitree"
SCENE = "04d32013c179d2f3272e0d4bb07e473465a25f9193ab30be94ae449903fd22cc"


def fetch(path, url, expected):
    def valid(p):
        return hashlib.sha256(p.read_bytes()).hexdigest() == expected

    if path.exists():
        if not valid(path):
            raise SystemExit(
                f"Local file differs from the pinned version. Move it aside and retry: {path}"
            )
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {path.name}", flush=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "2",
                "--max-time",
                "120",
                "-o",
                str(staged),
                url,
            ],
            check=True,
        )
        if not valid(staged):
            raise SystemExit(f"{path.name} SHA-256 verification failed")
        staged.replace(path)


def prepare(workspace, scene=None):
    if workspace.is_symlink() or (workspace / "plant").is_symlink():
        raise ValueError("Linked model directory")
    if scene is None:
        scene = HERE.parents[1] / "data/cache" / SCENE / "scene.npz"
    fetch(
        scene, f"https://media.githubusercontent.com/media/{UPSTREAM}/scene.npz", SCENE
    )
    dest = workspace / "plant"
    dest.mkdir(exist_ok=True)
    with (
        tempfile.TemporaryDirectory(dir=dest) as tmp,
        np.load(scene, allow_pickle=False) as data,
    ):
        model = Path(tmp) / "scene.mjb"
        model.write_bytes(data["mjb"].tobytes())
        friction = Path(tmp) / "friction.npz"
        np.savez_compressed(
            friction,
            static=data["static"],
            kinetic=data["dynamic"],
            speed=data["speed"],
        )
        for src in (model, friction):
            out = dest / src.name
            if (
                out.is_symlink()
                or out.exists()
                and out.read_bytes() != src.read_bytes()
            ):
                raise SystemExit(
                    f"A different version exists. Move it aside and retry: {out}"
                )
        for src in (model, friction):
            if not (dest / src.name).exists():
                src.replace(dest / src.name)
    print(f"Simulation model ready at {dest}")


if __name__ == "__main__":
    prepare(HERE / "workspace")
