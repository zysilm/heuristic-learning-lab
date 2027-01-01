"""Verify DexWriting arm meshes and the offline Playground typeface."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
REV = "310689a72f3cc1e506493a8dbd1eab362c0f3aa5"
URL = f"https://raw.githubusercontent.com/WillChan9/DexWriting/{REV}/dex_hand/ur5e/assets"
MESHES = {
    "base_0.obj": "9a3b21f1524baef6af8a52d7af90b6e94b79f7e3c2b04a0f6581f74d22291b0b",
    "base_1.obj": "cf7d54691a2c1eeda280955ebd6bd83c2dbecfc46fb53c10198f05d107511b50",
    "forearm_0.obj": "64c049a55149c2ab355594d52302b53d3e34da3677ceaa1917c427cde7743146",
    "forearm_1.obj": "a96fe203015cf532b193f414cd01268c7c36795e51a837dd33afd122334f81f2",
    "forearm_2.obj": "05b436505fc595aeab26675590c2b56b88a65b2d52d6352096fed9f07cb4c4ca",
    "forearm_3.obj": "fa31af19cfad7a765b62e8a2d5931cb014b88de84195a7850b4e5ee902112e9a",
    "shoulder_0.obj": "477387a7e7312782a6040484a3c2c2fcee33f40109f419076e31b6f6e1692c68",
    "shoulder_1.obj": "8537bba02804640ddf6e260f79fe66e895b3229ed3d44298a95e8e027eb5d435",
    "shoulder_2.obj": "291714518416bb8f0bafbf123867db011ecbf5146a05245ca5893ee8c57d4e21",
    "upperarm_0.obj": "14143d4f1175a7dbacc8e2f2f98f1cac5a2b2e238cd46cd03654d31f2610eb53",
    "upperarm_1.obj": "272899e927f4a32b7c25e34560ec70654c0346cc8ed1c616c0555f3f53b32d14",
    "upperarm_2.obj": "86c05350d60eb0e7e28a81b544267478b7db997baba41cef19088ebbeffecfa1",
    "upperarm_3.obj": "b257dab441e6fab64ea03b4b87029d8a96554ad1a513cce944d56acba0ad948a",
    "wrist1_0.obj": "7ef0c59b5c5d56a9902435c9a058b27d2a38c85fe2bae02d00a9284dd1f4d519",
    "wrist1_1.obj": "ee6d5c562e6becef94109b0543329080d285d1aef521a01ed98e18a5bf1e8684",
    "wrist1_2.obj": "88c66dc64f15391287147d50add37729a3f41dadd80b1f859cf2cb6d45daf32a",
    "wrist2_0.obj": "2ac2e2e39d8f7005bc3b3ab26cd61634be2e14930074615da5318b9ee7c569a8",
    "wrist2_1.obj": "a721d06dc61d3b3a8ec58c035c9e3358ed30d6991a72e077d8abf3c3c203b633",
    "wrist2_2.obj": "6df4335c8bd5e881fda2c224f770115ffe9ddd0cd321ebe3c0a4a310796f0987",
    "wrist3.obj": "0e51748f9c93bd66604360a5cf7e2e8a6e754550be64076333ff4fc19ec90c61",
}


FONT = "LXGWWenKaiLite-Regular.ttf"
FONT_URL = f"https://github.com/lxgw/LxgwWenKai-Lite/releases/download/v1.530/{FONT}"
FONT_SHA = "f799a538a3355877e597a0ae04050e897932c9ae7689eb9227c2953c5dd549ea"


def install(target, url, expected):
    def verify(path):
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected file contents or link at {path}")

    if target.is_symlink() or target.exists():
        verify(target)
        return
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / target.name
        subprocess.run(
            ["curl", "-fsSL", "--retry", "2", "--max-time", "120",
             url, "-o", str(staged)], check=True,
        )
        verify(staged)
        staged.replace(target)


def prepare(workspace):
    dest = workspace / "dex_hand" / "ur5e" / "assets"
    if dest.resolve() != workspace.parent.resolve() / workspace.name / "dex_hand" / "ur5e" / "assets":
        raise ValueError(f"Refusing linked directory {dest}")
    dest.mkdir(parents=True, exist_ok=True)

    def mesh(name):
        install(dest / name, f"{URL}/{name}", MESHES[name])

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(mesh, MESHES))
    print(f"Verified {len(MESHES)} UR5e meshes at {dest}")
    playground = workspace.parent / "playground"
    if playground.is_symlink():
        raise ValueError("Linked playground")
    if (playground / "OFL.txt").is_file():
        install(playground / FONT, FONT_URL, FONT_SHA)
        print(f"Verified {FONT}")


if __name__ == "__main__":
    prepare(ROOT / "workspace")
