<p align="center"><img src="src/ui/logo.svg" width="104" alt="HL Lab"></p>
<h1 align="center">HL Lab</h1>
<p align="center"><strong>Heuristic Learning Lab</strong><br>
Give an AI agent a goal. Watch it test and improve control code in simulation, then try the results in your browser.</p>

<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#try-the-included-experiments">Try the experiments</a> ·
  <a href="#research-with-hl-lab">Research with HL Lab</a> ·
  <a href="#cite-this-repository">Cite this repository</a> ·
  <a href="#references">References</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/hl-lab/"><img alt="PyPI 0.1.0" src="https://img.shields.io/badge/PyPI-v0.1.0-0073b7"></a>
  <a href="https://github.com/zysilm/heuristic-learning-lab/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/zysilm/heuristic-learning-lab/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-3776ab"></a>
  <a href="https://developers.openai.com/codex/cli/"><img alt="Codex CLI" src="https://img.shields.io/badge/agent-Codex_CLI-007361"></a>
</p>

HL Lab is a local platform for running AI experiments. You set the goal. An agent writes a controller, runs simulations and uses the results to revise its code in a dedicated workspace. HL Lab records the work and saves each controller version so you can replay trials, compare controllers and continue an experiment where it left off.

Try all three included experiments in your browser. You can run the controllers, watch replays and read the research logs without writing code or signing in to Codex.

**Dex5-S Pen Spinning** — The Dex5-S catches a pen dropped from 474 mm and keeps it spinning for 60 seconds.

<p align="center"><img src=".github/readme/pen-spinning.webp" width="920" alt="Run drop starts the replay. The hand catches the pen after 0.26 seconds and completes 10.40 effective turns in one minute."></p>

**Chrono Parallel Parking** — One controller, three starts, one 6.64 m space. After a randomized start, we drag the car and set two headings outside the standard test range. At −68° the nose points toward the car ahead. At +62° the tail points toward the car behind.

<p align="center"><img src=".github/readme/parallel-parking.webp" width="920" alt="Three parking trials in Playground showing how to randomize the start, drag the blue car and change its heading, with live steering, throttle and brake indicators"></p>

**Panda + Allegro Handwriting** — The hand picks up a pen and writes 新年好 (“Happy New Year”). The panel on the right shows each ink stroke over the target in gray.

<p align="center"><img src=".github/readme/handwriting.webp" width="920" alt="A Panda arm and Allegro hand pick up a pen and write 新年好 on paper"></p>

## Quick start

### Install from PyPI

