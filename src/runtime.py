"""Filesystem projects and supervised local Codex sessions."""

from contextlib import closing
from functools import lru_cache
import sys
import datetime, hashlib, json, os, re, secrets, shutil, sqlite3, subprocess, threading, tomllib
from pathlib import Path

from .platform_io import invalid_link, process_exists, stop_group

GOAL_LIMIT = 4000

CODE = Path(__file__).resolve().parent
INSTALLED = (CODE / "bundle").is_dir()
ROOT = CODE / "bundle" if INSTALLED else CODE.parent
HOME = (Path.home() / ".hl-lab").resolve() if INSTALLED else ROOT
PROJECTS = HOME / "projects"
DATA = HOME / "data"
ID = re.compile("[a-z][a-z0-9_-]{0,62}")
guard = threading.RLock()
processes: dict[str, tuple[Path, subprocess.Popen]] = {}


INTERFACES = {
    "visualization": ("visualization/render.py",),
    "playground": ("playground/index.html",),
}


def validate_interfaces(d, options):
    for name, mode in options.items():
        folder = d / name
        if mode == "off":
            if folder.exists():
                raise ValueError(f"{name} was disabled but generated")
        else:
            for path in INTERFACES[name]:
                if not (d / path).is_file() or not (d / path).read_bytes().strip():
                    raise ValueError(f"Missing project entry: {path}")


def read_project(d):
    if not ID.fullmatch(d.name) or d.is_symlink():
        raise ValueError("项目标识无效")
    for f in ("GOAL.md", "workspace", "project.toml"):
        if (d / f).is_symlink():
            raise ValueError("入口不能是链接")
    from .media import renderer

    c = tomllib.loads((d / "project.toml").read_text(encoding="utf-8"))
    if not (d / "workspace").is_dir() or c.get("id", d.name) != d.name:
        raise ValueError("项目目录不完整")
    project = dict(
        id=d.name,
        name=c.get("name", d.name),
        nameEn=c.get("name_en"),
        language=c.get("language", "zh"),
        goal=(d / "GOAL.md").read_text(encoding="utf-8"),
        template=c.get("template", "custom"),
        artifact=c.get("artifact", "compact"),
        renderer=renderer(d.name) is not None,
        playground=(d / "playground/index.html").is_file()
        and not any(
            (d / "playground" / path).is_symlink()
            for path in (".", "index.html", "server.py")
        ),
        copyable=c.get("copyable") is True,
        requiredFiles=required_files(c),
    )
    project["goalLengths"] = goal_lengths(
        d, [], initial_goal(project), project["language"] == "en"
    )
    return project


def projects():
    out = []
    for d in sorted(PROJECTS.glob("*")):
        try:
            out.append(read_project(d))
        except (ValueError, OSError, TypeError):
            continue
    return out


def copy_workspace(src, dst):
    if invalid_link(src) or any(
        invalid_link(p) or not (p.is_dir() or p.is_file()) for p in src.rglob("*")
    ):
        raise ValueError("工作区只接受普通文件和目录")
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(
            "__pycache__", ".venv", ".git", "*.db", "*.sqlite*", ".DS_Store"
        ),
    )


