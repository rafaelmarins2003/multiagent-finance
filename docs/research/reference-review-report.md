# M03 — Reference review, adjudication status and limitations

Date: 2026-09-13. This is an actual status report about the
[development reference package](reference/README.md), not a simulated human study.
M03 closes through the [bounded-scope decision](scope-decision.md): no finance
reviewers are available, so the review phase below was not performed.

## Completed work and current claim boundary

The synthetic reference package and annotation tooling are implemented. It contains
28 authored cases, 54 individual checks and 55 required explanation meanings,
plus nine paired interventions and eight authored response-calibration examples.
Inputs and labels are separate; labels are tied to validated input digests.

On 2026-09-13 the project owner confirmed that no reviewers with finance experience
are available for independent annotation. **There are zero human
annotations, zero independently reviewed case pairs, no adjudications, and no
measured inter-annotator agreement.** The empty [annotation collection](reference/annotations.json)
records this accurately. No colleague, adviser or reviewer was contacted by tools.

Current work supports an inspectable **synthetic constraint/evidence reference**.
It does not establish financially realistic policies, independently judged
explanation adequacy, or practical investor/adviser benefit. M02's financial-quality
version of RQ1 is withdrawn from the initial study by an explicit, dated decision
rather than silently. The bounded replacement must not be described as an evaluation
of financial explanation quality. Its C11 risk, that the rule control solves the
structured task, is handled by decision point S1 in the scope decision.

The [scope decision](scope-decision.md) records the consequence. The initial study
is restricted to synthetic constraint/evidence reasoning, with a revised RQ1,
a reference-exact primary endpoint and a new working title. It lists the
financial-quality claims that are now unsupported. M04 can use these synthetic
semantics. Domain review can return only through a dated amendment, before the
M11 freeze for primary claims.

## Actual package composition

These are **reference distributions**, not system performance or annotation agreement.
Cases are deliberately diagnostic development examples, not a representative sample.

| Property | Count |
|---|---:|
| Synthetic cases | 28 |
| Construction families | 9 |
| Equity-sleeve / whole all-equity / unknown scope | 25 / 2 / 1 |
| Reference checks: met / violated / undetermined / not applicable | 25 / 13 / 15 / 1 |
| Reference alignment: no violations / violations / undetermined | 4 / 9 / 15 |
| Reference evidence coverage: complete / partial / none | 11 / 5 / 12 |
| Prespecified development pairs | 9 |
| Checks mechanically re-derived from inputs / disagreements with labels | 54 / 0 |
| Human annotators / independent annotations / adjudications | 0 / 0 / 0 |
| Raw agreement / Cohen's kappa | Not measured / Not measured |

The [case index](reference/case-index.json) maps every case to its origin, purpose
and family. It expands the original D01–D12 examples and M02-E01–E06, adding false
applicability, future availability, insufficient per-asset statistics and missing
funding policy. No cases or policy labels were selected using model outputs.

## Author-side issues resolved while constructing the reference

These are documented specification decisions, **not disagreements between human
annotators**. No inter-rater score can be calculated from them.

