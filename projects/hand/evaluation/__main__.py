import argparse, difflib, subprocess
from . import *
from . import __doc__


def cli():
    p = argparse.ArgumentParser(prog="hl", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("run")
    s.add_argument("policy", type=Path)
    for k, t, d in [
        ("trials", int, 8),
        ("duration", float, 60),
        ("seed", int, 0),
        ("workers", int, 2),
        ("keep", int, 2),
        ("parent", int, None),
        ("name", str, None),
        ("hypothesis", str, ""),
        ("note", str, ""),
    ]:
        s.add_argument("--" + k, type=t, default=d)
    for k in ["list", "best"]:
        sub.add_parser(k)
    for k in ["show", "resume", "reproduce", "freeze", "replay"]:
        s = sub.add_parser(k)
        s.add_argument("id", type=int)
        if k == "replay":
            s.add_argument("--seed", type=int, required=True)
    for k in ["diff", "compare"]:
        s = sub.add_parser(k)
        s.add_argument("a", type=int)
        s.add_argument("b", type=int)
    sub.add_parser("dashboard").add_argument("--port", type=int, default=8766)
    a = p.parse_args()
    cmd = a.command
    if cmd == "dashboard":
        from .web import serve

        return serve(a.port)
    if cmd == "run":
        with Experiment(a.name or a.policy.stem, a.parent, a.hypothesis) as e:
            print("Experiment", e.id, flush=True)
            e.run(a.policy, a.trials, a.duration, a.seed, a.workers, a.keep)
            if a.note:
                e.note(a.note)
        print(dump(e.meta))
    if cmd in ("list", "best"):
        rows = history()
        if cmd == "best":
            rows = sorted(
                [
                    m
                    for m in rows
                    if m["rate"] is not None and m["status"] == "completed"
                ],
                key=lambda m: (-m["rate"], m["bytes"]),
            )[:1]
        for m in rows:
            print(
                m["id"],
                m["name"],
                m["status"],
                m["trials"],
                "drops",
                m["bytes"],
                "bytes",
                m["rate"] if m["rate"] is not None else "unscored",
            )
    if cmd == "show":
        print(dump(info(a.id, True)))
    if cmd == "resume":
        resume(a.id)
    if cmd == "reproduce":
        m = info(a.id)
        src = folder(a.id) / "policy.py"
        if sha(src) != m["policy_hash"] or not compatible(m["environment"]):
            raise ValueError("snapshot or environment changed")
        with Experiment(m["name"] + " · repeat", a.id, m["hypothesis"]) as e:
            if (src.parent / "isolated").exists():
                (e.path / "isolated").touch()
            r = e.run(
                src,
                duration=m["steps"] / 50,
                seeds=m["seeds"],
                workers=m["workers"],
                keep=m["keep"],
            )
            same = json.loads(dump(r)) == info(a.id, True)["results"]
            e.log({"matches_parent": same})
            print(e.id, "identical:", same)
    if cmd == "freeze":
        m = info(a.id)
        src = folder(a.id) / "policy.py"
        if m["status"] != "completed" or sha(src) != m["policy_hash"]:
            raise ValueError("invalid snapshot")
        subprocess.run(
            [sys.executable, "-m", "projects.hand.evaluation.judge", "freeze", src],
            check=True,
        )
    if cmd == "replay":
        from .web import movie

        m = info(a.id, True)
        path = folder(a.id)
        if not (path / f"{a.seed}.npz").exists():
            from .runner import run

            if (
                a.seed not in m["seeds"]
                or sha(path / "policy.py") != m["policy_hash"]
                or not compatible(m["environment"])
            ):
                raise ValueError("unknown seed or snapshot changed")
            import tempfile

            with tempfile.TemporaryDirectory(dir=path) as d:
                if (path / "isolated").exists():
                    (Path(d) / "isolated").touch()
                r = run(path / "policy.py", [a.seed], m["steps"], 1, Path(d), 1)
                if r[0] not in m["results"]:
                    raise ValueError("replay differs from original")
                shutil.move(Path(d) / f"{a.seed}.npz", path)
        print(movie(a.id, a.seed))
    if cmd in ("diff", "compare"):
        x, y = info(a.a, True), info(a.b, True)
        if cmd == "diff":
            print(
                "".join(
                    difflib.unified_diff(
                        x["source"].splitlines(True),
                        y["source"].splitlines(True),
                        str(a.a),
                        str(a.b),
                    )
                )
            )
        else:
            if x["steps"] != y["steps"]:
                raise ValueError("different durations")
            old = {r["seed"]: r for r in x["results"]}
            pairs = [(old[r["seed"]], r) for r in y["results"] if r["seed"] in old]
            if not pairs:
                raise ValueError("no paired seeds")
            print("seed   old turns   new turns    old pass   new pass")
            for i, j in pairs:
                print(i["seed"], i["turns"], j["turns"], i["passed"], j["passed"])


if __name__ == "__main__":
    cli()
