"""Install the wheel in a disposable tool home. Never use live research data."""

import json
import os
from pathlib import Path
import shutil
import sqlite3
from contextlib import closing
import subprocess
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile


def check(directory, wheel):
    env = dict(
        os.environ,
        UV_TOOL_DIR=str(directory / "tools"),
        UV_TOOL_BIN_DIR=str(directory / "bin"),
        PYTHONUTF8="1",
    )
    env.pop("VIRTUAL_ENV", None)
    app = directory / "bin" / ("hl.exe" if os.name == "nt" else "hl")
    python = (
        directory
        / "tools/hl-lab"
        / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    subprocess.run(
        ["uv", "tool", "install", "--python", "3.12", wheel],
        env=env,
        cwd=directory,
        check=True,
        timeout=300,
    )
    # Use the package interpreter, no source imports or global Codex account.
    env.update(
        HOME=str(directory),
        USERPROFILE=str(directory),
        CODEX_HOME=str(directory / "codex"),
    )

    def run(*cmd, cwd=directory, ok=True):
        result = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            timeout=300,
            text=True,
            encoding="utf-8",
            capture_output=True,
        )
        if ok and result.returncode:
            raise RuntimeError(f"{cmd} failed\n{result.stdout}\n{result.stderr}")
        return result

    home = directory / ".hl-lab"
    assert "HL Lab" in run(app, "--version").stdout
    before = run(app, "--no-browser", ok=False)
    assert before.returncode and "hl setup" in before.stderr
    run(app, "setup", "dex5s_pen_spinning")
    chrono = home / "projects/chrono_parallel_parking"
    hand = home / "projects/dex5s_pen_spinning"
    assert hand.is_dir() and not chrono.exists()
    (saved,) = (home / "data/sessions" / hand.name).iterdir()
    assert not (home / "data/sessions" / chrono.name).exists()
    sentinel = saved / "work/user-note"
    sentinel.parent.mkdir(exist_ok=True)
    sentinel.write_text("keep")
    for _ in range(2):
        result = run(app, "setup", "dex5s_pen_spinning", ok=False)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
    assert sentinel.read_text() == "keep"
    assert (hand / "workspace/plant/scene.mjb").stat().st_size
    run(
        python,
        "-B",
        "-c",
        "from arena import world; import numpy as np\nwith world(1,seed=1) as w: w.step(np.zeros((1,22)))",
        cwd=hand / "workspace",
    )
    assert not chrono.exists()
    writing = home / "projects/panda_allegro_handwriting"
    run(app, "setup", writing.name)
    run(
        python, "-B", "-c",
        "from arena import World; w=World(seed=7); w.step(w.home); w.finish()",
        cwd=writing / "workspace",
    )
    assert (writing / "evaluation/judge.py").is_file()
    assert not (writing / "workspace/judge.py").exists()
    # Add the parking fixture for browser checks without downloading PyChrono.
    run(python, "-c", "from hl_lab.prepare import install_projects, restore_sessions; "
        "install_projects('chrono_parallel_parking'); restore_sessions('chrono_parallel_parking')")
    assert (chrono / "visualization/film.html").is_file()
    assert not (chrono / "workspace/chrono.ready").exists()
    run(
        python,
        "-B",
        "-c",
        "import parking; assert parking.SCORE_VERSION == 3; parking.scenario(7)",
        cwd=chrono / "workspace",
    )
    if "--chrono" in sys.argv:
        run(app, "setup", "chrono_parallel_parking")
        test = directory / "case"
        test.mkdir()
        nominal = test / "nominal"
        nominal.mkdir()
        fixture = nominal / "policy.py"
        fixture.write_text("def act(obs): return (-.4,.1,0,-1,0)")
        launch = [python, "-B", chrono / "workspace/run.py", "-IB"]
        rows = run(
            *launch, chrono / "workspace/parking.py", fixture, "--seed", "7", cwd=test
        )
        assert json.loads(rows.stdout.splitlines()[0])["status"] == "collision"
        checked = run(
            *launch,
            chrono / "evaluation/check.py",
            nominal,
            "--seed",
            "7",
            "--count",
            "1",
        )
        assert json.loads(checked.stdout.splitlines()[0])["status"] == "collision"
        if not shutil.which("ffmpeg"):
            from imageio_ffmpeg import get_ffmpeg_exe

            target = directory / "bin" / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
            shutil.copy(get_ffmpeg_exe(), target)
            env["PATH"] = str(target.parent) + os.pathsep + env["PATH"]
        run(python, "-IB", chrono / "visualization/render.py", test, test / "output")
        assert (test / "output/04 Replay.mp4").stat().st_size > 2000

    with subprocess.Popen(
        [app, "--port", "0", "--no-browser"],
        cwd=directory,
        env=env,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
    ) as proc:
        try:
            line = proc.stdout.readline()
            assert line.startswith("HL Lab  http://127.0.0.1:"), line
            url = line.split()[-1]

            def get(path):
                with urlopen(url + path, timeout=8) as response:
                    return response.read()

            assert b"app.js" in get("")
            assert get("app.js") and get("app.css")
            sessions = json.loads(get("api/sessions"))
            assert len(sessions) == 3
            with closing(sqlite3.connect(home / "data/hl_lab.db")) as db:
                indexed = db.execute("SELECT id, project, status, record FROM sessions").fetchall()
            assert len(indexed) == 3
            assert {(i, p, status, json.loads(record)["name"]) for i, p, status, record in indexed} == {
                (s["id"], s["project"], s["status"], s["name"]) for s in sessions
            }
            assert {s["project"]: len(s["turns"]) for s in sessions} == {hand.name: 3, chrono.name: 2, writing.name: 1}
            for session in sessions:
                root = home / "data/sessions" / session["project"] / session["id"]
                for i in range(1, len(session["turns"]) + 1):
                    with ZipFile(root / "turns" / f"{i:04d}" / "artifact.zip") as submission:
                        assert submission.read("policy.py")
            projects = json.loads(get("api/projects"))
            assert {p["id"] for p in projects} == {"dex5s_pen_spinning", "chrono_parallel_parking", writing.name}
            assert all(p["renderer"] and p["playground"] for p in projects)
            conflict = run(
                app, "--port", url.split(":")[-1].rstrip("/"), "--no-browser", ok=False
            )
            assert conflict.returncode and "busy" in conflict.stderr, conflict.stderr
            if "--browser" in sys.argv:
                from playwright.sync_api import sync_playwright

                with sync_playwright() as pw:
                    browser = pw.chromium.launch(channel="chrome", headless=True)
                    page = browser.new_page()
                    page.set_default_timeout(12000)
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.goto(url)
                    page.get_by_text(
                        "Chrono Parallel Parking", exact=True
                    ).first.click()
                    page.get_by_role("button", name="New project", exact=True).click()
                    for option in ("visualization", "playground"):
                        assert (
                            page.locator(f"select[name={option}]").input_value()
                            == "required"
                        )
                    assert not errors, errors
                    browser.close()
        finally:
            if os.name == "nt":
                subprocess.run(["taskkill.exe", "/F", "/T", "/PID", str(proc.pid)])
            else:
                proc.terminate()
            proc.wait(timeout=10)
    print("Release smoke test passed", flush=True)


