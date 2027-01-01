<p align="center"><img src="src/ui/logo.svg" width="104" alt="HL Lab"></p>
<h1 align="center">HL Lab</h1>
<p align="center"><strong>Heuristic Learning Lab</strong><br>
Give Codex a research goal, watch the simulation and test the code it writes.</p>

<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="#experiments">Experiments</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#create-a-project">Create a project</a> ·
  <a href="docs/project-guide.md">Developer guide (中文)</a>
</p>

<p align="center">
  <img alt="Local dashboard" src="https://img.shields.io/badge/dashboard-local-24292f">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776ab">
  <a href="https://developers.openai.com/codex/cli/"><img alt="Codex CLI" src="https://img.shields.io/badge/agent-Codex_CLI-007361"></a>
</p>

Can a robot hand keep a pen spinning for a minute? Can a car parallel park without swinging too far into the road? HL Lab runs both experiments locally with Codex. Start the dashboard from the terminal and do the research in your browser.

- **Watch a run.** Follow Codex's commands and inspect simulation replays as it works.
- **Change the goal.** Pause a session, add a constraint and resume with the same files and conversation.
- **Compare rounds.** Inspect the code, download saved submissions and try them on the same scenario in Playground.
- **Run in parallel.** Give each session its own workspace while sharing your computer's resources and Codex allowance.

<p align="center"><img src=".github/readme/dashboard-en.png" width="920" alt="HL Lab session overview with a pen-spinning replay, research goal and recent activity"></p>

## Experiments

<!-- Add verified, normal-speed experiment clips beside their descriptions when available. -->

| Project | Research goal | Try in Playground |
| --- | --- | --- |
| [Dex5-S Pen Spinning](projects/hand/README.md) | Catch a randomly dropped pen and sustain full revolutions for 60 seconds with a compact controller. | Change the release pose and camera noise, then orbit the 3D replay to check both ends of the pen. |
| [Autonomous Parallel Parking](projects/chrono/README.md) | Park a Chrono Sedan without contact, leave even gaps and limit sudden acceleration. | Drag the car, change its heading and watch steering, pedals and gear selection in 3D replay. |

Playground runs use a copy of the session environment. They do not count toward independent evaluation.

## Quick start

Run HL Lab from a source checkout. Install Git, [uv](https://docs.astral.sh/uv/), [Node.js with npm](https://nodejs.org/), curl and [FFmpeg](https://ffmpeg.org/) with libx264. Sign in to the [Codex CLI](https://developers.openai.com/codex/cli/) before starting research. Only run trusted code. Policies run with your local permissions.

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
```

### macOS and Linux

Choose a setup command from the repository root. The default prepares the hand. **Parking requires an explicit Chrono setup.**

| First run | Setup command |
| --- | --- |
| Pen spinning (default) | `./hl setup` |
| Parallel parking | `./hl setup chrono` |
| Both experiments | `./hl setup && ./hl setup chrono` |
| Dashboard only | `./hl setup --minimal` |

After setup, start the dashboard with the same command each time.

```bash
./hl
```

### Windows PowerShell

```powershell
uv sync --locked --no-install-project --python 3.12
npm ci
npm run build
.\.venv\Scripts\python.exe -B -m src.prepare hand
.\.venv\Scripts\python.exe -B -m src
```

For parking, replace `hand` with `chrono` in the preparation command. Run it once for each project you want. To open just the dashboard, skip the preparation command.

### What gets installed?

- **Dashboard and hand.** The default macOS/Linux setup creates a Python 3.12 environment, builds the dashboard and downloads the Dex5-S model. On Windows the commands above perform these steps separately.
- **Parking.** Chrono needs several GB for a separate PyChrono environment, vehicle assets and a browser for rendering replays. Setup reuses Chrome when available. The 3D viewer requires WebGL 2. Chrono setup has been tested on Apple Silicon Macs. Other platforms need `micromamba` on PATH and a compatible PyChrono 10.0.0 build. Linux and Windows support is experimental.

### Run an experiment

The dashboard opens at [HL Lab](http://127.0.0.1:8765). Next time, run `./hl` from the repository root, or `.\.venv\Scripts\python.exe -B -m src` on Windows. Add `--no-browser` to print the URL only or `--port 8767` to change the port.

Projects live in `projects/`. Back up `data/sessions/` to keep session files, submitted policies and replays. The SQLite index alone cannot restore a session.

1. Choose a project and click **New session**. Enter a name, select a model and reasoning effort, then click **Start Goal**.
2. Watch **Overview** for replays or **Activity** for commands. Use **Pause** and **Resume** to steer the next round.
3. When a completed round has a saved submission, open **Playground**. Review the project before granting trust. Select a round if several are available, then run a trial.
4. Inspect **Files & code**, download the saved submission or generate a **Report**.

Use **中文** in the sidebar to switch the interface language. Project instructions and existing logs keep their original language.

## Create a project

Choose **New project** to generate an environment with Codex, copy an existing environment or start empty. **Compact** favors a small self-contained program. **Flexible** lets the project define the submission format. Video replay and Playground are enabled by default for Codex-generated projects.

For a more involved experiment, start with the [project skill](.agents/skills/create-project/SKILL.md) in Codex.

> $create-project Design a warehouse robot experiment. Let's discuss the simulator and how to measure success before writing files.

Review generated code before running it. For projects with a `prepare.py` installer, review the script and run `./hl setup <project-id>` (on Windows, use the preparation command above with the project ID). See the [developer guide](docs/project-guide.md) for workspace boundaries, evaluation and replay interfaces.

Each project can manage its own dependencies. Before including a project in HL Lab, maintainers review its installer and check whether it can reuse an existing simulator environment.