def models():
    try:
        job = subprocess.run(
            [sys.executable, "-IB", str(CODE / "goal_runner.py"), "--models"],
            timeout=15,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        return json.loads(job.stdout)
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        raise ValueError(
            "无法获取本机 Codex 模型，请检查登录状态和 CLI 版本。"
        ) from exc


def validate_model(model, effort):
    if not model and not effort:
        return
    if not any(
        row["id"] == model and effort in row["efforts"] for row in models()["models"]
    ):
        raise ValueError("该模型或推理强度不可用，请重新选择。")


def invoke(task, work, log, thread=None, model="", effort="", english=False):
    env = os.environ.copy()
    for k in ("CODEX_THREAD_ID", "PYTHONPATH"):
        env.pop(k, None)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    (log / "goal.md").write_text(task, encoding="utf-8")
    with (log / "agent.jsonl").open("w") as out, (log / "stderr.log").open("w") as err:
        if log.parent.name == "builds":
            cmd = [
                "codex",
                "exec",
                "--no-read-memories",
                "--no-subagents",
                "--web-search",
                "disabled",
                "--ephemeral",
                "--ignore-user-config",
                "--sandbox",
                "workspace-write",
                "--skip-git-repo-check",
                "--json",
            ]
        else:
            env["HL_LANGUAGE"] = "en" if english else "zh"
            cmd = [sys.executable, "-IB", str(CODE / "goal_runner.py")]
            if model:
                cmd.extend(["--model", model, effort])
            if thread:
                cmd.extend(["resume", thread])
        return subprocess.Popen(
            [*cmd, task],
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
        stop_group(p)
        p.wait()
        return "timeout"


def required_files(config):
    paths = config.get("required_files", [])
    if not isinstance(paths, list) or any(
        not isinstance(name, str)
        or not Path(name).parts
        or Path(name).is_absolute()
        or ".." in Path(name).parts
        for name in paths
    ):
        raise ValueError("Invalid required_files in project.toml")
    return paths


def check_assets(project, meta):
    workspace = project / "workspace"
    for name in meta["requiredFiles"]:
        file = workspace / name
        if file.resolve() != workspace.resolve() / name or not file.is_file():
            raise ValueError(f"Missing workspace file {name}. Run {'hl' if INSTALLED else './hl'} setup {project.name}")


def copy_environment(source, draft):
    if not (source / "project.toml").is_file():
        raise ValueError("未知模板")
    meta = read_project(source)
    if not meta["copyable"]:
        raise ValueError("未知模板")
    check_assets(source, meta)
    copy_workspace(source / "workspace", draft / "workspace")
    if meta["renderer"]:
        copy_workspace(source / "visualization", draft / "visualization")
    for name in ("prepare.py", ".gitignore"):
        file = source / name
        if file.is_symlink():
            raise ValueError("Linked project file")
        if file.is_file():
            shutil.copyfile(file, draft / name)
    with (draft / "project.toml").open("a", encoding="utf-8") as out:
        out.write(f'required_files = {json.dumps(meta["requiredFiles"], ensure_ascii=False)}\n')
    (draft / "README.md").write_text(
        f"Environment copied from `{source.name}`. See [GOAL.md](GOAL.md) for this project's objective.\n", encoding="utf-8"
    )


def create(req):
    goal = req["goal"].strip()
    id = req.get("id", "").strip() or "project-" + secrets.token_hex(4)
    if not ID.fullmatch(id) or not goal:
        raise ValueError("请填写目标和合法项目 ID")
    name = req.get("name", "").strip() or goal.splitlines()[0][:40]
    t = req.get("template", "blank")
    # Older clients sent the source id directly.
    if not isinstance(t, str) or not ID.fullmatch(t.removeprefix("copy:")):
        raise ValueError("未知模板")
    preference = req.get("artifact", "compact")
    if preference not in ("compact", "free"):
        raise ValueError("Invalid artifact preference")
    options = {k: req.get(k, "required") for k in INTERFACES}
    if any(v not in ("required", "off") for v in options.values()):
        raise ValueError("Invalid interface preference")
    if t != "codex" and any(k in req for k in INTERFACES):
        raise ValueError("Interface choices require Codex generation")
    dest = PROJECTS / id
    if dest.exists() or dest.is_symlink():
        raise ValueError("项目已存在")
    job = DATA / "builds" / secrets.token_hex(8)
    d = job / "draft"
    d.mkdir(parents=True)
    (d / "GOAL.md").write_text(goal + "\n", encoding="utf-8")
    (d / "project.toml").write_text(
        f'id = "{id}"\nname = {json.dumps(name, ensure_ascii=False)}\ntemplate = "{t}"\nartifact = "{preference}"\n', encoding="utf-8"
    )
    if t == "codex":
        with (d / "project.toml").open("a", encoding="utf-8") as out:
            for key, mode in options.items():
                out.write(f'{key} = "{mode}"\n')
    if t not in ("codex", "blank"):
        copy_environment(PROJECTS / t.removeprefix("copy:"), d)
    elif t == "blank":
        (d / "workspace").mkdir()
        (d / "workspace/.gitkeep").touch()
    else:
        (d / "workspace").mkdir()
        skill = ROOT / ".agents/skills/create-project"
        task = (
            "Autonomous mode. Build in this draft only. Read GOAL.md as a creation brief and replace it with a researcher-facing goal. Read project.toml. No network or external files. Use the user's language. Artifact preference: "
            + preference
            + ". Keep project.toml unchanged.\n"
            + f"visualization={options['visualization']}, playground={options['playground']}.\n"
            + "\n".join(
                (skill / f).read_text(encoding="utf-8")
                for f in ("SKILL.md", "references/design.md", "references/delivery.md")
            )
        )
        if wait_for_project_build(invoke(task, d, job), 300) != "completed":
            raise ValueError("Codex 创建未完成，请检查 data/builds")
        if not all(
            (d / f).is_file() and (d / f).read_text(encoding="utf-8").strip()
            for f in ("workspace/TASK.md", "README.md", "GOAL.md")
        ):
            raise ValueError("缺少任务书、目标或说明，请检查草稿")
    if any(
        p.is_symlink() or p.suffix in (".db", ".sqlite", ".sqlite3")
        for p in d.rglob("*")
    ):
        raise ValueError("项目不能包含链接或数据库")
    if dest.exists():
        raise ValueError("项目已存在")
    cfg = tomllib.loads((d / "project.toml").read_text(encoding="utf-8"))
    if (
        cfg.get("id") != id
        or cfg.get("template") != t
        or cfg.get("artifact") != preference
    ):
        raise ValueError("Unexpected project metadata")
    if t == "codex":
        if any(cfg.get(k) != v for k, v in options.items()):
            raise ValueError("Unexpected interface preferences")
        validate_interfaces(d, options)
    required_files(cfg)
    PROJECTS.mkdir(exist_ok=True)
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
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(d / "session.json")


def metadata(d):
    return json.loads((d / "session.json").read_text(encoding="utf-8"))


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


def goal_info(log):
    path = log / "agent.jsonl"
    first = next(lines(path), {})
    if not first.get("model"):
        return {}
    info = dict(model=first["model"], effort=first.get("effort"))
    for event in lines(path, tail=131072):
        if event.get("number"):
            info["steps"] = event.get("number")
        elif event.get("type") == "goal.ended":
            info.update(steps=event["turns"], outcome=event["status"])
    return info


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
            goal=(d / "goal.md").read_text(encoding="utf-8"),
            events=events,
            activity=recent(d),
            status=(d / "status").read_text(encoding="utf-8") if (d / "status").exists() else "running",
        )
    m = metadata(d)
    if not m["turns"]:
        return None
    log = turn_dir(d, len(m["turns"]))
    if m["turns"][-1].get("mode") == "goal" and not m["turns"][-1].get("ended"):
        m["turns"][-1].update(goal_info(log))
    goal = (d / "goal.md").read_text(encoding="utf-8")
    resumable = can_resume(d, m)
    return dict(
        canResume=resumable,
        **m,
        id=d.name,
        project=d.parent.name,
        goal=goal,
        goalLengths=goal_lengths(
            d, m["turns"], resume_goal(goal, m), m.get("language") == "en"
        ) if resumable else None,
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
    with closing(sqlite3.connect(DATA / "hl_lab.db")) as c, c:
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
    samples = d / "work" / ".hl-preview"
    if samples.is_dir() and not samples.is_symlink():
        try:
            samples.rename(log / "samples")
        except OSError:
            pass
    tid = thread_id(log)
    first = next(lines(log / "agent.jsonl"), {})
    replaced = first.get("replaced_thread")
    if tid and (not m["thread"] or (replaced == m["thread"] and first.get("thread_id") == tid)):
        m["thread"] = tid
    elif tid and tid != m["thread"]:
        state = "failed"
        turn["error"] = "Codex 返回了不同的会话 ID，已保留原 ID。"
    if turn.get("mode") == "goal":
        turn.update(goal_info(log))
        if state == "completed":
            state = {
                "complete": "achieved",
                "paused": "paused",
                "blocked": "blocked",
                "usageLimited": "limited",
                "budgetLimited": "limited",
            }.get(turn.get("outcome"), "interrupted")
    from .artifacts import snapshot

    try:
        artifact = snapshot(d / "work", log)
        if artifact:
            turn["artifact"] = artifact
    except (OSError, ValueError, RuntimeError) as exc:
        turn["artifactError"] = str(exc)
    turn.update(status=state, ended=now())
    m["updated"] = turn["ended"]
    save(d, m)


def watch(p, d):
    from .media import schedule

    stop_sampling = threading.Event()
    schedule(d, turn_dir(d, len(metadata(d)["turns"])), stop_sampling)
    code = p.wait()
    with guard:
        if processes.get(d.name) != (d, p):
            stop_sampling.set()
            return
        try:
            paused = metadata(d)["turns"][-1]["status"] == "pausing"
            finish(d, "paused" if paused else ("completed" if code == 0 else "failed"))
        finally:
            del processes[d.name]
            stop_sampling.set()
        index()


def numbered_prompt(d, turns, task, english=False):
    """Label the current turn. Only older, unnumbered turns need matching hints."""
    number = len(turns) + 1
    pattern = "[HL Lab Round {}]" if english else "【HL Lab 第 {} 轮】"
    header = pattern.format(number)
    if turns:
        previous = turn_dir(d, number - 1) / "goal.md"
        if previous.is_file() and previous.read_text(encoding="utf-8").startswith(
            pattern.format(number - 1)
        ):
            return header + "\n\n" + task
    hints = []
    for n, turn in enumerate(turns, 1):
        log = turn_dir(d, n)
        messages = (
            item["message"] for item in reversed(recent(log)) if item.get("message")
        )
        anchor = " ".join(next(messages, "").split())[:72]
        if english:
            label = {"completed": "completed", "paused": "paused"}.get(
                turn["status"], "interrupted"
            )
            hints.append(f"Round {n} ({label})" + (f' "{anchor}…"' if anchor else ""))
            continue
        label = "已结束" if turn["status"] == "completed" else "未正常结束"
        if turn["status"] == "paused":
            label = "已暂停"
        hints.append(f"第 {n} 轮（{label}）" + (f"「{anchor}…」" if anchor else ""))
    if hints:
        title = (
            "Earlier rounds (opening words of the last reply for reference)"
            if english
            else "旧轮次对照（末条回复开头，仅供定位）"
        )
        header += "\n" + title + "\n" + "\n".join(hints)
    return header + "\n\n" + task


def initial_goal(meta):
    return (
        meta["goal"]
        + "\nSubmit the chosen result in freeze/nominal/. Follow explicit project constraints. "
        + (
            "Prefer one small self-contained file, including all task-specific parameters, after meeting the task objective."
            if meta["artifact"] == "compact"
            else "Use the file format and number of files best suited to this task."
        )
        + (
            "\nUse only research materials in this directory. Do not access parent directories, "
            "the network, or existing solutions. Start now, choose your own methods and stages, "
            "and follow the task specification."
            if meta["language"] == "en"
            else "\n仅使用当前目录中的研究材料，不访问上级目录、网络或已有答案。立即执行研究，方法与阶段自行决定。遵守任务书。"
        )
    )


def resume_goal(goal, m):
    return (
        "Resume research in this session. Check saved progress and any interrupted work "
        "in the current directory before continuing. Follow the original task and constraints.\n"
        if m.get("language") == "en"
        else "继续本会话的研究。先核对当前目录中已保存的进度和可能中断的工作，再继续实验。遵守原任务和限制。\n"
    ) + goal


def round_prompt(d, turns, task, note, english):
    if note:
        task += (
            "\nAdditional instructions for this round: "
            if english
            else "\n本轮补充说明："
        ) + note
    return numbered_prompt(d, turns, task, english) + (
        "\n\nFollow the research goal and constraints above. Verify the result against the project "
        "requirements. Mark the Goal complete only when supported by evidence. After an interim "
        "report or batch of experiments, continue independently if the goal remains unmet and "
        "promising approaches remain. If you cannot proceed, explain the specific obstacle and "
        "mark the Goal blocked."
        if english
        else "\n\n以上是本会话的研究目标与限制。按项目要求验证结果，只有证据支持目标已达成时才将 Goal 标记为完成。"
        "阶段性报告或一批实验结束后，若目标尚未达到且仍有可行的研究方向，请自行继续。"
        "如确实无法继续，请说明具体阻碍并将 Goal 标记为受阻。"
    )


def goal_lengths(d, turns, task, english):
    return dict(
        limit=GOAL_LIMIT,
        base=len(round_prompt(d, turns, task, "", english)),
        withNote=len(round_prompt(d, turns, task, "x", english)) - 1,
    )


def launch(d, m, task, note, model, effort):
    log = turn_dir(d, len(m["turns"]) + 1)
    log.mkdir(parents=True)
    if (PROJECTS / d.parent.name / "visualization/render.py").is_file():
        (d / "work" / ".hl-preview").mkdir(exist_ok=True)
    m["updated"] = now()
    m["turns"].append(
        dict(started=m["updated"], status="running", note=note, mode="goal")
    )
    if model:
        m["turns"][-1].update(requestedModel=model, requestedEffort=effort)
    save(d, m)
    if not (d / "goal.md").exists():
        (d / "goal.md").write_text(task, encoding="utf-8")
    english = m.get("language") == "en"
    task = round_prompt(d, m["turns"][:-1], task, note, english)
    try:
        opts = dict(model=model, effort=effort) if model else {}
        if m["thread"]:
            opts["thread"] = m["thread"]
        if english:
            opts["english"] = True
        proc = invoke(task, d / "work", log, **opts)
    except OSError:
        finish(d, "failed")
        raise
    processes[d.name] = (d, proc)
    m["turns"][-1]["pid"] = proc.pid
    save(d, m)
    threading.Thread(target=watch, args=(proc, d), daemon=False).start()
    return dict(id=d.name)


def start(id, name="", note="", model="", effort=""):
    validate_model(model, effort)
    if not ID.fullmatch(id):
        raise ValueError("项目 ID 无效")
    with guard:
        src = PROJECTS / id
        meta = read_project(src)
        check_assets(src, meta)
        key = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)
        dest = DATA / "sessions" / id / key
        snap = dest / "initial"
        snap.mkdir(parents=True)
        for f in ["project.toml", "GOAL.md"]:
            shutil.copy2(src / f, snap)
        copy_workspace(src / "workspace", snap / "workspace")
        copy_workspace(snap / "workspace", dest / "work")
        hashes = {
            p.relative_to(snap).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in snap.rglob("*")
            if p.is_file()
        }
        (dest / "snapshot.json").write_text(json.dumps(hashes))
        goal = initial_goal(meta)
        m = dict(
            language=meta["language"],
            name=name.strip()[:100]
            or ("Research " if meta["language"] == "en" else "研究 ")
            + key[4:8]
            + " · "
            + key[9:15],
            archived=False,
            thread=None,
            turns=[],
        )
        return launch(
            dest,
            m,
            goal,
            note,
            model,
            effort,
        )


def can_resume(d, m):
    work = d / "work"
    return not m.get("archived") and work.is_dir() and not invalid_link(work)


def resume(sid, note="", model="", effort=""):
    validate_model(model, effort)
    with guard:
        d = folder(sid)
        m = metadata(d)
        if sid in processes or m["turns"][-1]["status"] in ("running", "pausing"):
            raise ValueError("该会话正在运行或暂停中")
        if not can_resume(d, m):
            raise ValueError("需要未归档的会话和可用的研究工作目录")
        task = resume_goal((d / "goal.md").read_text(encoding="utf-8"), m)
        return launch(
            d,
            m,
            task,
            note,
            model,
            effort,
        )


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
    """Pause one session, or all managed sessions during server shutdown."""
    with guard:
        if sid is not None and sid not in processes:
            raise ValueError("该会话未运行")
        targets = processes.values() if sid is None else [processes[sid]]
        for d, proc in targets:
            if proc.poll() is not None:
                if sid is not None:
                    raise ValueError("该会话未运行")
                continue
            m = metadata(d)
            if m["turns"][-1]["status"] == "pausing":
                continue
            try:
                stop_group(proc, interrupt=True)
            except ProcessLookupError:
                continue
            m["turns"][-1]["status"] = "pausing"
            save(d, m)


def recover():
    # A previous server may have exited before recording a turn's result.
    for p in (DATA / "sessions").glob("*/*/session.json"):
        d = p.parent
        if not metadata(d)["turns"]:
            continue
        t = metadata(d)["turns"][-1]
        if t["status"] in ("running", "pausing"):
            if not t.get("pid") or not process_exists(t["pid"]):
                finish(d, "interrupted")
            else:
                raise RuntimeError(f"仍有研究进程 {t['pid']}，请先结束该进程")


def history(sid, n):
    d = folder(sid)
    if not 1 <= n <= len(metadata(d)["turns"]):
        raise ValueError("轮次无效")
    return dict(activity=recent(turn_dir(d, n)))
