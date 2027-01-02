# Phase and evaluation design

One HL Lab session spans five phases. The user authorizes each phase. The agent sees all requirements for the phase at once, chooses the research order and diagnostics, freezes one submission and stops. A phase may span several rounds. Identify accepted artifacts by their recorded phase and round.

## Research inputs

[GOAL.md](GOAL.md) supplies the initial objective and resume rules. Keep it within 1,200 characters to leave space for platform instructions. The workspace includes TASK.md, RULES.md and all five phase directories. Each contains a goal and a flat map of numeric targets. RESUME.md guides every continuation and asks the agent to reassess transfer, scale, construction and weight migration. Reading later instructions does not authorize advancement. Keep model references, score provenance, formal data, hidden seeds and independent results outside the workspace.

Before benchmarking, the agent preserves its first architecture choices in FIRST.md, builds a complete numerical Transformer, demonstrates open-ended generation and passes preflight. Preflight also runs on subsequent candidates. The driver derives scoring and replies from one local native Transformer checkpoint. Keep the weight generator separate from the archived model. Passing a benchmark never waives the architecture review.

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
| mmlu_redux | 35.0 | 44.6 | 64.4 | 77.3 | 79.5 |
| math500 | 10.0 | 55.2 | 73.0 | 84.8 | 87.4 |
| humaneval_plus | 5.0 | 15.0 | 30.0 | 45.0 | 60.0 |
| ifeval | 35.0 | 54.5 | 68.2 | 81.2 | 83.0 |
| multi_if | 10.0 | 33.3 | 44.7 | 61.3 | 69.2 |
| bfcl | — | 44.1 | 52.2 | 57.6 | 60.2 |
| integrated | 50.0 | 60.0 | 70.0 | 75.0 | 80.0 |
| Retrieval length | 4K | 4K | 8K | 16K | 32K |

The initial thresholds for knowledge, mathematics and instruction following must exceed trivial constant-response baselines on development data. Recheck these baselines when changing the datasets, splits or scoring rules. Keep distribution-specific scores separate from external leaderboard results.

## Scoring by capability

1. Shuffle the pool of distinct sentences before scoring. Compare complete minimal pairs using summed autoregressive log probabilities. The correct sentence must score strictly higher. Report each suite separately.
2. Compute bAbI accuracy per task and take the macro average. Report single-key retrieval by length. Retain all earlier lengths for regression.
3. Apply temporary dictionaries, then require increasingly complex permutations, chained mappings and example-driven transformations. For counterfactual reasoning, change one fact or relation and require both answers to be correct.
4. Measure MMLU-Redux accuracy against the answer key.
5. Use normalized LaTeX matching on MATH-500. Generate once per HumanEval+ item. All base and additional inputs must pass in the isolated timed evaluator. Never execute generated code in the research process or chat page.
6. Require all supported instructions per IFEval prompt and all three turns of Multi-IF. Award each normalized successful response or response sequence credit once per suite. For each instruction suite, the raw pass rate on the intended prompts must exceed the rate on mismatched prompts by at least 10 percentage points. The evaluator tests up to 16 shuffled assignments of the same replies before deduplication. Separately review complete conversations for natural expression, follow-ups, corrections and consistency.
7. Use the offline BFCL v3 simple subset. Generate calls from tool descriptions. Score function names and arguments without invoking external services.

Use BBH for additional diagnostics. The integrated evaluation generates 100 paired situations with fresh seeds after freezing. Both variants require information from the first turn and have the same later messages but different correct answers. Phase 1 combines price corrections and quantities. Phase 2 adds quantity updates and formatting. Phase 3 introduces unrelated records. Phase 4 uses a long catalog, a simulated tool response, unit conversions and arithmetic. Phase 5 adds alias resolution. Assess each phase at its own difficulty and retain previous checks. Record group counts and keep qualitative conversation reviews separate.

## Progression and regression

Experiment freely between checkpoints. Single-suite checks and limited samples are diagnostic. Full runs jointly check attention ablations by capability group as described in TASK.md. The groups impose no research sequence. Each promotion requires the same model to clear all applicable thresholds, including earlier lengths, with no metric falling more than two percentage points below its historical best passing score. Retain the last successful version on failure. Save construction steps, digest, resources and scores. Verify offline loading and real numerical inference. Review the weight construction source, frozen configuration and ablations before acceptance.

Run a clean rebuild after the final development check and stop. Independently evaluate the frozen artifact, separate public results from fresh probes and record failures. For paired comparisons, retest previous submissions on the same fresh inputs. The local runner tracks historical scores automatically. Use --replay with the saved independent report for paired review. Keep replay separate from new acceptance runs. Share only aggregate findings. A platform completion alone does not establish independent acceptance.

On interruption or budget exhaustion, preserve the current phase and explain the blocker. An ordinary resume follows RESUME.md and continues unfinished work. The agent may migrate useful weights, change dimensions or rebuild after reviewing the evidence for transfer. A request to repair a phase triggers another cumulative check with fresh independent probes. After acceptance, the user can explicitly request “Start Phase 2” and proceed likewise through Phase 5. Stop after the final submission.

## Resources and chat

Use the budgets in TASK.md. Set and record any additional operator time or disk limits before research. Record submission size, expanded weights, parameter counts, context, latency and throughput. Keep compact, reproducible construction programs separately. Budget for a complete checkpoint in each archived round.

Playground uses trusted frozen submissions via the platform round selector. Keep earlier versions available during research. On switching versions, cancel active generation, discard stale replies and clear the conversation and caches. Closing chat or starting over preserves research history. Keep chats out of research and evaluation logs. See [README.md](README.md) for the implemented local profiles and limits.
