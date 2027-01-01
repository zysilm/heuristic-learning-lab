# HL Lab

Run experiments with Codex in a local browser dashboard. Follow runs, watch simulation replays and compare the programs submitted in different rounds.

Install the Codex CLI, sign in and put FFmpeg and curl on your PATH. Then run the following commands.

```sh
hl setup
hl
```

Setup installs both projects and prepares the hand. Run `hl setup chrono` to prepare parallel parking separately. This downloads several GB of dependencies. Automatic micromamba installation is available on Apple Silicon. Other platforms require micromamba on PATH and a compatible PyChrono build. The dashboard opens at http://127.0.0.1:8765. Use `hl --no-browser` to leave the browser closed.

Playground and evaluation run policies with your local permissions. Linux and Windows support for the dashboard and simulations is experimental. Run only trusted projects. Research uses your Codex allowance.

[Source and usage](https://github.com/zysilm/heuristic-learning-lab)
