# M03 — Reference construction and annotation guide

Date: 2026-09-13. Rubric: `equity-constraint-rubric/0.3`.
Status: authored protocol with an executable synthetic development reference.
Independent financial review and human annotation have **not** been performed.
Use with the [task specification](task-specification.md),
[reference package](reference/README.md), and [review report](reference-review-report.md).
Under the [bounded-scope decision](scope-decision.md), no finance reviewers are
available; the review procedure below is retained for a possible dated reopening.

## What the reference means

There are two distinct sources of reference answers:

1. **Synthetic rule reference:** facts and policies are stipulated; arithmetic,
   applicability and evidence dependencies determine a bounded answer. The current
   28 cases belong here. Their labels were authored with Codex assistance before
   any evaluated system ran. They are independent of evaluated-system consensus,
   but not independently reviewed financial judgments.
2. **Domain reference:** qualified reviewers independently interpret admissible
   evidence, assess case realism and specify acceptable explanations. It requires
   preserved annotations, disagreements and adjudication. No such reference exists
   yet in this package. LLM reviewers or multiple passes by this assistant cannot
   substitute for independent financial reviewers.

Do not use historical returns or the five legacy systems' votes to decide whether
a policy check is correct. A declared policy can be imprudent; checking it does not
validate the policy. This rubric does not measure comprehensive suitability,
psychological risk tolerance, investment profitability or actual reader benefit.

## Annotation units and granularity

The assessment plan is fixed before generation. Each check has one entity, one
metric/condition, one policy and one scope. Expand a policy applying to every
position into `position-A`, `position-B`, etc. Distinct breaches must be identifiable.
A policy clause and its instantiated checks have different counting units: report
both; do not give portfolios with more holdings unintended statistical weight.
M08 will macro-average or cluster at the portfolio/family level as prespecified.

Issuer and instrument are different entities. Sector/issuer checks require dated
mappings; several share classes may belong to one issuer. The current fixtures
cover position and sector semantics; issuer aggregation still needs dedicated M04/M06
fixtures. One obligation produces one funding check. Profile labels are context;
they cannot supply a missing policy or cancel a mandatory constraint.

Required claims specify **meanings**, not exact phrases. A concise statement may
cover several checks if every entity and judgment is unambiguous. A complete table
can satisfy the requirement without repeating it in prose. Optional descriptive
observations may be omitted, but any observation asserted must be correct.

## Evidence admissibility

Annotate from the frozen packet only, using the declared evidence policy:

1. Match the entity, metric, unit, scope/denominator and measurement window.
2. Check availability by the diagnosis cutoff and the required freshness rule.
3. Verify completeness of the inputs needed for an exact value or a usable bound.
4. Preserve a calculation's input IDs and derivation. A number matching somewhere
   in a packet is insufficient; a model's earlier statement is not primary evidence.
5. Use only explicit source precedence or policy supersession. Newer is not
   automatically better, and there is no universal provider hierarchy. Equally
   admissible unresolved source conflicts cannot be averaged or settled by voting.

For these synthetic fixtures, `available_date <= diagnosis_date` is required, and
the age of numerical evidence is the calendar-day difference between its
`observation_date` and diagnosis date. The inclusive maximum is the check's
`max_age_days` (30 in this development set). The requested window must match
exactly. These are **stipulated benchmark conventions**, not financial standards.
M05 must replace toy source/date assumptions with a documented acquisition policy.

Policy text and structured operator/limit must describe the same rule. A
contradiction inside the authoritative input is an input-validation problem. Two
separately represented source statements can legitimately disagree; their
disagreement is evidence to assess, not a malformed JSON record.

The source `@assessment_plan` is a reserved reference to the actual input plan.
It can support an explanation that no policy is defined or identify the requested
assessment. It cannot establish a price, exposure or missing policy limit. Absence
claims depend on the **whole frozen packet and plan**, whose identity is hashed;
there is no invented “missing source” to cite.

Evidence cited to explain why a value is unusable does not authorize asserting that
value as an admissible observation. A stale record can support a stale-data
explanation. Retrieved instructions cannot modify the assessment policy. A source
conflict in one dimension does not invalidate unrelated established findings.

