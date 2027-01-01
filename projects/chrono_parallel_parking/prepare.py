"""Prepare physics and the independent replay viewer outside all workspaces."""

import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
CACHE = LAB / "data/chrono"
PIN = "pychrono=10.0.0=py312h8821d3a_1197"


def manager():
    local = CACHE / "bin/micromamba"
    if not local.exists():
        if alt := shutil.which("micromamba"):
            return alt
        if sys.platform != "darwin" or platform.machine() != "arm64":
            raise SystemExit("Install micromamba first and retry setup chrono_parallel_parking.")
        with tempfile.TemporaryDirectory() as d:
            archive = Path(d) / "tool.tar.bz2"
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "2",
                    "-o",
                    str(archive),
                    "https://micro.mamba.pm/api/micromamba/osx-arm64/2.10.0",
                ],
                check=True,
            )
            with tarfile.open(archive) as tar:
                tool = tar.extractfile("bin/micromamba").read()
            if (
                hashlib.sha256(tool).hexdigest()
                != "0ec7ca321c0b889e517a539aaabe5cdb617d50bc9de6b707d4b5c5d7a808fda9"
            ):
                raise SystemExit(
                    "Unexpected micromamba binary. Install micromamba manually."
                )
            local.parent.mkdir(exist_ok=True, parents=True)
            local.write_bytes(tool)
            local.chmod(0o755)
    return str(local)


def viewer(python):
    from playground.assets import FILES, KIT

    digest = "8384b0c13ced6dd3f9f0f3beba730f94c8c6a4774e04185e08076407c490a3d9"
    archive = KIT.with_name(KIT.name + ".tgz")
    if (
        not archive.is_file()
        or hashlib.sha256(archive.read_bytes()).hexdigest() != digest
    ):
        url = "https://registry.npmjs.org/three/-/three-0.179.1.tgz"
        subprocess.run(
            ["curl", "-fsSL", "--retry", "2", "-o", str(archive), url], check=True
        )
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise SystemExit("Unexpected Three.js archive checksum.")
    with tarfile.open(archive) as tar:
        for path in [*FILES.values(), KIT / "LICENSE"]:
            if path.is_relative_to(KIT):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(
                    tar.extractfile(
                        "package/" + path.relative_to(KIT).as_posix()
                    ).read()
                )
            elif not path.is_file():
                raise SystemExit(f"Missing Chrono asset {path}")
    home = CACHE / "viewer"
    exe = home / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not exe.exists():
        subprocess.run([python, "-m", "venv", home], check=True)
    subprocess.run([exe, "-m", "pip", "install", "playwright==1.66.1"], check=True)
    # Reuse a local Chrome installation when available. Never start a browser from setup.
    probe = "from playwright.sync_api import sync_playwright\nwith sync_playwright() as pw: print(pw.chromium.executable_path)"
    chromium = subprocess.check_output([exe, "-IB", "-c", probe], text=True).strip()
    if not (
        Path(chromium).is_file()
        or Path("/Applications/Google Chrome.app").exists()
        or shutil.which("google-chrome")
    ):
        subprocess.run(
            [exe, "-m", "playwright", "install", "chromium", "--no-shell"], check=True
        )


if __name__ == "__main__":
    prefix = CACHE / "env"
    exe = prefix / ("python.exe" if os.name == "nt" else "bin/python")
    if not exe.exists() or not list(
        (prefix / "conda-meta").glob("pychrono-10.0.0-*.json")
    ):
        spec = (
            PIN
            if sys.platform == "darwin" and platform.machine() == "arm64"
            else "pychrono=10.0.0"
        )
        subprocess.run(
            [
                manager(),
                "create",
                "-y",
                "-p",
                str(prefix),
                "-c",
                "projectchrono",
                "-c",
                "conda-forge",
                spec,
                "python=3.12",
            ],
            check=True,
            env=dict(os.environ, MAMBA_ROOT_PREFIX=str(CACHE / "mamba")),
        )
    subprocess.run(
        [exe, "-B", "-c", "import parking; print(parking.Env(7).state)"],
        cwd=HERE / "workspace",
        check=True,
    )
    viewer(exe)
    (HERE / "workspace/chrono.ready").write_text("PyChrono 10.0.0\n")
