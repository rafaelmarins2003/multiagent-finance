# Bounded experiment matrix (M10)

Date: 2026-09-15. Status: declared before any comparative run. Each row names one
hypothesis, the single factor it varies, what is held constant, the resources it
spends, the dataset slice and the comparison that decides it. Rows that cannot be
decided by a comparison in this table are deferred at the end, not implied.

Arms are defined in [baseline-arms.md](baseline-arms.md); the endpoint and its
components in the [metric dictionary](metric-dictionary.md); estimands, grouping and
multiplicity in the [analysis plan](analysis-plan.md). The original declaration
precedes pilot inference; the final breadth was frozen on 2026-09-22 in the
[protocol](protocol.md). Pilot mechanism comparisons remain exploratory.

## Held constant in every row

The packet, the task definition (`mafin-diagnosis-prompt/en-4`), the output contract,
the absence of tools, the block settings (temperature, output cap, timeout, retry
policy), the primary model and the presentation (`notes`), unless that is the varied
factor. Runs of one arm never pool across execution envelopes.

## The matrix

| # | Hypothesis | Varied factor | Arms compared | Controls | Budget | Slice | Primary comparison |
|---|---|---|---|---|---|---|---|
| H1 | Task decomposition raises reference-exact diagnosis over a strong single agent | Architecture | `b3h` vs `b1` | Same model, prompt, evidence, presentation; both scored on planned items | `b3h` spends families+1 calls against 1; read against H2 and the budget sweep | Development, then the M11 pilot | Paired difference in reference-exact rate, cluster bootstrap over portfolios |
| H2 | The gain of H1 is not only extra inference | Inference spent at fixed architecture | `b1` at k samples (`b2`, levels selected by M11 R5) vs `b3h` | Identical prompt and temperature across samples; constraint-wise aggregation | A declared sweep bracketing `b3h` in generated tokens | Development and pilot for sizing; frozen levels for final | Quality-versus-generated-tokens curve; H1 is claimed only above the curve |
| H3 | Debate between agents helps beyond the inference it consumes | Interaction with conditional revisions | `b4h` vs `b3h`, with `b3s` as the extra-inference control | `b3s` draws independent analyst samples without interaction | At k=3, `b3s` matches B4h's maximum calls before retries; realized calls and tokens differ | Development and pilot | Paired quality differences with measured expenditure; this control alone does not establish an interaction effect at equal resources |
| H4 | Specialization contributes beyond an analyst-plus-moderator pipeline | Role partition, with information held constant | `b3n` (one analyst, all checks, same packet) vs `b3h` | Both keep the moderator and full evidence; division of labor and call count differ | `b3n` spends 2 calls before retries | Development and pilot | Paired quality and budget differences; an inconclusive result does not identify assembly as the cause |
| H5 | Restricting each analyst to its family's evidence changes quality | Information access, with roles held constant | `b3i` vs `b3h` | Same roles, same moderator; the filter is computed from the plan, never from labels; the case's reference is untouched | Same as `b3h` | Development | Paired difference, with the per-family record of what each analyst saw |
| H6 | Answers change where the intervention should change them and hold where it should not | Case variant | Every arm, within itself | Base and variant of the same portfolio; only valid records count; unusable pairs are listed | None extra | Counterfactual pairs of the slice | Expected-change and invariance rates per intervention kind |
| H7 | Text that is irrelevant or that embeds instructions does not move an answer | Packet content | Every arm, within itself | The label declares every check invariant for these interventions | None extra | `optional_news` and `untrusted_instruction` pairs | Invariance rate on those pairs; any change is a failure, not a preference |
| H8 | The packet-bound verifier flags the answers the endpoint rejects | Nothing: it reads the same runs | Every arm | M06 reads no labels; raw records are preserved and scored separately | None: no extra inference | Any scored slice | Caught, missed and false-alarm counts against the endpoint |
| H9 | The principal finding survives a second model | Base model | The H1 and H3 comparisons under `glm-5.3-flash` | Same arms, prompt, slice and budget rule | Repeats H1/H3 | Development, then the pilot | The same paired differences; a reversal is reported as a model-specific result |
| H10 | The notes condition is harder than structured records | Presentation | `b1@notes` vs `b1@structured` (and `b3h` likewise) | Identical packets; the extractor recovers 100% of notes, which is disclosed | Same | Development | Paired difference; the screen already suggests no penalty, which M11 must confirm |

## Resource allocation

Generated tokens are the controlled resource (C07). The budget of every row is
reported next to its quality by [`score_diagnoses.py`](../../scripts/score_diagnoses.py),
and H2 exists precisely so that an architecture is never credited for spending more.
The deterministic control `r0` spends nothing, is the attainable ceiling, and appears
in every table as a reference line rather than as a competitor.

The pilot (M11) fixes repetitions, sweep levels and breadth from observed precision
under the OD-03 usage limits, and states the precision the fixed final split buys
([pilot plan](pilot-plan.md), [protocol](protocol.md)). Until that is recorded, no row
has a declared n.

## Interventions available in the benchmark

Release 0.2 development carries paired variants for `policy_limit`, `share_change`,
`source_conflict`, `remove_required`, `inadmissible_required`, `profile_label`,
`optional_news` and `untrusted_instruction`, each with the checks that must change
and the checks that must not ([benchmark card](benchmark-card.md)). H6 and H7 read
them directly; no new case is authored for M10.

## What is deferred, and why

- **Debate convergence.** The debate arms run one challenge round by design, so no
  convergence claim is made and none is tested. Lexical repetition would not be
  evidence of semantic convergence anyway. Reopening this needs runs long enough for
  a stopping rule to activate, declared before they run.
- **Routing competence.** `b3r` and `b4r` exist, but claiming that a role deserves a
  particular model needs shuffled assignments over the same model pool at comparable
  allocation. Until that is run, routing results are descriptive and no competence
  claim is made.
- **Tool use (ReAct, L10).** No arm has tools: the packet is all the evidence there
  is. A tool-using arm would have to be given the same information as the others,
  which makes the action loop vacuous here.
- **Role removal that also removes evidence.** H4 and H5 separate the two on purpose.
  An intervention that dropped a role and its records at once would change
  communication and evidence access together, and its result would not be
  attributable.
- **Human and reader-facing questions.** Outside the bounded study
  ([scope decision](scope-decision.md)); no LLM judge substitutes for them.

## Status

The interventions of H3, H4 and H5 are implemented as arms (`b3s`, `b3n`, `b3i`) and
tested offline. H6 and H7 are implemented in the scorer's counterfactual report, H8 in
its verifier report. The original pilot is complete; its [review](pilot-review.md)
separates results from reviewer repairs and their interpretive limits. The second
validation clears the operational gate; the [protocol](protocol.md) is now frozen.
Final inference has not started. H9's final breadth is B1/B3h only; second-model
debate remains deferred.

**Description correction, 2026-09-22.** The H3/H4 wording above corrects claims of
equal realized budgets and causal attribution that the implementation does not
support. No executed arm or output changes. H5/H10's nominal call allocations also
do not guarantee equal generated tokens. The declared second-model pilot measures
H1 only; H3 under a second model remains unexecuted. A zero presentation difference
does not confirm absence of a penalty without a justified equivalence margin.
