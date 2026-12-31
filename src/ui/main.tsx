import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { diffLines } from "diff";
import {
  FlaskConical,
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
  Hand,
  Terminal,
  Atom,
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
type Row = Record<string, any>;
const pages = ["会话概览", "研究活动", "文件与代码", "研究报告"];
const icons = [Layers, Activity, FolderOpen, NotebookText];
const sessionList = pages.length;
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
const status: Row = {
  ready: "已完成",
  completed: "本轮结束",
  achieved: "Agent 判定达标",
  blocked: "研究受阻",
  limited: "额度受限",
  paused: "已暂停",
  pausing: "暂停中",
  interrupted: "已中断",
  running: "研究中",
  stopped: "已停止",
  failed: "失败",
  timeout: "超时",
};
async function api(url: string, body?: Row) {
  const res = await fetch(
    "/api/" + url,
    body
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-HL-Action": "project",
          },
          body: JSON.stringify(body),
        }
      : {},
  );
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "请求未完成");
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
            ? "没有可选模型，请检查 Codex 登录状态。"
            : "正在读取本机 Codex 模型…")}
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
        研究模型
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
        推理强度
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
function App() {
  const [snapshot, snap] = useState<{
    projects: Row[];
    sessions: Row[];
  }>({ projects: [], sessions: [] });
  const [connected, online] = useState(false),
    [project, select] = useState("hand"),
    [session, choose] = useState(""),
    [page, nav] = useState(sessionList),
    [collapsed, fold] = useState(innerWidth < 850),
    [modal, dialog] = useState(""),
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
  const { projects, sessions } = snapshot,
    p = projects.find((x) => x.id === project) || projects[0],
    items = sessions.filter((x) => x.project === p?.id),
    s = items.find((x) => x.id === session),
    running = sessions.find((x) => ["running", "pausing"].includes(x.status));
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
    wait(true);
    fail("");
    try {
      const form = Object.fromEntries(new FormData(e.currentTarget));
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
          <i>
            <Atom size={25} />
          </i>{" "}
          HL Lab{" "}
          <button className="mobile" onClick={() => fold(true)}>
            <X />
          </button>
        </div>
        <nav aria-label="研究项目">
          <div className="label">研究项目</div>
          {projects.map((x) => (
            <button
              key={x.id}
              className={"nav project " + (x.id === p?.id ? "on" : "")}
              aria-current={x.id === p?.id ? "true" : undefined}
              title={x.name}
              onClick={() => switchTo(x.id)}
            >
              {x.hasHand ? <Hand /> : <FlaskConical />}
              <span>{x.name}</span>
              {running?.project === x.id && (
                <Activity
                  className="projectActivity"
                  aria-label="有会话运行中"
                />
              )}
            </button>
          ))}
          <button className="nav dim" onClick={() => dialog("create")}>
            <Plus />
            新建项目
          </button>
        </nav>
        <div className="foot">
          <span className={"dot " + (connected ? "green" : "")} />
          {connected ? "本地服务已连接" : "连接中…"}
          <small>127.0.0.1 · 8765</small>
        </div>
      </aside>
      <div className="body">
        <header>
          <button title="切换侧栏" onClick={() => fold(!collapsed)}>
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
                <b>研究会话</b>
              ) : (
                <>
                  <button onClick={() => go(sessionList)}>研究会话</button>
                  <ChevronRight />
                  <b className="crumb" title={s?.name}>
                    {s?.name}
                  </b>
                </>
              )}
            </>
          )}
          {running && (
            <button
              className="liveLink"
              title={"打开研究活动 · " + running.name}
              aria-label={status[running.status] + " · " + running.name}
              onClick={() => {
                select(running.project);
                choose(running.id);
                file("");
                go(1);
              }}
            >
              <Activity />
              {status[running.status]}
              <span>{running.name}</span>
            </button>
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
                      {items.filter((x) => !x.archived).length} 个会话 ·{" "}
                      {items.filter((x) => x.archived).length} 个归档
                    </div>
                  </div>
                  <button
                    className="primary"
                    title={
                      running ? "暂停或结束当前研究后可新建会话" : undefined
                    }
                    disabled={!!running || !connected}
                    onClick={() => dialog("start")}
                  >
                    <Plus />
                    新建会话
                  </button>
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
                          ← 全部会话
                        </button>
                        <h1>{s.name}</h1>
                        <div className="sub">
                          <span className={"badge " + s.status}>
                            {status[s.status]}
                          </span>
                          {s.turns.length || 1} 轮 · 创建于 {stamp(s.id)}
                        </div>
                      </div>
                      <div className="actions">
                        {s.turns.length > 0 && (
                          <>
                            <button
                              onClick={() => dialog("rename")}
                              title="重命名"
                            >
                              <Pencil />
                              重命名
                            </button>
                            {running?.id !== s.id && (
                              <button
                                onClick={() =>
                                  dialog(s.archived ? "restore" : "archive")
                                }
                              >
                                <Archive />
                                {s.archived ? "取消归档" : "归档"}
                              </button>
                            )}
                            {!s.archived &&
                              (running?.id === s.id ? (
                                <button
                                  className="primary"
                                  disabled={
                                    s.status === "pausing" || !connected
                                  }
                                  onClick={() => dialog("stop")}
                                >
                                  <Pause />
                                  暂停研究
                                </button>
                              ) : (
                                <button
                                  className="primary"
                                  disabled={
                                    !!running || !s.thread || !connected
                                  }
                                  onClick={() => dialog("resume")}
                                >
                                  <Play />
                                  继续研究
                                </button>
                              ))}
                          </>
                        )}
                      </div>
                    </div>
                    {!s.turns.length ? (
                      <p>旧版会话只供查阅，未保存可恢复的 Codex 对话。</p>
                    ) : (
                      !s.thread &&
                      !running && (
                        <p role="alert">
                          未取得 Codex 会话 ID，无法恢复。请查看本轮
                          stderr.log。
                        </p>
                      )
                    )}
                    <div className="tabs">
                      {pages.map((label, i) => {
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
                  running={running}
                  enter={(id: string) => {
                    choose(id);
                    file("");
                    go(0);
                  }}
                />
              ) : !s ? (
                <section>正在读取会话…</section>
              ) : (
                <div key={s.id + s.turns.length + s.status}>
                  {page === 0 && <SessionOverview s={s} open={open} go={go} />}
                  {page === 1 && <Turns s={s} open={open} />}
                  {page === 2 && <Files s={s} path={path} file={file} />}
                  {page === 3 && <Report s={s} open={open} />}
                </div>
              )}
            </>
          ) : (
            <section>{connected ? "请先新建项目" : "正在读取工作区…"}</section>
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
                      create: "新建研究项目",
                      start: "新建独立会话",
                      resume: "继续研究",
                      stop: "暂停当前会话？",
                      rename: "重命名会话",
                      archive: "归档会话？",
                      restore: "取消归档？",
                    } as Row
                  )[modal]
                }
              </h2>
              <button
                type="button"
                disabled={busy}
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
                  项目名称
                  <input name="name" placeholder="可选" />
                </label>
                <label>
                  初始环境
                  <select name="template">
                    <option value="codex">Codex 根据目标生成 · 消耗额度</option>
                    <option value="hand">复制 Dex5-S 物理环境</option>
                    <option value="blank">空白工作区</option>
                  </select>
                </label>
                <label>
                  研究目标
                  <textarea name="goal" rows={5} required />
                </label>
                <small>仅创建项目，不启动算法研究。</small>
              </>
            ) : modal === "start" || modal === "resume" ? (
              <>
                {modal === "start" ? (
                  <>
                    <label>
                      会话名称
                      <input
                        name="name"
                        required
                        maxLength={100}
                        placeholder="例如：周期控制探索"
                      />
                    </label>
                    <details>
                      <summary>查看项目目标</summary>
                      <p className="prose">{p.goal}</p>
                    </details>
                    <p>从项目初始环境开始，创建独立的 Codex 对话和工作目录。</p>
                  </>
                ) : (
                  <p>
                    沿用「{s!.name}」的 Codex 对话与已保存文件，开始第{" "}
                    {s!.turns.length + 1} 轮。
                  </p>
                )}
                <ModelPicker
                  catalog={catalog}
                  previous={modal === "resume" ? s?.turns.at(-1) : undefined}
                />
                <label>
                  本轮补充说明（可选）
                  <textarea rows={3} name="note" placeholder="只对本会话生效" />
                </label>
              </>
            ) : modal === "rename" ? (
              <label>
                会话名称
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
                  ? "将中断正在执行的命令。保留对话和已写入的文件，内存中的计算进度可能丢失。"
                  : modal === "archive"
                    ? "归档后可在归档列表中查看和恢复。所有文件和对话都会保留。"
                    : "会话将移回列表，研究不会自动启动。"}
              </p>
            )}
            {error && <p role="alert">{error}</p>}
            <button
              disabled={busy || (research && !catalog?.models?.length)}
              className="primary"
            >
              {busy
                ? "处理中…"
                : modal === "create"
                  ? "创建项目"
                  : research
                    ? "启动 Goal 研究"
                    : "确认"}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