Install [uv](https://docs.astral.sh/uv/), curl and [FFmpeg](https://ffmpeg.org/) with libx264.

```bash
uv tool install --python 3.12 hl-lab
```

Choose a simulation environment to install.

| Command | What it installs |
| --- | --- |
| `hl setup dex5s_pen_spinning` | MuJoCo simulation of the Dex5-S hand catching and spinning a pen |
| `hl setup chrono_parallel_parking` | Project Chrono vehicle simulation for parallel parking, including a 3D viewer |
| `hl setup panda_allegro_handwriting` | MuJoCo simulation of a [Panda arm and Allegro hand picking up a pen and writing](projects/panda_allegro_handwriting/) |
| `hl setup all` | All three environments |

If the project includes sessions tested by the developers, setup restores them to `~/.hl-lab/data/sessions/` so you can run the saved results right away in Playground. Running setup again preserves local progress.

[Chrono](projects/chrono_parallel_parking/README.md#setup) needs several GB of disk space. On platforms other than Apple Silicon Macs, install micromamba first.

Run this command from any directory to open the dashboard in your browser.

```bash
hl
```

<details>
<summary>Run locally from source</summary>

To work on HL Lab itself, install Git and [Node.js with npm](https://nodejs.org/) in addition to the tools above.

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
```

```bash
cd heuristic-learning-lab
```

Use `./hl` (or `.\hl.cmd` in Windows PowerShell) in place of `hl` in the commands above. These commands start the pen spinning experiment.

```bash
./hl setup dex5s_pen_spinning
./hl
```

The first setup builds the dashboard and creates a virtual environment. The checkout stores its own projects and sessions separately from the PyPI installation.

</details>

## Try the included experiments

① Select [Dex5-S Pen Spinning](projects/dex5s_pen_spinning/README.md) in the sidebar. ② Open **Sustained Horizontal Pen Spinning**. The replay starts automatically.

![Select the pen-spinning project, then open the included three-round session](docs/img/open-session-en.png)

The pen-spinning experiment ran for three rounds. Each round saved a version of the controller that you can test in **Playground**.

Open **Playground**. Click **Trust project and open** only for code you trust. Controllers run with your local permissions.

① Pick a round under **Submission**. ② Adjust the release angle with **Azimuth**. ③ Click **Run drop**. Try all three rounds with the same angle and seed. Which controller keeps the pen spinning for a minute?

![Pen spinning with the round selector, release settings and Run drop button highlighted beside the round 3 replay](docs/img/spin-en.png)

<details>
<summary>Try Chrono Parallel Parking (2 rounds)</summary>

Open the included [Chrono Parallel Parking](projects/chrono_parallel_parking/README.md) session and go to **Playground**. ① Choose round 2. ② Drag the blue car or use the sliders to set its starting pose. ③ Click **Run parking trial**. Switch to round 1 and set the same starting pose again to compare.

![Parking with the round selector, starting pose and Run parking trial button highlighted beside a replay of the blue car reversing](docs/img/parking-en.png)

</details>

Open **Writing Astra Max** under **Panda + Allegro** to watch the hand pick up a pen and write 新年好. In Playground, try your own text or move the pen. The session includes the 12 traces linked from the reports. Other temporary joint traces were omitted to keep the download small.

- **Overview → Saved submission → Download ZIP** downloads the selected round’s controller.
- **Activity** shows the commands and results from each round. **Files & code** opens the scripts and reports Codex wrote.

## Research with HL Lab

Did the new controller spin the pen longer because it improved, or did it get an easier drop? In HL Lab you can test both versions from the same starting pose, find an angle that breaks the new one and make that failure the focus of the next round.

| What you want to do | How HL Lab helps |
| --- | --- |
| Trace how a controller was built | Follow commands and outputs in **Activity**. Open **Files & code** to inspect test scripts, analyses and reports. |
| Check whether a change helped | Switch between saved rounds in **Playground** and repeat a trial under the same conditions. Download any saved submission for local analysis. |
| Steer the next round | Pause the experiment and add a new target. HL Lab keeps the session’s working files and research history together. |
| Let someone else verify and extend the work | [Share a session](docs/sessions.md) with its initial workspace, logs, controllers and replays. |

A **project** defines the task, environment and success criteria. A **session** is one independent experiment within a project. It can span many **rounds**. Resume to improve a controller, start a separate session to try another approach, or create a project for a different task.

HL Lab runs the research agent through the [Codex CLI](https://developers.openai.com/codex/cli/). Sign in before starting your first round. Running rounds and generating projects with Codex use your Codex allowance.

### Resume an experiment to improve the controller

The included pen-spinning session started with a cone-shaped spin. Round 2 asked for horizontal spins. Round 3 aimed to sustain them for a full minute on at least 80% of random drops.

Open **Sustained Horizontal Pen Spinning** and click **Resume**. HL Lab gives Codex the current workspace and prior requests so it can build on the round 3 controller. ① Tell it what to improve. ② Click **Start Goal** to begin round 4.

> Keep round 3 as the baseline. Aim for 90% success at 60 seconds of horizontal spinning. Compare both policies on the same 256 fresh drops.

<details>
<summary>See the round 4 instructions</summary>

<img src="docs/img/resume-en.png" width="526" alt="Resume with the next target entered in Additional instructions and Start Goal highlighted">

</details>

### Start a new session to try another approach

On the **Chrono Parallel Parking** project page, click **New session**. HL Lab creates a separate workspace from the project's original files and opens a fresh Codex conversation for round 1. The included two-round experiment stays intact.

① Name the session **Parking in tight spaces**. ② Add a focus for this experiment if you like. ③ Click **Start Goal**.

> Design a parking controller from scratch. Investigate collisions in tight spaces and report success separately for the shortest 10% of slots.

<details>
<summary>See the new parking session</summary>

<img src="docs/img/new-session-en.png" width="526" alt="New session with the name, parking instructions and Start Goal highlighted">

</details>

### Create a project for a different task

**From the dashboard**, click **New project** in the sidebar and name it **Warehouse navigation**. ① Describe what the robot can see, what it can do and how to score a run. ② Click **Create project with Codex**.

> Place random shelves on a 10 × 10 grid with a path to the exit. A robot sees only the four adjacent cells and moves one cell per step. Maximize the share of runs reaching the exit within 100 steps, then minimize steps.

Codex drafts the task, environment and controller interface from your description, without fetching resources or reading external files. Review the project, then click **New session** to start research.

<details>
<summary>See the warehouse project form</summary>

<img src="docs/img/new-project-en.png" width="526" alt="New project with the warehouse research goal and Create project with Codex highlighted">

</details>

**In Codex**, open this repository and use the [`$create-project` skill](.agents/skills/create-project/SKILL.md) to plan a task that needs an external simulator. Try this prompt to explore a different parking maneuver.

> $create-project I want to study perpendicular parking with Project Chrono. First check whether the simulator runs on my machine. Walk me through what the controller can observe and how to score collisions and clearance. Wait for us to agree on the design before creating the project.

[Included sessions](sessions/) · [Sharing sessions](docs/sessions.md) · [Project development guide (中文)](docs/project-guide.md)

## Cite this repository

If you use HL Lab in your research, add this entry to your `.bib` file and cite it with `\cite{song2026hllab}`. For reproducibility, report the Git commit and the session and round you evaluated.

```bibtex
@misc{song2026hllab,
  author       = {Song, Ziyang},
  title        = {{HL Lab}: {Heuristic Learning Lab}},
  year         = {2026},
  howpublished = {GitHub repository},
  url          = {https://github.com/zysilm/heuristic-learning-lab}
}
```

## References

### Heuristic learning and pen spinning

Jiayi Weng’s [Learning Beyond Gradients](https://trinkle23897.github.io/learning-beyond-gradients/) introduced the idea that inspired HL Lab. A coding agent can learn a task by testing and revising a program. His follow-up post [Beating Neural Nets with Code](https://trinkle23897.github.io/beating-neural-nets/) demonstrates this approach with a hand that catches a falling pen and spins it for a minute.

[Unitree Robotics](https://github.com/unitreerobotics/unitree_dex5s_pen_spin/tree/c94e1e8496f743f469d14475475166b14923747c) provided the Dex5-S hand and pen models. HL Lab loads the 16 mm scene and joint friction parameters from [Weng’s pen-spinning experiment](https://github.com/Trinkle23897/beating-neural-nets/tree/0a8b3111993b4d71584fcee4a73641dab42c0d54/unitree). The three controllers in the included session were developed in HL Lab.

### Simulation and task models

- **Robotics.** Both hand projects use [MuJoCo](https://github.com/google-deepmind/mujoco) for dynamics and contact. See Todorov, Erez and Tassa, [MuJoCo: A Physics Engine for Model-Based Control](https://doi.org/10.1109/IROS.2012.6386109).
- **Automated parking (ADAS).** [Chrono::Vehicle](https://doi.org/10.1504/IJVP.2019.097096) supplies the [Sedan model](https://github.com/projectchrono/chrono/tree/10.0.0/src/chrono_models/vehicle/sedan) and [TMeasy tire dynamics](https://api.projectchrono.org/10.0.0/wheeled_tire.html). [Three.js](https://threejs.org/) renders the parking scene in Playground and replays.
- **Robotic handwriting.** The Panda arm and Allegro hand assembly comes from [SafePBDS](https://github.com/Stanford-TML/SafePBDS/tree/a15e85b735caa0d0f9af485bba241dfc2e9e0fa1) by [Wu et al.](https://arxiv.org/abs/2605.21811). The desk, paper and pressure-dependent ink model draw on [DexWriting](https://github.com/WillChan9/DexWriting/tree/310689a72f3cc1e506493a8dbd1eab362c0f3aa5) and Chen et al.’s [Grip, Trace, Write](https://arxiv.org/abs/2611.10451).
- **Writing targets.** The fixed target uses [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) data distributed with DexWriting. Playground renders custom text with [LXGW WenKai Lite](https://github.com/lxgw/LxgwWenKai-Lite/releases/tag/v1.530).
