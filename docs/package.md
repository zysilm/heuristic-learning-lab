# HL Lab

Run experiments with Codex in a local browser dashboard. Follow runs, watch simulation replays and compare the programs submitted in different rounds.

Install the Codex CLI, sign in and put FFmpeg and curl on your PATH. Then run the following commands.

```sh
hl setup
hl
```

Setup prepares the bundled pen-spinning and parallel-parking projects. Use `hl setup parking` to install only the parking project. The dashboard opens at http://127.0.0.1:8765. Use `hl --no-browser` to leave the browser closed.

The built-in interactive policy runners and the hand judge use a macOS sandbox. Linux and Windows support for the dashboard and simulations is experimental. Run only trusted projects. Research uses your Codex allowance.

[Source and usage](https://github.com/zysilm/heuristic-learning-lab)
