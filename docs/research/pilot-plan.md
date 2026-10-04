# Pilot plan (M11)

Date: 2026-09-17. Status: **declared before the pilot runs**; execution preflight
recorded below on 2026-09-20. Every rule that turns a pilot number into a protocol decision is written
here first, so that no choice can follow the result it produces (C08).

The arms are defined in [baseline-arms.md](baseline-arms.md), the hypotheses in the
[experiment matrix](experiment-matrix.md), the endpoint in the
[scope decision](scope-decision.md) and the estimands in the
[analysis plan](analysis-plan.md). What the pilot fixes is written into the
[protocol](protocol.md), which freezes when these runs are read.

## What the pilot is for

1. **Does the whole path work on unseen cases?** Loading, inference, verification,
   tracing, scoring, resume after a usage limit, and artifact generation, for every
   arm, with each arm receiving the evidence it is supposed to receive.
2. **What precision will the study have?** The between-portfolio spread of the
   primary contrast, which is what a half-width depends on.
3. **How many repetitions are needed?** How often repetitions of one case disagree
   on the endpoint within an arm.
4. **What does the matrix cost?** Generated tokens, calls and wall clock per plan
   item, under the OD-03 limits (parallelism ≤ 3, stop and resume at resets).

It is **not** an experiment. No pilot number decides a hypothesis, and no pilot
number appears as a result in the paper.

## The data

Release 0.2 **pilot** split: 21 portfolios, 84 cases, 604 checks, four cases per
portfolio (a base case and three interventions). No model has seen it, and no case of
it was read while the prompt was written — prompt work used development cases only
([model review](model-review.md)).

Sampled stages use 8 portfolios drawn by `--sample-portfolios 8
--case-selection-seed 20260917`: `p-4c284786`, `p-53154749`, `p-5678e531`,
`p-5e350deb`, `p-79928196`, `p-c1185944`, `p-d2e0327d`, `p-e763f1f9` — 32 cases and
196 checks, 24 of them undetermined. Sampling is by **portfolio**, never by case, so
that the counterfactual pairs stay inside one block and the resampling unit of the
analysis stays intact.

## Stages

One block per arm, so a stopped arm resumes on its own and blocks run in parallel.
All stages use the primary model `deepseek-v4.1-flash` with reasoning on and the
`notes` presentation unless the stage varies exactly that.

| Stage | Arms | Cases | Repetitions | Plan items | Answers |
|---|---|---|---|---|---|
| `precision` | `r0`, `b1`, `b3h` | 84 (all 21 portfolios) | 1 | 252 | Questions 1 and 2 |
| `arms` | `b2` (k=5), `x1`, `b3n`, `b3i`, `b3s` (k=3), `b4h` | 32 | 1 | 192 | Questions 1 and 4 |
| `repeats` | `b1`, `b3h` | 32 | 2 and 3 | 128 | Question 3 |
| `robustness` | `b1`, `b3h` under `glm-5.3-flash` | 32 | 1 | 64 | Question 1, second model |
| `structured` | `b1`, `b3h` under `structured` | 32 | 1 | 64 | Question 1, presentation |

700 plan items in total; 84 of them are `r0` and spend nothing. `b3s` runs at k = 3;
the other arms record k = 1, which is what they run. Description corrected after
review (2026-09-22): k=3 matches B4h's maximum call allocation before retries, not
its realized call count or token expenditure, because B4h's revisions are conditional.

The primary contrast is measured on all 21 portfolios and the expensive arms on 8,
because the spread that sizes the study comes from the contrast, while an arm's
mechanism and cost are visible on a subset. Contrasts involving the `arms` stage are
therefore paired on the 32 shared cases, which the scorer reports.

## What is measured

