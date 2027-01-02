"use strict";
const $ = (id) => document.getElementById(id);
const input = $("input"),
  feed = $("feed"),
  send = $("send"),
  main = document.querySelector("main");
let historyRows = [],
  active = null,
  stopping = false;
function node(tag, parent, text = "", cls = "") {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  parent.append(el);
  return el;
}
// A small text-only Markdown subset. Never insert model HTML or load URLs.
function markdown(target, text) {
  target.replaceChildren();
  const blocks = text.split(/^```[^\n]*$/gm);
  blocks.forEach((block, i) => {
    if (i % 2) {
      const code = node("pre", target);
      const tokens = block
        .trim()
        .split(
          /("[^"\n]*"|'[^'\n]*'|\b(?:return|if|else|for|in|import|from|def|class|function|const|let|var|true|false|None|while|yield|async|await)\b)/g,
        );
      code.replaceChildren();
      tokens.forEach((s, j) => {
        if (j % 2) node("span", code, s, /^["']/.test(s) ? "str" : "kw");
        else code.append(s);
      });
      return;
    }
    block.split("\n").forEach((line, n) => {
      if (n) target.append("\n");
      const title = line.match(/^(#{1,3}) (.*)$/);
      if (title) {
        node("h" + (title[1].length + 1), target, title[2]);
        return;
      }
      line
        .replace(/^[-*] /, "• ")
        .split(/(`[^`]+`|\*\*[^*]+\*\*)/g)
        .forEach((s, j) => {
          if (!(j % 2)) target.append(s);
          else if (s.startsWith("*")) node("strong", target, s.slice(2, -2));
          else node("code", target, s.slice(1, -1));
        });
    });
  });
}
function refresh() {
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
  send.disabled = stopping || (!active && !input.value.trim());
  send.setAttribute("aria-label", active ? "Stop generating" : "Send");
  send
    .querySelector("path")
    .setAttribute("d", active ? "M6 6h12v12H6z" : "M12 20V4m-7 7 7-7 7 7");
}
async function request(action, id, messages) {
  const response = await fetch("./" + action, {
    method: "POST",
    body: JSON.stringify({ id, messages }),
    keepalive: action === "stop",
  });
  const result = await response.json();
  if (!response.ok || result.error)
    throw new Error(result.error || "Please reopen Playground.");
  return result;
}
// Check the frozen workspace version without loading submitted code.
request("info")
  .then(({ legacy }) => {
    $("legacy").hidden = !legacy;
  })
  .catch((e) => {
    $("error").textContent = e.message;
  });
function stop() {
  const id = active;
  if (id) {
    active = null;
    request("stop", id).catch(() => {});
  }
}
async function run() {
  if (stopping) return;
  if (active) {
    stopping = true;
    send.disabled = true;
    stop();
    return;
  }
  const text = input.value.trim();
  if (!text) return;
  $("error").textContent = "";
  feed.hidden = false;
  $("welcome").hidden = true;
  feed.querySelector(".meta button")?.remove();
  node("article", feed, text, "user");
  historyRows.push({ role: "user", content: text });
  const article = node("article", feed),
    message = node("div", article, "", "wait");
  const id = (active = Array.from(
    crypto.getRandomValues(new Uint8Array(16)),
    (b) => b.toString(16).padStart(2, "0"),
  ).join(""));
  input.value = "";
  refresh();
  input.focus();
  main.scrollTop = main.scrollHeight;
  let reply = "",
    first,
    stats;
  try {
    await request("start", id, historyRows);
    if (active !== id) await request("stop", id);
    while (active === id) {
      const r = await request("poll", id);
      if (active !== id) break;
      if (r.text && r.text !== reply) {
        const pinned =
          main.scrollHeight - main.clientHeight - main.scrollTop < 80;
        reply = r.text;
        first = r.first;
        message.textContent = reply;
        if (pinned) main.scrollTop = main.scrollHeight;
      }
      if (r.done) {
        stats = r.stats;
        break;
      }
      await new Promise((resolve) => setTimeout(resolve, 110));
    }
  } catch (e) {
    if (active === id) {
      $("error").textContent = e.message;
      request("stop", id).catch(() => {});
    }
  }
  if (!article.isConnected) return;
  const cancelled = active !== id;
  active = null;
  stopping = false;
  message.className = "";
  if (reply) {
    markdown(message, reply);
    historyRows.push({ role: "assistant", content: reply });
  } else historyRows.pop();
  const meta = node(
    "div",
    article,
    cancelled ? "Stopped" : reply ? "First chunk " + first + " ms" : "",
    "meta",
  );
  if (stats && !cancelled) {
    node(
      "span",
      meta,
      `${stats.tokens_per_second} tok/s · ${stats.parameters.toLocaleString()} params · ${stats.context.toLocaleString()} context`,
    ).title =
      "Tokens per second includes the stop token and excludes model loading.";
  }
  node("button", meta, "↻  Regenerate").onclick = () => {
    if (reply) historyRows.splice(-2);
    article.previousElementSibling.remove();
    article.remove();
    const draft = input.value;
    input.value = text;
    run();
    input.value = draft;
    refresh();
  };
  refresh();
}
$("reset").onclick = () => {
  stop();
  stopping = false;
  historyRows = [];
  feed.replaceChildren();
  feed.hidden = true;
  $("welcome").hidden = false;
  $("error").textContent = "";
  input.value = "";
  refresh();
  input.focus();
};
window.addEventListener("pagehide", stop);
send.onclick = run;
input.oninput = refresh;
input.onkeydown = (e) => {
  if (!e.isComposing && e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    if (!active) run();
  }
};
