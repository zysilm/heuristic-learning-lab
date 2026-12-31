# HL Lab

English · [简体中文](README.zh-CN.md)

Run experiments with Codex on your Mac. Give it a goal, watch the simulation, and compare the programs it submits across rounds.

![HL Lab showing a Dex5-S pen-spinning replay and a sample research session](.github/readme/dashboard-en.png)

## Install and run

Install [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) with npm, curl and [FFmpeg](https://ffmpeg.org/). Sign in to the [Codex CLI](https://developers.openai.com/codex/cli/).

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
./hl setup
./hl
```

Open [the dashboard](http://127.0.0.1:8765). Setup downloads the hand model. Next time, just run `./hl`.

## Try pen spinning

1. Select **Dex5-S Pen Spinning** and click **New session**.
2. Name the session, choose a model and reasoning effort, then click **Start Goal**.
3. Watch the replay in **Overview** or follow the commands in **Activity**.
4. After a round, preview or download the **Saved submission** if available. Open **Report** to generate a separate summary.
5. In a session, open **Playground**, select a round and confirm you trust the project. Set the release pose and camera noise seed, then run a trusted controller and replay the drop in 3D. Trials use a separate copy of the session environment and do not count toward official evaluation.

You can run multiple sessions in parallel within a project or across projects. Each session has its own files, replays, and submissions. All running sessions share your Mac’s resources and Codex allowance. **Pause** and **Resume** keep the conversation and saved files. Use **中文** in the sidebar to switch languages. Project prompts and research logs keep their original language.

## Create a project

Video replay and Playground default to **Enable** for new Codex projects. Select **Disable** for either feature in the dashboard or tell `$create-project` which feature to omit.

Click **New project** to generate an environment with Codex, copy a published environment or start empty. Choose **Compact** to favor a small self-contained program or **Flexible** for project-specific files.

For a complex project, open Codex in this repository and ask `$create-project Help me design a parking experiment. Discuss the simulator first.` Review generated code before running it. For projects with a custom installer, run `./hl setup <project-id>` after review.

[Project skill](.agents/skills/create-project/SKILL.md) · [Hand evaluation](projects/hand/README.md) · [Developer guide (中文)](docs/project-guide.md) · [Parking evaluation](projects/parking/README.md)
