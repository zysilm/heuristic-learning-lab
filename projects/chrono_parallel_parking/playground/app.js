const $ = (id) => document.getElementById(id),
  canvas = document.querySelector("canvas"),
  rad = Math.PI / 180;
// Chrono 10.0 Sedan_RackPinion.cpp: 80 mm rack travel / 30 mm pinion radius.
const pinionLockDegrees = 0.08 / 0.03 / rad;
const outcomes = {
  overspeed: "Speed limit exceeded",
  error: "Physics error",
  success: "Parked",
  timeout: "Timed out",
  collision: "Collision",
  invalid: "Invalid action",
};
let scene,
  view = "overview",
  original,
  drag,
  running = false,
  pose,
  frames = [],
  steering = [],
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
  if (raf) drawSteering(steering[i]);
  cancelAnimationFrame(raf);
  raf = 0;
  $("play").textContent = "Play";
}
const sliders = [
  ["Space length", 5.92, 7.92],
  ["Chassis offset from front of space", -8, 12],
  ["Chassis distance to curb", 2.95, 12],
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
  const reach = 2.46 * Math.abs(Math.sin(angle)) + 0.93 * Math.cos(angle);
  const mirrors = 0.87 * Math.abs(Math.sin(angle)) + 1.09 * Math.cos(angle);
  const min = Math.ceil(100 * (2.21 + Math.max(reach, mirrors))) / 100;
  pose[2] = Math.max(pose[2], min);
  const changed = pose.some((v, k) => v !== original.pose[k]);
  const extended =
    pose[1] < 0.5 ||
    pose[1] > 5 ||
    pose[2] > 4.4 ||
    pose[2] < 3.35 + 2.46 * Math.abs(Math.sin(angle)) ||
    Math.abs(pose[3]) > 10;
  $("note").dataset.extended = String(extended);
  $("note").textContent =
    (extended
      ? "Outside evaluation range"
      : changed
        ? "Within evaluation range"
        : "Seed " + original.seed) +
    " · Min. chassis distance to curb " +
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
  frames = [[pose[0] + pose[1], pose[2], pose[3] * rad, 0, 0, 0, 0, 1, 0, 1]];
  steering = [0];
  scene.setup(pose[0], frames);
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

function position(e) {
  const box = canvas.getBoundingClientRect();
  return scene.groundPoint(
    (2 * (e.clientX - box.left)) / box.width - 1,
    1 - (2 * (e.clientY - box.top)) / box.height,
  );
}
function hitsCar(x, y) {
  if (!pose || status || running) return false;
  const [a, b, h] = frames[0],
    dx = x - a,
    dy = y - b;
  return (
    Math.abs(dx * Math.cos(h) + dy * Math.sin(h)) <= 2.46 &&
    Math.abs(dy * Math.cos(h) - dx * Math.sin(h)) <= 0.93
  );
}
canvas.onpointerdown = (e) => {
  if (!pose || view !== "overview" || e.button !== 0 || drag) return;
  const [x, y] = position(e);
  drag = hitsCar(x, y)
    ? { id: e.pointerId, x: x - pose[1], y: y - pose[2] }
    : { id: e.pointerId, orbit: true, x: e.clientX, y: e.clientY };
  canvas.setPointerCapture(e.pointerId);
  canvas.classList.add("dragging");
};
canvas.onpointermove = (e) => {
  if (!pose || view !== "overview") return;
  if (drag?.id === e.pointerId && drag.orbit) {
    $("camera").value = "overview";
    scene.orbit(e.clientX - drag.x, e.clientY - drag.y);
    drag.x = e.clientX;
    drag.y = e.clientY;
    draw();
    return;
  }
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
$("camera").onchange = () => {
  const selected = $("camera").value;
  view = selected === "top" ? "overview" : selected;
  if (view === "overview") scene.home(selected === "top");
  canvas.classList.toggle("onboard", view !== "overview");
  $("in").disabled = $("out").disabled = view !== "overview";
  draw();
};
for (const [id, delta] of [
  ["in", 0.17],
  ["out", -0.17],
]) {
  $(id).onclick = () => {
    scene.magnify(delta);
    draw();
  };
}
canvas.onwheel = (e) => {
  if (!pose || view !== "overview") return;
  e.preventDefault();
  scene.magnify(-Math.max(-0.2, Math.min(0.2, 0.0015 * e.deltaY)));
  draw();
};
function drawSteering(turn) {
  // Positive steering turns left.
  $("wheel").style.transform = `rotate(${-pinionLockDegrees * turn}deg)`;
  const percent = Math.round(Math.abs(turn) * 100);
  $("steer").textContent = percent
    ? (turn > 0 ? "L " : "R ") + percent + "%"
    : "0%";
}
function draw() {
  const [, , h, v, d, shifts, hold, gear, gas, brake] = frames[i];
  drawSteering(steering[i]);
  scene.draw(i, view);
  $("status").textContent = !policy
    ? "Preview only"
    : !status
      ? "Starting pose"
      : i === frames.length - 1
        ? outcomes[status]
        : v < -0.03
          ? "Reversing"
          : v > 0.03
            ? "Moving forward"
            : "Stopped";
  $("clock").value = (i / 10).toFixed(1) + " s";
  $("seek").value = i;
  $("gear").dataset.reverse = String(gear === -1);
  $("gasFill").style.transform = `scaleY(${gas})`;
  $("brakeFill").style.transform = `scaleY(${brake})`;
  for (const [key, value] of Object.entries({
    v: (Math.abs(v) < 0.005 ? 0 : v).toFixed(2),
    d: (d / rad).toFixed(1) + "°",
    h: (h / rad).toFixed(1) + "°",
    shifts,
    throttle: Math.round(gas * 100) + "%",
    brake: Math.round(brake * 100) + "%",
    gear: gear === -1 ? "R" : "D",
    hold: (hold / 10).toFixed(1) + " s",
  }))
    $(key).textContent = value;
}
function play() {
  if (raf) return pause();
  if (i === frames.length - 1) {
    i = 0;
    draw();
  }
  $("play").textContent = "Pause";
  start = performance.now();
  elapsed = i * 100;
  function tick(now) {
    elapsed += Math.max(0, now - start) * parseFloat($("speed").value);
    start = now;
    const next = Math.min(frames.length - 1, Math.floor(elapsed / 100));
    if (i !== next) {
      i = next;
      draw();
    }
    if (i === frames.length - 1) pause();
    else {
      // Interpolate the dial between 10 Hz samples without changing vehicle data.
      const fraction = elapsed / 100 - i;
      drawSteering(steering[i] + fraction * (steering[i + 1] - steering[i]));
      raf = requestAnimationFrame(tick);
    }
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
  $("status").textContent = "Running Chrono…";
  try {
    const result = await api("./run", {
      pose,
      policy,
    });
    if (token !== revision) return;
    frames = result.frames;
    steering = result.steering;
    scene.setup(pose[0], frames);
    status = result.status;
    canvas.classList.remove("editable", "grabbable");
    $("result").dataset.state = status === "success" ? "success" : "failed";
    $("result").textContent =
      outcomes[status] +
      " · " +
      ((frames.length - 1) / 10).toFixed(1) +
      " s · Drive shifts: " +
      frames.at(-1)[5];
    const q = result.quality;
    const metrics = [
      "Closest car gap " + q.min_gap_m.toFixed(3) + " m",
      "Peak road width " + q.peak_outer_m.toFixed(2) + " m",
      "Extra width " + q.extra_width_m.toFixed(2) + " m",
    ];
    $("points").hidden = true;
    if (q.score_version === 3) {
      metrics.push(
        "Front / rear space " +
          q.front_gap_m.toFixed(2) +
          " / " +
          q.rear_gap_m.toFixed(2) +
          " m",
        "Gap difference " + Math.round(100 * q.gap_difference_m) + " cm",
        "Peak lateral / longitudinal acceleration " +
          q.peak_lateral_mps2.toFixed(2) +
          " / " +
          q.peak_longitudinal_mps2.toFixed(2) +
          " m/s²",
      );
    }
    if (q.score_version === 2 || q.score_version === 3) {
      $("result").textContent += " · " + q.score.toFixed(1) + " / 100";
      metrics.push(
        "Final curb gap (front / rear) " +
          (100 * q.front_curb_m).toFixed(1) +
          " / " +
          (100 * q.rear_curb_m).toFixed(1) +
          " cm",
        "Center offset " + q.center_error_m.toFixed(2) + " m",
        "Final heading error " + q.heading_error_deg.toFixed(1) + "°",
      );
      if (status === "success") {
        $("points").replaceChildren();
        for (const [name, max] of Object.entries({
          Changes: q.score_version === 3 ? 20 : 25,
          Time: q.score_version === 3 ? 15 : 20,
          Clearance: 20,
          Width: 15,
          Placement: q.score_version === 3 ? 15 : 10,
          Smoothness: q.score_version === 3 ? 15 : 10,
        })) {
          const item = document.createElement("div");
          const value = document.createElement("b");
          value.textContent =
            q.points[name.toLowerCase()].toFixed(1) + " / " + max;
          item.append(name, value);
          $("points").append(item);
        }
        $("points").hidden = false;
      }
    } else {
      metrics.push(
        "Maneuver cost " + q.maneuver_cost.toFixed(3) + " (lower is better)",
      );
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
  $("status").textContent = "Loading Chrono meshes…";
  const { createScene } = await import("./scene.js");
  scene = await createScene(canvas);
  const { policies, version } = await api("./policies");
  [policy] = policies;
  $("rules").textContent =
    "Chrono Sedan · Brake and hold inside for 0.5 s within 3° and 30 cm of the curb. Mirrors count against other cars. Aim for 30 cm clearance. Keep speed below 3 m/s." +
    (version === 3
      ? " Allow for creep in D and R. Aim for a final gap difference of 10 cm or less."
      : "");
  $("policy").textContent = policy
    ? "Saved policy · policy.py"
    : "No saved policy";
  $("meta").textContent = policy
    ? policy.size + " bytes · SHA-256 " + policy.sha.slice(0, 12)
    : "Preview only. Select a round with a saved policy.py to run a trial.";
  await load();
  for (const id of ["camera", "in", "out", "load", "dice", "seed"])
    $(id).disabled = false;
}
init().catch((e) => {
  $("status").textContent = "3D preview unavailable";
  showError(
    "Check WebGL 2 and Chrono setup. " +
      (e.message || "Unable to load 3D assets."),
  );
});
