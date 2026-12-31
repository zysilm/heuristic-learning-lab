"""Small local experiment registry. Use only trusted code for development."""

import datetime, hashlib, json, os, platform, shutil, sqlite3, sys, time, traceback
from pathlib import Path
from contextlib import contextmanager, closing
import numpy as np
import mujoco

ROOT = Path(__file__).resolve().parents[3]
LAB = Path(os.environ.get("HL_DATA", ROOT / "data/hand/research")).resolve()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dump(obj):
    return json.dumps(
        obj,
        ensure_ascii=False,
        allow_nan=False,
        default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x),
    )


@contextmanager
def db():
    LAB.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(LAB / "lab.db", timeout=15)) as c, c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY AUTOINCREMENT, meta TEXT)"
        )
        c.execute("CREATE TABLE IF NOT EXISTS events(run INTEGER, data TEXT)")
        yield c


def history():
    with db() as c:
        return [
            json.loads(row[0])
            for row in c.execute("SELECT meta FROM runs ORDER BY id DESC")
        ]


def folder(i):
    return LAB / f"{int(i):06}"


def info(i, full=False):
    with db() as c:
        row = c.execute("SELECT meta FROM runs WHERE id=?", (i,)).fetchone()
        if not row:
            raise ValueError(f"Unknown experiment {i}")
        m = json.loads(row[0])
        if full:
            m["logs"] = [
                json.loads(r[0])
                for r in c.execute(
                    "SELECT data FROM events WHERE run=? ORDER BY rowid", (i,)
                )
            ]
            p = folder(i)
            m["source"] = (
                (p / "policy.py").read_text() if (p / "policy.py").exists() else ""
            )
            m["results"] = (
                json.loads((p / "results.json").read_text())
                if (p / "results.json").exists()
                else []
            )
            m["traces"] = sorted(
                int(x.stem) for x in p.glob("[0-9]*.npz") if x.stem.isdigit()
            )
        return m


def environment():
    return dict(
        python=sys.version.split()[0],
        platform=platform.platform(),
        numpy=np.__version__,
        mujoco=mujoco.__version__,
        hashes={
            s: sha(ROOT / s)
            for s in [
                "projects/hand/workspace/plant/scene.mjb",
                "projects/hand/workspace/plant/friction.npz",
                "projects/hand/workspace/arena.py",
                "research/hand/legacy/runner.py",
            ]
        },
    )


def compatible(saved):
    """Accept only audited moves and video-only changes to the pilot runner."""
    now = environment()
    if now == saved:
        return True
    legacy = dict(saved.get("hashes", {}))
    if now["hashes"].pop("research/hand/legacy/runner.py") != (
        "a6cb1dd47843c105e67a4dd88aa7416ef4f5fb7e34b4d5e8a27177962a22ff04"
    ):
        return False
    if "hlab/runner.py" in legacy:
        if legacy.pop("hlab/runner.py") != (
            "931615eb0a1104e0d128e61ac8650325f6e3013e278ba50d260617ac7c098004"
        ):
            return False
    elif legacy.pop("projects/hand/evaluation/runner.py", None) not in (
        "69930f4e6085e2c8ef75055474a1f33d26084d7388c047b4a76971d9a49f8074",
        "25048e992bf95a3ab284e6ee442f2b6091a7199c56245549f5b53d163431c022",
    ):
        return False
    remap = {
        k.replace("mac/arena/", "projects/hand/workspace/"): v
        for k, v in legacy.items()
    }
    return now == {**saved, "hashes": remap}


