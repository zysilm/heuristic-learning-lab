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
- **Run in parallel.** Give each session its own workspace while sharing your Mac's resources and Codex allowance.

<p align="center"><img src=".github/readme/dashboard-en.png" width="920" alt="HL Lab session overview with a pen-spinning replay, research goal and recent activity"></p>

## Experiments

<!-- Add verified, normal-speed experiment clips beside their descriptions when available. -->

| Project | Research goal | Try in Playground |
| --- | --- | --- |
| [Dex5-S Pen Spinning](projects/hand/README.md) | Catch a randomly dropped pen and sustain full revolutions for 60 seconds with a compact controller. | Change the release pose and camera noise, then orbit the 3D replay to check both ends of the pen. |
| [Autonomous Parallel Parking](projects/chrono/README.md) | Park a Chrono Sedan without touching nearby cars, mirrors or the curb. Requires a source checkout and `./hl setup chrono`. | Change the starting pose and inspect the trajectory and clearance. |
| [Autonomous Parallel Parking (old)](projects/parking/README.md) | Park without contact. Balance clearance from parked cars against outward swing. | Drag the car, change its heading or resize the space. Inspect the closest gap and the road width used. |

Playground trials use a separate copy of the session environment. They do not count toward independent evaluation.

## Quick start

Install [uv](https://docs.astral.sh/uv/), curl and [FFmpeg](https://ffmpeg.org/). Sign in to the [Codex CLI](https://developers.openai.com/codex/cli/) for research. The dashboard and simulators run locally. Policies run with your local permissions. Only run code you trust. Linux and Windows support is experimental.

### From a wheel

If you have the built wheel, run these commands from its directory. The dashboard is bundled, so users do not need Node.js. The package has not been published to PyPI.

```sh
uv tool install --python 3.12 ./hl_lab-0.1.0-py3-none-any.whl
hl setup
hl
```

The first setup installs both projects under `~/.hl-lab/projects/` and downloads the hand model. To start with parking alone, run `hl setup parking` instead. Repeating setup preserves existing project files and reuses the cached download. Sessions stay in `~/.hl-lab/data/` across tool upgrades.

### From source

Install [Node.js with npm](https://nodejs.org/) to build the dashboard. On macOS or Linux run the following in a terminal.

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
./hl setup
./hl
```

For Windows, run `npm ci`, `npm run build` and `uv build` from the checkout, then follow the wheel instructions in `dist/`. The source launcher keeps projects and data in the checkout. Use `./hl setup --minimal` to skip model downloads.

### Run an experiment

The browser opens [HL Lab](http://127.0.0.1:8765) automatically. Next time just run `hl` or `./hl` from source. Use `--no-browser` to print the URL only or `--port 8767` to change the port.

1. Choose a project and click **New session**. Enter a name, select a model and reasoning effort, then click **Start Goal**.
2. Watch **Overview** for replays or **Activity** for commands. Use **Pause** and **Resume** to steer the next round.
3. When a completed round has a saved submission, open **Playground**. Review the project before granting trust. Select a round if several are available, then run a trial.
4. Inspect **Files & code**, download the saved submission or generate a **Report**.

Use **中文** in the sidebar to switch the interface language. Project instructions and existing logs keep their original language.

## Create a project

Choose **New project** to generate an environment with Codex, copy an existing environment or start empty. **Compact** favors a small self-contained program. **Flexible** lets the project define the submission format. Video replay and Playground are enabled by default for Codex-generated projects.

For a more involved experiment, start with the [project skill](.agents/skills/create-project/SKILL.md) in Codex.

> $create-project Design a warehouse robot experiment. Let's discuss the simulator and how to measure success before writing files.

Review generated code before running it. For projects with an installer, review the script and run `hl setup <project-id>` (from source, `./hl setup <project-id>`). See the [developer guide](docs/project-guide.md) for workspace boundaries, evaluation and replay interfaces.