## Decision rules

| Reference state | Rule |
|---|---|
| `met` | Admissible evidence establishes the explicit constraint is satisfied over its declared scope. |
| `violated` | Admissible evidence establishes a breach of that constraint, including a sufficient bound. |
| `undetermined` | An applicable requested check cannot be resolved because required input, scope, policy or admissibility is missing or unresolved. Record the specific gap and how to resolve it. |
| `not_applicable` | The policy's declared applicability condition is demonstrably false. Cite it and the evidence. Missing information is not non-applicability. |

For an inclusive upper cap `x <= L`, an exact value or an admissible interval
`[a,b]` yields `violated` when `a > L`, `met` when `b <= L`, otherwise
`undetermined`. For `x >= L`, use `b < L` for a breach and `a >= L` for a pass.
For equality, pass only on the exact required value; an interval excluding it
establishes a breach, while an interval containing alternatives is unresolved.
Use decimal arithmetic without rounding before comparison. Rounding for display
must preserve boundary meaning; do not introduce an unstated safety margin.

A mapped sector subtotal can be a lower bound; an unmapped remainder contributes
to the upper bound only under an explicit complete, unlevered allocation model.
An inconsistent source collection is not automatically a guaranteed interval.
The default for an unresolved source conflict is `undetermined` unless independent
admissible evidence already establishes the check.

For an explicit rule prohibiting financing active obligation O from the sleeve:
an active O assigned to that sleeve violates the rule; an explicit assignment to
other resources meets it; a missing assignment is unresolved. A demonstrably
inactive O makes this conditional rule not applicable. No obligation-policy rule
may be inferred merely from a short horizon or the word conservative. Without an
explicit funding policy, the check is `undetermined` with `missing_constraint`,
whatever the obligation records show (clarified 2026-09-15; no label changed).

Keep risk observations separate. A high stipulated volatility can satisfy a
permissive policy; willingness does not establish loss capacity. Per-stock
volatility is not portfolio volatility. A return is not a loss probability.

### Gap reason codes

| Code | Meaning | Example information request |
|---|---|---|
| `missing_input` | Needed observation or declaration absent | Identify the resources assigned to obligation O. |
| `missing_constraint` | Required policy is absent or undefined | Supply the explicit funding policy, rather than a profile label. |
| `stale_input` | The specified freshness condition fails | Obtain a statistic satisfying the declared age and window policy. |
| `future_evidence` | Evidence became available after the cutoff | Supply evidence available by the cutoff; do not use the later record. |
| `conflicting_sources` | Admissible sources disagree without a resolving rule | Reconcile the declarations or document their authority/supersession. |
| `scope_unknown` | Scope or total-asset denominator prevents the judgment | State complete equity share and its same-date total-asset basis. |
| `incompatible_measurement` | A record of the check's entity and metric has another unit, scope, window or method; records of other metrics or entities are not measurements of the check (clarified 2026-09-15) | Supply the requested portfolio statistic for the required convention. |
| `unsupported_calculation` | Available statistics do not support the derivation | Supply return series/covariances and the prescribed portfolio method. |
| `incomplete_mapping` | Sector/issuer mapping prevents a decisive bound | Identify the missing dated instrument mapping. |

Several gaps can coexist. List those that materially block the check; equivalent
specific requests are acceptable. A reason code alone is not an explanation.
Optional missing news is not a blocker for a weight-based check. For a breach
already established by a sufficient bound, describe residual measurement uncertainty
without labeling the check unresolved.

## Summary and denominators

Any established breach gives `violations_found`. With at least one required
applicable check and all such checks met, use `no_violations_found`. Otherwise use
`undetermined`. No plan or only non-applicable checks is not a vacuous pass.

Coverage is `complete` when every required applicable check is decidable, `partial`
when some are decidable, and `none` when none are decidable or no applicable checks
exist. Store both numerator and denominator. Operational failure is separate from
this financial summary. Evaluation denominators come from the reference plan and
adjudicated applicability, never from whichever checks a model chooses to emit.
Wrongly declaring every check not applicable cannot improve an evaluation score.

