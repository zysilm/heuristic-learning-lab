<p align="center"><img src="src/ui/logo.svg" width="104" alt="HL Lab"></p>
<h1 align="center">HL Lab</h1>
<p align="center"><strong>Heuristic Learning Lab</strong><br>
Set a research goal. Watch Codex run experiments, learn from the results and refine its approach.</p>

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

Can a robot hand keep a pen spinning for a minute? Can a car parallel park without swinging too far into the road? Can a hand pick up a pen and write 新年好? HL Lab runs these experiments locally with Codex. Start the dashboard from the terminal and do the research in your browser.

- **Try it in Playground.** Drop the pen at a different angle or move the car farther from the curb. Run the same scenario with policies from different rounds to see what changed.
- **Watch a run.** Follow Codex's commands and inspect simulation replays as it works.
- **Change the goal.** Pause a session, add a constraint and resume with the same files and conversation.
- **Download a policy.** Choose a round and download its saved policy as a ZIP to run locally with the project simulator.

<p align="center"><img src=".github/readme/dashboard-en.png" width="920" alt="HL Lab showing the third round of the Dex5-S experiment and its replay"></p>

## Experiments

The source checkout includes two [sessions](sessions/). Explore **three rounds of pen spinning** and **two rounds of parking** without starting a research job. The handwriting project starts with a fresh workspace.

| Project | Research goal | Try in Playground |
| --- | --- | --- |
| [Dex5-S Pen Spinning](projects/dex5s_pen_spinning/README.md) | Catch a randomly dropped pen and sustain full revolutions for 60 seconds with a compact controller. | Change the release pose and camera noise, then orbit the 3D replay to check both ends of the pen. |
| [DexWriting · Robotic Handwriting](projects/dexwriting_penmanship/README.md) | Pick up a randomly placed pen and write 新年好 on paper in one continuous trial. | Type a short Chinese or English target and compare the ink with each character. |
| [Chrono Parallel Parking](projects/chrono_parallel_parking/README.md) | Park a Chrono Sedan without contact, leave even gaps and limit sudden acceleration. | Drag the car, change its heading and watch steering, pedals and gear selection in 3D replay. |

Playground runs use a copy of the session environment. They do not count toward independent evaluation.

## Quick start

Run HL Lab from a source checkout. Install Git, [uv](https://docs.astral.sh/uv/), [Node.js with npm](https://nodejs.org/), curl and [FFmpeg](https://ffmpeg.org/) with libx264. Sign in to the [Codex CLI](https://developers.openai.com/codex/cli/) before starting research. Only run trusted code. Policies run with your local permissions.

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
```

Choose one setup command. In Windows PowerShell, use `.\hl.cmd` in place of `./hl`.

- `./hl setup dex5s_pen_spinning` sets up Dex5-S robotic hand simulation with MuJoCo.
- `./hl setup dexwriting_penmanship` installs the arm meshes for DexWriting in MuJoCo.
- `./hl setup chrono_parallel_parking` installs Project Chrono for vehicle dynamics and driving simulation.
- `./hl setup all` installs all simulation environments.

Run `./hl` to open the dashboard. Setup restores the sessions for the projects you selected. You can browse files, play videos, download submissions and try Playground without signing in to Codex.

### Continue a saved experiment

Open **Dex5-S Pen Spinning → Sustained Horizontal Pen Spinning** to compare the three controllers on the same drop. Under **Chrono Parallel Parking**, compare the two controllers by moving the car farther from the slot. The two sessions include 12 videos and 664 browsable files. **Activity** lets you page through all recorded commands, outputs and messages for each round.

Choose **Resume** to start round 4 or round 3 respectively. HL Lab reuses the local Codex thread when available. On a fresh clone it starts a new thread with the saved workspace, original goal, prior round requests and excerpts from the final replies. The original conversation stays on its creator's machine. Resume uses your Codex allowance.

### Share a session

Run `./hl pack <session-id>` on a stopped session. Review the resulting `sessions/<project-id>/<session-id>.zip` before sharing. It includes the original logs, which may contain local paths or sensitive output, the initial snapshot, working files, submissions and videos. It omits generated NumPy arrays outside the initial assets and frozen submission, render samples and caches. Some analyses may require regenerating their inputs.

Commit the ZIP alongside the project. Running `./hl setup <project-id>` restores it under `data/sessions/` only if that session ID is absent. Local progress survives repeated setup. Use `--force` with `pack` to replace an earlier export. Keep the full local session directory for backups.

### Run an experiment

The dashboard opens at [HL Lab](http://127.0.0.1:8765). Add `--no-browser` to print the URL only or `--port 8767` to change the port.

Projects live in `projects/`. Back up `data/sessions/` to keep session files, submitted policies and replays. The SQLite index alone cannot restore a session.

1. Choose a project and click **New session**. Enter a name, select a model and reasoning effort, then click **Start Goal**.
2. Watch **Overview** for replays or **Activity** for commands. Use **Pause** and **Resume** to steer the next round.
3. When a completed round has a saved submission, open **Playground**. Review the project before granting trust. Select a round if several are available, then run a trial.
4. In **Overview**, select a round under **Saved submission** and click **Download ZIP** or generate a **Report**.

Use **中文** in the sidebar to switch the interface language. Project instructions and existing logs keep their original language.

## Create a project

Choose **New project**, describe your research goal and click **Create project with Codex**. **Compact** favors a small self-contained program. **Flexible** lets the project define the submission format. Video replay and Playground are enabled by default.

For a more involved experiment, start with the [project skill](.agents/skills/create-project/SKILL.md) in Codex.

> $create-project Design a warehouse robot experiment. Let's discuss the simulator and how to measure success before writing files.

Review generated code before running it. For projects with a `prepare.py` installer, review the script and run `./hl setup <project-id>`. See the [developer guide](docs/project-guide.md) for workspace boundaries, evaluation and replay interfaces.

Each project can manage its own dependencies. Before including a project in HL Lab, maintainers review its installer and check whether it can reuse an existing simulator environment.
