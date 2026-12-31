"""Filesystem projects and supervised local Codex sessions."""

from functools import lru_cache
import datetime, hashlib, json, os, re, secrets, shutil, signal, sqlite3, subprocess, threading, tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ROOT / "projects"
DATA = ROOT / "data"
ID = re.compile("[a-z][a-z0-9_-]{0,62}")
guard = threading.RLock()
active = None
proc = None


def read_project(d):
    if not ID.fullmatch(d.name) or d.is_symlink():
        raise ValueError("项目标识无效")
    for f in ("GOAL.md", "workspace", "project.toml"):
        if (d / f).is_symlink():
            raise ValueError("入口不能是链接")
    c = tomllib.loads((d / "project.toml").read_text())
    if not (d / "workspace").is_dir() or c.get("id", d.name) != d.name:
        raise ValueError("项目目录不完整")
    return dict(
        id=d.name,
        name=c.get("name", d.name),
        goal=(d / "GOAL.md").read_text(),
        template=c.get("template", "custom"),
        hasHand=d.name == "hand" or c.get("template") == "hand",
    )


def projects():
    out = []
    for d in sorted(PROJECTS.iterdir()):
        try:
            out.append(read_project(d))
        except (ValueError, OSError, TypeError):
            continue
    return out


def copy_workspace(src, dst):
    if src.is_symlink() or any(
        p.is_symlink() or not (p.is_dir() or p.is_file()) for p in src.rglob("*")
    ):
        raise ValueError("工作区只接受普通文件和目录")
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(
            "__pycache__", ".venv", ".git", "*.db", "*.sqlite*", ".DS_Store"
        ),
    )


def invoke(task, work, log, thread=None):
    env = os.environ.copy()
    for k in ("CODEX_THREAD_ID", "PYTHONPATH"):
        env.pop(k, None)
    env["PATH"] = str(ROOT / ".venv/bin") + os.pathsep + env["PATH"]
    (log / "goal.md").write_text(task)
    with (log / "agent.jsonl").open("w") as out, (log / "stderr.log").open("w") as err:
        return subprocess.Popen(
            [
                "codex",
                "exec",
                *([] if thread else ["--no-read-memories", "--no-subagents"]),
                "--web-search",
                "disabled",
                *(["--ephemeral"] if log.parent.name == "builds" else []),
                "--ignore-user-config",
                "--sandbox",
                "workspace-write",
                "--skip-git-repo-check",
                "--json",
                *(["resume", thread] if thread else []),
                task,
            ],
            cwd=work,
            env=env,
            stdout=out,
            stderr=err,
            start_new_session=True,
            stdin=subprocess.DEVNULL,
        )


def wait_for_project_build(p, limit):
    try:
        return (
            "completed"
            if p.wait(timeout=limit) == 0
            else ("stopped" if p.returncode < 0 else "failed")
        )
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        return "timeout"


def check_hand_assets(workspace):
    if not all(
        (workspace / "plant" / f).is_file() for f in ("scene.mjb", "friction.npz")
    ):
        raise ValueError("缺少灵巧手模型，请在仓库根目录执行 ./hl assets")


def create(req):
    goal = req["goal"].strip()
    id = req.get("id", "").strip() or "project-" + secrets.token_hex(4)
    if not ID.fullmatch(id) or not goal:
        raise ValueError("请填写目标和合法项目 ID")
    name = req.get("name", "").strip() or goal.splitlines()[0][:40]
    t = req.get("template", "blank")
    dest = PROJECTS / id
    if dest.exists() or dest.is_symlink():
        raise ValueError("项目已存在")
    job = DATA / "builds" / secrets.token_hex(8)
    d = job / "draft"
    d.mkdir(parents=True)
    (d / "GOAL.md").write_text(goal + "\n")
    (d / "project.toml").write_text(
        f'id = "{id}"\nname = {json.dumps(name, ensure_ascii=False)}\ntemplate = "{t}"\n'
    )
    if t == "hand":
        check_hand_assets(PROJECTS / "hand/workspace")
        copy_workspace(PROJECTS / "hand/workspace", d / "workspace")
        (d / ".gitignore").write_text(
            "/workspace/plant/scene.mjb\n/workspace/plant/friction.npz\n"
        )
    elif t == "blank":
        (d / "workspace").mkdir()
        (d / "workspace/.gitkeep").touch()
    elif t == "codex":
        (d / "workspace").mkdir()
        task = """你是研究项目创建者。只在本目录操作，不联网，不读外部项目。根据 GOAL.md 创建可供另一位研究者使用的最小研究环境。保留 GOAL.md 和 project.toml。写 README.md、workspace/TASK.md，按需提供可运行的环境或输入，独立验收脚本放 evaluation/。不提供答案或示范，不执行求解，不生成数据库、缓存或虚拟环境。不确定的外部依赖写清缺口，不伪造数据。任务简单时保持精简。"""
        if wait_for_project_build(invoke(task, d, job), 300) != "completed":
            raise ValueError("Codex 创建未完成，请检查 data/builds")
        if not (d / "workspace/TASK.md").is_file():
            raise ValueError("缺少任务书，请检查草稿")
    else:
        raise ValueError("未知模板")
    if any(
        p.is_symlink() or p.suffix in (".db", ".sqlite", ".sqlite3")
        for p in d.rglob("*")
    ):
        raise ValueError("项目不能包含链接或数据库")
    if dest.exists():
        raise ValueError("项目已存在")
    d.rename(dest)
    return read_project(dest)


