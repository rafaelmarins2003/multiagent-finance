# Review of the completed M11 pilot

Updated 2026-09-22. All original 700 outcomes are accounted for: 687 without
execution errors and 13 failures. The final split has not run. The M11 closure and
decisions are recorded below.
This is synthetic feasibility evidence, not validation of financial suitability.
The intervals below are descriptive, unadjusted pilot intervals.

## Corrections and preserved evidence

Use the regenerated reports in `data/results/pilot-0.2/accounting-v2/`. Original
reports and raw blocks remain in place. Reanalysis confirmed unchanged quality
endpoints and contrasts, and token/call totals matching all raw attempts.

- Failed cases now count toward expenditure (`mafin-budget-accounting/2`).
  Self-Refine's generated-token total rises from 374,272 to **773,843**, debate from
  440,577 to **515,007**, and precision-stage decomposition from 659,732 to **702,779**.
  Unknown usage remains unknown. Convention-family filtering preserves telemetry.
- Counterfactual summaries now pair within repetition and retain per-repetition
  tables (`mafin-counterfactual-summary/2`). Previously a case-ID dictionary kept
  only the last repetition and could join different repetitions. The definition
  remains descriptive self-consistency: a change is not necessarily a correct
  change, and repeated pairs do not become independent portfolios.
- Reviewer requests contradicted their concern-list schema with a diagnosis-output
  instruction. The [first repair](reviewer-repair-plan.md) removed that conflict
  and required an explicit concern list. Its development validation **failed**:
  X1 had two errors in 12 cases; B4h had none. All 24 outcomes are preserved and
  neither pilot rerun started. Traces show repeated checking until the token cap.
  Fixing the output instruction alone did not establish reliability. The
  [second correction](reviewer-repair-iteration-2.md) passed both gates: 24/24
  development and 32/32 pilot outcomes per arm, without case failures. All 112
  outcomes remain separate from the earlier iterations.

## Quality and sensitivity

On all 84 primary-model cases, B1 is reference-exact on **73/84 (86.90%)** and B3h
on **81/84 (96.43%)**: **+9.52 points [95% CI +1.19, +19.05]**, resampling portfolios.
Without the citation gate, they score 79/84 and 81/84: **+2.38 points
[−4.76, +11.90]**. The headline difference depends substantially on the citation
convention. Median generated tokens are 3,670.5 and 7,342 respectively, including
failed cases; this does not establish a gain at equal expenditure.

The rule control solves all 84 cases and 604 checks without LLM calls. It establishes
an attainable ceiling under this contract, not independent financial validation.

The same 32 cases from eight portfolios give these comparisons:

| Condition | B1 exact / 32 | B3h exact / 32 |
|---|---:|---:|
| Primary model, notes, repetition 1 | 28 | 29 |
| Primary model, notes, repetition 2 | 30 | 27 |
| Primary model, notes, repetition 3 | 30 | 32 |
| Second model, notes | 30 | 27 |
| Primary model, structured | 30 | 30 |

There is no stable pilot ranking: the three same-case repetitions total **88/96
for both arms**. The second-model difference is −9.375 points [−18.75, −3.125];
the structured difference is zero [−18.75, +18.75], which is not equivalence.
The full 84-case estimate and this 32-case subset have different coverage.

On the 32-case subset, other original arms score B2 28, B3n 31, B3i 28, B3s 29,
B4h 25 and X1 18. B4h and X1 include two and ten execution failures. They do not
establish inherent limitations of debate or Self-Refine. Mechanism comparisons
remain exploratory pilot evidence.

## Exposure, failures and representative errors

The audit reconstructed **all 1,818 actual request packet views** and found each
equal to its declared presentation and access policy. Every B3i evidence-ID handoff
also matched. B3i uses the declared union of relevant entities and family metrics,
plus scope and policies; the moderator retains the full packet. This is not
disjoint information access across the entire system. Exposure audit does not
establish what the model attended to or free-text factual quality.

All **44 failed attempts** report a length stop; there are no recorded overloads.
The first two stages had 42, and repetitions added two recovered failures. Of the
first 42, 26 were self-feedback and seven challenger attempts; all reached 16,384
output tokens with reasoning and no final answer. All 97 accepted original reviewer
responses contained `concerns`; missing-field approval was not observed.

Representative primary errors, without case-specific prompt tuning:

- B1, `c-9a5aa940f4`, `k04`: correct violation state but incomplete support. Six of
  its eleven rejected diagnoses fail only the citation gate.
- B1, `c-0810f3a845`, `k05`: `missing_input` instead of `scope_unknown`, with the
  correct undetermined state. Two related cases repeat this convention error.