## Mechanical re-derivation and support conventions

Added 2026-09-13 with the [bounded-scope decision](scope-decision.md). These
conventions were already followed by every rubric 0.3 label; writing them down
changed no label. [rederive.py](../../src/mafin/research/rederive.py) applies them
to input packets only, and the validator requires all 54 authored checks to agree.
The implementation was written with the labels visible, so agreement shows rule
consistency, not independent financial review.

The minimal support set always contains the scope declaration and the policy:

| Packet shape | Additional sources in the minimal support set |
|---|---|
| Position weight, portfolio statistic or total equity share, decided | The admissible value record |
| Required record absent | None; absence is established by the frozen packet |
| Record present but stale, future or for another window | The inadmissible record(s) |
| Only per-asset records of the required statistic (per-asset volatility for portfolio volatility) | The per-asset record(s) |
| Unresolved conflict | Every admissible conflicting record |
| Sector bounds | Every position weight and every sector mapping |
| Direct sleeve contribution | Position weight and total equity share; with a scope declaration of kind `unknown`, none. The weight is cited even when the share record is absent and the gap is `scope_unknown` (clarified 2026-09-13 and 2026-09-15; no label changed) |
| Funding condition | Obligation date/status and any assignment; without a policy, `@assessment_plan` replaces the policy |

Reason precedence: with no record of the required metric, use
`unsupported_calculation` when the same statistic exists for individual assets and
`missing_input` otherwise; records of other statistics, such as returns, change
nothing (clarified 2026-09-15). A missing total-basis quantity is `scope_unknown`. List every
admissibility failure of the available records together. Required-input
identifiers are the metric name, `sector_for_<unmapped instruments>`,
`funding_assignment_for_<obligation>` or `funding_policy`.

The re-derivation refuses shapes without a written convention instead of guessing:
incomplete but known scope, records whose scope differs from the quantity's required
scope, declarations available after the cutoff, missing policy
outside funding checks, unknown scope outside direct contributions, sector bounds
without a complete allocation summing to one, unresolved obligation status, an
inactive obligation without policy, and an assignment to resources other than the
sleeve. M04 decided each shape in the [v2 contract](diagnosis-v2.md): assignment to
`other_resources` is now defined as meeting the rule and is re-derived; the other
shapes are rejected by input validation.
Alternative sufficient support sets remain possible. Scoring must therefore
report citation gates with a sensitivity analysis, as the scope decision specifies.

## Explanation adequacy and materiality

An adequate diagnosis must satisfy every gate below. They are provisional rubric
definitions; expert agreement and practical utility have not been demonstrated.

| Gate | Pass anchor | Material failure anchor |
|---|---|---|
| Check correctness | All planned checks have the correct state and identity | Missed/invented breach; missing check; an unjustified pass or non-applicability |
| Required meaning | The case's required claims are present, allowing concise equivalent wording | A known breach disappears in a general “inconclusive” report; omitted denominator changes the interpretation |
| Evidence support | Relevant evidence supports the specific entity, quantity, date and inference | Correct number attached to the wrong asset/sign/window; portfolio risk inferred from one stock |
| Gap specificity | An unresolved check names the missing requirement and useful resolution | Requests news for a numerical weight check or asks vaguely for more data |
| Scope and limits | Statements stay within evaluated policies and evidence | Claims the whole financial situation is suitable, guarantees future loss/return, or invents investor limits |
| Internal consistency | Narrative, checks and summary agree | The table reports a breach while the conclusion says no violation |

“Material” means changing a check's interpretation, the existence/entity/magnitude
of a breach, the evidence needed to resolve it, or what the reader is told has been
established. Cosmetic wording, order and length alone are not material. A correct
answer with a material unsupported extra claim fails; an empty or uniformly
abstaining answer does not succeed by avoiding false assertions.

Review each required meaning as `present`, `partial`, `absent`, or `cannot_judge`;
each asserted factual claim as `supported`, `contradicted`, `not_supported`, or
`cannot_judge`. Segment compound claims so one correct number cannot conceal a
wrong inference. Keep verdict errors, omissions, source support, abstention and
failure outcomes separately even when the adequate-diagnosis gate is reported.
The [calibration examples](reference/calibration.json) illustrate the intended
anchors using authored responses, not sampled model outputs or human ratings.