if __name__ == "__main__":
    (wheel,) = Path("dist").resolve().glob("*.whl")
    with ZipFile(wheel) as archive:
        files = set(archive.namelist())
        assert "hl_lab/bundle/.agents/skills/create-project/SKILL.md" in files
        assert "hl_lab/bundle/schemas/presentation.json" in files
        assert {f for f in files if f.startswith("hl_lab/bundle/sessions/") and not f.endswith("/")} == {
            "hl_lab/bundle/sessions/dex5s_pen_spinning/20270101-015726-7f2628.zip",
            "hl_lab/bundle/sessions/chrono_parallel_parking/20270101-030714-487edc.zip",
            "hl_lab/bundle/sessions/panda_allegro_handwriting/20270101-165415-517bb5.zip",
        }
        writing = "hl_lab/bundle/projects/panda_allegro_handwriting/"
        assert writing + "workspace/target.png" in files
        for name in ("kai.png", "han.png", "latin.png", "cells.json"):
            assert writing + "workspace/examples/" + name in files
        assert not any(f.startswith(writing) and f.endswith(".ttf") for f in files)
        assert writing + "workspace/robot/panda_allegro_pbds.xml" in files
        assert writing + "evaluation/judge.py" in files
        assert writing + "evaluation/hanzi_medians.json" not in files
        assert writing + "evaluation/strokes.py" not in files
        assert writing + "workspace/quality.py" in files
        assert not any(f.startswith(writing + "workspace/robot/assets/") for f in files)
        assert all(
            "/data/" not in f
            and not f.endswith((".mjb", ".db", ".npz", ".pyc", ".ready"))
            for f in files
        )
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp).resolve(), wheel)
