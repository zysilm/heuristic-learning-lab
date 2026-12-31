---
name: create-project
description: Design, prepare or validate an HL Lab research project from a question or prior discussion. Use for collaborative scoping and autonomous project creation, not for running or solving a research session.
---

# Create an HL Lab project

Work as the experiment designer. Stop at the requested stage. Never run the search, supply a solution or start a research session.

## Decide how far to go

- In conversation, default to collaboration. Reuse earlier decisions. If asked to explore or plan, discuss feasibility and stop before writing files. Surface only consequential open choices (observability, simulator fidelity, data rights, cost, success criteria). For staged approvals, complete the agreed stage and wait at the user's checkpoints. Continue routine work independently.
- In autonomous mode, build and verify in one pass. Use reasonable defaults and state assumptions in README.md. Work within available permissions. If a necessary asset or decision is missing, document the exact gap and stop short of claiming readiness. Never invent measurements or silently replace a required simulator.
- For an existing draft, inspect its contents first. Preserve user work and any supplied id, name, template, constraints and explicit format. In the GUI the current draft directory **is** the project root and reference text is supplied inline. In a repository create projects/<id>/ using a lowercase letter followed by up to 62 lowercase letters, digits, hyphens or underscores.

## Design and build

1. Translate the user's desired behavior into observable outcomes. For research, environment selection, local adaptation and evaluation consult references/design.md. Use authorized sources only. Keep reference answers, papers, test data and development history outside workspace/.
2. Rewrite the initial brief into direct instructions to the future researcher. Remove creator-only requests (e.g. "build a task", "do not solve it") from GOAL.md. Check that the researcher is explicitly asked to solve and verify the problem. Provide project.toml with id, name and optional artifact = "compact" (default) or "free", GOAL.md with the standalone research objective, README.md with setup, use, provenance and limitations, and workspace/TASK.md with runnable instructions. Only workspace/ is copied to the research work directory. Goal text is supplied separately. Include input data or a reproducible way to obtain it. Avoid dependencies on other projects. No runtime databases, symlinks, caches or prior session files.
3. Define observations, legal actions, units, timing, allowed tools and data, validation and deliverables. Preserve freedom to choose algorithms. Follow references/delivery.md for packaging, optional installation, visualization and interactive use. For new projects, enable both video replay and the interactive Playground by default, including when invoked directly in Codex. Only disable a feature on explicit user request. Do not ask for routine confirmation or infer preferences from the task. Embed the Playground in the Session tab using playground/index.html and the session’s workspace simulator.
4. Verify from a clean workspace with a minimal neutral input. Check reset, valid and invalid inputs, evaluation and all enabled entry points. Report a missing enabled feature as incomplete. Run commands only when authorized. Verify no reference solution or private test data is in the research inputs. Leave generated outputs outside the project. State exactly what ran, what is missing and how to start. For a retrospective on experiment design only, see references/hand.md. Do not copy its task-specific assumptions into unrelated projects.