`score_diagnoses.py` gives the endpoint, its gates, the check components, the
counterfactual table and the verifier-as-detector table.
`plan_main_experiment.py` adds the four planning figures: each arm's rate with a
cluster bootstrap over portfolios, within-arm repetition disagreement, the
between-portfolio spread of the contrast with the half-width it projects at 21, 26
and 38 portfolios, and the cost of a candidate matrix from the measured medians.

## Decision rules, declared before the run

**R1 — Discrimination.** If `b1@notes` reaches a reference-exact rate ≥ 0.90 with a
lower interval bound ≥ 0.85, the benchmark has little headroom for an architecture to
win. The consequence is fixed now: the main experiment still runs the registered
comparison, and the paper's primary statement becomes the measured difference **with
its interval**, next to the explicit statement that a single strong agent already
solves most of this task under this contract (C04, C11). The endpoint does not
change, no component metric replaces it, and no case is selected by difficulty. The
cases whose reference contains at least one `undetermined` check — 56 of the 84
pilot cases, a slice defined by the labels and not by any arm's behavior — are
reported as a prespecified secondary slice whatever the outcome.

**R2 — Sample size.** The final split has 38 portfolios and 152 cases; that is the
maximum, not a free parameter. The pilot therefore does not choose `n`: it states the
precision 38 portfolios buy. If the projected conservative half-width of the primary
contrast at 38 portfolios exceeds 0.10, the protocol records that the study cannot
resolve differences smaller than that, and no claim narrower than the interval is
made anywhere. Development and pilot slices may be reported next to the final slice,
always separately and always labeled as slices the prompt work touched.

**R3 — Repetitions.** From the mean pairwise disagreement `d` of the `repeats` stage:
`d ≤ 0.02` → 2 repetitions; `d > 0.02` → 3. Repetitions measure within-arm
variability; they never count as independent portfolios. If the projected wall clock
of the chosen matrix exceeds 30 hours at parallelism 3, arms above the median cost
per item drop to the next lower repetition count, primary-contrast arms last.