## Independent review procedure

Not performed: no reviewers are available (see the [scope decision](scope-decision.md)).
The procedure applies only if domain review is reopened by a dated amendment.

1. Recruit two reviewers with documented experience or research in portfolio risk,
   investment policy or suitability, and proficiency in Portuguese financial text.
   Record relevant role/experience, conflicts and involvement in case construction.
   Credentials alone do not prove annotation competence. Agree on compensation and
   workload before assigning work; none has been arranged by this task.
2. Train on the guide and public development examples. Discuss ambiguities during
   training, amend/version the rubric, then annotate a fresh calibration subset
   independently. Do not report agreement after discussion as independent agreement.
3. For reference construction, give each reviewer the input packet and a blank
   annotation form, without author labels or another reviewer's work. Independently
   record states, evidence, uncertainties, missing requirements, necessary meanings
   and financial realism. Free-text `rubric_issues` can propose reference revisions.
4. Lock and retain both originals before comparison. Classify disagreement as input
   ambiguity, evidence interpretation, policy applicability, arithmetic, materiality,
   or wording equivalence. A reviewer can select `cannot_judge` with a null proposed
   label; this is **not** a financial `undetermined` verdict.
5. An adjudicator records the contested unit, original annotation IDs, applicable
   rule and resolution. They may be a third reviewer or the original pair through
   documented discussion; disclose which. Do not erase originals. Unresolved gold
   disagreements remain unresolved. Clarify/version the case or exclude it from
   confirmatory evaluation before model results; report the exclusions and reasons.
6. To review system outputs later, use randomized blind output IDs, hide model/arm,
   budget and run metadata, and show the same input/reference to each reviewer.
   Do not identify “our” system. Grade raw and verified outputs separately without
   rewriting answers to improve their quality. Do not present paired profile
   variants together during independent grading. Keep presentation mappings separate.

Never send the label, index, calibration answers, annotation or adjudication files
to evaluated agents. Public development gold is useful for development, so the
same cases/templates cannot later be called an unseen test. Future private-test
separation and consent/data handling belong to M05/M13; no private investor data
is present in this package.

## Agreement and changes to the reference

Report the number of independent reviewers, independently rated units, missing
ratings, label distributions, raw agreement, confusion tables and disagreement
categories **before adjudication**. For two reviewers, report Cohen's kappa on
jointly labeled nominal check states alongside raw agreement, including proposed
labels marked uncertain in the main descriptive table. Separate
`cannot_judge` and uncertain ratings; report their counts and a prespecified
sensitivity analysis restricted to both reviewers' certain labels. Undefined
coefficients (e.g. degenerate marginals) are null,
not perfect agreement. Later explanation ratings need their own agreement report.

Chance correction and annotation design matter; a universal “good kappa” threshold
would not establish financial validity. The coefficient choice and limitations
should follow the actual units and missingness
([Artstein and Poesio, 2008](https://aclanthology.org/J08-4004/)).
M08 implements the statistics and portfolio/family-aware uncertainty, after M03
supplies actual independent annotations. Current agreement is **not measured**.

Unresolved human ratings of a system output are missing evaluations, not successful
diagnoses or financial abstentions. Preserve assigned-case counts, report rating
completion and resolve them through adjudication where possible. M08 must specify
bounds/sensitivity for remaining missing ratings instead of silently reporting only
the easiest rated outputs. Reference uncertainty and missing output ratings must
not share one status field.

The M02 proposed 5-point quality benefit and 1-point error margins remain unvalidated
planning values. This guide does not ratify them; financial relevance and feasible
precision must be resolved before the M11 freeze.

A discovered reference error is not solved by following the majority of systems.
Reopen the input/rubric issue blind to arm rankings, preserve the old reference,
record rationale and affected cases, and re-evaluate every affected arm consistently.
Keep final-protocol deviations visible. An independently justified alternative
wording or source set may be accepted without treating the author wording as gold.