def lines(p, tail=0):
    if p.is_file() and not p.is_symlink():
        with p.open("rb") as f:
            if tail and p.stat().st_size > tail:
                f.seek(-tail, 2)
                f.readline()
            for l in f:
                try:
                    o = json.loads(l)
                except ValueError:
                    continue
                if isinstance(o, dict):
                    yield o


def recent(log):
    path = log / "agent.jsonl"
    if not path.is_file():
        return []
    info = path.stat()
    return _recent(path, info.st_mtime_ns, info.st_size)


@lru_cache(maxsize=128)
def _recent(path, stamp, size):
    activity = []
    for e in lines(path, tail=1024 * 1024):
        if e.get("type") != "item.completed":
            continue
        i = e.get("item", {})
        if i.get("type") == "command_execution":
            activity.append(
                dict(
                    command=i.get("command", "")[:500],
                    output=i.get("aggregated_output", "")[-1200:],
                    exit=i.get("exit_code"),
                )
            )
        if i.get("type") == "agent_message":
            activity.append(dict(message=i.get("text", "")[:2000]))

    return activity[-24:]


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def save(d, meta):
    tmp = d / "session.tmp"
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    tmp.replace(d / "session.json")


def metadata(d):
    return json.loads((d / "session.json").read_text())


def folder(sid):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", sid):
        raise ValueError("会话标识无效")
    matches = list((DATA / "sessions").glob("*/" + sid))
    if len(matches) != 1 or matches[0].is_symlink():
        raise ValueError("找不到会话")
    return matches[0]


def turn_dir(d, n):
    return d / "turns" / f"{n:04d}"


def thread_id(log):
    for e in lines(log / "agent.jsonl"):
        if e.get("type") == "thread.started" and re.fullmatch(
            r"[a-f0-9-]{36}", e.get("thread_id", "")
        ):
            return e["thread_id"]


def summary(d):
    if not (d / "session.json").exists():
        # Earlier ephemeral runs can only be inspected.
        events = [
            e
            for e in lines(d / "work/events.jsonl")
            if e.get("v") == 1 and isinstance(e.get("metrics"), dict)
        ]
        return dict(
            id=d.name,
            project=d.parent.name,
            name="旧版实验 · " + d.name[:15],
            archived=True,
            turns=[],
            thread=None,
            updated="",
            preview=(d / "turns/0001/preview.bin").exists(),
            goal=(d / "goal.md").read_text(),
            events=events,
            activity=recent(d),
            status=(d / "status").read_text() if (d / "status").exists() else "running",
        )
    m = metadata(d)
    if not m["turns"]:
        return None
    log = turn_dir(d, len(m["turns"]))
    return dict(
        **m,
        id=d.name,
        project=d.parent.name,
        goal=(d / "goal.md").read_text(),
        events=[],
        activity=recent(log),
        status=m["turns"][-1]["status"],
    )


def listing():
    rows = [summary(p.parent) for p in (DATA / "sessions").glob("*/*/goal.md")]
    return sorted(
        filter(None, rows), key=lambda x: (x["updated"], x["id"]), reverse=True
    )


def index():
    rows = listing()
    DATA.mkdir(exist_ok=True)
    with sqlite3.connect(DATA / "hl_lab.db") as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,project TEXT,status TEXT,record TEXT)"
        )
        c.execute("DELETE FROM sessions")
        c.executemany(
            "INSERT INTO sessions VALUES(?,?,?,?)",
            [
                (r["id"], r["project"], r["status"], json.dumps(r, ensure_ascii=False))
                for r in rows
            ],
        )
    return rows


def finish(d, state):
    m = metadata(d)
    turn = m["turns"][-1]
    log = turn_dir(d, len(m["turns"]))
    preview = d / "work" / ".hl-preview"
    if m.get("preview") and not preview.is_symlink():
        try:
            (preview / "preview.bin").replace(log / "preview.bin")
        except OSError:
            pass
    tid = thread_id(log)
    if tid and not m["thread"]:
        m["thread"] = tid
    elif tid and tid != m["thread"]:
        state = "failed"
        turn["error"] = "Codex 返回了不同的会话 ID，已保留原 ID。"
    turn.update(status=state, ended=now())
    m["updated"] = turn["ended"]
    save(d, m)


