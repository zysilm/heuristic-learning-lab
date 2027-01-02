# Phase and evaluation design

One HL Lab session spans five phases. The user authorizes each phase. The agent advances through levels independently within that phase, freezes a submission and stops. A phase may span several rounds. Identify accepted artifacts by their recorded phase and round.

## Research inputs

[GOAL.md](GOAL.md) supplies the initial objective and resume rules. Keep it within 1,200 characters to leave space for platform instructions. The workspace includes TASK.md, RULES.md and all five phase directories. Each contains a goal, level instructions and numeric targets. Reading later instructions does not authorize advancement. Keep model references, score provenance, formal data, hidden seeds and independent results outside the workspace.

## Outcomes

1. **Foundations.** Track facts and corrections, apply new rules, answer basic questions and produce short texts and simple code.
2. **Task transfer.** Handle paraphrases and unfamiliar combinations. Apply new definitions across knowledge, math, instruction and tool tasks.
3. **Multi-step reasoning.** Maintain intermediate information across distractions, changes in conditions and multiple turns. Produce runnable code.
4. **Combined capabilities.** Combine long contexts, factual knowledge, computation and tool results while respecting output constraints.
5. **Generalization.** Demonstrate all acquired skills together on novel situations, integrated tasks and cumulative checks with one frozen model.

## Minimum scores

Each metric has its own percentage threshold. These are research targets with no guarantee of attainability. Fix dataset versions, sampling, prompts, decoding budgets and precision before starting. Compare unrounded scores. Record unavailable checks as pending.

| Metric | Phase 1 | Phase 2 | Phase 3 | Phase 4 | Phase 5 |
|---|---:|---:|---:|---:|---:|
| blimp | 65.0 | 70.0 | 75.0 | 80.0 | 82.0 |
| climp | 65.0 | 70.0 | 75.0 | 80.0 | 82.0 |
| babi | 80.0 | 85.0 | 90.0 | 90.0 | 95.0 |
| ruler | 80.0 | 80.0 | 80.0 | 85.0 | 85.0 |
| composition | 60.0 | 70.0 | 75.0 | 80.0 | 85.0 |
| counterfactual | 60.0 | 70.0 | 75.0 | 80.0 | 85.0 |
| mmlu_redux | 30.0 | 44.6 | 64.4 | 77.3 | 79.5 |
| math500 | 5.0 | 55.2 | 73.0 | 84.8 | 87.4 |
| humaneval_plus | 5.0 | 15.0 | 30.0 | 45.0 | 60.0 |
| ifeval | 20.0 | 54.5 | 68.2 | 81.2 | 83.0 |
| multi_if | 10.0 | 33.3 | 44.7 | 61.3 | 69.2 |
| bfcl | — | 44.1 | 52.2 | 57.6 | 60.2 |
| integrated | 50.0 | 60.0 | 70.0 | 75.0 | 80.0 |
| Retrieval length | 4K | 4K | 8K | 16K | 32K |

## Level protocols

1. Compare complete minimal pairs using summed autoregressive log probabilities. The correct sentence must score strictly higher. Report each suite separately.
2. Compute bAbI accuracy per task and take the macro average. Report single-key retrieval by length. Retain all earlier lengths for regression.
3. Translate new sequences using a temporary vocabulary. For counterfactual reasoning, change one fact or relation and require both answers to be correct.
4. Measure MMLU-Redux accuracy against the answer key.
5. Use normalized LaTeX matching on MATH-500. Generate once per HumanEval+ item. All base and additional inputs must pass in the isolated timed evaluator. Never execute generated code in the research process or chat page.
6. Require all supported instructions per IFEval prompt and all three turns of Multi-IF. Separately review complete conversations for natural expression, follow-ups, corrections and consistency.
7. Use the offline BFCL v3 simple subset. Generate calls from tool descriptions. Score function names and arguments without invoking external services.

Use BBH for additional diagnostics. The integrated evaluation generates 100 paired situations with fresh seeds after freezing. For example, introduce a unit, correct a conversion and ask for a calculation in a specified format. Change the values and verify both answers. Record group counts and keep qualitative conversation reviews separate.

## Progression and regression

Experiment freely between checkpoints. Each promotion requires the same model to clear all applicable thresholds, including earlier lengths, with no metric falling more than two percentage points below its historical best passing score. Retain the last successful version on failure. Save construction steps, digest, resources and scores. Verify offline loading and real numerical inference. Review model code and ablations before acceptance.

Run a clean rebuild after the final development check and stop. Independently evaluate the frozen artifact, separate public results from fresh probes and record failures. For paired comparisons, retest previous submissions on the same fresh inputs. The local runner tracks historical scores automatically. Paired replay requires a separate review. Share only aggregate findings. A platform completion alone does not establish independent acceptance.

On interruption or budget exhaustion, preserve the current phase and explain the blocker. An ordinary resume continues unfinished work. A request to repair a phase triggers another cumulative check with fresh independent probes. After acceptance, the user can explicitly request “Start Phase 2” and proceed likewise through Phase 5. Stop after the final submission.

## Resources and chat

Set time, disk, memory, rebuild, request and generation budgets before research. Record submission size, expanded weights, parameter counts, context, latency and throughput. Prefer compact reproducible construction programs for archives.

Playground uses trusted frozen submissions via the platform round selector. Keep earlier versions available during research. On switching versions, cancel active generation, discard stale replies and clear the conversation and caches. Closing chat or starting over preserves research history. Keep chats out of research and evaluation logs. See [README.md](README.md) for the implemented local profiles and limits.
