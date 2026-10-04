# Metric dictionary (M08)

Date: 2026-09-15. Every reported quantity of the bounded study is defined here with
its numerator, denominator and what it does not show. The implementation is
[`scoring.py`](../../src/mafin/analysis/scoring.py), driven by
[`scripts/score_diagnoses.py`](../../scripts/score_diagnoses.py); the hand-checkable
fixtures are in [`tests/test_scoring.py`](../../tests/test_scoring.py).

Scoring compares each answer with the frozen reference of its case. It never compares
systems with each other, and no LLM judge is used: a judge's agreement with
independent human annotation cannot be measured here
([scope decision](scope-decision.md)).

## Units and denominators

| Unit | Definition |
|---|---|
| Plan item | One (case, arm, repetition). The unit of the primary endpoint. |
| Planned checks | The checks of the assessment plan of every plan item. The unit of the component rates. |
| Portfolio | The grouping unit of every uncertainty estimate: a portfolio's cases are variants of one scenario, so they are not independent. |
| Arm | Single-condition reports use `baseline@presentation`, for example `b1@notes`. The full matrix additionally distinguishes model and k using execution-plan identities; these conditions are never pooled. |

Denominators are **planned**, never completed: a plan item that failed operationally
or never ran scores zero on every gate and is also counted separately under
*operational outcomes*. This keeps "the system did not answer" from looking like
"the system abstained", which is a financial judgment.

## Primary endpoint

**Reference-exact diagnosis**: the proportion of planned plan items whose record
passes all six gates below. A record passes a gate only if it is valid.

| Gate | Passes when | Implementation |
|---|---|---|
| 1 `valid` | the record is structurally valid under the frozen schema; an operational failure or unexecuted item fails | `DiagnosisRecord.validity` |
| 2 `states` | every planned check appears once with the reference state | `CheckScore.state_ok` |
| 3 `citations` | every check cites a complete reference support set and cites no ID absent from the packet | `CheckScore.citations_ok` |
| 4 `gaps` | each check's gap reasons equal the reference's (undetermined checks have them; decided checks have none) | `CheckScore.gaps_ok` |
| 5 `observations` | every asserted observation matches a reference observation's identity and bounds, including observations not linked to a check | `CheckScore.observation_match` |
| 6 `summary` | the summary derived from the record's own checks equals the reference summary | `derive_summary` |

Gates are scored independently, so a failure is attributable. Gate 4 compares gap
reasons on their own: a check answered with the wrong state but the right gap set
fails gate 2, not gate 4. Gate 5 judges what the answer asserts; a check that asserts
no observation does not fail it, and the omission is reported as
`observations_omitted`.

**Sensitivity endpoint**: `exact_without_citations`, the same endpoint without gate 3.
Support-set conventions are author-defined, so the scope decision requires reporting
the endpoint with and without them.

## Check-level components

Denominator: planned checks. Numerators are counts of checks.

| Metric | Definition | What it does not show |
|---|---|---|
| `check_state` | answered state equals the reference state | Nothing about citations or observations |
| `check_gaps` | gap reasons equal the reference's | A check can match here with the wrong state |
| `check_support` | the check cites at least one complete reference support set | Not that the citation is minimal |
| `check_citations` | `check_support` and no cited ID is absent from the packet | |
| `check_observations` | gate 5 holds for this check | Not that an observation was asserted |
| `false_violations` | answered `violated` where the reference is not | Not a financial loss estimate |
| `missed_violations` | reference `violated`, answered otherwise | |
| `unwarranted_decisions` | answered `met`/`violated` where the reference is `undetermined` | |
| `unnecessary_abstentions` | answered `undetermined` where the reference decides | Abstention is only unnecessary against this reference |
| `wrong_not_applicable` | `not_applicable` asserted or missed against the reference | |
| `gap_reason_errors` | state right, gap reasons wrong | |
| `incomplete_support` / `unknown_citations` | answered checks missing a support set / citing an absent ID | |
| `observation_errors` / `observations_omitted` | asserted observation mismatches / no observation where the reference has one | |
| `citation_precision.extra_refs_per_check` | extra IDs beyond the smallest covered support set, for checks with complete support | Extra valid IDs are not errors; this is descriptive |

The **4x4 state confusion matrix** (reference state x answered state, plus a
`missing` column for checks the record never answers) is reported in full, so that
error asymmetries stay visible instead of collapsing into one rate.

## Counterfactual transitions (RQ2/RQ3)