def watch(p, d):
    global active
    code = p.wait()
    with guard:
        paused = metadata(d)["turns"][-1]["status"] == "pausing"
        finish(d, "paused" if paused else ("completed" if code == 0 else "failed"))
        active = None
        index()


def available():
    if active or any(
        (turns := metadata(p.parent)["turns"])
        and turns[-1]["status"] in ("running", "pausing")
        for p in (DATA / "sessions").glob("*/*/session.json")
    ):
        raise ValueError("已有研究在运行，请先暂停")


def launch(d, m, task, note):
    global proc, active
    log = turn_dir(d, len(m["turns"]) + 1)
    log.mkdir(parents=True)
    m["updated"] = now()
    m["turns"].append(dict(started=m["updated"], status="running", note=note))
    save(d, m)
    if not (d / "goal.md").exists():
        (d / "goal.md").write_text(
            task.removesuffix("\n本轮补充说明：" + note) if note else task
        )
    try:
        proc = (
            invoke(task, d / "work", log, m["thread"])
            if m["thread"]
            else invoke(task, d / "work", log)
        )
    except OSError:
        finish(d, "failed")
        raise
    active = d
    m["turns"][-1]["pid"] = proc.pid
    save(d, m)
    threading.Thread(target=watch, args=(proc, d), daemon=True).start()
    return dict(id=d.name)


def start(id, name="", note=""):
    if not ID.fullmatch(id):
        raise ValueError("项目 ID 无效")
    with guard:
        available()
        src = PROJECTS / id
        meta = read_project(src)
        if meta["hasHand"]:
            check_hand_assets(src / "workspace")
        key = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)
        dest = DATA / "sessions" / id / key
        snap = dest / "initial"
        snap.mkdir(parents=True)
        for f in ["project.toml", "GOAL.md"]:
            shutil.copy2(src / f, snap)
        copy_workspace(src / "workspace", snap / "workspace")
        copy_workspace(snap / "workspace", dest / "work")
        hashes = {
            str(p.relative_to(snap)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in snap.rglob("*")
            if p.is_file()
        }
        (dest / "snapshot.json").write_text(json.dumps(hashes))
        goal = (
            meta["goal"]
            + "\n仅使用当前目录中的研究材料，不访问上级目录、网络或已有答案。立即执行研究，方法与阶段自行决定。遵守任务书。"
        )
        m = dict(
            preview=meta["hasHand"],
            name=name.strip()[:100] or "研究 " + key[4:8] + " · " + key[9:15],
            archived=False,
            thread=None,
            turns=[],
        )
        if m["preview"]:
            (dest / "work" / ".hl-preview").mkdir()
        return launch(dest, m, goal + ("\n本轮补充说明：" + note if note else ""), note)


def resume(sid, note=""):
    with guard:
        available()
        d = folder(sid)
        m = metadata(d)
        if m["archived"] or not m["thread"] or not (d / "work").is_dir():
            raise ValueError("需要未归档的会话、原工作目录和有效的 Codex 记录")
        task = (
            "继续本会话的研究。先核对当前目录中已保存的进度和可能中断的工作，再继续实验。遵守原任务和限制。\n"
            + (d / "goal.md").read_text()
        )
        return launch(d, m, task + ("\n本轮补充说明：" + note if note else ""), note)


def edit(sid, name=None, archived=None):
    with guard:
        d = folder(sid)
        m = metadata(d)
        if name is not None:
            if not name.strip():
                raise ValueError("请填写会话名称")
            m["name"] = name.strip()[:100]
        if archived is not None:
            if m["turns"][-1]["status"] in ("running", "pausing"):
                raise ValueError("请先暂停会话")
            m["archived"] = archived
        save(d, m)
        index()
        return dict(id=sid)


def stop(sid=None):
    with guard:
        if (
            active is None
            or (sid is not None and sid != active.name)
            or proc.poll() is not None
        ):
            if sid is not None:
                raise ValueError("该会话未运行")
            return
        m = metadata(active)
        m["turns"][-1]["status"] = "pausing"
        save(active, m)
        os.killpg(proc.pid, signal.SIGINT)


def recover():
    # A previous server may have exited before recording a turn's result.
    for p in (DATA / "sessions").glob("*/*/session.json"):
        d = p.parent
        if not metadata(d)["turns"]:
            continue
        t = metadata(d)["turns"][-1]
        if t["status"] in ("running", "pausing"):
            try:
                os.kill(t["pid"], 0)
            except (KeyError, ProcessLookupError):
                finish(d, "interrupted")
            else:
                raise RuntimeError(f"仍有研究进程 {t['pid']}，请先结束该进程")


def history(sid, n):
    d = folder(sid)
    if not 1 <= n <= len(metadata(d)["turns"]):
        raise ValueError("轮次无效")
    return dict(activity=recent(turn_dir(d, n)))
