# HL Lab

Run experiments with Codex in a local browser dashboard. Follow runs, watch simulation replays and compare the programs submitted in different rounds.

Install the Codex CLI, sign in and put FFmpeg and curl on your PATH. Then run the following commands.

```sh
hl setup default
hl
```

Run `hl setup` to list groups. Use `hl setup all` instead of `hl setup default` to include Chrono parking alongside the default hand simulator. This downloads several GB of dependencies. Automatic micromamba installation is available on Apple Silicon. Other platforms require micromamba on PATH and a compatible PyChrono build. The dashboard opens at http://127.0.0.1:8765. Use `hl --no-browser` to leave the browser closed.

Playground and evaluation run policies with your local permissions. Linux and Windows support for the dashboard and simulations is experimental. Run only trusted projects. Research uses your Codex allowance.

[Source and usage](https://github.com/zysilm/heuristic-learning-lab)