class Experiment:
    def __init__(self, name, parent=None, hypothesis=""):
        if parent is not None:
            info(parent)
        self.start = time.monotonic()
        with db() as c:
            self.id = c.execute("INSERT INTO runs(meta) VALUES(NULL)").lastrowid
            self.path = folder(self.id)
            self.path.mkdir()
            self.meta = dict(
                id=self.id,
                name=name,
                parent=parent,
                hypothesis=hypothesis,
                notes="",
                created=datetime.datetime.now()
                .astimezone()
                .isoformat(timespec="seconds"),
                status="running",
                bytes=0,
                steps=0,
                rate=None,
                trials=0,
                elapsed=0,
            )
            c.execute("UPDATE runs SET meta=? WHERE id=?", (dump(self.meta), self.id))
        self.save()

    def save(self, **changes):
        self.meta.update(changes)
        self.meta["elapsed"] = round(time.monotonic() - self.start, 4)
        raw = dump(self.meta)
        tmp = self.path / "manifest.tmp"
        tmp.write_text(raw)
        tmp.replace(self.path / "manifest.json")
        with db() as c:
            c.execute("UPDATE runs SET meta=? WHERE id=?", (raw, self.id))

    def snapshot(self, *files):
        dest = self.path / "sources"
        dest.mkdir(exist_ok=True)
        for f in files:
            target = dest / Path(f).name
            if target.exists() and sha(target) != sha(f):
                raise ValueError("snapshot name collision")
            shutil.copyfile(f, target)

    def log(self, data):
        event = {**data, "elapsed_s": round(time.monotonic() - self.start, 4)}
        raw = dump(event)
        with db() as c:
            c.execute("INSERT INTO events VALUES(?,?)", (self.id, raw))
        with (self.path / "events.jsonl").open("a") as f:
            print(raw, file=f)

    log_metrics = log

    def note(self, text):
        self.save(notes=(self.meta["notes"] + "\n" + text).strip())

    def run(self, policy, trials=8, duration=60, seed=0, workers=2, keep=2, seeds=None):
        steps = round(duration * 50)
        ids = (
            list(range(seed, seed + trials)) if seeds is None else list(map(int, seeds))
        )
        if not (
            1 <= steps <= 3000
            and ids
            and min(ids) >= 0
            and len(set(ids)) == len(ids)
            and 1 <= workers <= 32
            and keep >= 0
        ):
            raise ValueError("invalid duration, seeds, workers or keep")
        p = self.path / "policy.py"
        if p.exists():
            raise ValueError("one policy run per experiment")
        shutil.copyfile(policy, p)
        self.save(
            bytes=p.stat().st_size,
            policy_hash=sha(p),
            environment=environment(),
            steps=steps,
            seeds=ids,
            trials=len(ids),
            workers=workers,
            keep=keep,
        )
        return self.execute()

    def execute(self):
        from .runner import run

        m = self.meta
        p = self.path / "policy.py"
        if sha(p) != m["policy_hash"] or not compatible(m["environment"]):
            raise ValueError("policy or environment changed")
        result = run(p, m["seeds"], m["steps"], m["workers"], self.path, m["keep"])
        if sha(p) != m["policy_hash"]:
            raise ValueError("policy changed during execution")
        (self.path / "results.json").write_text(dump(result))
        rate = (
            sum(int(r["passed"]) for r in result) / len(result)
            if m["steps"] == 3000
            else None
        )
        self.save(rate=rate, control_steps=sum(r["steps"] for r in result))
        self.log(
            {
                "rate": rate,
                "mean_turns": np.mean([r["turns"] for r in result]),
                "warnings": sum(bool(r["warning"]) for r in result),
            }
        )
        return result

    def __enter__(self):
        return self

    def __exit__(self, typ, value, tb):
        if typ:
            self.log({"exception": "".join(traceback.format_exception(typ, value, tb))})
        self.save(status="failed" if typ else "completed")


def resume(i):
    ex = Experiment.__new__(Experiment)
    ex.id, ex.meta, ex.path = i, info(i), folder(i)
    if ex.meta["status"] == "completed":
        raise ValueError("already completed")
    ex.start = time.monotonic() - ex.meta["elapsed"]
    with ex:
        ex.save(status="running")
        ex.execute()