- B1, `c-46ad9bc81e`, and B3h, `c-416260cd13`, `k03`: unnecessary abstention on a
  check the reference can decide.
- B3h, `c-fb16c75780`, `k07`: correct violation state, incorrect observation.
- B3h, `c-03bbafc4a6`: no diagnosis after truncation. Its three missed violations
  are missing answers, not three affirmative claims that the constraints were met.

The prespecified 56-case slice containing an undetermined reference check scores
49/56 for B1, 54/56 for B3h and 56/56 for the control. The verifier flags all eleven
nonexact B1 records and both returned nonexact B3h records, but also flags five and
two exact records respectively. It is not a perfect quality oracle.

`data/results/pilot-0.2/accounting-v2/review-audit.json` contains every nonexact
item, same-case contrasts, the undetermined slice, exposure checks and budgets.
It is generated by `data/results/pilot-0.2/review-original.py`.

## Protocol decisions — 2026-09-22

- **R1:** the near-ceiling trigger is not met: B1's full first-run rate and
  case-averaged repeated estimate are below 0.90. Keep the endpoint and all cases.
- **R2:** 38 final portfolios give projected half-widths of **6.10 points** by the
  ordinary estimate and **8.65 points** conservatively. Small gains may remain
  unresolved; these projections do not guarantee final precision.
- **R3:** disagreement is 0.1667 for B1 and 0.1250 for B3h. Both exceed 0.02,
  selecting **three repetitions**. Both whole-matrix projections satisfy the
  30-hour rule, so no arm loses repetitions.
- **R5:** on matched cases, mean B2 tokens per sample, including retries, are
  `679259 / (32 * 5) = 4245.36875`; mean B3h tokens per case are
  `264790 / 32 = 8274.6875`. This selects **k = 1 and 2** around B3h. Medians select
  the same levels. K=1 is B1's method, not independent architecture evidence.
  Repaired B4h averages 10,630.96875 tokens per case. The next projected
  level above it is **k=3**, and it fits. Final sweep: **1, 2, 3**.
- **Practical margin:** none is justified; make no equivalence/non-inferiority claim.
- **R4/R7:** the second reviewer validation passes the operational gate. Retain
  the [declared full matrix](main-budget-plan.md): 11 blocks, 5,016 scheduled
  outcomes, including 456 deterministic-control outcomes with zero inference.
  Three block workers project **18.77 hours** from mean durations and **15.45
  hours** from medians. Both are below 30 hours. Usage resets, outages and
  provider drift can extend calendar time. The old 2.3-hour estimate covered
  only R0/B1/B3h and must not be presented as the full-study forecast.

B4h revises only when concerns are raised: at most `3 * families + 1` calls before
retries. B3s at k=3 spends that full amount. They do not have equal realized calls
or generated tokens. Describe B3s as an additional-inference control with this
limitation; its comparison alone does not isolate interaction at equal resources.

## Reviewer interpretation and accounting closure

The repaired pilot scores X1 30/32 reference-exact (32/32 without citations) and
B4h 31/32 on both endpoints. B4h raised no concerns and made no revisions; X1's two
revisions repaired citations only. Eleven failed attempts recovered across the 112
validation cases. These results support operational feasibility under the declared
settings, not a causal benefit from debate or financial validation. All 450 request
views in the second validation match the declared exposure. See the
[iteration report](reviewer-repair-iteration-2.md#results).

Accounting version `mafin-budget-accounting/3` additionally sums every execution in
a linked resume chain while scoring only its last outcome. Parent links and source
hashes are required; successful outcomes, competing branches and independent copies
cannot replace each other. Unknown usage remains unknown. Active execution seconds
include retries across blocks but exclude the waits between them; report those
waits separately as calendar time. No M11 input used a linked resume, so this change
leaves their numeric budgets and quality untouched. The regression audit covers all
**836 outcomes**: 700 original, 24 failed-repair development and 112 repair-2.
The preserved reports and audit are in `accounting-v3/` directories and
`data/results/reviewer-repair-2-0.2/accounting-v3-audit.json`.

The k=2 budget point has a limitation dictated by the unchanged aggregation rule:
with two complete answers, a disagreement ties and the first sample wins. It can
fill a missing first-sample check but does not provide a majority decision between
two complete samples. Retain this mechanically selected level and disclose it;
k=3 is the nontrivial voting point. Do not retune aggregation after observing final
results or describe the k=2 cost increase as evidence of a useful voting mechanism.

The [protocol](protocol.md) and [execution plan](main-execution-plan.json) record
these decisions before any final inference. The expected precision remains a limit
on interpretation: a small or unstable difference is a valid research result.
