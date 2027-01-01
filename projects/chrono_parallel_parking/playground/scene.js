/** Shared Z-up replay. Geometry and textures are local Project Chrono assets. */
import * as T from "./three.module.min.js";
import { mergeVertices } from "./BufferGeometryUtils.js";
import { OBJLoader } from "./OBJLoader.js";
import { RoomEnvironment } from "./RoomEnvironment.js";

const vec = (x, y, z) => new T.Vector3(x, y, z);
const coat = (color, roughness = 0.65, metalness = 0) =>
  new T.MeshStandardMaterial({ color, roughness, metalness });

async function model(name) {
  const response = await fetch("./" + name + ".obj");
  if (!response.ok) throw Error("Missing Chrono model: " + name);
  const mesh = new OBJLoader().parse(await response.text());
  if (name === "chassis") {
    mesh.traverse((part) => {
      if (
        !part.isMesh ||
        !["Material.001", "Material.004"].includes(part.material.name)
      )
        return;
      const geometry = part.geometry;
      geometry.deleteAttribute("normal");
      geometry.deleteAttribute("uv");
      part.geometry = mergeVertices(geometry);
      part.geometry.computeVertexNormals();
      geometry.dispose();
    });
  }
  return mesh;
}

async function texture(file) {
  const tex = await new T.TextureLoader().loadAsync("./" + file);
  tex.colorSpace = T.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

function sedan(shell, tire, rim, color) {
  const car = new T.Group(),
    wheels = [];
  const paint = coat(color, 0.34, 0.36);
  const glass = coat(0x243849, 0.14, 0.56);
  const trim = coat(0x161a20, 0.39);
  const body = shell.clone();
  body.traverse((part) => {
    if (!part.isMesh) return;
    part.material =
      {
        "Material.001": paint,
        "Material.004": glass,
        "Material.006": coat(0xbed0db, 0.15, 0.88),
        "Material.007": coat(0xe5f5ff, 0.19, 0.23),
        "Material.008": coat(0xd7150b, 0.19, 0.2),
      }[part.material.name] || trim;
    part.material.side = T.DoubleSide;
    part.castShadow = true;
    part.receiveShadow = true;
  });
  body.position.z = 0.21;
  car.add(body);
  // Mirror boxes follow the simulator's additional chassis shapes.
  for (const sign of [-1, 1]) {
    const mirror = new T.Mesh(new T.BoxGeometry(0.24, 0.16, 0.15), paint);
    mirror.position.set(0.75, sign * 1.01, 1.09);
    mirror.castShadow = true;
    car.add(mirror);
    for (const x of [1.389, -1.384]) {
      const axle = new T.Group();
      axle.position.set(x, sign * (x > 0 ? 0.797 : 0.803), 0.333);
      const wheel = new T.Group();
      wheel.add(tire.clone(), rim.clone());
      if (sign < 0) wheel.rotation.z = Math.PI;
      axle.add(wheel);
      wheels.push({ wheel, axle });
      car.add(axle);
    }
  }
  return { car, wheels };
}

export async function createScene(canvas) {
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    preserveDrawingBuffer: true,
  });
  const scene = new T.Scene();
  const [shell, tire, rim, asphalt, concrete, grass, sky, tree, mask] =
    await Promise.all([
      model("chassis"),
      model("tire"),
      model("rim"),
      ...[
        "asphalt.png",
        "concrete.png",
        "grass.jpg",
        "sky.jpg",
        "tree.png",
        "mask.png",
      ].map(texture),
    ]);
  const pmrem = new T.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  scene.environment = pmrem.fromScene(room, 0.04).texture;
  room.dispose();
  pmrem.dispose();
  scene.environmentIntensity = 0.46;
  sky.mapping = T.EquirectangularReflectionMapping;
  scene.background = sky;
  scene.backgroundRotation.x = -Math.PI / 2;
  scene.backgroundIntensity = 1.65;
  const fog = new T.Fog(0xc9dce6, 32, 85);
  const sun = new T.DirectionalLight(0xfff0d7, 2.1);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.normalBias = 0.018;
  sun.shadow.bias = -0.00015;
  Object.assign(sun.shadow.camera, {
    left: -18,
    right: 18,
    top: 18,
    bottom: -18,
    near: 0.1,
    far: 65,
  });
  sun.shadow.camera.updateProjectionMatrix();
  const ambient = new T.HemisphereLight(0xdceeff, 0x796c61, 1.18);
  ambient.position.set(0, 0, 1);
  scene.add(sun, sun.target, ambient);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  function block(x, y, z, w, h, d, material) {
    const obj = new T.Mesh(new T.BoxGeometry(w, h, d), material);
    obj.position.set(x, y, z);
    obj.receiveShadow = true;
    scene.add(obj);
    return obj;
  }
  function ground(y, z, h, tex, color, tile) {
    tex.wrapS = tex.wrapT = T.RepeatWrapping;
    tex.repeat.set(220 / tile, h / tile);
    const mat = coat(color, 0.92);
    mat.map = tex;
    block(0, y, z - 0.1, 220, h, 0.2, mat);
  }
  ground(10.5, 0, 21, asphalt, 0xb7bfca, 5);
  ground(-1.1, 0.135, 2.2, concrete, 0xd3cfc5, 2);
  ground(22.1, 0.135, 2.2, concrete.clone(), 0xd3cfc5, 2);
  ground(4.5, -0.01, 210, grass, 0xc0c592, 7);
  const curb = coat(0xd7d0bc);
  for (const y of [-0.08, 21.08])
    block(0, y, 0.075, 220, 0.16, 0.15, curb).castShadow = true;
  const white = coat(0xe4e1d6);
  for (let n = -18; n <= 18; n++) {
    for (const y of [5.75, 9.0, 12.25, 15.5])
      block(n * 6, y, 0.003, 2.55, 0.095, 0.006, white);
  }
  mask.colorSpace = T.NoColorSpace;
  const foliage = new T.MeshLambertMaterial({
    map: tree,
    alphaMap: mask,
    alphaTest: 0.45,
    side: T.DoubleSide,
  });
  const crown = new T.PlaneGeometry(7, 7);
  for (let n = -11; n <= 11; n++) {
    for (const y of [-10.5, 25.5]) {
      for (const rotation of [0, Math.PI / 2]) {
        const obj = new T.Mesh(crown, foliage);
        obj.position.set(n * 8 + (y > 0 ? 3 : 0), y, 3.5);
        obj.rotation.order = "ZXY";
        obj.rotation.set(Math.PI / 2, 0, rotation + 0.25 * n);
        obj.castShadow = true;
        scene.add(obj);
      }
    }
  }
  const boundary = coat(0x86efd2);
  const end = block(0, 1.25, 0.007, 0.07, 2.5, 0.01, boundary);
  const line = block(0, 2.5, 0.007, 1, 0.07, 0.01, boundary);
  block(0, 1.25, 0.007, 0.07, 2.5, 0.01, boundary);
  for (const [part, material] of [
    [rim, coat(0xb7c4cc, 0.23, 0.8)],
    [tire, coat(0x151617)],
  ]) {
    part.traverse((object) => {
      if (object.isMesh) {
        object.material = material;
        object.castShadow = true;
      }
    });
  }
  const { car, wheels } = sedan(shell, tire, rim, 0x007aff);
  const back = sedan(shell, tire, rim, 0x758594).car;
  const front = sedan(shell, tire, rim, 0xe2dfd5).car;
  scene.add(back, front, car);
  back.position.set(-2.46, 1.11, 0);
  const top = new T.OrthographicCamera(-1, 1, 1, -1, 0.1, 1800);
  const onboard = new T.PerspectiveCamera(61, 1, 0.055, 120);
  onboard.up.set(0, 0, 1);
  const ray = new T.Raycaster(),
    plane = new T.Plane(vec(0, 0, 1), 0);
  let angle = -0.18,
    elevation = 0.94,
    zoom = 1;
  let frames, distance, center, width, height, pivot, previous;
  let path;
  function setup(length, rows) {
    frames = rows;
    previous = -1;
    distance = [0];
    const bounds = new T.Box3(
      vec(-5.4, -0.35, 0),
      vec(length + 5.4, 6.1, 1.75),
    );
    for (const [i, [x, y, , v]] of rows.entries()) {
      bounds.expandByPoint(vec(x - 3, y - 2.6, 0));
      bounds.expandByPoint(vec(x + 3, y + 2.6, 1.75));
      if (i) distance.push(distance[i - 1] + (v + rows[i - 1][3]) * 0.05);
    }
    center = bounds.getCenter(new T.Vector3());
    // Keep the slot in view even with a long diagonal approach.
    center.y -= 0.65;
    width = bounds.max.x - bounds.min.x;
    height = bounds.max.y - bounds.min.y;
    front.position.set(length + 2.46, 1.11, 0);
    end.position.x = length;
    line.scale.x = length;
    line.position.x = length / 2;
    if (path) {
      scene.remove(path);
      path.geometry.dispose();
      path.material.dispose();
    }
    const points = rows.map(([x, y]) => vec(x, y, 0.023));
    path = new T.Line(
      new T.BufferGeometry().setFromPoints(points),
      new T.LineBasicMaterial({ color: 0xffbb4a }),
    );
    scene.add(path);
    pivot = center.clone();
  }

  function draw(index, view = "overview") {
    const [x, y, h, , steer] = frames[index];
    car.position.set(x, y, 0);
    car.rotation.z = h;
    for (const { wheel, axle } of wheels) {
      axle.rotation.z = axle.position.x > 0 ? steer : 0;
      wheel.rotation.y = distance[index] / 0.338;
    }
    path.geometry.setDrawRange(0, index + 1);
    if (previous !== index) {
      sun.target.position.set(x, y, 0);
      sun.position.set(x - 8, y + 7, 15);
      renderer.shadowMap.needsUpdate = true;
      previous = index;
    }
    const w = canvas.width,
      k = canvas.height;
    function project(camera, left, bottom, a, b) {
      renderer.setViewport(left, bottom, a, b);
      renderer.setScissor(left, bottom, a, b);
      renderer.setScissorTest(true);
      renderer.render(scene, camera);
    }
    function overview(left, bottom, a, b) {
      const c = Math.abs(Math.cos(angle)),
        s = Math.abs(Math.sin(angle));
      const span = Math.max(
        width * c + height * s,
        (((width * s + height * c) * Math.sin(elevation) +
          1.8 * Math.cos(elevation)) *
          a) /
          b,
      );
      const half = (span * 0.525) / zoom;
      Object.assign(top, {
        left: -half,
        right: half,
        top: (half * b) / a,
        bottom: (-half * b) / a,
      });
      top.up.set(-Math.sin(angle), Math.cos(angle), 0);
      scene.fog = null;
      const range = Math.max(25, width + height);
      top.position
        .copy(pivot)
        .addScaledVector(
          vec(
            Math.sin(angle) * Math.cos(elevation),
            -Math.cos(angle) * Math.cos(elevation),
            Math.sin(elevation),
          ),
          range,
        );
      top.lookAt(pivot);
      top.updateProjectionMatrix();
      project(top, left, bottom, a, b);
    }
    function camera(sign, left, bottom, a, b) {
      scene.fog = fog;
      onboard.aspect = a / b;
      onboard.updateProjectionMatrix();
      const f = vec(Math.cos(h) * sign, Math.sin(h) * sign, 0);
      onboard.position
        .set(x, y, 1.45)
        .addScaledVector(f, sign === 1 ? 1.19 : 1.93);
      onboard.lookAt(
        onboard.position
          .clone()
          .add(f)
          .add(vec(0, 0, -0.38)),
      );
      project(onboard, left, bottom, a, b);
    }
    if (view === "film") {
      overview(324, 0, w - 324, k);
      camera(1, 0, k / 2 + 2, 320, k / 2 - 2);
      camera(-1, 0, 0, 320, k / 2 - 2);
    } else if (view === "overview") overview(0, 0, w, k);
    else camera(view === "front" ? 1 : -1, 0, 0, w, k);
  }
  function groundPoint(x, y) {
    ray.setFromCamera(new T.Vector2(x, y), top);
    const point = ray.ray.intersectPlane(plane, new T.Vector3());
    return [point.x, point.y];
  }
  return {
    setup,
    draw,
    groundPoint,
    orbit(dx, dy) {
      angle -= dx * 0.006;
      elevation = T.MathUtils.clamp(elevation + dy * 0.006, 0.38, Math.PI / 2);
    },
    magnify(delta) {
      zoom = T.MathUtils.clamp(zoom * Math.exp(delta), 0.7, 3);
    },
    home(flat = false) {
      angle = flat ? 0 : -0.18;
      elevation = flat ? Math.PI / 2 : 0.94;
      zoom = 1;
    },
  };
}
