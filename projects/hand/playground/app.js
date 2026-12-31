"use strict";
const $ = (id) => document.getElementById(id);
const canvas = document.querySelector("canvas");
const limits = [
  ["X position", -115, -85, -100, "mm"],
  ["Y position", -15, 15, 0, "mm"],
  ["Height", 350, 650, 500, "mm"],
  ["Azimuth", -180, 180, 30, "°"],
  ["Elevation", -10, 10, 0, "°"],
];
const decode = (str) =>
  new Float32Array(Uint8Array.from(atob(str), (ch) => ch.charCodeAt(0)).buffer);
const radians = (x) => (Math.PI * x) / 180;
function statusLine(text, error = false) {
  $("status").textContent = text;
  $("status").classList.toggle("error", error);
}
async function request(url, body) {
  const res = await fetch(
    url,
    body
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-HL-Action": "simulate",
          },
          body: JSON.stringify(body),
        }
      : {},
  );
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Request failed.");
  return data;
}

function renderer(scene) {
  const gl = canvas.getContext("webgl", { antialias: true, alpha: true });
  if (!gl || !gl.getExtension("OES_standard_derivatives"))
    throw Error("Enable WebGL to display the 3D hand.");
  const program = gl.createProgram();
  function shader(type, source) {
    const s = gl.createShader(type);
    gl.shaderSource(s, source);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS))
      throw Error(gl.getShaderInfoLog(s));
    gl.attachShader(program, s);
  }
  shader(
    gl.VERTEX_SHADER,
    `
 attribute vec3 vertex;
 uniform vec4 quat;
 uniform vec3 pos,focus,right,up;
 uniform vec2 scale;
 varying vec3 v;
 void main(){
  vec3 world=vertex+2.*cross(quat.yzw,cross(quat.yzw,vertex)+quat.x*vertex)+pos-focus;
  v=vec3(dot(world,right),dot(world,up),dot(world,cross(right,up)));
  gl_Position=vec4(scale*v.xy,-v.z,1.);
 }`,
  );
  shader(
    gl.FRAGMENT_SHADER,
    `
 #extension GL_OES_standard_derivatives : enable
 precision highp float;
 varying vec3 v;
 uniform vec3 tint;
 void main(){
  vec3 n=normalize(cross(dFdx(v),dFdy(v)));
  vec3 l=normalize(vec3(-.5,.65,.7));
  float glossy=pow(max(0.,dot(n,normalize(l+vec3(0.,0.,1.)))),28.);
  gl_FragColor=vec4(tint*(.48+.65*max(dot(l,n),0.))+.18*glossy,1.);
 }`,
  );
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS))
    throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.enable(gl.DEPTH_TEST);
  const attr = gl.getAttribLocation(program, "vertex");
  gl.enableVertexAttribArray(attr);
  const uniforms = Object.fromEntries(
    ["quat", "pos", "focus", "right", "up", "scale", "tint"].map((name) => [
      name,
      gl.getUniformLocation(program, name),
    ]),
  );
  const parts = [];
  function part(body, vertices, color) {
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);
    parts.push({ body, buf, color, count: vertices.length / 3 });
  }
  for (const [id, bytes] of scene.meshes)
    part(id, decode(bytes), id === 1 ? [0.55, 0.72, 0.76] : [0.83, 0.91, 0.92]);
  // MuJoCo's pen long axis is local +X. Contrasting end caps show full turns.
  function cylinder(x0, x1, color) {
    const data = [];
    const point = (x, i) => [
      x,
      0.008 * Math.cos((i * Math.PI) / 16),
      0.008 * Math.sin((i * Math.PI) / 16),
    ];
    for (let i = 0; i < 32; i++) {
      const a = point(x0, i),
        b = point(x1, i),
        c = point(x0, i + 1),
        d = point(x1, i + 1);
      data.push(
        ...a,
        ...b,
        ...c,
        ...c,
        ...b,
        ...d,
        x0,
        0,
        0,
        ...a,
        ...c,
        x1,
        0,
        0,
        ...b,
        ...d,
      );
    }
    part(scene.bodies - 1, new Float32Array(data), color);
  }
  cylinder(-0.115, -0.092, [0, 0.98, 1]);
  cylinder(-0.092, 0.092, [1, 0.65, 0.14]);
  cylinder(0.092, 0.115, [1, 0.19, 0.23]);
  let az = 0.55,
    el = 0.62,
    zoom = 1,
    last,
    drag;
  function draw(pose = last) {
    if (!pose) return;
    last = pose;
    const w = canvas.width,
      h = canvas.height;
    gl.viewport(0, 0, w, h);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const c = Math.cos(az),
      s = Math.sin(az),
      e = Math.sin(el),
      f = Math.cos(el);
    const height = Math.max(0, pose[pose.length - 5] - 0.16);
    const span = Math.max(0.37 + height * f, (0.4 * h) / w);
    gl.uniform3f(uniforms.focus, -0.1, 0, 0.109 + height * 0.5);
    gl.uniform3f(uniforms.right, c, s, 0);
    gl.uniform3f(uniforms.up, -s * e, c * e, f);
    gl.uniform2f(uniforms.scale, (2 * zoom * h) / w / span, (2 * zoom) / span);
    for (const { body, buf, color, count } of parts) {
      const i = body * 7;
      gl.uniform3fv(uniforms.pos, pose.subarray(i, i + 3));
      gl.uniform4fv(uniforms.quat, pose.subarray(i + 3, i + 7));
      gl.uniform3fv(uniforms.tint, color);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.vertexAttribPointer(attr, 3, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.TRIANGLES, 0, count);
    }
  }
  new ResizeObserver(() => {
    const scale = Math.min(2, devicePixelRatio);
    canvas.width = canvas.clientWidth * scale;
    canvas.height = canvas.clientHeight * scale;
    draw();
  }).observe(canvas);
  canvas.onpointerdown = (e) => {
    drag = [e.clientX, e.clientY, az, el];
    canvas.setPointerCapture(e.pointerId);
  };
  canvas.onlostpointercapture = () => (drag = null);
  canvas.onpointermove = (e) => {
    if (drag) {
      az = drag[2] - (e.clientX - drag[0]) * 0.009;
      el = Math.max(
        -1.57,
        Math.min(1.57, drag[3] + (e.clientY - drag[1]) * 0.009),
      );
      draw();
    }
  };
  const magnify = (k) => {
    zoom = Math.min(4, Math.max(0.5, zoom * k));
    draw();
  };
  canvas.onwheel = (e) => {
    e.preventDefault();
    magnify(Math.exp(-e.deltaY * 0.002));
  };
  $("near").onclick = () => magnify(1.25);
  $("far").onclick = () => magnify(0.8);
  for (const [id, a, e] of [
    ["reset", 0.55, 0.62],
    ["side", 0, 0],
    ["top", 0, Math.PI / 2],
  ]) {
    $(id).onclick = () => {
      az = a;
      el = e;
      zoom = 1;
      draw();
    };
  }
  return draw;
}

