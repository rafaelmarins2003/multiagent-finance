# Protocol of the bounded study (M11)

First declared 2026-09-17. **Frozen 2026-09-22**, after the original pilot and
two documented reviewer corrections. The five decisions are resolved in
[§9](#9-decisions-from-the-pilot--frozen). Changes require dated amendments.
The [exact execution plan](main-execution-plan.json) contains 11 conditions,
5,016 scheduled outcomes and the M12 preflight gates. No final inference had run
at the freeze. Execution began 2026-09-26 at 17:34 UTC after the instrumentation
amendment and renewed preflight; see the [execution record](main-execution.md).

This is a **private protocol freeze**, not a preregistration. Nothing was deposited
with a registry, and the term "preregistered" is not used anywhere in this project.
What makes it checkable is that the file is versioned and dated in the repository
before the runs it governs, with every amendment kept.

## 1. Question and endpoint — *frozen*

Whether task-based multiagent decomposition produces more reference-exact diagnoses
than a strong single agent on explicit constraint packets, at a comparable
generated-token budget ([contribution plan](contribution-plan.md), RQ1).

The primary outcome is the **reference-exact diagnosis of a plan item**: a binary
per (case, arm, repetition) that requires all six gates — valid record, states,
citations, gaps, observations, derived summary — as fixed by the
[scope decision](scope-decision.md) and implemented in
[`scoring.py`](../../src/mafin/analysis/scoring.py). Denominators are **planned**
plan items: a failed or unexecuted run scores zero and is reported separately.
There is no headline rate over completed items only, and no LLM judge anywhere.

## 2. Data and splits — *frozen*

Release **0.2** of the [synthetic equity-constraint benchmark](benchmark-card.md),
generator `equity-constraint-benchmark-generator/0.2`, seed `20260914`, checksums in
`data/public/equity-constraint-benchmark/0.2/manifest.json`.

| Split | Portfolios / cases / checks | Role |
|---|---|---|
| development | 26 / 103 / 699 | Prompt, conventions, arms, scoring; model-screen and reviewer-repair exposure disclosed |
| pilot | 21 / 84 / 604 | The M11 pilot. Exposed once its results are read |
| final | 38 / 152 / 1,144 | The M12 run, under this protocol only |

Splits are partitioned by portfolio and composition; every variant of a portfolio
stays with it. Sampling inside a split is by **portfolio**
(`--sample-portfolios`, seeded), never by case, so counterfactual pairs and the
resampling unit stay intact. The final workload is refused unless
`--allow-final-split` is given, and the scorer refuses final labels outside this
protocol.

## 3. Task definition, contract and rubric — *frozen*

| Component | Version |
|---|---|
| Task definition (all arms) | `mafin-diagnosis-prompt/en-4` |
| Decomposition role addenda | `mafin-decomposition-prompt/en-1` |
| Self-Refine addenda | `mafin-self-refine-prompt/en-2` |
| Shared reviewer framing | `mafin-review-prompt/en-2` |
| Input / output / record contract | `mafin-diagnosis-input/2`, `mafin-diagnosis-output/2`, `mafin-diagnosis-record/2` |
| Evidence notes | `mafin-evidence-notes/1` |
| Assessment rubric | `equity-constraint-rubric/0.3` |
| Deterministic rules / control | `mafin-deterministic-rules/1`, `mafin-rule-control/1` |
| Packet-bound verifier | `mafin-evidence-verifier/1` |
| Constraint-wise aggregation | `mafin-constraint-vote/1` |
| Execution record | `mafin-execution/2` |
| Budget accounting | `mafin-budget-accounting/3` |
| Counterfactual summary | `mafin-counterfactual-summary/2` |

Task and inference versions are recorded in execution manifests and compared
before blocks are pooled. Budget and counterfactual versions belong to derived
reports; changes require declared reanalysis of the retained raw records. Every
version change requires a dated reason. The summary is derived by code from the
answered states; no arm writes it.

## 4. Arms, models and settings — *frozen*

Arms and their call counts are in [baseline-arms.md](baseline-arms.md). Single-condition
reports use `baseline@presentation`; the complete matrix must also distinguish
model and k, using each execution-plan block's `analysis_identity`.
The final split runs `r0`, `b1`, `b2` (at the sweep levels
of §9), `x1`, `b3h` and `b4h`. The intervention arms `b3n`, `b3i` and `b3s` answer
mechanism questions and run on development and pilot only.

- **Primary model:** `deepseek-v4.1-flash`, reasoning **on**. **Robustness model:**
  `glm-5.3-flash`, reasoning **on** ([model review](model-review.md), OD-03). Reasoning
  tokens count toward the budget when the provider reports them.
- **Presentation:** `notes` is the study condition (OD-01); `structured` is a
  secondary condition and is never pooled with it.
- **Block settings:** temperature 0.2 (including B2), output cap 16,384 per
  attempt, timeout 600 s, manual structured output, two attempts including the
  first, capped exponential backoff 8–90 s without jitter. One concurrent call
  per block, at most three simultaneous blocks; overload stops the block. Record
  these comparability-breaking fields per block. Reasoning stays on; inference
  seeds are not requested from this hosted endpoint.
- **Ordering:** randomized within each block with the fixed seeds and normalized
  schedule hashes in the execution plan. Fixed three-worker queues use the
  mean-duration packing declared in the budget projection. Provider stops and
  resets extend elapsed time; they do not change cases, repetitions or settings.
- Hosted model tags are mutable and the provider exposes no digest: the manifest
  records the tag, and that limit is disclosed with every result.

## 5. Analysis — *frozen*

The [analysis plan](analysis-plan.md) governs, in summary:

- Paired difference in reference-exact rate, cases paired within portfolios,
  **cluster bootstrap over portfolios**, 10,000 resamples with a recorded seed,
  95% intervals. Repetitions of a case are averaged before pairing.
- One primary contrast (`b3h` − `b1`), no multiplicity adjustment. The prespecified
  secondary family contains the 12 contrasts enumerated in analysis-plan §9:
  citation-gate sensitivity, control, presentation, model and external method.
  Portfolio-level paired permutation p-values receive Holm adjustment at 0.05;
  unadjusted p-values and descriptive, unadjusted bootstrap intervals are shown
  beside them. The randomization null requires within-portfolio exchangeability.
- Sensitivity analyses: without the citation gate; without the unresolved-conflict
  convention family; raw against M06-corrected records; by presentation; by model.
- Prespecified slice: cases whose reference contains at least one `undetermined`
  check — defined by the labels, not by any arm's behavior.
- Descriptive, never tested: the component rates, the confusion matrix, the
  counterfactual table, the verifier-as-detector table, the error counts.
- No equivalence or non-inferiority claim without a margin fixed in advance; an
  interval that includes zero is reported as inconclusive, never as equivalence.

## 6. Budget — *frozen*

Generated tokens are the controlled resource (C07). Every stage counts, retries
count, truncated answers count what they produced, and an unknown token count is
never read as zero. Quality is reported at the budget it used; the single-agent arm
is swept over sample counts so the primary contrast is read on a
quality-versus-tokens curve rather than at one point. `r0` spends nothing and is
outside every budget-matched contrast. Wall clock and cost are recorded but are not
the controlled resource. The primary B3h−B1 contrast uses the same per-attempt
cap, not the same realized total allocation; it cannot alone establish resource
efficiency. K=2 tie-breaking selects the first complete sample, a declared limit
of that budget point. No post-result interpolation selects an equal-token winner.

## 7. Execution, exclusions and reruns — *frozen*

- One block per arm/model/presentation/k condition; every plan item has a run ID
  assigned before execution, so an
  absent output stays visible.
- A block stopped by a usage limit, an overload or an interruption resumes with
  `--rerun-failed`, which links the rerun to the plan item instead of creating a new
  repetition. A plan item still unanswered after three resume attempts is recorded
  as failed and scores zero.
- Two independent blocks of one arm over the same plan items are conflicting copies
  and are refused; only a linked rerun supersedes an item. The parent run and
  source SHA-256 must match. Successful items and branching resume chains cannot
  be replaced. All linked executions count toward spend; only the last outcome
  contributes to quality. Unknown expenditure stays unknown. Execution-duration
  sums exclude interblock waits, which are recorded separately as calendar time.
- Runs whose execution envelope differs in a comparability-breaking field are not
  pooled unless the variation is declared with a reason.
- Exclusions are listed with every estimate. Silent exclusion is never acceptable.
- The final run requires a clean working tree (`--require-clean-tree`) and records
  the source snapshot with the results.

## 8. Stopping conditions — *frozen*

- The matrix is fixed before the run; blocks are not stopped because a difference
  looks favorable, and no arm is added mid-run.
- Interim looking at final-split quality is not allowed. Operational monitoring
  (failures, stops, token use) is allowed and is what decides a resume.
- The study stops when every planned item has an accounted-for outcome. Items that
  never completed are reported, not replaced.
- A defect found mid-run is recorded as a deviation; fixing it and re-running an arm
  requires a dated amendment and applies to every arm equally.

## 9. Decisions from the pilot — *frozen*

| # | Decision | Evidence and interpretation |
|---|---|---|
| 1 | Three repetitions for every block | R3 disagreement 0.1667 (B1), 0.1250 (B3h); whole-matrix mean and median projections both below 30 hours |
| 2 | B2 k=1, 2, 3; reuse B1 at k=1 | R5 mean sample cost 4,245.36875 tokens; matched B3h 8,274.6875; repaired B4h 10,630.96875. K=1/2 bracket B3h; k=3 exceeds B4h's projected mean |
| 3 | All 38 final portfolios / 152 cases | Projected half-width 6.10 percentage points ordinarily, 8.65 conservatively; not guaranteed power or precision |
| 4 | No practical margin | No equivalence or non-inferiority claim; zero-containing intervals remain inconclusive |
| 5 | Eleven blocks / 5,016 outcomes | Primary notes: R0, B1, B2(k=2/3), X1, B3h, B4h. Robustness notes: B1/B3h. Primary structured: B1/B3h. B3n/B3i/B3s remain pilot/development only |

The R1 near-ceiling trigger was not met; neither the task nor endpoint changes.
R7 is cleared for the revised reviewers by 112/112 accounted-for outcomes without
case failures (24 development and 32 pilot per arm). Eleven failed attempts still
recovered through retries. Earlier failed iterations remain intact and unpooled.

The full projection is **18.77 hours from means / 15.45 hours from medians**,
with three sequential block workers. Both satisfy R3. Usage resets, outages,
mutable tags and different final-case costs can extend calendar time. B2 costs at
k=2/3 are linear projections from the measured k=5 pilot, not measured durations.
The [review](pilot-review.md) records limits on debate, citation-dependent effects
and model/repetition sensitivity; a methodological freeze does not validate those
claims. The final split remains held out.

## 10. Amendments

Every change after the freeze is appended here with its date, its reason, the
experiments and claims it affects, and whether it requires a new pilot iteration
(R7). An amendment never edits an earlier entry.

| Date | Change | Affects | New pilot iteration |
|---|---|---|---|
| 2026-09-26 | Correct legacy temperature metadata in new v2 manifests; audit original attempts | B2/B3s manifest interpretation and M12 preflight; no inference behavior or endpoint changes | No; regression tests and renewed preflight |
| 2026-09-26 | Add execution supervisor, durable initial checkpoint, case-boundary stops, explicit quota-stop handling and final completion gate | Operational execution/recovery and final-label access; matrix, prompts and estimands unchanged | No; mocked failure-path tests and renewed preflight |

### Pilot continuation decision — 2026-09-21 (before protocol freeze)

After the documented R7 stop, the owner instructed continuation of execution.
Complete the original `repeats`, `robustness` and `structured` stages (256 remaining
items) under the existing model, prompt, output cap, retry, scoring and concurrency
settings. Preserve all 444 previous outcomes, including the 13 execution failures;
do not retry completed failed cases to replace their outcomes.

This permits additional feasibility measurements and does not clear R7, validate
Self-Refine, close M11 or authorize final-split evaluation. The known 10/32
Self-Refine breach is acknowledged by exact block hash in
`data/results/pilot-0.2/continuation-2026-09-21/decision.json`. A new or changed
threshold breach still stops execution for review. Source/workload checks and
provider-stop rules remain in effect. Resolving the failure mechanism and rerunning
affected arms under a dated amendment remain required before protocol freeze.

### Reviewer and reporting corrections — 2026-09-21 (before protocol freeze)

The [repair plan](reviewer-repair-plan.md) documents the reviewer output-task
conflict, strict concern-list contract and budget correction found during pilot
review. `x1` and `b4h` require development validation followed by a separate pilot
iteration on their entire original subset. Models and inference settings remain
fixed. Budget accounting includes failed outcomes, and counterfactual summaries
retain and pair within repetitions. These deterministic report corrections require
reanalysis with unchanged metric definitions, quality labels and endpoints; they
do not require reinference of unchanged agent arms.
Original reports and outcomes are preserved. M11 remains open pending this evidence
and completion of the five protocol decisions.

### Second reviewer correction — 2026-09-22 (before protocol freeze)

The first correction failed its development gate (X1: 2/12 execution failures;
B4h: 0/12) and no pilot reruns started. Preserve those outcomes. The
[second declaration](reviewer-repair-iteration-2.md) frames the shared contract as
review criteria and adds a finite stopping procedure, without changing its content
or inference settings. It selects six development portfolios disjoint from the
first repair, then permits full-subset pilot reruns only after both arms pass.
The reviewer version is now `mafin-review-prompt/en-2`. The version table in §3
describes the original pilot; it will be reconciled only after validation.

The [completed-pilot review](pilot-review.md) records provisional repetition,
precision and B2-sweep decisions. No practical margin is justified. Reviewer
reliability, the full budget projection and the final protocol freeze remain open.

### Resource projection clarification — 2026-09-22 (before protocol freeze)

The [resource projection declaration](main-budget-plan.md) fixes arithmetic means,
including failures, for R5's previously unspecified token-summary estimator. It
reports medians as a sensitivity and projects the complete primary and secondary
matrix with three block workers. B1 is reused as the k=1 budget point. No endpoint,
label, model behavior or original outcome changes. Both projected wall times must
satisfy the existing R3 limit before retaining three repetitions throughout.

### Freeze and final accounting clarification — 2026-09-22

The original 700-item pilot, failed 24-item repair and successful 112-item second
validation are all retained separately. Review of the second validation clears
R7 for the corrected X1/B4h method. No original failure is replaced. The five
pilot decisions are now fixed in §9; the version table now identifies the methods
for the final study rather than the original pilot.

Budget accounting/3 validates complete parent-linked resume chains, retains all
expenditure and prevents basename collisions from hiding execution-envelope
changes. Reanalysis of all **836 outcomes** leaves their numerical quality and
budgets unchanged: none used a linked resume. This is a measurement-integrity
correction with unchanged endpoints; it requires regression tests and reanalysis,
not another inference iteration. The archive keeps the executed sources.

The [analysis-plan clarification](analysis-plan.md#9-freeze-clarification--2026-09-22)
fixes the ambiguous secondary-family reference and test procedure before final
inference. It also corrects the draft's equal-total-budget wording. The exact
plan freezes block identities, ordering, settings and schedule digests. M12 must
verify the secondary-analysis implementation, condition separation, a clean source
snapshot and all dry-run manifests before the first final call. Final labels and
quality reports stay closed during operational execution. No new prompt, rubric,
endpoint, aggregation or arm tuning is permitted under this freeze.

The freeze also corrects two counts copied from release 0.1 into the 0.2 split
table: development has 699 planned checks and final has 1,144, counted directly
from workload assessment plans (previously 679 and 1,220). No packet or reference was changed,
and no final answer or reference label was inspected for this metadata check.

### M12 temperature-metadata correction — 2026-09-26

The first clean-checkout preflight stopped at B2: the v2 execution manifest
reported temperature 0.4, whereas the runner used B1's 0.2. The same legacy
metadata branch affected B3s. Auditing every recorded attempt in their original
pilot blocks confirms client settings of 0.2 for all **423 attempts**: 162 in B2
(160 successful, two retry errors) and 261 in B3s (260 successful, one retry
error). This establishes the settings recorded by the client, not the hosted
provider's internal implementation. The raw manifests and traces are preserved;
the discrepancy must be disclosed when using those manifests.

The correction makes new v2 manifests report the actual 0.2 setting and retains
the legacy v1 self-consistency setting of 0.4. No model call, prompt, route,
aggregation, outcome, endpoint or frozen schedule changes. Consequently it
requires regression tests and renewed preflight, not a new inference pilot.
The [preflight record](m12-preflight.md) links the read-only telemetry audit,
failed validation, corrected source snapshot and subsequent validation evidence.

### M12 execution instrumentation — 2026-09-26

Before final inference, implement the three frozen worker queues with an inherited
exclusive lock, a durable schedule checkpoint before the first case, graceful
stops between cases, bounded parent-linked resumes and an operational completion
audit. Preserve all attempts and expenditure; reject incomplete or changed traces.
The final-reference loader and automatic report option require audited closure.

Provider-stop recognition now also covers HTTP 402 and explicit usage/quota
messages, applying §7's usage-limit rule without retrying them as parsing errors.
Global admission waits 600 seconds after transient overload or 3,600 seconds after
an explicit usage/quota/payment limit; other workers finish their current case
before stopping. These waits do not change inference settings or the three-resume
allowance, and are recorded as calendar time. A provider reset is not guaranteed
within the wait. A completed block's failed cases remain failed; no replacement
block is launched to improve its outcomes.

These changes affect operational measurement and recovery, not prompts, models,
reference labels, arms, schedules or estimands. They require development-only
failure-path tests and renewed clean-source preflight rather than model retuning
or another pilot. The [execution record](main-execution.md) documents the commands,
completion gate, crash limits and eventual launch artifacts. The original M11
freeze and both earlier preflight iterations remain preserved.

### M12 recovery of inert legacy metadata — 2026-09-27

At 02:50 UTC the first resumed workers reached the provider's session usage limit.
They saved terminal `stopped_overload` checkpoints. The controller then failed its
cross-block comparison: original manifests contain `debate_min_rounds=1`, while
the first resumes contain `2`. The unpinned legacy environment default changed
after the owner's shutdown. The first-resume preflight checked every frozen v2
setting but did not reject this unused v1 field; the stricter collector did.

Inspection of the unchanged executed source confirms that diagnosis-input/2 never
reads `DEBATE.min_rounds`. V2 B4h makes one challenge per family, followed by a
revision only when the challenge contains concerns. There is no v1 convergence
loop in these arms. Other comparability-breaking fields are identical within each
of the three saved chains. This is an operational metadata discrepancy, not a
change to the executed debate algorithm.

Recovery uses an explicit controller-only adapter, `scripts/recover_main.py`,
archived under `data/results/main-0.2/recovery-2026-09-27/`. It supplies the existing
collector's declared-variation mechanism with a reason for this field alone,
restricted to the exact audited source digest, v2 schemas, frozen manifests and
values 1 or 2. It never rewrites raw results. The scope guard, ordinary strict
comparison and parent-chain checks remain active. The runtime adapter is confined
to the controller interpreter: workers start fresh interpreters from the original
clean checkout and original passing preflight. Their subsequent legacy metadata is
pinned to 1. Prompts, settings used by inference, schedules, reference labels and
analysis estimands remain frozen. The adapter must also be used for final report
replay; its digest and declaration are recorded with the operational history and
report, rather than silently treated as part of the original preflight.

All six saved blocks were audited against their SQLite traces before admission:
1,143 outcome executions, including one replaced failed execution, are preserved.
The original sealed artifacts are unchanged. There are 1,137 successful unique
outcomes, five current failures and the remaining unanswered items. No final
reference or quality score was inspected. The recovery adds eight offline
regressions; the full suite passes 373 tests, plus Ruff and whitespace checks.

The owner reported a session-quota reset about five minutes after 02:52 UTC. This
one recovery therefore permits admission no earlier than **03:00 UTC**, after its
audits pass, instead of starting an additional one-hour wait from the review's
completion. This owner-reported time is not verified provider availability. A
further limit response uses the existing global 3,600-second cooldown; the
three-resume allowance remains unchanged. The adapter record preserves this
exception and the prior `needs_review` checkpoint.