function SessionOverview({ s, go, open }: any) {
  const turns: Row[] = s.turns;
  const files = useLoad("files/" + s.id);
  const policy = "freeze/nominal/policy.py";
  const submitted =
    Array.isArray(files) && files.some((x) => x.path === policy);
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
                最新进展
              </h2>
              <button className="link" onClick={() => go(1)}>
                研究活动 <ArrowUpRight />
              </button>
            </div>
            {summary ? (
              <p className="prose briefText">{summary}</p>
            ) : (
              <p>
                {latest
                  ? "近期记录仅包含命令，可在研究活动中查看输出。"
                  : "等待首条研究记录。"}
              </p>
            )}
            {latest?.command && (
              <details>
                <summary>最近执行的命令</summary>
                <pre>{latest.command}</pre>
              </details>
            )}
            {s.status === "failed" && (
              <p role="alert">本轮执行失败，请查看运行记录。</p>
            )}
          </section>
          <section>
            <h2>
              <FileText />
              研究目标
            </h2>
            <details>
              <summary>{s.goal.split("\n")[0]}</summary>
              <p className="prose">{s.goal.split("\n").slice(1).join("\n")}</p>
            </details>
            {turns.at(-1)?.mode === "goal" && (
              <p>
                Codex Goal · {turns.at(-1)?.model || "连接中"}
                {turns.at(-1)?.effort && " · " + turns.at(-1)?.effort}
                {turns.at(-1)?.steps > 0 &&
                  " · 本轮第 " + turns.at(-1)?.steps + " 步"}
              </p>
            )}
            {s.status === "achieved" && (
              <small>目标由 Agent 自评，尚需独立验收。</small>
            )}
            {turns.at(-1)?.note && (
              <details>
                <summary>本轮补充说明</summary>
                <p>{turns.at(-1)?.note}</p>
              </details>
            )}
            {turns.length > 0 && (
              <div className="row">
                <small>累计运行时长</small>
                <strong>{duration}</strong>
              </div>
            )}
            <div className="actions">
              {submitted && (
                <button onClick={() => open(policy)}>
                  <FileCode />
                  提交代码
                </button>
              )}
              <button onClick={() => go(2)}>
                <FolderOpen />
                文件与代码
              </button>
              <button onClick={() => go(3)}>
                <NotebookText />
                研究报告
              </button>
            </div>
          </section>
        </div>
      </div>
    </>
  );
}
function Sessions({ items, project, running, enter }: any) {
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
          <strong>项目提示词</strong>
          <span>{project.goal.split("\n")[0]}</span>
          <ChevronRight />
        </summary>
        <div>
          <p className="prose">{project.goal}</p>
          <p>
            新会话读取 <code>projects/{project.id}/GOAL.md</code>
            ，已有会话沿用创建时的版本。
          </p>
          <small>初始工作目录 · projects/{project.id}/workspace/</small>
        </div>
      </details>
      <div className="row tools">
        <h2>研究会话</h2>
        <div className="find">
          <Search size={16} />
          <input
            aria-label="搜索会话"
            placeholder="搜索名称或编号"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
        </div>
      </div>
      <div className="tabs">
        {[
          ["all", "全部"],
          ["active", "研究中"],
          ["resume", "可继续"],
          ["archive", "已归档"],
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
      {running && running.project !== project.id && (
        <p>其他项目正在研究中，暂停或结束后可新建会话。</p>
      )}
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
                      (x.turns.length ? "沿用项目目标" : "旧版记录 · 仅供查阅")}
                  </small>
                </span>
                <span className={"badge " + x.status}>
                  {status[x.status] || x.status}
                </span>
                <small>{x.turns.length || 1} 轮</small>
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
                ? "没有匹配的会话"
                : tab === "all"
                  ? "开始第一次研究"
                  : "此分类暂无会话"}
            </h2>
            <p>
              {query
                ? "试试其他名称或编号。"
                : tab === "all"
                  ? "点击右上角「新建会话」。每个会话拥有独立的对话和文件，可分多轮继续研究。"
                  : "切换分类查看其他会话。"}
            </p>
          </div>
        )}
      </section>
    </>
  );
}
type Clip = { id: string; name: string; turn: number; version: string };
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
          实验回放
        </h2>
        {clips.length > 1 ? (
          <select
            aria-label="切换回放"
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
                第 {x.turn} 轮 · {x.name.replace(/^\d+\s+/, "")}
              </option>
            ))}
          </select>
        ) : (
          <small>{clip.name.replace(/^\d+\s+/, "")}</small>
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
          播放更新
        </button>
      )}
      {error && <p role="alert">无法播放这段视频，请检查文件是否完整。</p>}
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
              运行记录
            </h2>
            <small>共 {s.turns.length} 轮</small>
          </div>
          <div className="tabs rounds">
            {s.turns.map((x: Row, i: number) => (
              <button
                key={i}
                className={n === i + 1 ? "on" : ""}
                onClick={() => set(i + 1)}
              >
                第 {i + 1} 轮 · {status[x.status]}
              </button>
            ))}
          </div>
          <p>
            {t.started.slice(0, 19).replace("T", " ")} 至{" "}
            {t.ended?.slice(0, 19).replace("T", " ") || "现在"}
          </p>
          {t.model && (
            <p>
              Codex Goal · {t.model} · {t.effort} · {t.steps || 0} 步
            </p>
          )}
          {t.note && <p className="prose">{t.note}</p>}
          {t.status === "failed" && (
            <p role="alert">{t.error || "执行失败，请检查本轮 stderr.log。"}</p>
          )}
          <details>
            <summary>会话信息</summary>
            <pre>
              {s.id}
              {"\n"}Codex · {s.thread || "等待记录"}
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
        <p>{old?.error || "读取中…"}</p>
      )}
    </>
  );
}
function Timeline({ s, open }: any) {
  return (
    <section>
      <h2>
        <Activity />
        研究活动
      </h2>
      <p>本轮最近 24 条公开命令与说明</p>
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
                {a.message ? "说明" : a.exit === 0 ? "完成" : "退出 " + a.exit}
              </b>
            </summary>
            <pre>{a.message || a.command + "\n" + a.output}</pre>
          </details>
        ))}
      <details>
        <summary>初始研究指令</summary>
        <pre>{s.goal}</pre>
      </details>
      {s.events.length > 0 && (
        <button className="link" onClick={() => open("events.jsonl")}>
          原始事件 <ArrowUpRight />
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
          工作目录
        </h2>
        <input
          placeholder="筛选文件"
          value={filter}
          onChange={(e) => search(e.target.value)}
        />
        {pair && (
          <button className="link" onClick={() => file("@diff")}>
            <GitCompareArrows />
            比较策略源码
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
          <p>该文件不支持文本预览。</p>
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
            {data?.truncated ? "\n… 预览已截断" : ""}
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
        "将筛选后的工作区文本快照交给独立 Codex 分析，会消耗额度。请确认允许处理这些资料。",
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
          <h2>UI Agent · 独立解读</h2>
          <span className="badge">只读快照</span>
        </div>
        <p>研究结束后按需生成。报告与研究目录分开保存，不传回研究会话。</p>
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
              ? "正在分析快照…"
              : ["running", "pausing"].includes(s.status)
                ? "等待研究结束"
                : state.status === "failed"
                  ? "重试生成"
                  : "生成报告"}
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
createRoot(document.getElementById("root")!).render(<App />);
