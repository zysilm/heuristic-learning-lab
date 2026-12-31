"""Fetch the pinned Dex5-S scene and rebuild the CPU simulator inputs."""

import argparse
import hashlib
import subprocess
import tempfile
import tomllib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REF = HERE / "references/unitree"
REV = "0a8b3111993b4d71584fcee4a73641dab42c0d54"
UPSTREAM = f"Trinkle23897/beating-neural-nets/{REV}/unitree"
RAW = "https://raw.githubusercontent.com/"
SCENE = "04d32013c179d2f3272e0d4bb07e473465a25f9193ab30be94ae449903fd22cc"
EVALUATOR = "9130a1f182bdc7e12cc4635c536236ebbe925ad14209e1d6a874ff2af6d86205"
REFERENCES = {
    "365b.py": "03f54aafa3c4c2de609832a572a0e46242929403bbbad74af00d6ce09f8cab3b",
    "365b-thick.py": "856e02999b8ace66e52a9cb970f21fcc03d5f7cbc7e811b0c8d4696e3ff6c19e",
}


def fetch(path, url, expected):
    def valid(p):
        return hashlib.sha256(p.read_bytes()).hexdigest() == expected

    if path.exists():
        if not valid(path):
            raise SystemExit(f"本地文件与固定版本不同，请先移走再重试：{path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"下载 {path.name}", flush=True)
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
            raise SystemExit(f"{path.name} SHA-256 校验失败")
        staged.replace(path)


def prepare(workspace):
    scene = REF / "scene.npz"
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
            if out.exists() and out.read_bytes() != src.read_bytes():
                raise SystemExit(f"已有不同版本，请先移走再重试：{out}")
        for src in (model, friction):
            if not (dest / src.name).exists():
                src.replace(dest / src.name)
    print(f"仿真模型已就绪 {dest}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--docs", action="store_true", help="同时下载文档字体与参考代码"
    )
    args = parser.parse_args()
    prepare(HERE / "workspace")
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
        if (
            workspace.is_dir()
            and tomllib.loads(config.read_text()).get("template") == "hand"
        ):
            prepare(workspace)
    if args.docs:
        for name, digest in REFERENCES.items():
            fetch(REF / name, f"{RAW}{UPSTREAM}/{name}", digest)
        font = "NotoSansCJKsc-Regular.otf"
        fetch(
            HERE / "docs" / font,
            f"{RAW}notofonts/noto-cjk/Sans2.004/Sans/OTF/SimplifiedChinese/{font}",
            "2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b",
        )


if __name__ == "__main__":
    main()