**R4 — Breadth.** The final split runs `r0`, `b1`, `b2` at the sweep levels, `x1`,
`b3h` and `b4h`. The intervention arms `b3n`, `b3i` and `b3s` answer mechanism
questions (H4, H5, H3's control) and run on development and pilot only. A budget
projection that leaves room does not move them; only a dated amendment does.

**R5 — Budget sweep.** `b2`'s levels are computed from the pilot's measured tokens:
`k_low` is the largest k whose projected generated tokens stay below `b3h`'s, `k_high`
the smallest k above it, plus one level above `b4h`'s cost when it fits. The formula
is fixed here; the numbers it produces go into the protocol.

**R6 — Operational rules.** A block stopped by a usage limit or an overload resumes
with `--rerun-failed`; a plan item still unanswered after three resume attempts is
recorded as failed and scores zero, never silently dropped. Deviations are recorded
in the manifest. The final run additionally requires a clean tree
(`--require-clean-tree`), so the owner commits before it.

**R7 — What invalidates the pilot.** A prompt, rubric, arm or scoring change made
after reading pilot results requires a dated amendment **and** a new pilot iteration
for the affected arms; attractive results are not kept from the old one. The same
applies if more than 10% of plan items fail operationally, or if an arm is found to
receive evidence it should not (for example a leak into `b3i`'s restricted view).

## Exposure and integrity

- The two cases exposed by the M07 live block (`c-31914323dd`, `c-2ee2259911`) belong
  to release **0.1**. Neither their case IDs nor their instrument codes exist in 0.2
  ([benchmark card](benchmark-card.md#exposure)); they were not used to tune anything
  and are not in this pilot.
- 51 **development** cases were inspected while the prompt was revised (27 in stages A
  and B, 24 in stage B2). They stay in development and are disclosed in the model
  review.
- Reading this pilot exposes the pilot split. From then on it is a development-grade
  slice: it may be reported, never as an independent confirmation of a final-split
  result.
- The final split stays untouched. No command here passes `--allow-final-split`, and
  the scorer refuses to load final labels outside the frozen protocol.

## Commands (the owner runs them)

```bash
# 1. Inspect the plans without spending anything (writes stage-*/plans/ARM.json).
PILOT_DRY_RUN=1 scripts/run_pilot.sh precision

# 2. The stages, in this order. Re-running a stage skips completed blocks and
#    resumes stopped ones, so a usage limit only means "run it again later".
scripts/run_pilot.sh precision
scripts/run_pilot.sh arms
scripts/run_pilot.sh repeats
scripts/run_pilot.sh robustness
scripts/run_pilot.sh structured

# 3. Quality, per stage (the arms of one stage share an execution envelope).
uv run python scripts/score_diagnoses.py data/results/pilot-0.2/stage-precision \
    --split pilot --contrast b3h@notes b1@notes --json data/results/pilot-0.2/precision.json
uv run python scripts/score_diagnoses.py data/results/pilot-0.2/stage-arms \
    --split pilot --json data/results/pilot-0.2/arms.json

# 4. The planning figures that the protocol freeze consumes.
uv run python scripts/plan_main_experiment.py \
    data/results/pilot-0.2/stage-precision data/results/pilot-0.2/stage-repeats \
    --split pilot --contrast b3h@notes b1@notes \
    --json data/results/pilot-0.2/sizing.json
```

The robustness stage is scored on its own, because its model differs; pooling it with
the primary model would need `--declare model_routes=...` and is not done.

## What the pilot cannot do

It cannot make a small sample informative about an effect, validate the reference
(the labels are author-side re-derivations), establish financial quality, or replace
the domain review the [scope decision](scope-decision.md) removed. A projection is a
design figure, never evidence about an arm.

## Results

**Started 2026-09-20; stopped for R7 review.** The `precision` and `arms` stages
finished with 444 accounted-for outcomes, of which 13 failed operationally. The
Self-Refine arm failed 10/32 cases, exceeding the 10% threshold. All 42 failed
attempts hit the 16,384-token cap before producing a final answer; no provider or
overload errors were recorded. At that stop the remaining three stages had not run. See the
[execution report](pilot-report.md). The protocol remains unfrozen and the final
split untouched.

**Continuation authorized 2026-09-21.** The remaining `repeats`, `robustness` and
`structured` stages will complete the original feasibility workload with unchanged
experimental settings. The 13 failed outcomes are preserved. The exact known
Self-Refine threshold breach is acknowledged for this continuation; R7 remains
unresolved and new breaches still stop execution. This is the
[dated continuation decision](protocol.md#pilot-continuation-decision--2026-09-21-before-protocol-freeze),
not a protocol freeze or a new confirmatory iteration.

**Completed and reviewed, 2026-09-22.** The remaining stages finished September 21
at 12:17:56 Brasília. All 700 original outcomes are accounted for: 687 execution
successes and 13 failures. The [review](pilot-review.md) records corrected budgets,
repetition-aware counterfactual reports, evidence audits and final decisions.
The first reviewer repair failed its development gate. The
[second validation](reviewer-repair-iteration-2.md#results) passed all 112 outcomes
without case failures, clearing R7 for the corrected method. The protocol is now
privately frozen. Original outcomes are preserved; no final inference has run.

### Execution preflight — 2026-09-20

Before any pilot inference, the launcher was corrected to enforce one concurrent
call per block (`LLM_MAX_CONCURRENCY=1`) and one to three concurrent blocks. The
previous launcher inherited the local value of three calls per block, which could
have exceeded OD-03's total provider cap. The same reasoning, output-cap, timeout
and concurrency settings now apply to dry runs and live runs. Dry-run standard
output is valid JSON, and a stopped or failed block makes the launcher exit nonzero.
These corrections change execution plumbing only; no prompt, arm, rubric, scoring
rule, case selection or pilot decision rule changed. No pilot outcome informed them.
The user authorized continuation and live pilot execution on 2026-09-20.