async function setup() {
  const [scene, policies] = await Promise.all([
    request("./scene"),
    request("./policies"),
  ]);
  const draw = renderer(scene),
    initial = decode(scene.pose),
    stride = initial.length;
  let frames,
    playing = false,
    timestamp,
    position = 0,
    animation;
  const params = new URLSearchParams(location.search);
  const requested = params.get("session");
  const selected = () => policies.find((x) => x.id === $("policy").value);
  for (const p of policies)
    $("policy").add(
      new Option(
        p.id === "rest" || p.id === "selected" ? p.name : p.name + " · " + p.id,
        p.id,
      ),
    );
  $("policy").value =
    requested && policies.some((p) => p.id === requested)
      ? requested
      : policies[0].id === "selected"
        ? "selected"
        : "rest";
  const sliders = limits.map(([name, min, max, value, unit], i) => {
    const label = document.createElement("label"),
      output = document.createElement("output"),
      slider = document.createElement("input");
    label.textContent = name;
    label.htmlFor = slider.id = "axis" + i;
    label.append(output);
    Object.assign(slider, { type: "range", min, max, value });
    slider.oninput = preview;
    $("sliders").append(label, slider);
    return { slider, output, unit };
  });
  function pose() {
    return sliders.map((x) => +x.slider.value);
  }
  function pause() {
    playing = false;
    cancelAnimationFrame(animation);
    $("play").textContent = "Play";
  }
  function preview() {
    pause();
    frames = null;
    position = 0;
    $("time").disabled = $("play").disabled = true;
    $("time").value = 0;
    $("clock").textContent = "0.00 s";
    for (const id of ["turns", "touch", "survival"]) $(id).textContent = "—";
    for (const { slider, output, unit } of sliders)
      output.textContent = slider.value + " " + unit;
    const [x, y, z, yaw, pitch] = pose(),
      a = radians(yaw) / 2,
      b = -radians(pitch) / 2;
    const u = Math.cos(a),
      v = Math.sin(a),
      w = Math.cos(b),
      t = Math.sin(b);
    initial.set(
      [x / 1000, y / 1000, z / 1000, u * w, -v * t, u * t, v * w],
      stride - 7,
    );
    draw(initial);
    const p = selected();
    $("identity").textContent =
      p.size + " bytes · SHA-256 " + p.sha.slice(0, 16);
    statusLine(
      p.id === "rest"
        ? "Example selected. Choose a saved controller to test a session."
        : "Ready to simulate up to 60 seconds.",
    );
  }
  function seek() {
    const index = Math.min(+$("time").max, Math.floor(position));
    draw(frames.subarray(index * stride, (index + 1) * stride));
    $("time").value = index;
    $("clock").textContent = (index / 50).toFixed(2) + " s";
  }
  function tick(t) {
    if (!playing) return;
    position = Math.min(
      +$("time").max,
      position + Math.max(0, t - timestamp) * 0.05 * +$("speed").value,
    );
    timestamp = t;
    seek();
    if (position >= +$("time").max) pause();
    else animation = requestAnimationFrame(tick);
  }
  function play() {
    if (playing) return pause();
    if (position >= +$("time").max) position = 0;
    playing = true;
    $("play").textContent = "Pause";
    timestamp = performance.now();
    animation = requestAnimationFrame(tick);
  }
  $("play").onclick = play;
  $("time").oninput = () => {
    pause();
    position = +$("time").value;
    seek();
  };
  $("policy").onchange = preview;
  $("seed").oninput = preview;
  $("random").onclick = () => {
    for (const { slider } of sliders)
      slider.value =
        +slider.min + Math.floor(Math.random() * (slider.max - slider.min + 1));
    $("seed").value = crypto.getRandomValues(new Uint32Array(1))[0];
    preview();
  };
  $("run").onclick = async () => {
    if (!$("settings").reportValidity()) return;
    preview();
    $("controls").disabled = true;
    statusLine("Simulating 60 seconds in MuJoCo…");
    try {
      const p = selected(),
        result = await request("./simulate", {
          pose: pose(),
          seed: +$("seed").value,
          session: p.id,
          sha: p.sha,
        });
      const m = result.metrics;
      frames = decode(result.frames);
      $("time").max = frames.length / stride - 1;
      $("time").disabled = $("play").disabled = false;
      $("turns").textContent = m.turns.toFixed(2);
      $("touch").textContent =
        m.first_contact_s == null
          ? "None"
          : m.first_contact_s.toFixed(3) + " s";
      $("survival").textContent = m.survival_s.toFixed(3) + " s";
      statusLine(
        {
          floor: "Ground contact",
          pass: "Passed this drop",
          no_contact: "No hand contact",
          under_10: "Fewer than 10 effective turns",
        }[m.reason],
      );
      seek();
      play();
    } catch (err) {
      statusLine(err.message, true);
    } finally {
      $("controls").disabled = false;
    }
  };
  $("controls").disabled = false;
  preview();
  if (requested && requested !== selected().id)
    statusLine(
      "No frozen policy for this session yet. Showing the relaxed hand example.",
      true,
    );
}
setup().catch((err) => statusLine(err.message, true));
