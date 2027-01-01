# HL Lab

HL Lab lets AI agents improve controllers through repeated simulation. Test dexterous pen spinning and automated parking (ADAS), compare saved controllers in your browser and continue experiments with Codex.

Install the Codex CLI, sign in and put FFmpeg and curl on your PATH. Choose one setup command.

- `hl setup dex5s_pen_spinning` for Dex5-S robotic hand simulation with MuJoCo
- `hl setup panda_allegro_handwriting` for Panda + Allegro handwriting with MuJoCo
- `hl setup chrono_parallel_parking` for vehicle dynamics and driving simulation with Project Chrono
- `hl setup all` for all simulation environments

Run `hl` to open the dashboard at http://127.0.0.1:8765.

Playground and evaluation run policies with your local permissions. Linux and Windows support for the dashboard and simulations is experimental. Run only trusted projects. Research uses your Codex allowance.

[Source and usage](https://github.com/zysilm/heuristic-learning-lab)
