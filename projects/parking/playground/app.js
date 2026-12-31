const $ = (id) => document.getElementById(id),
  canvas = document.querySelector("canvas"),
  ctx = canvas.getContext("2d"),
  rad = Math.PI / 180;
const outcomes = {
  success: "Parked",
  timeout: "Timed out",
  collision: "Collision",
  invalid: "Invalid action",
};
let original,
  drag,
  running = false,
  pose,
  frames = [],
  policy,
  i = 0,
  raf = 0,
  start,
  elapsed,
  status,
  revision = 0;
async function api(url, data) {
  const r = await fetch(
    url,
    data
      ? {
          method: "POST",
          headers: {
            "X-HL-Action": "parking",
            "Content-Type": "application/json",
          },
          body: JSON.stringify(data),
        }
      : {},
  );
  const result = await r.json();
  if (!r.ok) throw Error(result.error);
  return result;
}
function pause() {
  cancelAnimationFrame(raf);
  raf = 0;
  $("play").textContent = "Play";
}
const sliders = [
  ["Space length", 5.6, 7.6],
  ["Rear axle offset from front of space", -8, 12],
  ["Rear axle distance to curb", 2.95, 12],
  ["Initial heading", -90, 90],
].map(([name, min, max], k) => {
  const label = document.createElement("label"),
    out = document.createElement("output"),
    slider = document.createElement("input");
  label.textContent = name;
  label.append(out);
  slider.id = label.htmlFor = "axis" + k;
  Object.assign(slider, {
    type: "range",
    min,
    max,
    step: "any",
    disabled: true,
  });
  slider.oninput = () => {
    pose[k] = +slider.value;

    preview();
  };
  $("controls").append(label, slider);
  return { slider, out };
});
function preview() {
  revision++;
  pause();
  const angle = pose[3] * rad;
  // Leave 5 mm between the lowest corner and the line of parked cars.
  const min =
    Math.ceil(
      100 *
        (2.025 +
          0.92 * Math.cos(angle) +
          Math.max(0.95 * Math.sin(angle), -3.65 * Math.sin(angle))),
    ) / 100;
  pose[2] = Math.max(pose[2], min);
  const changed = pose.some((v, k) => v !== original.pose[k]);
  const extended =
    pose[1] < 0.5 ||
    pose[1] > 5 ||
    pose[2] > 4.2 ||
    pose[2] < 3.1 + Math.max(0, -3.65 * Math.sin(angle)) ||
    Math.abs(pose[3]) > 10;
  $("note").dataset.extended = String(extended);
  $("note").textContent =
    (extended
      ? "Outside evaluation range"
      : changed
        ? "Within evaluation range"
        : "Seed " + original.seed) +
    " · Min. rear axle distance to curb " +
    min.toFixed(2) +
    " m";
  $("reset").disabled = false;
  $("result").dataset.state = "";
  $("result").textContent =
    "Drag the car or use the sliders. Reset restores the loaded scene.";
  $("edit").hidden = true;
  $("quality").hidden = $("points").hidden = true;
  canvas.classList.add("editable");
  $("error").hidden = true;
  sliders[2].slider.min = min;
  sliders.forEach(({ slider, out }, k) => {
    slider.disabled = false;
    slider.value = pose[k];
    out.value = pose[k].toFixed(2) + (k === 3 ? "°" : " m");
  });
  frames = [[pose[0] + pose[1], pose[2], pose[3] * rad, 0, 0, 0, 0]];
  status = "";
  i = 0;
  $("run").disabled = !policy || running;
  $("seek").disabled = $("play").disabled = true;
  $("seek").max = 0;
  draw();
}
function reset() {
  $("seed").value = original.seed;
  pose = original.pose.slice();
  preview();
}
$("reset").onclick = reset;
$("edit").onclick = preview;
function showError(message) {
  $("error").textContent = message;
  $("error").hidden = false;
}
async function load() {
  const seed = $("seed").valueAsNumber;
  if (!Number.isInteger(seed) || seed < 0 || seed > 4294967295)
    return showError("Enter an integer seed from 0 to 4294967295.");
  const request = ++revision;
  try {
    const result = await api("./scene", { seed });
    if (request !== revision) return;
    original = { seed, pose: result };
    reset();
  } catch (e) {
    if (request === revision) showError(e.message);
  }
}

