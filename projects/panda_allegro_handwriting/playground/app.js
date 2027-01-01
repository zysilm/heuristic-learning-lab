"use strict";
const $ = (id) => document.getElementById(id);
const fields = ["x", "y", "yaw"];
let policy,
  result,
  summary,
  url,
  busy = false;
const board = $("board"),
  movie = $("movie");
function say(message, error = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", error);
}
async function request(path, data) {
  const response = await fetch(
    "./" + path,
    data
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-HL-Action": "simulate",
          },
          body: JSON.stringify(data),
        }
      : {},
  );
  if (!response.ok)
    throw Error((await response.json()).error || "Request failed.");
  return path === "video" ? response.blob() : response.json();
}
function pose() {
  return fields.map((id) => +$(id).value);
}
let text = "",
  custom = false;
function breakdown(parts) {
  const fields = ["image", "grip", "pressure", "motion"];
  for (const id of fields) {
    $(id).textContent = parts ? parts[id].toFixed(1) : "—";
  }
  if (!parts) {
    $("weights").textContent = "";
    return;
  }
  // Old sessions run their original workspace and can return extra components.
  $("weights").textContent =
    Object.keys(parts).length === fields.length
      ? "Scores out of 100 · Shape 50%, grip 20%, pressure 15%, motion 15%."
      : "This session uses an earlier scoring system. Start a new session to use the current weights.";
}
function glyphs(
  rows = Array.from($("titleText").textContent.replaceAll(" ", ""), (char) => ({
    char,
  })),
) {
  $("glyphs").replaceChildren(
    ...rows.map((g) => {
      const cell = document.createElement("div"),
        value = document.createElement("strong");
      const match = g.match ?? g.f1;
      cell.textContent =
        g.char + (g.match == null && g.f1 != null ? " F1" : " Shape");
      value.textContent = match == null ? "—" : (match * 100).toFixed(1) + "%";
      cell.append(value);
      return cell;
    }),
  );
}
function update() {
  const [x, y, a] = pose();
  const overlap = x < 209 + 70 * Math.abs(Math.cos((a * Math.PI) / 180));
  $("pen").setAttribute(
    "transform",
    "translate(" + (295 + x) + " " + (400 - y) + ") rotate(" + -a + ")",
  );
  fields.forEach(
    (id) =>
      ($(id + "Value").textContent =
        $(id).value + (id === "yaw" ? "°" : " mm")),
  );
  const dirty = $("text").value.trim() !== text;
  $("apply").disabled = !dirty;
  $("run").disabled = overlap || dirty;
  if (dirty) say("Apply the new target to preview it before running.");
  else if (overlap)
    say(
      "The pen would start on the paper. Move it right or turn the cap.",
      true,
    );
  else
    say(
      (custom ? "Generalization trial" : "Original target") +
        " · Within the pose range · Up to 60 simulated seconds",
    );
  return !overlap;
}
$("text").oninput = update;
$("text").onkeydown = (e) => {
  if (e.key === "Enter" && !e.isComposing) $("apply").click();
};
$("apply").onclick = async () => {
  busy = true;
  $("controls").disabled = true;
  say("Preparing target…");
  try {
    const input = $("text").value.trim();
    const data = await request("target", { text: input });
    text = input;
    custom = data.custom;
    breakdown();
    $("text").value = text;
    $("titleText").textContent = data.text;
    $("custom").hidden = !custom;
    $("kind").textContent = custom ? "Custom" : "Original";
    $("sheet").setAttribute("href", "data:image/png;base64," + data.image);
    glyphs();
    update();
  } catch (e) {
    say(e.message, true);
  } finally {
    busy = false;
    $("controls").disabled = false;
  }
};
function edit() {
  result = null;
  movie.pause();
  movie.removeAttribute("src");
  movie.load();
  if (url) URL.revokeObjectURL(url);
  movie.hidden = $("views").hidden = true;
  board.removeAttribute("hidden");
  $("heading").textContent = "Tabletop";
  $("controls").disabled = false;
  $("lift").textContent = $("score").textContent = "—";
  glyphs();
  breakdown();
  update();
}
async function view() {
  const angle = $("view").value;
  busy = true;
  $("edit").disabled = $("view").disabled = true;
  const time = movie.currentTime;
  movie.pause();
  say(summary + " · Rendering replay…");
  try {
    const blob = await request("video", { id: result.id, view: angle });
    if (url) URL.revokeObjectURL(url);
    movie.src = url = URL.createObjectURL(blob);
    movie.hidden = false;
    board.setAttribute("hidden", "");
    movie.currentTime = time;
    movie.play().catch(() => {});
    say(summary);
  } catch (e) {
    say(summary + " · Replay unavailable. " + e.message, true);
  } finally {
    busy = false;
    $("edit").disabled = $("view").disabled = false;
  }
}
function display(metrics) {
  $("lift").textContent = metrics.lifted ? "Yes" : "No";
  $("score").textContent = metrics.score.toFixed(1);
  glyphs(metrics.glyphs);
  breakdown(metrics.components);
  const reason =
    {
      no_pickup: "No sustained pickup",
      no_ink: "No ink on paper",
      poor_match: "Incomplete character match",
      unfinished: "Final pen lift missing",
      success: "Passed this trial",
    }[metrics.reason] || metrics.reason;
  if (!metrics.lifted || !metrics.pen_up)
    $("weights").textContent +=
      " Scoring requires a pickup, ink on the page and a final pen lift.";
  summary =
    reason +
    " · " +
    metrics.duration_s.toFixed(2) +
    " s · Ink segments " +
    metrics.strokes;
  $("heading").textContent = "Replay";
  $("views").hidden = false;
}
$("run").onclick = async () => {
  if (!$("seed").reportValidity()) return;
  busy = true;
  $("controls").disabled = true;
  say("Simulating arm, hand and pen contacts…");
  try {
    result = await request("simulate", {
      sha: policy.sha,
      seed: +$("seed").value,
      pose: pose(),
      text,
    });
    display(result.metrics);
    await view();
  } catch (e) {
    busy = false;
    $("controls").disabled = false;
    say(e.message, true);
  }
};
$("edit").onclick = edit;
$("view").onchange = view;
$("reset").onclick = () => {
  for (const id of fields.concat("seed")) $(id).value = $(id).defaultValue;
  $("text").value = "";
  update();
  if (text) $("apply").click();
};
$("random").onclick = () => {
  do {
    for (const id of fields) {
      const f = $(id);
      f.value = +f.min + Math.floor(Math.random() * (+f.max - +f.min + 1));
    }
  } while (!update());
  $("seed").value = crypto.getRandomValues(new Uint32Array(1))[0];
};
function drag(event) {
  if (busy || result || !policy) return;
  const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(
    board.getScreenCTM().inverse(),
  );
  $("x").value = Math.round(p.x - 295);
  $("y").value = Math.round(400 - p.y);
  update();
}
board.onpointerdown = (e) => {
  board.setPointerCapture(e.pointerId);
  drag(e);
};
board.onpointermove = (e) => {
  if (board.hasPointerCapture(e.pointerId)) drag(e);
};
fields.forEach((id) => ($(id).oninput = update));
request("policy")
  .then((p) => {
    policy = p;
    $("identity").textContent =
      "policy.py · " + p.size + " B · " + p.sha.slice(0, 12);
    edit();
  })
  .catch((e) => {
    $("identity").textContent = "No compatible submission";
    say(e.message, true);
  });
