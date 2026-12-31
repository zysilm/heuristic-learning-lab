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
  CheckCheck,
  ChartNoAxesCombined,
  FileCode,
  ScanLine,
  RefreshCw,
  Settings2,
  CircleAlert,
  NotebookText,
} from "lucide-react";
import Replay from "./Replay";
// @ts-ignore
import "./styles.css";
type Row = Record<string, any>;
const pages = [
  "会话概览",
  "研究活动",
  "文件与代码",
  "研究报告",
  "项目设置",
  "研究会话",
];
const icons = [Layers, Activity, FolderOpen, NotebookText, Settings2, Layers];
const status: Row = {
  ready: "已完成",
  completed: "本轮结束",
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
function App() {
  const [snapshot, snap] = useState<{
    projects: Row[];
    sessions: Row[];
    runs: Row[];
  }>({ projects: [], sessions: [], runs: [] });
  const [connected, online] = useState(false),
    [project, select] = useState("hand"),
    [session, choose] = useState(""),
    [page, nav] = useState(5),
    [collapsed, fold] = useState(innerWidth < 850),
    [modal, dialog] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [path, file] = useState("");
  useEffect(() => {
    let es = new EventSource("/api/stream");
    es.onmessage = (e) => {
      snap(JSON.parse(e.data));
      online(true);
    };
    es.onerror = () => online(false);
    return () => es.close();
  }, []);
  const { projects, sessions, runs } = snapshot,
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
    go(5);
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
      if (modal === "archive" || modal === "restore") go(5);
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
        <div className="label row">
          研究项目
          <button title="新建项目" onClick={() => dialog("create")}>
            <Plus />
          </button>
        </div>
        {projects.map((x) => (
          <button
            key={x.id}
            className={"nav project " + (x.id === p?.id ? "sel" : "")}
            onClick={() => switchTo(x.id)}
          >
            {x.hasHand ? <Hand /> : <FlaskConical />}
            <span>{x.name}</span>
          </button>
        ))}
        <button className="nav dim" onClick={() => dialog("create")}>
          <Plus />
          新建项目
        </button>
        {p && (
          <>
            <div className="label">当前项目</div>
            {[5, 4].map((i) => {
              const Icon = icons[i];
              return (
                <button
                  key={i}
                  className={
                    "nav " + (page === i || (i === 5 && page < 4) ? "on" : "")
                  }
                  onClick={() => go(i)}
                >
                  <Icon />
                  {pages[i]}
                </button>
              );
            })}
            {running && (
              <>
                <div className="label">正在运行</div>
                <button
                  className="nav"
                  onClick={() => {
                    switchTo(running.project);
                    choose(running.id);
                    go(1);
                  }}
                >
                  <Activity />
                  <span>{running.name}</span>
                </button>
              </>
            )}
          </>
        )}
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
          <span>研究项目</span>
          <ChevronRight />
          <b>{p?.id}</b>
          <ChevronRight />
          {page < 4 ? (
            <button onClick={() => go(5)}>研究会话</button>
          ) : (
            pages[page]
          )}
          {page < 4 && (
            <>
              <ChevronRight />
              {pages[page]}
            </>
          )}
        </header>
        <main>
          {p ? (
            <>
              {page >= 4 ? (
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
                        <button className="link" onClick={() => go(5)}>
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
                      {pages.slice(0, 4).map((label, i) => {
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
              {page === 5 ? (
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
                  settings={() => go(4)}
                />
              ) : page === 4 ? (
                <section>
                  <h2>研究目标</h2>
                  <p className="prose">{p.goal}</p>
                  <hr />
                  <p>
                    项目文件　<code>projects/{p.id}/project.toml</code>
                  </p>
                  <p>
                    初始环境　<code>projects/{p.id}/workspace/</code>
                  </p>
                  <p>修改项目文件后，新会话将使用更新后的配置。</p>
                </section>
              ) : !s ? (
                <section>正在读取会话…</section>
              ) : (
                <div key={s.id + s.turns.length + s.status}>
                  {page === 0 && (
                    <Overview
                      s={s}
                      runs={runs
                        .filter((r) => r.session === s.id)
                        .sort((a, b) => a.id - b.id)}
                      open={open}
                      go={go}
                    />
                  )}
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
                <label>
                  本轮补充说明（可选）
                  <textarea rows={3} name="note" placeholder="只对本会话生效" />
                </label>
                <p>
                  使用本机 Codex 额度，无时间上限。可手动暂停，Codex
                  结束本轮后可再次继续。
                </p>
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
            <button disabled={busy} className="primary">
              {busy ? "处理中…" : modal === "create" ? "创建项目" : "确认"}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
function Overview({ s, runs, open, go }: any) {
  const raw = useLoad(
    runs.length === 2 ? "file/" + s.id + "?path=drops.jsonl" : "",
  );
  const [seed, setSeed] = useState(200);
  if (!raw?.text || runs.length !== 2)
    return (
      <>
        <Turns s={s} open={open} />
      </>
    );
  const drops: Row[] = raw.text
    .trim()
    .split("\n")
    .flatMap((t: string) => {
      try {
        return [JSON.parse(t)];
      } catch {
        return [];
      }
    });
  const val = drops.filter((x) => x.stage === "validation"),
    base = val.filter((x) => x.policy === "baseline"),
    cand = val.filter((x) => x.policy === "candidate");
  const pairs = cand.filter((x) => base.some((y) => y.seed === x.seed));
  if (!pairs.length) return <Turns s={s} open={open} />;
  const current = pairs.find((x) => x.seed === seed) || pairs[0];
  const count = (arr: Row[]) => arr.filter((x) => x.held).length;
  const avg = (arr: Row[]) =>
    arr.reduce((v, x) => v + x.contact_ms, 0) / arr.length;
  const old = avg(base),
    now = avg(cand),
    bad = pairs.find((x) => !x.held);
  return (
    <>
      <div className="intro">
        <strong>接笔短测</strong>
        <span>观察前 2 秒</span>
        <span>{drops.length} 次仿真</span>
        <span>{pairs.length} 组配对复测</span>
        <button className="link" onClick={() => go(3)}>
          研究报告 <ArrowUpRight />
        </button>
      </div>
      <div className="grid">
        <section className="player">
          <div className="row cap">
            <h2>
              <ScanLine />
              同步回放
            </h2>
            <select
              aria-label="回放种子"
              value={current.seed}
              onChange={(e) => setSeed(+e.target.value)}
            >
              {pairs.map((t) => (
                <option key={t.seed} value={t.seed}>
                  种子 {t.seed} · {t.held ? "托住" : "落地"}
                </option>
              ))}
            </select>
          </div>
          <Replay seed={current.seed} ids={runs.map((r: Row) => r.id)} />
        </section>
        <section className="result">
          <h2>
            <CheckCheck />
            配对验证
          </h2>
          <p>2 秒末仍托住笔</p>
          <div className="number">
            {count(cand)}
            <small> / {cand.length} 次</small>
          </div>
          {[base, cand].map((set, i) => (
            <div key={i} className="barrow">
              <span>{i ? "候选" : "基线"}</span>
              <div>
                {set.map((x) => (
                  <button
                    title={"种子 " + x.seed}
                    onClick={() => setSeed(x.seed)}
                    key={x.seed}
                    className={
                      (x.held ? "pass" : "miss") +
                      (current.seed === x.seed ? " focus" : "")
                    }
                  />
                ))}
              </div>
              <b>
                {count(set)}/{set.length}
              </b>
            </div>
          ))}
          <hr />
          <p>
            平均接触时间{" "}
            <span className="delta">
              {now >= old ? "+" : ""}
              {Math.round(now - old)} ms
            </span>
          </p>
          <div className="times">
            {Math.round(old)} →{" "}
            <strong>{Math.round(now).toLocaleString()} ms</strong>
          </div>
          <p className="note">本轮只测接笔，尚未验证一分钟连续转笔。</p>
          {bad && (
            <button className="warn" onClick={() => setSeed(bad.seed)}>
              <CircleAlert />
              查看失败样本 · {bad.seed}
              <ChevronRight />
            </button>
          )}
        </section>
      </div>
      <div className="grid lower">
        <Sweep drops={drops} s={s} />
        <section>
          <h2>策略改动</h2>
          <p>{s.events.find((x: Row) => x.stage === "search")?.hypothesis}</p>
          <button className="link" onClick={() => open("@diff")}>
            <GitCompareArrows />
            比较策略源码
          </button>
          <hr />
          <button className="link" onClick={() => open("search.py")}>
            <FileCode />
            查看搜索程序
          </button>
        </section>
      </div>
      <section>
        <h2>逐次复测</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {["种子", "基线接触", "候选接触", "变化", "候选结果", ""].map(
                  (k) => (
                    <th key={k}>{k}</th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {pairs.map((x) => {
                const b = base.find((y) => y.seed === x.seed)!;
                return (
                  <tr key={x.seed}>
                    <td>{x.seed}</td>
                    <td>{b.contact_ms} ms</td>
                    <td>{x.contact_ms} ms</td>
                    <td>{x.contact_ms - b.contact_ms} ms</td>
                    <td>{x.held ? "托住" : "落地"}</td>
                    <td>
                      <button
                        className="link"
                        onClick={() => {
                          setSeed(x.seed);
                          document.querySelector(".player")?.scrollIntoView();
                        }}
                      >
                        回放 <Play />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
function Sweep({ drops, s }: { drops: Row[]; s: Row }) {
  const [hover, point] = useState<number>();
  const a = drops.filter((x) => x.stage === "search"),
    angles = Array.from(new Set(a.map((t) => +t.policy.split("_")[1]))).sort(
      (a, b) => a - b,
    );
  const vals = angles.map((x) => {
    let rows = a.filter((t) => +t.policy.split("_")[1] === x);
    return rows.reduce((v, t) => v + t.contact_ms, 0) / rows.length;
  });
  const selected = angles.indexOf(
    s.events.find((x: Row) => x.stage === "search")?.metrics.selected_rad,
  );
  const hi = hover ?? Math.max(0, selected);
  const x = (i: number) =>
      55 + ((angles[i] - angles[0]) / (angles.at(-1)! - angles[0])) * 488,
    y = (v: number) => 138 - (v - 900) * 0.19;
  if (angles.length < 2) return null;
  return (
    <section>
      <div className="row">
        <h2>
          <ChartNoAxesCombined />
          卷指角度搜索
        </h2>
        <span className="badge">
          {angles[hi]} rad · {vals[hi].toFixed(1)} ms
        </span>
      </div>
      <p>开发集平均接触时间（ms） · 每档 4 次</p>
      <svg
        className="curve"
        viewBox="0 0 580 178"
        onMouseLeave={() => point(undefined)}
      >
        {[900, 1100, 1300, 1500].map((v) => (
          <g key={v}>
            <text x="0" y={y(v) + 4}>
              {v}
            </text>
            <path d={"M48 " + y(v) + "H560"} stroke="#e2e8ee" />
          </g>
        ))}
        <polyline
          points={vals.map((v, i) => x(i) + "," + y(v)).join(" ")}
          stroke="#008473"
          strokeWidth="2.7"
          fill="none"
        />
        {angles.map((v, i) => (
          <g key={i} onMouseEnter={() => point(i)} onClick={() => point(i)}>
            <circle
              cx={x(i)}
              cy={y(vals[i])}
              r={hi === i ? 10 : 5}
              fill={i === selected ? "#ec9245" : "#007f70"}
            />
            <text x={x(i)} y="164" textAnchor="middle">
              {v}
            </text>
            <circle cx={x(i)} cy={y(vals[i])} r={24} fill="transparent" />
          </g>
        ))}
      </svg>
      <small>横轴为弯曲幅度（rad） · 橙色为选定值</small>
    </section>
  );
}
function Sessions({ items, project, running, enter, settings }: any) {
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
      <section className="brief">
        <div className="row">
          <h2>
            <FileText />
            项目目标
          </h2>
          <button className="link" onClick={settings}>
            查看项目 <ChevronRight />
          </button>
        </div>
        <p>{project.goal.split("\n")[0]}</p>
      </section>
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
      {running && (
        <p>本机正在运行「{running.name}」。暂停或结束后可启动其他研究。</p>
      )}
      <section className="shelf">
        {rows.length ? (
          rows.map((x: Row) => (
            <button
              className="sessionRow"
              key={x.id}
              onClick={() => enter(x.id)}
            >
              <span className="glyph">
                <History />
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
          ))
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
function Preview({ s, n }: any) {
  const [state, set] = useState<Row>({}),
    [shown, show] = useState<Row>(),
    [follow, toggle] = useState(true);
  const live =
    ["running", "pausing"].includes(s.status) && n === s.turns.length;
  useEffect(() => {
    let stale = false,
      t: number;
    async function poll() {
      try {
        let x = await api("preview/" + s.id + "/" + n);
        if (stale) return;
        set(x);
        if (x.clip) show((prev) => prev ?? x);
        if (!live && ["ready", "waiting", "error"].includes(x.state)) return;
      } catch {
        if (stale) return;
        set({ state: "error" });
      }
      t = window.setTimeout(poll, 2300);
    }
    poll();
    return () => {
      stale = true;
      clearTimeout(t);
    };
  }, [s.id, n, live]);
  const pending = state.clip && state.clip !== shown?.clip;
  return (
    <section className="preview">
      <div className="screen">
        {shown ? (
          <video
            controls
            muted
            autoPlay
            playsInline
            key={shown.clip}
            loop={!follow || !pending}
            onEnded={() => {
              if (follow && pending) show(state);
            }}
            src={
              "/api/preview/" +
              s.id +
              "/" +
              shown.turn +
              "/" +
              shown.clip +
              ".mp4"
            }
          />
        ) : (
          <div>
            <ScanLine size={30} />
            <div>
              {state.state === "error"
                ? "无法生成预览"
                : state.state === "rendering"
                  ? "正在渲染仿真片段…"
                  : live
                    ? "等待仿真产生轨迹…"
                    : "本轮尚无可回放的轨迹"}
            </div>
          </div>
        )}
      </div>
      <div>
        <h2>
          <Activity />
          {shown?.reconstructed ? "候选动作复现" : "仿真回放"}
        </h2>
        {shown?.reconstructed ? (
          <p>
            根据停止前保存的 p1.npy 第一个候选重跑 8.8 秒，初始偏移 +1
            mm。画面从握笔后开始。
          </p>
        ) : (
          <>
            <p>
              {shown && shown.turn !== n
                ? "等待本轮仿真，暂时显示第 " + shown.turn + " 轮的片段。"
                : live
                  ? "自动抽取最近的仿真片段，播放完当前片段后更新。"
                  : "显示这一轮最后保存的仿真片段。"}
              抽样包含失败尝试，不能据此判断通过率。
            </p>
            {shown && (
              <small>
                采样时间　
                {new Date(Number(shown.clip.split("-")[0])).toLocaleTimeString(
                  "zh-CN",
                )}
              </small>
            )}
            {live && (
              <label className="following">
                <input
                  type="checkbox"
                  checked={follow}
                  onChange={(e) => toggle(e.target.checked)}
                />
                跟随最新片段
              </label>
            )}
            {pending && (
              <button onClick={() => show(state)}>
                <RefreshCw />
                播放最新片段
              </button>
            )}
          </>
        )}
        {state.state === "error" && (
          <p role="alert">渲染失败，请检查 MuJoCo 和 FFmpeg。</p>
        )}
      </div>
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
      {s.preview && <Preview key={"preview-" + n} s={s} n={n || 1} />}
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