// Convert CSS pixels to metres using the same view as the road drawing.
function position(e) {
  const area = canvas.getBoundingClientRect();
  const point = new DOMPoint(
    ((e.clientX - area.left) * canvas.width) / area.width,
    ((e.clientY - area.top) * canvas.height) / area.height,
  ).matrixTransform(ctx.getTransform().inverse());
  return [point.x, point.y];
}
function hitsCar(x, y) {
  if (!pose || status || running) return false;
  const [a, b, h] = frames[0],
    dx = x - a,
    dy = y - b;
  return (
    Math.abs(dx * Math.cos(h) + dy * Math.sin(h) - 1.35) <= 2.3 &&
    Math.abs(dy * Math.cos(h) - dx * Math.sin(h)) <= 0.92
  );
}
canvas.onpointerdown = (e) => {
  const [x, y] = position(e);
  if (!hitsCar(x, y) || e.button !== 0 || drag) return;
  drag = { id: e.pointerId, x: x - pose[1], y: y - pose[2] };
  canvas.setPointerCapture(e.pointerId);
  canvas.classList.add("dragging");
};
canvas.onpointermove = (e) => {
  const [x, y] = position(e);
  canvas.classList.toggle("grabbable", hitsCar(x, y));
  if (drag?.id !== e.pointerId || running || status) return;
  const dx = sliders[1].slider;
  pose[1] = Math.min(+dx.max, Math.max(+dx.min, x - drag.x));
  pose[2] = Math.min(+sliders[2].slider.max, y - drag.y);
  preview();
};
canvas.onlostpointercapture = () => {
  drag = null;
  canvas.classList.remove("dragging");
};
function draw() {
  const L = pose[0],
    [x, y, h, v, d, shifts, hold] = frames[i],
    c = ctx;
  const left = Math.min(-5.4, ...frames.map((f) => f[0] - 4)),
    right = Math.max(L + 9.2, ...frames.map((f) => f[0] + 4.2)),
    top = Math.max(
      6.6,
      ...frames.map(
        (f) =>
          f[1] +
          Math.max(
            2.4,
            3.65 * Math.sin(f[2]) + 0.92 * Math.abs(Math.cos(f[2])) + 0.35,
          ),
      ),
    );
  const scale = Math.min(1340 / (right - left), 600 / top);
  c.setTransform(1, 0, 0, 1, 0, 0);
  c.clearRect(0, 0, 1400, 700);
  c.translate(700 - ((right + left) * scale) / 2, 330 + (top * scale) / 2);
  c.scale(scale, -scale);
  function rect(x, y, w, h, color, r = 0) {
    c.beginPath();
    c.roundRect(x, y, w, h, r);
    c.fillStyle = color;
    c.fill();
  }
  function line(x, y, u, v, col, width = 0.025) {
    c.strokeStyle = col;
    c.lineWidth = width;
    c.beginPath();
    c.moveTo(x, y);
    c.lineTo(u, v);
    c.stroke();
  }
  for (let k = Math.ceil(left); k < right; k++) line(k, 0, k, top, "#233e51");
  for (let k = 1; k < top; k++) line(left, k, right, k, "#233e51");
  rect(left, -0.48, right - left, 0.48, "#425967");
  line(left, 0, right, 0, "#dfedf1", 0.055);
  rect(0, 0, L, 2.5, "#174d49");
  c.lineWidth = 0.045;
  c.strokeStyle = "#58dbab";
  c.setLineDash([0.2, 0.12]);
  c.strokeRect(0, 0, L, 2.5);
  c.setLineDash([]);
  function car(x, y, h, d, active) {
    c.save();
    c.translate(x, y);
    c.rotate(h);
    rect(-0.95, -0.92, 4.6, 1.84, active ? "#25b6fc" : "#91a7b5", 0.24);
    rect(-0.28, -0.73, 2.94, 1.46, "#203b50", 0.17);
    rect(0.17, -0.64, 1.83, 1.28, active ? "#79d4ff" : "#b9ccd5", 0.12);
    for (const side of [-1, 1]) {
      rect(3.43, side * 0.6 - 0.18, 0.14, 0.36, "#fff8c4", 0.05);
      rect(-0.91, side * 0.6 - 0.18, 0.11, 0.36, "#ec6b65", 0.04);
      if (active)
        for (const axle of [0, 2.7]) {
          c.save();
          c.translate(axle, side * 0.8);
          if (axle) c.rotate(d);
          rect(-0.39, -0.13, 0.78, 0.26, "#071826", 0.05);
          line(-0.3, 0, 0.3, 0, "white", 0.05);
          c.restore();
        }
    }
    c.restore();
  }
  car(-3.65, 1.1, 0, 0, false);
  car(L + 0.95, 1.1, 0, 0, false);
  c.strokeStyle = "#ffbd5b";
  c.lineWidth = 0.065;
  c.beginPath();
  for (let n = 0; n <= i; n++) c.lineTo(frames[n][0], frames[n][1]);
  c.stroke();
  car(x, y, h, d, true);
  $("status").textContent = !policy
    ? "Preview only"
    : !status
      ? "Starting pose"
      : i === frames.length - 1
        ? outcomes[status]
        : v < 0
          ? "Reversing"
          : v > 0
            ? "Moving forward"
            : "Stopped";
  $("clock").value = (i / 10).toFixed(1) + " s";
  $("seek").value = i;
  for (const [key, value] of Object.entries({
    v: v.toFixed(2) + " m/s",
    d: (d / rad).toFixed(1) + "°",
    h: (h / rad).toFixed(1) + "°",
    shifts,
    hold: (hold / 10).toFixed(1) + " s",
  }))
    $(key).textContent = value;
}
function play() {
  if (raf) return pause();
  if (i === frames.length - 1) i = 0;
  $("play").textContent = "Pause";
  start = performance.now();
  elapsed = i * 100;
  function tick(now) {
    elapsed += Math.max(0, now - start) * parseFloat($("speed").value);
    start = now;
    i = Math.min(frames.length - 1, Math.floor(elapsed / 100));
    draw();
    if (i === frames.length - 1) pause();
    else raf = requestAnimationFrame(tick);
  }
  raf = requestAnimationFrame(tick);
}
$("run").onclick = async () => {
  pause();
  const token = ++revision;
  if (running || !policy) return;
  running = true;
  $("run").disabled = true;
  $("seek").disabled = $("play").disabled = true;
  $("error").hidden = true;
  $("status").textContent = "Simulating…";
  try {
    const result = await api("./run", {
      pose,
      policy,
    });
    if (token !== revision) return;
    frames = result.frames;
    status = result.status;
    canvas.classList.remove("editable", "grabbable");
    $("result").dataset.state = status === "success" ? "success" : "failed";
    $("result").textContent =
      outcomes[status] +
      " · " +
      ((frames.length - 1) / 10).toFixed(1) +
      " s · Direction changes: " +
      frames.at(-1)[5];
    const q = result.quality;
    const metrics = [
      "Closest car gap " + q.min_gap_m.toFixed(3) + " m",
      "Peak road width " + q.peak_outer_m.toFixed(2) + " m",
      "Extra width " + q.extra_width_m.toFixed(2) + " m",
    ];
    $("points").hidden = true;
    if (q.score_version === 2) {
      $("result").textContent += " · " + q.score.toFixed(1) + " / 100";
      metrics.push(
        "Final curb gap (front / rear) " +
          (100 * q.front_curb_m).toFixed(1) + " / " +
          (100 * q.rear_curb_m).toFixed(1) + " cm",
        "Center offset " + q.center_error_m.toFixed(2) + " m",
        "Final heading error " + q.heading_error_deg.toFixed(1) + "°",
      );
      if (status === "success") {
        $("points").replaceChildren();
        for (const [name, max] of Object.entries({
          Changes: 25, Time: 20, Clearance: 20, Width: 15, Placement: 10, Smoothness: 10,
        })) {
          const item = document.createElement("div");
          const value = document.createElement("b");
          value.textContent = q.points[name.toLowerCase()].toFixed(1) + " / " + max;
          item.append(name, value);
          $("points").append(item);
        }
        $("points").hidden = false;
      }
    } else {
      metrics.push("Maneuver cost " + q.maneuver_cost.toFixed(3) + " (lower is better)");
    }
    $("quality").hidden = false;
    $("quality").textContent = metrics.join(" · ");
    $("edit").hidden = false;
    i = 0;
    $("seek").max = frames.length - 1;
    $("seek").disabled = $("play").disabled = frames.length < 2;
    draw();
    if (frames.length > 1) play();
  } catch (e) {
    if (token === revision) {
      preview();
      showError(e.message);
    }
  } finally {
    running = false;
    $("run").disabled = !policy;
    $("seek").disabled = $("play").disabled = frames.length < 2;
  }
};
$("seed").onkeydown = (e) => {
  if (e.key === "Enter") load();
};
$("load").onclick = load;
$("dice").onclick = () => {
  $("seed").value = Math.floor(Math.random() * 1e7);
  load();
};
$("play").onclick = play;
$("seek").oninput = () => {
  pause();
  i = +$("seek").value;
  draw();
};
async function init() {
  const { policies, version } = await api("./policies");
  [policy] = policies;
  $("rules").textContent = version === 2
    ? "Stop fully inside for 0.5 s, facing forward within 3°. Both curb-side corners must be within 30 cm of the curb. Any contact fails. Aim for 30 cm between cars, aligned at 18 cm from the curb. Minimize time, direction changes and outward swing."
    : "Original rules · Stop fully inside for 0.5 s, facing forward within 5°. Any contact fails. Finish within 45 s. Aim for a 30 cm gap to parked cars and minimize outward swing.";
  $("policy").textContent = policy
    ? "Saved policy · policy.py"
    : "No saved policy";
  $("meta").textContent = policy
    ? policy.size + " bytes · SHA-256 " + policy.sha.slice(0, 12)
    : "Preview only. Select a round with a saved policy.py to run a trial.";
  await load();
}
init().catch((e) => showError(e.message));
