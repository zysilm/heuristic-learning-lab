# Designing the experiment

Work backwards from the claim a successful result should support. Identify the distribution of initial conditions, observations available at deployment versus debugging, control frequency, duration and failure cases. Explain what to measure when two objectives compete. Ask about ambiguous behavior before imposing a constraint that would exclude novel valid solutions.

Compare suitable environments on relevant physics, license, local hardware, speed, reproducibility and accessible state. For a complex driving project, first agree which vehicle model, sensors, traffic scenarios and safety constraints matter. Treat a simulation result as evidence for those conditions only. Record source URLs, versions, adaptations and checks against the upstream environment. For offline drafts, use supplied material or clearly label a simplified environment.

In GOAL.md describe the intended outcome, evidence needed before completion, research restrictions and how to deliver. In TASK.md specify the executable contract, including shapes and units, reset semantics, examples of invoking the environment without solving the task, and the precise scoring rule. Resolve conflicts between original and local instructions.

When independent evaluation is useful, put it in evaluation/. Keep holdout seeds and private results out of workspace/. Provide development checks that measure both the score and actual behavior. Try to falsify the metric with a trivial counterexample. Compare revisions on the same fresh inputs, separate tuned demonstrations from generalization, and label sample counts and uncertainty. Run untrusted submissions under appropriate isolation. A workspace directory alone does not provide read isolation.
