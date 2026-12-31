# Dex5-S research archive

These files support historical review and reproduction. Keep them outside [the active project](../../projects/hand/) and every session workspace. The active simulator, judge, replay and interactive page work without this directory.

- [paper/](paper/) contains the [study](paper/pen-study.pdf), TeX source and font license. The English edition builds with standard TeX fonts.
- [upstream/](upstream/) preserves the GPU environment and English adaptations of the task and two prompts. The local setup script resolves the scene and licenses from the archived reference folder. The original follow-up came after a first solution. The live goal supplies both instructions at the start and requests a report in English.
- [references/unitree/](references/unitree/) contains the upstream CPU README and license notices. Its relative commands refer to the author's repository. Downloaded code and data remain untracked here.
- [reproduction/](reproduction/) contains the pinned downloads, CPU parity check and Section 6 scripts.
- [legacy/](legacy/) contains the standalone development registry and its optional viewer. HL Lab does not start it automatically.

## Sources and local reproduction

The [upstream revision](https://github.com/Trinkle23897/beating-neural-nets/tree/0a8b3111993b4d71584fcee4a73641dab42c0d54) uses Unitree assets. Preserve the [pen spin](references/unitree/licenses/pen-spin.txt) and [robot](references/unitree/licenses/robot.txt) license notices. The [project installer](../../projects/hand/prepare.py) pins the revision and scene digest. [Research downloads](reproduction/prepare.py) additionally pin the evaluator and reference programs. Review the external code before running it.

Run from the HL Lab root after setup. Run the first two commands for the CPU consistency check on a neutral fixture. To reproduce the paper, continue with the last three. Only `--docs` downloads reference programs.

    ./hl assets
    .venv/bin/python -B -m unittest research.hand.reproduction.test_parity
    ./hl assets --docs
    bash research/hand/reproduction/compare.sh
    .venv/bin/python -B research/hand/reproduction/trace_case.py

The scripts write local files under `data/hand/reproduction/`. Contacts can differ across devices. The GPU version has its own requirements and is separate from the Mac CPU experiment.

## Historical records

Run `./hl hand list` to inspect the existing registry under `data/hand/research/`. Use `./hl hand dashboard` to open its optional loopback viewer on port 8766. The CLI also supports `show`, `compare`, `replay`, `run`, `resume` and `reproduce`. Development runs execute trusted Python with local permissions. Check the source before running any policy. A neutral example is `./hl hand run projects/hand/examples/rest.py --trials 6 --duration 2`.

The move preserves recorded manifests. Resume and reproduction still check the environment and policy. Historical runs with a different simulator digest remain readable but cannot be resumed or reproduced in this environment. A changed runner cache key may require recomputing trials on explicit resume. Official blind tests use [the project judge](../../projects/hand/evaluation/judge.py) and separate storage under `data/hand/private/`.
