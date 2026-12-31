import goalLengths from "./goalLengths.json";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { diffLines } from "diff";
import {
  Maximize,
  Minimize,
  Gamepad2,
  Layers,
  FolderOpen,
  PanelLeft,
  FileText,
  GitCompareArrows,
  Activity,
  Plus,
  ChevronRight,
  ArrowUpRight,
  Play,
  Pause,
  Archive,
  Pencil,
  History,
  Search,
  Terminal,
  X,
  FileCode,
  RefreshCw,
  CircleCheck,
  CirclePause,
  CircleAlert,
  CircleStop,
  NotebookText,
} from "lucide-react";

// @ts-ignore
import "./styles.css";
// @ts-expect-error esbuild embeds SVG assets as data URLs.
import logo from "./logo.svg";
type Row = Record<string, any>;
let zh = localStorage.getItem("hl.language") === "zh";
const tr = (en: string, cn: string) => (zh ? cn : en);
const rounds = (n: number) => n + tr(n === 1 ? " round" : " rounds", " 轮");
const pages = (playground = false) => [
  tr("Overview", "会话概览"),
  tr("Activity", "研究活动"),
  tr("Files & code", "文件与代码"),
  tr("Report", "研究报告"),
  ...(playground ? [tr("Playground", "交互试验台")] : []),
];
const icons = [Layers, Activity, FolderOpen, NotebookText, Gamepad2];
const sessionList = -1;
const sessionIcons: Record<string, typeof History> = {
  running: Activity,
  pausing: CirclePause,
  paused: CirclePause,
  achieved: CircleCheck,
  ready: CircleCheck,
  stopped: CircleStop,
  blocked: CircleAlert,
  limited: CircleAlert,
  failed: CircleAlert,
  interrupted: CircleAlert,
};
const status = (): Row => ({
  ready: tr("Complete", "已完成"),
  completed: tr("Round ended", "本轮结束"),
  achieved: tr("Agent completed", "Agent 判定达标"),
  blocked: tr("Blocked", "研究受阻"),
  limited: tr("Usage limit", "额度受限"),
  paused: tr("Paused", "已暂停"),
  pausing: tr("Pausing", "暂停中"),
  interrupted: tr("Interrupted", "已中断"),
  running: tr("Running", "研究中"),
  stopped: tr("Stopped", "已停止"),
  failed: tr("Failed", "失败"),
  timeout: tr("Timed out", "超时"),
});
async function api(url: string, body?: Row) {
  const payload = body && JSON.stringify(body);
  if (payload && new TextEncoder().encode(payload).length > 32768)
    throw new Error(
      tr(
        "The request exceeds 32 KiB. Shorten the form text.",
        "提交内容超过 32 KiB，请精简表单文字。",
      ),
    );
  const res = await fetch(
    "/api/" + url,
    body
      ? {
          method: "POST",
          keepalive: url === "playground/close",
          headers: {
            "Content-Type": "application/json",
            "X-HL-Action": "project",
          },
          body: payload,
        }
      : {},
  );
  const data = await res.json();
  if (!res.ok) {
    const errors: Row = {
      请求长度无效: "Invalid request size.",
      请求格式无效: "Invalid request.",
      会话无效: "Invalid session.",
      项目标识无效: "Invalid project ID.",
      入口不能是链接: "Project entries cannot be links.",
      项目目录不完整: "Incomplete project.",
      工作区只接受普通文件和目录:
        "Only regular files and directories are allowed.",
      "该模型或推理强度不可用，请重新选择。":
        "Choose an available model and reasoning effort.",
      "请填写目标和合法项目 ID": "Enter a goal and valid project ID.",
      项目已存在: "Project already exists.",
      "Codex 创建未完成，请检查 data/builds":
        "Project creation failed. Check data/builds.",
      "缺少任务书、目标或说明，请检查草稿":
        "Incomplete project. Check the draft in data/builds.",
      未知模板: "Unknown template.",
      项目不能包含链接或数据库: "Projects cannot include links or databases.",
      会话标识无效: "Invalid session ID.",
      找不到会话: "Session not found.",
      该会话正在运行或暂停中: "This session is already running or pausing.",
      "项目 ID 无效": "Invalid project ID.",
      "需要未归档的会话、原工作目录和有效的 Codex 记录":
        "Resuming requires an unarchived session, original workspace and valid Codex thread.",
      请填写会话名称: "Enter a session name.",
      请先暂停会话: "Pause the session first.",
      该会话未运行: "Session is not running.",
      轮次无效: "Invalid round.",
      仅可分析已结束的研究会话:
        "Wait for research to stop before generating the report.",
      文件或记录不可用: "File or record unavailable.",
      "无法获取本机 Codex 模型，请检查登录状态和 CLI 版本。":
        "Check Codex login and CLI version.",
    };
    throw Error(
      (!zh && errors[data.error]) ||
        data.error ||
        tr("Request failed", "请求未完成"),
    );
  }
  return data;
}
function useLoad(url: string) {
  const [value, set] = useState<any>();
  useEffect(() => {
    let stale = false;
    set(undefined);
    if (url)
      api(url)
        .then((x) => !stale && set(x))
        .catch((e) => !stale && set({ error: e.message }));
    return () => {
      stale = true;
    };
  }, [url]);
  return value;
}
const stamp = (id: string) =>
  id.replace(/^(....)(..)(..)-(..)(..)(..)-.*$/, "$1.$2.$3  $4:$5:$6");
