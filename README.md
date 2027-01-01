<p align="center"><img src="src/ui/logo.svg" width="104" alt="HL Lab"></p>
<h1 align="center">HL Lab</h1>
<p align="center"><strong>Heuristic Learning Lab</strong><br>
Try the controllers Codex built. See how they changed from one round to the next.</p>

<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#try-the-included-experiments">Try the experiments</a> ·
  <a href="#research-with-codex">Research with Codex</a>
</p>

<p align="center">
  <img alt="Local dashboard" src="https://img.shields.io/badge/dashboard-local-24292f">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776ab">
  <a href="https://developers.openai.com/codex/cli/"><img alt="Codex CLI" src="https://img.shields.io/badge/agent-Codex_CLI-007361"></a>
</p>

HL Lab comes with two experiments you can try in your browser. Make a robot hand **spin a pen** or see how far from a parking spot a car can start and still **parallel park**. Every round includes a replay, a research log and a controller you can run without writing code or signing in to Codex.

<p align="center"><img src=".github/readme/dashboard-en.png" width="920" alt="Round 3 of the built-in pen-spinning experiment, with the replay and results side by side"></p>

## Quick start

Install Git, [uv](https://docs.astral.sh/uv/), [Node.js with npm](https://nodejs.org/), curl and [FFmpeg](https://ffmpeg.org/) with libx264. In Windows PowerShell, use `.\hl.cmd` in place of `./hl`.

Start with pen spinning. These commands install the simulator, load all three rounds and open the dashboard.

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
./hl setup dex5s_pen_spinning
./hl
```

For parking, replace the setup line with `./hl setup chrono_parallel_parking`. To install all three projects, use `./hl setup all`. [Chrono](projects/chrono_parallel_parking/README.md#setup) needs several GB of disk space. On platforms other than Apple Silicon Macs, install micromamba first.

## Try the included experiments

① Select [Dex5-S Pen Spinning](projects/dex5s_pen_spinning/README.md) in the sidebar. ② Open **Sustained Horizontal Pen Spinning**. The replay starts automatically.

![Select the pen-spinning project, then open the included three-round session](docs/img/open-session-en.png)

Open **Playground**. Click **Trust project and open** only for code you trust. Controllers run with your local permissions.

① Pick a round under **Submission**. ② Adjust the release angle with **Azimuth**. ③ Click **Run drop**. Try all three rounds with the same angle and seed. Which controller keeps the pen spinning for a minute?

![Pen spinning with the round selector, release settings and Run drop button highlighted beside the round 3 replay](docs/img/spin-en.png)

<details>
<summary>Try Chrono Parallel Parking (2 rounds)</summary>

Open the included [Chrono Parallel Parking](projects/chrono_parallel_parking/README.md) session and go to **Playground**. ① Choose round 2. ② Drag the blue car or use the sliders to set its starting pose. ③ Click **Run parking trial**. Switch to round 1 and set the same starting pose again to compare.

![Parking with the round selector, starting pose and Run parking trial button highlighted beside a replay of the blue car reversing](docs/img/parking-en.png)

</details>

- **Overview → Saved submission → Download ZIP** downloads the selected round’s controller.
- **Activity** shows the commands and results from each round. **Files & code** opens the scripts and reports Codex wrote.

## Research with Codex

To run your own experiments, sign in to the [Codex CLI](https://developers.openai.com/codex/cli/). Research uses your Codex allowance.

- **Resume** either included session and give Codex a new goal, such as “Keep the pen horizontal even when it lands near the fingertips.”
- **New session** starts from scratch. Run `./hl setup dexwriting_penmanship` to try [DexWriting · Robotic Handwriting](projects/dexwriting_penmanship/README.md). The challenge is to teach a robot hand to pick up a pen and write 新年好. This project has no prebuilt controller.
- **New project** lets you describe a different task. You can also use the [project skill](.agents/skills/create-project/SKILL.md) in Codex.

[Included sessions](sessions/) · [Sharing sessions](docs/sessions.md) · [Project development guide (中文)](docs/project-guide.md)
