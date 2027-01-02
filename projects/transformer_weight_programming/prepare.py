"""Install checkpoint dependencies and offline benchmark data once per HL Lab checkout."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "data" / "benchmarks" / HERE.name


def main():
    marker = HERE / "workspace" / "benchmark.ready"
    marker.unlink(missing_ok=True)
    ROOT.mkdir(parents=True, exist_ok=True)
    if ROOT.resolve() != ROOT:
        raise ValueError("Linked benchmark directory")
    args = [
        "uv",
        "pip",
        "install",
        "--python",
        sys.executable,
        "pyarrow==23.0.1",
        "torch==2.10.0",
        "transformers==4.57.6",
        "tokenizers==0.22.2",
        "safetensors==0.7.0",
    ]
    requirements = HERE / "requirements-instructions.txt"
    if requirements.exists():
        args.extend(["-r", str(requirements)])
    subprocess.run(args, check=True)
    from benchmarks import datasets, instructions

    datasets.prepare(ROOT)
    instructions.prepare(ROOT)
    size = sum(p.stat().st_size for p in ROOT.rglob("*") if p.is_file())
    if size > 5_000_000_000:
        raise ValueError("Benchmark cache exceeds 5 GB")
    import corpus
    from protocol import manifest

    path = corpus.prepare(HERE)
    print(f"Research corpus: {path} ({path.stat().st_size / 1e6:.1f} MB)")

    (HERE / "workspace" / "protocol.json").write_text(
        manifest(HERE, ROOT), encoding="utf-8"
    )
    marker.write_text(str(HERE), encoding="utf-8")
    print(f"Benchmark cache: {ROOT} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