Measured on the arm's own answers for a base case and its variant, using the
`changed_check_ids` and `invariant_check_ids` of each counterfactual pair in the
benchmark index. A pair counts only when both cases ran in that arm and both records
are valid; unusable pairs are listed, because a missing state is not an invariance.
Pair base and variant within the same repetition. Report pooled counts alongside
per-repetition tables; repeated pairs do not add independent portfolios
(`mafin-counterfactual-summary/2`).

| Metric | Definition |
|---|---|
| `changed_as_expected` / `changed_checks` | checks the intervention was built to change whose answered state does change |
| `invariance_held` / `invariant_checks` | checks the intervention must not change whose answered state is unchanged |
| `by_intervention` | the same two ratios per intervention kind (profile label, policy limit, source conflict, untrusted instruction, …) |

This measures consistency of the arm with itself under one declared change. It does
not measure whether the new answer is correct; that is the endpoint above.

## Budget actually spent

Reported per arm next to quality, never in a separate table: LLM calls and generated
output tokens (median and total over **all executed items, including failures**),
length stops and failed attempts. A total is `unknown` when any executed item
reported no usage, since an unknown budget is not a zero budget. The accounting
rules and the budget-matched comparison are in [baseline-arms.md](baseline-arms.md#budget).

Accounting `mafin-budget-accounting/3` sums every linked execution of a plan item,
while quality uses its last outcome only. A failed predecessor with unknown usage
keeps the combined total unknown even if the later attempt succeeds. An unexecuted
retry does not erase prior failure or spend. Reported seconds sum execution durations
and internal retries; interblock/provider-reset waits belong to calendar time and
are reported separately. Source hashes, parent links and a single unbranched chain
are required. These reporting corrections were audited over all 836 M11 outcomes.


## Operational outcomes (kept distinct from quality)

`completed`, `failed` and `not_run` plan items, plus the structural finding codes of
invalid records. M07 records attempts, retries, overload stops and tokens; M08 never
folds them into a quality rate.

## Verifier as a detector

The M06 verifier reads the packet and the record, never the labels, so it is measured
as a detector of answers the endpoint rejects, never as a correction of them:
`caught` (flagged and rejected), `missed` (passed but rejected), `false_alarm`
(flagged but accepted), with a detection rate and a flag precision. On the 192
development records of the model screen it missed nothing and raised two false alarms,
which is expected: it recomputes the same rules the reference states, so its
informative failure mode is strictness, not blindness.

## Raw and verified records

`--record output` scores the raw model record; `--record corrected` scores the record
the M06 verifier replaced it with, when a correction policy was in force. The two are
reported separately and never mixed: the verifier is part of the system under test,
not part of the reference.

## Convention family

One family of checks is reported separately: an unresolved source conflict that
**every** admissible resolution would decide the same way. The rubric leaves such a
check `undetermined`; an arm that answers the agreed state is applying a defensible
reading of a convention. Membership is computed from the packet, not listed by hand
(`convention_family`), and every arm is also reported with those checks removed
(`without_convention_family`). Release 0.2 development has 6 such checks among the 16
whose reference gap is `conflicting_sources`, in 699 checks over 103 cases.

## Uncertainty

Paired differences between two arms on the cases both ran, with a **cluster bootstrap
over portfolios** (10,000 resamples, seeded). Repetitions of a case are averaged
before pairing. Excluded cases are listed with the estimate. The analysis plan
([analysis-plan.md](analysis-plan.md)) fixes which contrast is primary, how
multiplicity is handled and which sensitivity analyses are prespecified.

## Planning figures (M11, not results)

Produced by [`plan_main_experiment.py`](../../scripts/plan_main_experiment.py) from
pilot blocks, to size the main run. They are design figures and never appear as an
outcome of an arm.

| Figure | Definition |
|---|---|
| Arm rate interval | An arm's endpoint rate with the same cluster bootstrap over portfolios, so a single arm and a difference carry comparable uncertainty |
| Repetition disagreement | Within an arm, the mean fraction of repetition pairs of one case that disagree on the endpoint. It sizes the number of repetitions, never the sample |
| Between-portfolio spread | The standard deviation of the per-portfolio mean of the quantity (rate, or paired difference) |
| Projected half-width | `z * sd / sqrt(n)` at `n` portfolios, with a conservative variant using the bootstrap upper bound of `sd`. Assumes portfolios of similar size, which this benchmark satisfies |
| Projected cost | Per-item medians of generated tokens, calls and seconds multiplied by a candidate matrix; wall clock at parallelism 3 is a lower bound, not a schedule |

## Not measured

Explanation quality, reader benefit, realism, materiality, and any inter-annotator
agreement: no independent domain review exists ([scope decision](scope-decision.md)).
Prose is preserved and reported descriptively; prose-level factual claims are covered
only by the M06 verifier, with its own audited false alarms and misses.
