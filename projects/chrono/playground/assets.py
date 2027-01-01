"""Read only selected Project Chrono and Three.js assets from local setup."""

from pathlib import Path

CACHE = Path(__file__).resolve().parents[3] / "data/chrono"
KIT = CACHE / "three-0.179.1"
DATA = CACHE / "env/share/chrono/data"
if not DATA.is_dir():
    DATA = CACHE / "env/Library/share/chrono/data"
SEDAN = DATA / "vehicle/sedan"
GROUND = DATA / "vehicle/terrain"
FILES = {
    "three.module.min.js": KIT / "build/three.module.min.js",
    "three.core.min.js": KIT / "build/three.core.min.js",
    "OBJLoader.js": KIT / "examples/jsm/loaders/OBJLoader.js",
    "BufferGeometryUtils.js": KIT / "examples/jsm/utils/BufferGeometryUtils.js",
    "RoomEnvironment.js": KIT / "examples/jsm/environments/RoomEnvironment.js",
    "chassis.obj": SEDAN / "sedan_chassis_vis.obj",
    "rim.obj": SEDAN / "sedan_rim.obj",
    "tire.obj": SEDAN / "sedan_tire.obj",
    "asphalt.png": GROUND / "multilayer/asphalt_01_diff_1k.png",
    "concrete.png": GROUND / "multilayer/concrete_floor_01_diff_1k.png",
    "grass.jpg": GROUND / "textures/grass.jpg",
    "sky.jpg": DATA / "vsg/textures/vsg_skydome.jpg",
    "tree.png": DATA / "models/trees/textures/mapletree.png",
    "mask.png": DATA / "models/trees/textures/mapletreeA.png",
}


def asset(name):
    path = FILES[name]
    if path.suffix == ".js":
        # The opaque iframe cannot import from a CDN or resolve npm specifiers.
        return "text/javascript", path.read_bytes().replace(
            b"from 'three'", b"from './three.module.min.js'"
        )
    mime = {".obj": "text/plain", ".jpg": "image/jpeg", ".png": "image/png"}
    return mime[path.suffix], path.read_bytes()
