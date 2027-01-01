# HL Lab

Heuristic Learning Lab is a local workspace for AI experiments in simulation. Replay a Dex5-S hand spinning a pen, try parallel parking in Project Chrono, and compare the controllers that each round produced. The package includes three experiments, their videos and six saved policies.

## Install

Install [uv](https://docs.astral.sh/uv/), curl and FFmpeg with libx264. Run these commands in a terminal to start with pen spinning.

```sh
uv tool install --python 3.12 hl-lab
hl setup dex5s_pen_spinning
hl
```

The dashboard opens in your browser. Run `hl` again to return. Your projects and sessions live in `~/.hl-lab/`. Repeating setup preserves existing sessions.

## Add environments

- `hl setup chrono_parallel_parking` installs the vehicle simulator, viewer and two rounds of parking research. Allow several GB of disk space. Install micromamba first on platforms other than Apple Silicon Macs.
- `hl setup panda_allegro_handwriting` installs the Panda + Allegro handwriting task with a saved controller that picks up a pen and writes 新年好.
- `hl setup all` prepares all three environments.

Setup downloads additional simulator assets. Linux and Windows support is experimental. Review projects and policies before running them with your local permissions.

Watching replays and trying saved policies require no Codex account. To start or resume research, install the Codex CLI and sign in. Research uses your Codex allowance.

[Source, demos and usage](https://github.com/zysilm/heuristic-learning-lab)