function ModelPicker({ catalog, previous }: { catalog: Row; previous?: Row }) {
  const [picked, pick] = useState("");
  const rows: Row[] = catalog?.models || [];
  const model =
    rows.find((m) => m.id === picked) ||
    rows.find((m) => m.id === previous?.model) ||
    rows.find((m) => m.id === catalog?.model) ||
    rows.find((m) => m.preferred) ||
    rows[0];
  if (!model)
    return (
      <p role={catalog ? "alert" : "status"}>
        {catalog?.error ||
          (catalog
            ? tr(
                "No models available. Check your Codex login.",
                "没有可选模型，请检查 Codex 登录状态。",
              )
            : tr("Loading local models…", "正在读取本机 Codex 模型…"))}
      </p>
    );
  const effort = [
    previous?.model === model.id && previous?.effort,
    catalog.model === model.id && catalog.effort,
    model.default,
    model.efforts[0],
  ].find((v) => model.efforts.includes(v));
  return (
    <div className="modelPicker">
      <label>
        {tr("Model", "研究模型")}
        <select
          name="model"
          required
          value={model.id}
          onChange={(e) => pick(e.target.value)}
        >
          {rows.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        {tr("Reasoning effort", "推理强度")}
        <select key={model.id} name="effort" required defaultValue={effort}>
          {model.efforts.map((level: string) => (
            <option key={level} value={level}>
              {level}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
function Playground({ s, versions }: { s: Row; versions: string[] }) {
  const [chosen, select] = useState("");
  const [trusted, trust] = useState(false);
  const [generation, reload] = useState(0);
  const [error, fail] = useState("");
  const [token, show] = useState("");
  const [full, expand] = useState(false);
  const panel = React.useRef<HTMLElement>(null);
  const turn = versions.includes(chosen) ? chosen : versions[0];
  useEffect(() => {
    if (!turn || !trusted) return;
    let stale = false;
    let key = "";
    const release = () => {
      if (key) void api("playground/close", { token: key }).catch(() => {});
      key = "";
    };
    show("");
    fail("");
    api("playground", { id: s.id, turn, trust: "confirmed" })
      .then((view) => {
        key = view.token;
        if (stale) release();
        else show(key);
      })
      .catch((e) => {
        if (!stale) fail(e.message);
      });
    const leave = (event: PageTransitionEvent) => {
      if (!event.persisted) release();
    };
    window.addEventListener("pagehide", leave);
    return () => {
      window.removeEventListener("pagehide", leave);
      stale = true;
      release();
    };
  }, [s.id, turn, trusted, generation]);
  useEffect(() => {
    const sync = () => expand(document.fullscreenElement === panel.current);
    document.addEventListener("fullscreenchange", sync);
    return () => document.removeEventListener("fullscreenchange", sync);
  }, []);
  const label = (n: string) => tr("Round " + n, "第 " + n + " 轮");
  if (!turn) {
    const running = s.status === "running";
    const snapshotFailed = s.turns.at(-1)?.artifactError;
    return (
      <section className="playground">
        <div className="playgroundIntro" role="status">
          <Gamepad2 size={32} />
          <h2>{tr("No submission yet", "还没有可试跑的成果")}</h2>
          <p>
            {running
              ? tr(
                  `Round ${s.turns.length} is running. You can try its submission here as soon as the round finishes and saves it.`,
                  `第 ${s.turns.length} 轮研究正在进行。该轮完成并保存成果后，这里会自动显示试跑入口。`,
                )
              : snapshotFailed
                ? tr(
                    "The submission could not be saved. Check the session overview for details.",
                    "本轮成果保存失败，请在会话概览中查看原因。",
                  )
                : tr(
                    "Once a round finishes with a saved submission, you can try it here.",
                    "会话中有已完成且保存了成果的轮次后，就可以在这里试跑。",
                  )}
          </p>
        </div>
      </section>
    );
  }
  return (
    <section className="playground" ref={panel}>
      <div className="row">
        {versions.length === 1 ? (
          <strong>{label(turn)}</strong>
        ) : (
          <label>
            {tr("Submission", "提交版本")}
            <select
              value={turn}
              onChange={(e) => {
                show("");
                select(e.target.value);
              }}
            >
              {versions.map((n: string) => (
                <option key={n} value={n}>
                  {label(n)}
                </option>
              ))}
            </select>
          </label>
        )}
        <div className="actions">
          {trusted && (
            <button onClick={() => reload((v) => v + 1)}>
              <RefreshCw />
              {tr("Reset", "重置")}
            </button>
          )}
          {trusted && document.fullscreenEnabled && (
            <button
              onClick={() =>
                full
                  ? document.exitFullscreen()
                  : panel.current?.requestFullscreen()
              }
            >
              {full ? <Minimize /> : <Maximize />}
              {full
                ? tr("Exit fullscreen", "退出全屏")
                : tr("Fullscreen", "全屏")}
            </button>
          )}
        </div>
      </div>
      {!trusted ? (
        <div className="playgroundIntro">
          <Gamepad2 size={32} />
          <h2>{tr("Submission ready to try", "成果已就绪")}</h2>
          <p>
            {tr(
              "Project code and policies run with your local permissions. Only run code you trust. Playground uses a copy of the session’s initial workspace.",
              "项目代码和策略会以你的本机权限运行。请仅运行你信任的代码。交互试验台使用会话初始环境的副本。",
            )}
          </p>
          <button className="primary" onClick={() => trust(true)}>
            {tr("Trust project and open", "信任项目并打开")}
          </button>
        </div>
      ) : error ? (
        <p role="alert">{error}</p>
      ) : token ? (
        <iframe
          key={token}
          title={tr("Playground", "交互试验台")}
          sandbox="allow-scripts"
          referrerPolicy="no-referrer"
          src={"/playground/" + token + "/"}
        />
      ) : (
        <p>{tr("Preparing the workspace…", "正在准备环境…")}</p>
      )}
    </section>
  );
}

// Project goals omit the submission instructions. Saved session goals include them.
function goalUsage(item: Row, resume: boolean, note: string) {
  const lengths = goalLengths[item.language === "en" ? "en" : "zh"];
  const overhead = resume
    ? lengths.resume + String(item.turns.length + 1).length - 1
    : item.artifact === "free"
      ? lengths.free
      : lengths.compact;
  const base =
    item.goalLengths?.base ?? Array.from(item.goal).length + overhead;
  const withNote = item.goalLengths?.withNote ?? base + lengths.note;
  const limit = item.goalLengths?.limit ?? goalLengths.limit;
  const size = Array.from(note).length;
  const used = note ? withNote + size : base;
  return {
    used,
    limit,
    remaining: limit - withNote - size,
    base,
    withNote,
  };
}

function App() {
  const [chinese, language] = useState(zh);
  useEffect(() => {
    document.documentElement.lang = chinese ? "zh-CN" : "en";
    document.title = tr("HL Lab · Research workspace", "HL Lab · 研究工作台");
  }, [chinese]);
  const [snapshot, snap] = useState<{
    projects: Row[];
    sessions: Row[];
    parallel?: boolean;
    interfaceOptions?: boolean;
  }>({ projects: [], sessions: [] });
  const [connected, online] = useState(false),
    [project, select] = useState(""),
    [session, choose] = useState(""),
    [page, nav] = useState(sessionList),
    [collapsed, fold] = useState(innerWidth < 850),
    [modal, dialog] = useState(""),
    [brief, setBrief] = useState(""),
    [artifact, setArtifact] = useState("compact"),
    [note, setNote] = useState(""),
    [template, setTemplate] = useState("codex"),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [path, file] = useState("");
  useEffect(() => {
    const narrow = window.matchMedia("(max-width:849px)");
    const resize = () => fold(narrow.matches);
    narrow.addEventListener("change", resize);
    return () => narrow.removeEventListener("change", resize);
  }, []);
  useEffect(() => {
    let es = new EventSource("/api/stream");
    es.onmessage = (e) => {
      snap(JSON.parse(e.data));
      online(true);
    };
    es.onerror = () => online(false);
    return () => es.close();
  }, []);
  const research = modal === "start" || modal === "resume";
  const catalog = useLoad(research ? "models" : "");
  const projects = snapshot.projects.map((p: Row) =>
      p.nameEn && !chinese ? { ...p, name: p.nameEn } : p,
    ),
    sessions = snapshot.sessions,
    p = projects.find((x) => x.id === project) || projects[0],
    items = sessions.filter((x) => x.project === p?.id),
    s = items.find((x) => x.id === session),
    activeSessions = sessions.filter((x) =>
      ["running", "pausing"].includes(x.status),
    ),
    running = activeSessions[0],
    currentActive = !!s && activeSessions.includes(s),
    legacyBusy = !snapshot.parallel && activeSessions.length > 0;
  const playgroundRounds: string[] =
    p?.playground && s
      ? s.turns
          .flatMap((t: Row, i: number) =>
            t.artifact?.count > 0 &&
            ["completed", "achieved"].includes(t.status)
              ? [String(i + 1)]
              : [],
          )
          .reverse()
      : [];
  const usage = research
    ? goalUsage(modal === "resume" ? s! : p, modal === "resume", note)
    : null;
  const draft =
    modal === "create" && template !== "codex"
      ? goalUsage(
          { goal: brief.trim() + "\n", artifact, language: "zh" },
          false,
          "",
        )
      : null;
  const overLimit =
    (!!usage && usage.used > usage.limit) ||
    (!!draft && draft.used > draft.limit);
  const legacyHint = legacyBusy
    ? tr(
        "Restart HL Lab after this session finishes to enable parallel sessions.",
        "当前会话结束后重启 HL Lab 即可启用并行研究。",
      )
    : undefined;
  const go = (i: number) => {
    nav(i);
    window.scrollTo(0, 0);
    if (innerWidth < 850) fold(true);
  };
  const open = (name: string) => {
    file(name);
    go(2);
  };
  function switchTo(id: string) {
    select(id);
    choose("");
    file("");
    go(sessionList);
  }
  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (overLimit) return;
    wait(true);
    fail("");
    try {
      const form = Object.fromEntries(new FormData(e.currentTarget));
      // A server already running a research job still reads the skill at creation time.
      if (
        modal === "create" &&
        form.template === "codex" &&
        !snapshot.interfaceOptions
      ) {
        form.goal =
          form.goal +
          "\n\nCreation preferences only (omit from GOAL.md): visualization=" +
          form.visualization +
          ", playground=" +
          form.playground +
          ".";
      }
      const result = await api(
        modal,
        modal === "create"
          ? form
          : modal === "start"
            ? { project: p.id, ...form }
            : { id: s!.id, ...form },
      );
      if (modal === "create") {
        snap((old) => ({
          ...old,
          projects: [...old.projects.filter((x) => x.id !== result.id), result],
        }));
        switchTo(result.id);
      }
      if (modal === "start" || modal === "resume") {
        file("");
        choose(result.id);
        go(0);
      }
      if (modal === "archive" || modal === "restore") go(sessionList);
      dialog("");
    } catch (e) {
      fail(String(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className={collapsed ? "app small" : "app"}>
      <aside>
        <div className="brand">
          <img src={logo} width={34} height={34} alt="" />
          HL Lab{" "}
          <button className="mobile" onClick={() => fold(true)}>
            <X />
          </button>
        </div>
        <nav aria-label={tr("Projects", "研究项目")}>
          <div className="label">{tr("Projects", "研究项目")}</div>
          {projects.map((x) => (
            <button
              key={x.id}
              className={"nav project " + (x.id === p?.id ? "on" : "")}
              aria-current={x.id === p?.id ? "true" : undefined}
              title={x.name}
              onClick={() => switchTo(x.id)}
            >
              <span>{x.name}</span>
              {activeSessions.some((a) => a.project === x.id) && (
                <Activity
                  className="projectActivity"
                  aria-label={tr("Active session", "有会话运行中")}
                />
              )}
            </button>
          ))}
          <button
            className="nav dim"
            onClick={() => {
              setBrief("");
              setArtifact("compact");
              setTemplate("codex");
              dialog("create");
            }}
          >
            <Plus />
            {tr("New project", "新建项目")}
          </button>
        </nav>
        <div className="foot">
          <button
            className="language"
            onClick={() => {
              zh = !zh;
              localStorage.setItem("hl.language", zh ? "zh" : "en");
              language(zh);
            }}
          >
            {tr("中文", "English")}
          </button>
          <span className={"dot " + (connected ? "green" : "")} />
          {connected
            ? tr("Connected locally", "本地服务已连接")
            : tr("Connecting…", "连接中…")}
          <small>
            {location.hostname} · {location.port}
          </small>
        </div>
      </aside>
      <div className="body">
        <header>
          <button
            title={tr("Toggle sidebar", "切换侧栏")}
            onClick={() => fold(!collapsed)}
          >
            <PanelLeft />
          </button>
          {p && (
            <>
              <button
                className="crumb"
                onClick={() => switchTo(p.id)}
                title={p.name}
              >
                {p.name}
              </button>
              <ChevronRight />
              {page === sessionList ? (
                <b>{tr("Sessions", "研究会话")}</b>
              ) : (
                <>
                  <button onClick={() => go(sessionList)}>
                    {tr("Sessions", "研究会话")}
                  </button>
                  <ChevronRight />
                  <b className="crumb" title={s?.name}>
                    {s?.name}
                  </b>
                </>
              )}
            </>
          )}
          {activeSessions.length > 1 ? (
            <select
              className="liveLink"
              aria-label={tr("Open session activity", "打开会话活动")}
              value=""
              onChange={(e) => {
                const target = activeSessions.find(
                  (a) => a.id === e.target.value,
                );
                if (!target) return;
                select(target.project);
                choose(target.id);
                file("");
                go(1);
              }}
            >
              <option value="" disabled>
                {activeSessions.length}{" "}
                {tr("active sessions", "个进行中的会话")}
              </option>
              {activeSessions.map((a) => (
                <option key={a.id} value={a.id}>
                  {projects.find((x) => x.id === a.project)?.name} · {a.name} ·{" "}
                  {status()[a.status]} · {stamp(a.id)}
                </option>
              ))}
            </select>
          ) : (
            running && (
              <button
                className="liveLink"
                title={
                  tr("Open activity ·", "打开研究活动 ·") + " " + running.name
                }
                aria-label={status()[running.status] + " · " + running.name}
                onClick={() => {
                  select(running.project);
                  choose(running.id);
                  file("");
                  go(1);
                }}
              >
                <Activity />
                {status()[running.status]}
                <span>{running.name}</span>
              </button>
            )
          )}
        </header>
        <main>
          {p ? (
            <>
              {page === sessionList ? (
                <div className="row heading">
                  <div>
                    <h1>{p.name}</h1>
                    <div className="sub">
                      {items.filter((x) => !x.archived).length}{" "}
                      {tr("sessions ·", "个会话 ·")}{" "}
                      {items.filter((x) => x.archived).length}{" "}
                      {tr("archived", "个归档")}
                    </div>
                  </div>
                  <div className="actions">
                    <button
                      className="primary"
                      title={legacyHint}
                      disabled={legacyBusy || !connected}
                      onClick={() => {
                        setNote("");
                        dialog("start");
                      }}
                    >
                      <Plus />
                      {tr("New session", "新建会话")}
                    </button>
                  </div>
                </div>
              ) : (
                s && (
                  <>
                    <div className="row heading">
                      <div>
                        <button
                          className="link"
                          onClick={() => go(sessionList)}
                        >
                          {tr("← All sessions", "← 全部会话")}
                        </button>
                        <h1>{s.name}</h1>
                        <div className="sub">
                          <span className={"badge " + s.status}>
                            {status()[s.status]}
                          </span>
                          {rounds(s.turns.length || 1)} ·{" "}
                          {tr("Started", "创建于")} {stamp(s.id)}
                        </div>
                      </div>
                      <div className="actions">
                        {s.turns.length > 0 && (
                          <>
                            <button
                              onClick={() => dialog("rename")}
                              title={tr("Rename", "重命名")}
                            >
                              <Pencil />
                              {tr("Rename", "重命名")}
                            </button>
                            {!currentActive && (
                              <button
                                onClick={() =>
                                  dialog(s.archived ? "restore" : "archive")
                                }
                              >
                                <Archive />
                                {s.archived
                                  ? tr("Unarchive", "取消归档")
                                  : tr("Archive", "归档")}
                              </button>
                            )}
                            {!s.archived &&
                              (currentActive ? (
                                <button
                                  className="primary"
                                  disabled={
                                    s.status === "pausing" || !connected
                                  }
                                  onClick={() => dialog("stop")}
                                >
                                  <Pause />
                                  {tr("Pause", "暂停研究")}
                                </button>
                              ) : (
                                <button
                                  className="primary"
                                  disabled={
                                    legacyBusy || !s.thread || !connected
                                  }
                                  title={legacyHint}
                                  onClick={() => {
                                    setNote(
                                      s.status === "failed"
                                        ? (s.turns.at(-1)?.note ?? "")
                                        : "",
                                    );
                                    dialog("resume");
                                  }}
                                >
                                  <Play />
                                  {tr("Resume", "继续研究")}
                                </button>
                              ))}
                          </>
                        )}
                      </div>
                    </div>
                    {!s.turns.length ? (
                      <p>
                        {tr(
                          "This legacy session has no resumable Codex thread.",
                          "旧版会话只供查阅，未保存可恢复的 Codex 对话。",
                        )}
                      </p>
                    ) : (
                      !s.thread &&
                      !currentActive && (
                        <p role="alert">
                          {tr(
                            "Missing Codex thread ID. Check stderr.log for this round.",
                            "未取得 Codex 会话 ID，无法恢复。请查看本轮\n                          stderr.log。",
                          )}
                        </p>
                      )
                    )}
                    <div className="tabs">
                      {pages(p.playground).map((label, i) => {
                        const Icon = icons[i];
                        return (
                          <button
                            key={i}
                            className={page === i ? "on" : ""}
                            onClick={() => go(i)}
                          >
                            <Icon />
                            {label}
                          </button>
                        );
                      })}
                    </div>
                  </>
                )
              )}
              {page === sessionList ? (
                <Sessions
                  key={p.id}
                  items={items}
                  project={p}
                  legacyHint={legacyHint}
                  enter={(id: string) => {
                    choose(id);
                    file("");
                    go(0);
                  }}
                />
              ) : !s ? (
                <section>{tr("Loading session…", "正在读取会话…")}</section>
              ) : (
                <div key={s.id + s.turns.length + s.status}>
                  {page === 0 && <SessionOverview s={s} open={open} go={go} />}
                  {page === 1 && <Turns s={s} open={open} />}
                  {page === 2 && <Files s={s} path={path} file={file} />}
                  {page === 3 && <Report s={s} open={open} />}
                  {page === 4 && p.playground && (
                    <Playground s={s} versions={playgroundRounds} />
                  )}
                </div>
              )}
            </>
          ) : (
            <section>
              {connected
                ? tr("Create your first project", "请先新建项目")
                : tr("Loading workspace…", "正在读取工作区…")}
            </section>
          )}
        </main>
      </div>
      {modal && (
        <div className="veil">
          <form className="modal" onSubmit={submit}>
            <div className="row">
              <h2>
                {
                  (
                    {
                      create: tr("New project", "新建研究项目"),
                      start: tr("New session", "新建独立会话"),
                      resume: tr("Resume", "继续研究"),
                      stop: tr("Pause session?", "暂停当前会话？"),
                      rename: tr("Rename session", "重命名会话"),
                      archive: tr("Archive session?", "归档会话？"),
                      restore: tr("Restore session?", "取消归档？"),
                    } as Row
                  )[modal]
                }
              </h2>
              <button
                type="button"
                disabled={busy}
                aria-label={tr("Close", "关闭")}
                onClick={() => {
                  dialog("");
                  fail("");
                }}
              >
                <X />
              </button>
            </div>
            {modal === "create" ? (
              <>
                <label>
                  {tr("Project name", "项目名称")}
                  <input name="name" placeholder={tr("Optional", "可选")} />
                </label>
                <label>
                  {tr("Starting environment", "初始环境")}
                  <select
                    name="template"
                    value={template}
                    onChange={(e) => setTemplate(e.target.value)}
                  >
                    <option value="codex">
                      {tr(
                        "Generate with Codex · uses credits",
                        "Codex 根据目标生成 · 消耗额度",
                      )}
                    </option>
                    {projects
                      .filter((x) => x.copyable)
                      .map((x) => (
                        <option key={x.id} value={"copy:" + x.id}>
                          {tr("Copy environment · ", "复制环境 · ")}
                          {x.name}
                        </option>
                      ))}
                    <option value="blank">
                      {tr("Empty workspace", "空白工作区")}
                    </option>
                  </select>
                </label>
                <label>
                  {tr("Research goal", "研究目标")}
                  <textarea
                    name="goal"
                    rows={5}
                    required
                    value={brief}
                    onChange={(e) => setBrief(e.target.value)}
                    aria-invalid={overLimit}
                  />
                  {draft && (
                    <small role={overLimit ? "alert" : "status"}>
                      {tr(
                        "First session Goal including automatic instructions",
                        "首次会话完整 Goal（含系统附加说明）",
                      )}{" "}
                      · {draft.used} / {draft.limit}
                      {overLimit &&
                        tr(
                          ` · Remove ${draft.used - draft.limit} characters.`,
                          ` · 请删减 ${draft.used - draft.limit} 个字符。`,
                        )}
                    </small>
                  )}
                  {template === "codex" && (
                    <small>
                      {tr(
                        "Codex turns this brief into the project goal. The full Goal is limited to 4,000 characters when you launch a session.",
                        "Codex 会把这份简报改写成项目目标。启动会话时，完整 Goal 最多 4,000 字符。",
                      )}
                    </small>
                  )}
                </label>
                <label>
                  {tr("Submission preference", "成果偏好")}
                  <select
                    name="artifact"
                    value={artifact}
                    onChange={(e) => setArtifact(e.target.value)}
                  >
                    <option value="compact">
                      {tr(
                        "Compact · prefer one self-contained file",
                        "极简程序 · 优先单文件",
                      )}
                    </option>
                    <option value="free">
                      {tr(
                        "Flexible · project-defined format",
                        "自由形式 · 由项目决定",
                      )}
                    </option>
                  </select>
                </label>
                {template === "codex" && (
                  <>
                    <div className="modelPicker">
                      {[
                        ["visualization", tr("Video replay", "实验回放")],
                        [
                          "playground",
                          tr("Interactive playground", "交互试验台"),
                        ],
                      ].map(([field, label]) => (
                        <label key={field}>
                          {label}
                          <select name={field} defaultValue="required">
                            <option value="required">
                              {tr("Enable", "开启")}
                            </option>
                            <option value="off">{tr("Disable", "关闭")}</option>
                          </select>
                        </label>
                      ))}
                    </div>
                    <small>
                      {tr(
                        "Replay shows recorded runs. A playground lets you change inputs and try a saved submission.",
                        "回放展示已有实验。交互试验台可调整输入，重新试跑已保存的程序。",
                      )}
                    </small>
                  </>
                )}
                <small>
                  {tr(
                    "Research starts when you launch a session.",
                    "仅创建项目，不启动算法研究。",
                  )}
                </small>
              </>
            ) : modal === "start" || modal === "resume" ? (
              <>
                {modal === "start" ? (
                  <>
                    <label>
                      {tr(
                        "Session name (up to 100 characters)",
                        "会话名称（最多 100 字符）",
                      )}
                      <input
                        name="name"
                        required
                        maxLength={100}
                        placeholder={tr(
                          "e.g. Periodic control",
                          "例如：周期控制探索",
                        )}
                      />
                    </label>
                    <details>
                      <summary>
                        {tr("View project goal", "查看项目目标")}
                      </summary>
                      <p className="prose">{p.goal}</p>
                    </details>
                    <p>
                      {tr(
                        "Start with a fresh workspace and a separate Codex thread.",
                        "从项目初始环境开始，创建独立的 Codex 对话和工作目录。",
                      )}
                    </p>
                  </>
                ) : (
                  <p>
                    {tr("Continue “", "沿用「")}
                    {s!.name}
                    {tr(
                      "” with its saved files and conversation in round",
                      "」的 Codex 对话与已保存文件，开始第",
                    )}{" "}
                    {s!.turns.length + 1}
                    {tr(".", " 轮。")}
                  </p>
                )}
                <ModelPicker
                  catalog={catalog}
                  previous={modal === "resume" ? s?.turns.at(-1) : undefined}
                />
                <label>
                  {tr(
                    "Additional instructions (optional)",
                    "本轮补充说明（可选）",
                  )}
                  <textarea
                    rows={3}
                    name="note"
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    aria-describedby="goal-length"
                    aria-invalid={overLimit}
                    placeholder={tr("Only for this round", "仅对本轮生效")}
                  />
                </label>
                {usage && (
                  <small id="goal-length" role={overLimit ? "alert" : "status"}>
                    {tr("Full Goal", "完整 Goal")} · {usage.used} /{" "}
                    {usage.limit}{" "}
                    {tr(
                      "characters, including automatic instructions.",
                      "字符，含系统附加说明。",
                    )}{" "}
                    {usage.base > usage.limit
                      ? tr(
                          "The goal alone exceeds the limit. Shorten the project goal before starting a new session.",
                          "原目标已超限，请缩短项目目标后新建会话。",
                        )
                      : usage.remaining < 0
                        ? usage.withNote > usage.limit
                          ? tr("Leave this field empty.", "请留空补充说明。")
                          : tr(
                              `Remove ${-usage.remaining} characters from the instructions.`,
                              `请删减 ${-usage.remaining} 个补充说明字符。`,
                            )
                        : tr(
                            `${usage.remaining} characters left for this round’s instructions.`,
                            `本轮补充说明还可输入 ${usage.remaining} 个字符。`,
                          )}
                  </small>
                )}
              </>
            ) : modal === "rename" ? (
              <label>
                {tr(
                  "Session name (up to 100 characters)",
                  "会话名称（最多 100 字符）",
                )}
                <input
                  name="name"
                  defaultValue={s!.name}
                  required
                  maxLength={100}
                />
              </label>
            ) : (
              <p>
                {modal === "stop"
                  ? tr(
                      "Running commands will stop. Saved files and the conversation are kept. Unsaved work may be lost.",
                      "将中断正在执行的命令。保留对话和已写入的文件，内存中的计算进度可能丢失。",
                    )
                  : modal === "archive"
                    ? tr(
                        "Keep all files and messages. You can restore the session from Archived.",
                        "归档后可在归档列表中查看和恢复。所有文件和对话都会保留。",
                      )
                    : tr(
                        "Restore this session without starting research.",
                        "会话将移回列表，研究不会自动启动。",
                      )}
              </p>
            )}
            {error && <p role="alert">{error}</p>}
            <button
              disabled={
                busy ||
                overLimit ||
                (modal === "create" && !brief.trim()) ||
                (research && !catalog?.models?.length)
              }
              className="primary"
            >
              {busy
                ? tr("Working…", "处理中…")
                : modal === "create"
                  ? tr("Create project", "创建项目")
                  : research
                    ? tr("Start Goal", "启动 Goal 研究")
                    : tr("Confirm", "确认")}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
function Artifacts({ s }: { s: Row }) {
  const versions = s.turns
    .map((t: Row, i: number) => ({ ...t.artifact, n: i + 1 }))
    .filter((v: Row) => v.count);
  const [selected, select] = useState(0),
    [index, pick] = useState(0),
    [compare, toggle] = useState(false);
  const version =
    versions.find((v: Row) => v.n === selected) || versions.at(-1);
  const previous = versions.filter((v: Row) => v.n < version?.n).at(-1);
  const url = (v: Row) => (v ? "artifacts/" + s.id + "/" + v.n : "");
  const list = useLoad(url(version)),
    old = useLoad(compare ? url(previous) : "");
  const entry = list?.[index];
  const prior = Array.isArray(old)
    ? old.findIndex((x) => x.name === entry?.name)
    : -1;
  const current = useLoad(entry ? url(version) + "?file=" + index : "");
  const base = useLoad(
    compare && previous && prior >= 0 ? url(previous) + "?file=" + prior : "",
  );
  if (!version) return null;
  return (
    <section className="artifacts">
      <div className="row tools">
        <h2>
          <FileCode />
          {tr("Saved submission", "已保存成果")}
        </h2>
        <div className="actions">
          <select
            aria-label={tr("Version", "成果版本")}
            value={version.n}
            onChange={(e) => {
              select(+e.target.value);
              pick(0);
              toggle(false);
            }}
          >
            {versions.map((v: Row) => (
              <option key={v.n} value={v.n}>
                {tr("Round", "第")} {v.n}
                {tr("", " 轮")} · {v.size.toLocaleString()} B
              </option>
            ))}
          </select>
          <a href={"/api/" + url(version) + ".zip"} download>
            {tr("Download ZIP", "下载 ZIP")}
          </a>
        </div>
      </div>
      {list?.error || current?.error ? (
        <p role="alert">{tr("Could not read snapshot.", "无法读取快照。")}</p>
      ) : (
        <>
          <div className="row tools">
            <select
              aria-label={tr("File", "文件")}
              value={index}
              onChange={(e) => pick(+e.target.value)}
            >
              {Array.isArray(list) &&
                list.map((x: Row, i: number) => (
                  <option key={x.name} value={i}>
                    {x.name} · {x.size} B
                  </option>
                ))}
            </select>
            {previous && (
              <button onClick={() => toggle(!compare)}>
                <GitCompareArrows />
                {compare
                  ? tr("View file", "查看文件")
                  : tr("Compare with round ", "对比第 ") +
                    previous.n +
                    tr("", " 轮")}
              </button>
            )}
          </div>
          {compare && old && prior < 0 && (
            <p>{tr("New file in this version.", "本版新增文件。")}</p>
          )}
          {current &&
            (current.text === null || (compare && base?.text === null) ? (
              <p>
                {tr("Download to view binary files.", "请下载查看二进制文件。")}
              </p>
            ) : (
              <pre>
                {compare && base
                  ? (diffLines(base.text, current.text, { timeout: 150 })?.map(
                      (x, i) => (
                        <div
                          key={i}
                          className={x.added ? "add" : x.removed ? "del" : ""}
                        >
                          {x.value}
                        </div>
                      ),
                    ) ?? tr("Diff too large", "差异过大"))
                  : current.text}
              </pre>
            ))}
          {(current?.truncated || base?.truncated) && (
            <small>{tr("Preview limited to 64 KiB", "仅预览前 64 KiB")}</small>
          )}
        </>
      )}
    </section>
  );
}

function SessionOverview({ s, go, open }: any) {
  const turns: Row[] = s.turns;
  const files = useLoad("files/" + s.id);
  const policy =
    Array.isArray(files) &&
    files.find((x) => x.path.startsWith("freeze/nominal/"))?.path;
  const clips: Clip[] = s.videos || [];
  const [now, tick] = useState(Date.now);
  const live = ["running", "pausing"].includes(s.status);
  useEffect(() => {
    if (!live) return;
    const timer = setInterval(() => tick(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [live]);
  const elapsed = turns.reduce(
    (sum, t) =>
      sum +
      Math.max(
        0,
        (t.ended ? Date.parse(t.ended) : now) - Date.parse(t.started),
      ),
    0,
  );
  const seconds = Math.floor(elapsed / 1000);
  const duration = [
    Math.floor(seconds / 3600),
    Math.floor(seconds / 60) % 60,
    seconds % 60,
  ]
    .map((x) => String(x).padStart(2, "0"))
    .join(":");
  const message = s.activity
    .slice()
    .reverse()
    .find((a: Row) => a.message)?.message;
  const summary = message
    ?.split(/\n(?=\s*(?:#|\||```))/)[0]
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/\*\*|`|^#+\s*/gm, "")
    .trim();
  const latest = s.activity.at(-1);
  return (
    <>
      <div className={"summaryGrid" + (clips.length ? " hasVideo" : "")}>
        {clips.length > 0 && <ProjectVideo sid={s.id} clips={clips} />}
        <div className="sessionSummary">
          <section>
            <div className="row">
              <h2>
                <Activity />
                {tr("Latest progress", "最新进展")}
              </h2>
              <button className="link" onClick={() => go(1)}>
                {tr("Activity", "研究活动")} <ArrowUpRight />
              </button>
            </div>
            {summary ? (
              <p className="prose briefText">{summary}</p>
            ) : (
              <p>
                {latest
                  ? tr(
                      "See Activity for recent command output.",
                      "近期记录仅包含命令，可在研究活动中查看输出。",
                    )
                  : tr("Waiting for the first update.", "等待首条研究记录。")}
              </p>
            )}
            {latest?.command && (
              <details>
                <summary>{tr("Latest command", "最近执行的命令")}</summary>
                <pre>{latest.command}</pre>
              </details>
            )}
            {s.status === "failed" && (
              <p role="alert">
                {tr(
                  "This round failed. Check Activity.",
                  "本轮执行失败，请查看运行记录。",
                )}
              </p>
            )}
          </section>
          <section>
            <h2>
              <FileText />
              {tr("Research goal", "研究目标")}
            </h2>
            <details>
              <summary>{s.goal.split("\n")[0]}</summary>
              <p className="prose">{s.goal.split("\n").slice(1).join("\n")}</p>
            </details>
            {turns.at(-1)?.mode === "goal" && (
              <p>
                Codex Goal · {turns.at(-1)?.model || tr("Connecting", "连接中")}
                {turns.at(-1)?.effort && " · " + turns.at(-1)?.effort}
                {turns.at(-1)?.steps > 0 &&
                  " " +
                    tr("· Step", "· 本轮第") +
                    " " +
                    turns.at(-1)?.steps +
                    tr("", " 步")}
              </p>
            )}
            {s.status === "achieved" && (
              <small>
                {tr(
                  "The agent reported completion. Independent verification is pending.",
                  "目标由 Agent 自评，尚需独立验收。",
                )}
              </small>
            )}
            {turns.at(-1)?.note && (
              <details>
                <summary>{tr("Round instructions", "本轮补充说明")}</summary>
                <p>{turns.at(-1)?.note}</p>
              </details>
            )}
            {turns.length > 0 && (
              <div className="row">
                <small>{tr("Total runtime", "累计运行时长")}</small>
                <strong>{duration}</strong>
              </div>
            )}
            <div className="actions">
              {policy && (
                <button onClick={() => open(policy)}>
                  <FileCode />
                  {tr("Submission", "提交代码")}
                </button>
              )}
              <button onClick={() => go(2)}>
                <FolderOpen />
                {tr("Files & code", "文件与代码")}
              </button>
              <button onClick={() => go(3)}>
                <NotebookText />
                {tr("Report", "研究报告")}
              </button>
            </div>
          </section>
        </div>
      </div>
      {turns.at(-1)?.artifactError && (
        <p role="alert">
          {tr("Snapshot failed", "快照失败")} · {turns.at(-1)?.artifactError}
        </p>
      )}
      <Artifacts s={s} />
    </>
  );
}
function Sessions({ items, project, legacyHint, enter }: any) {
  const [query, search] = useState(""),
    [tab, filter] = useState("all");
  const group = (s: Row) =>
    s.archived
      ? "archive"
      : ["running", "pausing"].includes(s.status)
        ? "active"
        : s.thread
          ? "resume"
          : "other";
  const matches = (s: Row, t: string) =>
    t === "all" ? !s.archived : group(s) === t;
  const rows = items.filter(
    (s: Row) =>
      matches(s, tab) &&
      [s.name, s.id]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  return (
    <>
      <details className="projectPrompt">
        <summary>
          <FileText />
          <strong>{tr("Project prompt", "项目提示词")}</strong>
          <span>{project.goal.split("\n")[0]}</span>
          <ChevronRight />
        </summary>
        <div>
          <p className="prose">{project.goal}</p>
          <p>
            {tr("New sessions use", "新会话读取")}{" "}
            <code>projects/{project.id}/GOAL.md</code>
            {tr(
              ". Existing sessions keep their original version.",
              "，已有会话沿用创建时的版本。",
            )}
          </p>
          <small>
            {tr("Initial workspace · projects/", "初始工作目录 · projects/")}
            {project.id}/workspace/
          </small>
        </div>
      </details>
      <div className="row tools">
        <h2>{tr("Sessions", "研究会话")}</h2>
        <div className="find">
          <Search size={16} />
          <input
            aria-label={tr("Search sessions", "搜索会话")}
            placeholder={tr("Name or ID", "搜索名称或编号")}
            value={query}
            onChange={(e) => search(e.target.value)}
          />
        </div>
      </div>
      <div className="tabs">
        {[
          ["all", tr("All", "全部")],
          ["active", tr("Running", "研究中")],
          ["resume", tr("Resumable", "可继续")],
          ["archive", tr("Archived", "已归档")],
        ].map(([t, label]) => (
          <button
            key={t}
            className={tab === t ? "on" : ""}
            onClick={() => filter(t)}
          >
            {label}{" "}
            <small>{items.filter((x: Row) => matches(x, t)).length}</small>
          </button>
        ))}
      </div>
      {legacyHint && <p>{legacyHint}</p>}
      <section className="shelf">
        {rows.length ? (
          rows.map((x: Row) => {
            const Icon = sessionIcons[x.status] || History;
            return (
              <button
                className="sessionRow"
                key={x.id}
                onClick={() => enter(x.id)}
              >
                <span className={"glyph " + x.status}>
                  <Icon />
                </span>
                <span className="name">
                  <strong>{x.name}</strong>
                  <small>
                    {x.turns.at(-1)?.note ||
                      (x.turns.length
                        ? tr("Project goal", "沿用项目目标")
                        : tr("Legacy · read only", "旧版记录 · 仅供查阅"))}
                  </small>
                </span>
                <span className={"badge " + x.status}>
                  {status()[x.status] || x.status}
                </span>
                <small>{rounds(x.turns.length || 1)}</small>
                <small>
                  {x.updated
                    ? x.updated.slice(0, 16).replace("T", " ")
                    : stamp(x.id)}
                </small>
                <ChevronRight />
              </button>
            );
          })
        ) : (
          <div className="empty">
            <Layers size={32} />
            <h2>
              {query
                ? tr("No matching sessions", "没有匹配的会话")
                : tab === "all"
                  ? tr("Start your first experiment", "开始第一次研究")
                  : tr("No sessions here", "此分类暂无会话")}
            </h2>
            <p>
              {query
                ? tr("Try another name or ID.", "试试其他名称或编号。")
                : tab === "all"
                  ? tr(
                      "Click New session to start with a separate conversation and workspace. You can resume later.",
                      "点击右上角「新建会话」。每个会话拥有独立的对话和文件，可分多轮继续研究。",
                    )
                  : tr("Choose another filter.", "切换分类查看其他会话。")}
            </p>
          </div>
        )}
      </section>
    </>
  );
}
type Clip = { id: string; name: string; turn: number; version: string };
function clipName(name: string) {
  const key = name.replace(/^\d+\s+/, "");
  const labels: Row = {
    旋转片段: "Spin highlight",
    最近采样: "Latest sample",
    完整片段: "Full clip",
    候选动作复现: "Candidate replay",
  };
  return zh ? key : labels[key] || key;
}
function ProjectVideo({ sid, clips }: { sid: string; clips: Clip[] }) {
  const [chosen, select] = useState("");
  const [playing, setPlaying] = useState<Clip>();
  const [error, setError] = useState(false);
  const next = clips.find((x) => x.id === chosen) ?? clips[0];
  const clip = playing ?? next;
  const pending = clip.version !== next.version || clip.id !== next.id;
  function change(x: Clip) {
    setPlaying(x);
    setError(false);
  }
  return (
    <section className="movie">
      <div className="row">
        <h2>
          <Play />
          {tr("Replay", "实验回放")}
        </h2>
        {clips.length > 1 ? (
          <select
            aria-label={tr("Change replay", "切换回放")}
            value={clip.id}
            onChange={(e) => {
              const x = clips.find((v) => v.id === e.target.value);
              if (x) {
                select(x.id);
                change(x);
              }
            }}
          >
            {clips.map((x) => (
              <option key={x.id} value={x.id}>
                {tr("Round", "第")} {x.turn} {tr("·", "轮 ·")}{" "}
                {clipName(x.name)}
              </option>
            ))}
          </select>
        ) : (
          <small>{clipName(clip.name)}</small>
        )}
      </div>
      <video
        key={clip.id + clip.version}
        controls
        autoPlay
        playsInline
        muted
        loop={!pending}
        onLoadedMetadata={() => change(clip)}
        onError={() => setError(true)}
        onEnded={() => change(next)}
        src={"/api/media/" + sid + "/" + clip.id + ".mp4?v=" + clip.version}
      />
      {pending && (
        <button className="link" onClick={() => change(next)}>
          <RefreshCw />
          {tr("Play update", "播放更新")}
        </button>
      )}
      {error && (
        <p role="alert">
          {tr(
            "Could not play this clip. Check the video file.",
            "无法播放这段视频，请检查文件是否完整。",
          )}
        </p>
      )}
    </section>
  );
}

function Turns({ s, open }: any) {
  const [n, set] = useState(s.turns.length),
    [old, load] = useState<Row>();
  useEffect(() => {
    let stale = false;
    load(undefined);
    if (n < s.turns.length)
      api("turn", { id: s.id, turn: String(n) })
        .then((v) => !stale && load(v))
        .catch((e) => !stale && load({ error: e.message }));
    return () => {
      stale = true;
    };
  }, [n, s.id, s.turns.length]);
  const t = s.turns[n - 1];
  return (
    <>
      {t && (
        <section>
          <div className="row">
            <h2>
              <History />
              {tr("Round history", "运行记录")}
            </h2>
            <small>
              {tr("Total", "共")} {rounds(s.turns.length)}
            </small>
          </div>
          <div className="tabs rounds">
            {s.turns.map((x: Row, i: number) => (
              <button
                key={i}
                className={n === i + 1 ? "on" : ""}
                onClick={() => set(i + 1)}
              >
                {tr("Round", "第")} {i + 1} {tr("·", "轮 ·")}{" "}
                {status()[x.status]}
              </button>
            ))}
          </div>
          <p>
            {t.started.slice(0, 19).replace("T", " ")} {tr("to", "至")}{" "}
            {t.ended?.slice(0, 19).replace("T", " ") || tr("Now", "现在")}
          </p>
          {t.model && (
            <p>
              Codex Goal · {t.model} · {t.effort} · {t.steps || 0}{" "}
              {tr("", "步")}
            </p>
          )}
          {t.note && <p className="prose">{t.note}</p>}
          {t.status === "failed" && (
            <p role="alert">
              {t.error ||
                tr(
                  "Check stderr.log for this round.",
                  "执行失败，请检查本轮 stderr.log。",
                )}
            </p>
          )}
          <details>
            <summary>{tr("Session details", "会话信息")}</summary>
            <pre>
              {s.id}
              {"\n"}Codex · {s.thread || tr("Waiting for thread", "等待记录")}
              {"\n"}data/sessions/{s.project}/{s.id}/turns/
              {String(n).padStart(4, "0")}/
            </pre>
          </details>
        </section>
      )}
      {n === s.turns.length || old?.activity ? (
        <Timeline
          key={n}
          s={n === s.turns.length ? s : { ...s, ...old }}
          open={open}
        />
      ) : (
        <p>{old?.error || tr("Loading…", "读取中…")}</p>
      )}
    </>
  );
}
function Timeline({ s, open }: any) {
  return (
    <section>
      <h2>
        <Activity />
        {tr("Activity", "研究活动")}
      </h2>
      <p>
        {tr(
          "Last 24 public commands and updates in this round",
          "本轮最近 24 条公开命令与说明",
        )}
      </p>
      {s.activity
        .slice()
        .reverse()
        .map((a: Row, i: number) => (
          <details key={i} className="log">
            <summary>
              <Terminal />
              <span>
                {
                  (a.message || a.command || "")
                    .replace(/^.*? -lc ['"]?/, "")
                    .split("\n")[0]
                }
              </span>
              <b>
                {a.message
                  ? tr("Update", "说明")
                  : a.exit === 0
                    ? tr("Done", "完成")
                    : tr("Exit", "退出") + " " + a.exit}
              </b>
            </summary>
            <pre>{a.message || a.command + "\n" + a.output}</pre>
          </details>
        ))}
      <details>
        <summary>{tr("Initial instructions", "初始研究指令")}</summary>
        <pre>{s.goal}</pre>
      </details>
      {s.events.length > 0 && (
        <button className="link" onClick={() => open("events.jsonl")}>
          {tr("Raw events", "原始事件")} <ArrowUpRight />
        </button>
      )}
    </section>
  );
}
function Files({ s, path, file }: any) {
  const list = useLoad("files/" + s.id);
  const [filter, search] = useState("");
  const names: Row[] = Array.isArray(list) ? list : [];
  const pair = ["baseline.py", "candidate.py"].every((n) =>
    names.some((x) => x.path === n),
  );
  const name = path || (pair ? "@diff" : names[0]?.path);
  const read = (f: string) => "file/" + s.id + "?path=" + encodeURIComponent(f);
  const data = useLoad(
    name ? read(name === "@diff" ? "baseline.py" : name) : "",
  );
  const right = useLoad(name === "@diff" ? read("candidate.py") : "");
  return (
    <div className="files">
      <section>
        <h2>
          <FolderOpen />
          {tr("Workspace", "工作目录")}
        </h2>
        <input
          placeholder={tr("Filter files", "筛选文件")}
          value={filter}
          onChange={(e) => search(e.target.value)}
        />
        {pair && (
          <button className="link" onClick={() => file("@diff")}>
            <GitCompareArrows />
            {tr("Compare code", "比较策略源码")}
          </button>
        )}
        {names
          .filter((x) => x.path.includes(filter))
          .map((x) => (
            <button
              key={x.path}
              className={"nav " + (name === x.path ? "on" : "")}
              onClick={() => file(x.path)}
            >
              <FileText />
              <span>{x.path}</span>
            </button>
          ))}
      </section>
      <section>
        <h2>
          <FileCode />
          {name === "@diff" ? "baseline.py → candidate.py" : name}
        </h2>
        {data?.error ? (
          <p>{tr("Text preview unavailable.", "该文件不支持文本预览。")}</p>
        ) : name === "@diff" ? (
          <pre>
            {diffLines(data?.text || "", right?.text || "").map((x, i) => (
              <div key={i} className={x.added ? "add" : x.removed ? "del" : ""}>
                {x.value
                  .trimEnd()
                  .split("\n")
                  .map((l) => (x.added ? "+ " : x.removed ? "− " : "  ") + l)
                  .join("\n")}
              </div>
            ))}
          </pre>
        ) : (
          <pre>
            {data?.text}
            {data?.truncated
              ? "\n" + tr("… Preview truncated", "… 预览已截断")
              : ""}
          </pre>
        )}
      </section>
    </div>
  );
}
function Report({ s, open }: any) {
  const [state, set] = useState<Row>({}),
    [error, fail] = useState("");
  const active = state.status === "running";
  useEffect(() => {
    let stale = false;
    const read = () =>
      api("report/" + s.id)
        .then((x) => !stale && set(x))
        .catch((e) => fail(String(e)));
    read();
    const t = setInterval(() => active && read(), 2500);
    return () => {
      stale = true;
      clearInterval(t);
    };
  }, [active, s.id]);
  async function generate() {
    if (
      !confirm(
        tr(
          "Send selected workspace text to a separate Codex session for analysis? This uses credits.",
          "将筛选后的工作区文本快照交给独立 Codex 分析，会消耗额度。请确认允许处理这些资料。",
        ),
      )
    )
      return;
    fail("");
    try {
      set(await api("report", { id: s.id }));
    } catch (e) {
      fail(String(e));
    }
  }
  const r = state.report;
  return (
    <>
      <section>
        <div className="row">
          <h2>{tr("UI Agent · Independent review", "UI Agent · 独立解读")}</h2>
          <span className="badge">{tr("Read-only snapshot", "只读快照")}</span>
        </div>
        <p>
          {tr(
            "Generate a report after research stops. Reports stay separate from the research workspace.",
            "研究结束后按需生成。报告与研究目录分开保存，不传回研究会话。",
          )}
        </p>
        {error && <p role="alert">{error}</p>}
        {r ? (
          <>
            <h3>{r.title}</h3>
            <p className="prose">{r.summary}</p>
          </>
        ) : (
          <button
            className="primary"
            onClick={generate}
            disabled={active || ["running", "pausing"].includes(s.status)}
          >
            {active
              ? tr("Analyzing…", "正在分析快照…")
              : ["running", "pausing"].includes(s.status)
                ? tr("Waiting for research to stop", "等待研究结束")
                : state.status === "failed"
                  ? tr("Retry", "重试生成")
                  : tr("Generate report", "生成报告")}
          </button>
        )}
      </section>
      {r?.sections.map((x: Row, i: number) => (
        <section key={i}>
          <h2>{x.title}</h2>
          <p className="prose">{x.finding}</p>
          <div className="chips">
            {x.metrics.map((m: Row, j: number) => (
              <span key={j}>
                {m.label}　<b>{m.value}</b>
              </span>
            ))}
          </div>
          <div className="chips">
            {x.evidence.map((f: string) => (
              <button className="link" key={f} onClick={() => open(f)}>
                <FileText />
                {f}
              </button>
            ))}
          </div>
        </section>
      ))}
    </>
  );
}
const favicon = document.createElement("link");
favicon.rel = "icon";
favicon.type = "image/svg+xml";
favicon.href = logo;
document.head.append(favicon);
createRoot(document.getElementById("root")!).render(<App />);