| ID | Issue found | Resolution and affected artifacts |
|---|---|---|
| M03-A01 | A maximum-position label could hide multiple breached holdings and obscure the denominator | Instantiate one check per holding; dev-004 explicitly records A and B as separate breaches and C as met. Original 12 design examples remain unchanged; their aggregate check counts differ. |
| M03-A02 | A preliminary stale-volatility fixture combined an old observation date with a window ending later, introducing an unintended temporal inconsistency | dev-009 uses a matching older required/supplied window ending 2026-07-31 and observation date 2026-08-01. The 30-day freshness rule alone makes it stale on 2026-09-10. This correction occurred before evaluation. |
| M03-A03 | An absent policy could be confused with non-applicability | dev-008 has no plan and no vacuous pass; dev-028 keeps the requested funding check unresolved because policy is absent. dev-024 alone establishes non-applicability from an inactive obligation. |
| M03-A04 | A partial sector weight could be read as exact or used to justify a pass | dev-013/dev-014 record lower and upper bounds; 45% already breaches a 30% cap, while 20% with an 80% unmapped remainder does not establish compliance. |
| M03-A05 | “Inconclusive” could refer to three different events | Financial `undetermined`, annotator `cannot_judge` with a null label, and operational failure have separate representations and accounting rules. |
| M03-A06 | Adequate calibration example cal-01 cited `[policy-vol, @assessment_plan]` for the volatility gap, while the reference support set is `[policy-vol, scope]`. Under the support-set rule, the example would fail the evidence gate it was meant to pass. | Found while writing the re-derivation's support conventions. Per the guide, `@assessment_plan` supports absent policies or identifies the assessment; the policy already names method and window. The calibration citation was changed to `[policy-vol, scope]`; no label changed. Alternative sufficient sets remain an M08 sensitivity analysis. |

## Verification and what it establishes

The offline validator checks all 28 packet/reference identities, the 54 planned
checks, source/observation links, status/gap relationships, derived summaries,
the nine expected pair relationships, and agreement between three exported schemas
and their Pydantic definitions. It explicitly reports zero human annotation records.

It also [re-derives](../../src/mafin/research/rederive.py) every check's state,
gap reasons and required inputs, observation bounds/identity and minimal support
set from the input packet alone. It uses the guide's decision rules and its
[written support conventions](annotation-guide.md#mechanical-re-derivation-and-support-conventions).
All 54 authored checks agree. The implementation was written with the labels
visible, on the same AI-assisted author side. It shows the labels follow written
rules, not that those rules are financially appropriate. Shapes without a
convention raise an error instead of being guessed. Required explanation meanings
and prohibited claims are prose and are not re-derived.

Regression tests cover corruption of inputs, omitted checks, invented citations,
incorrect summaries, duplicated cases, answer fields in task input, financial versus
annotator uncertainty, invalid adjudication provenance, and broken counterfactual
invariance. Separate decimal calculations check example concentration comparisons,
scope conversions and sector bounds against source facts. They are software and
synthetic arithmetic checks, not independent financial judgments.

Validation commands and final outcomes are recorded in M03's notes in
[TODO.md](../../TODO.md). No live LLM or financial-provider calls are required.
The existing v1 runtime, prompts, routing, workload loading and experiment metrics
are unchanged by this step. The original financial experiment has not been rerun.

## Deferred review work (only if reopened by amendment)

1. Establish actual reviewer access, qualifications, conflicts and assignment scope.
   One reviewer can provide useful domain feedback, but cannot produce inter-rater
   agreement. Reviewer pseudonyms and authentic timestamps accompany submissions.
2. Train using the public calibration examples; independently label a fresh assigned
   subset without the author gold. Record prior exposure. A case whose gold a reviewer
   has already studied belongs to training, not the independent agreement estimate.
3. Resolve financial realism, constraint granularity, source precedence/freshness,
   funding-policy interpretation and required explanation meanings. Independent
   reviewers should also challenge the task's usefulness beyond template reports.
4. Retain original labels, then adjudicate disagreements. Report distributions,
   completion, uncertainty, agreement and unresolved cases before promoting any
   domain-reviewed reference version. The procedure and blank form are ready.
5. Reassess M02's proposed practical-effect margins with domain input; freeze a
   supportable task/rubric before the final dataset and main experiment.

Additional limits: issuer aggregation, near-threshold numeric uncertainty and more
diverse qualitative source disputes need further development cases. The current
28 have nine construction families and cannot justify statistical generalization.
Source dates, freshness limits, asset IDs and policies are synthetic stipulations;
historical-risk values are not estimates from observed market returns. No grading
of free-form model outputs or agreement statistics has been implemented in M03;
those implementations belong to M08. The re-derivation covers only packet shapes
present in these 28 cases. The guide lists the shapes it refuses, which M04 must
define or reject.
