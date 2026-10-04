# Main-experiment review — 2026-09-27

## Decision before inspecting final quality

Recorded at approximately 21:07 Brasília on September 27 after the owner resumed
work. The completed matrix has 4,970 operational successes, six failures and 40
unexecuted items, out of 5,016 planned. The final report was generated automatically
at collection closure; its quality results have not yet been read in this review.

The quota-recovery amendment proposed in the submission schedule was never
activated. Retain the completed study under its frozen three-resume policy. Do not
reopen it or replace failures. The primary analysis retains every planned item;
failures and unexecuted items score zero as specified before inference. Report
missingness separately, especially for B3h/GLM, and avoid interpreting its
full-denominator model contrast as a pure model-quality effect.

No additional inference is planned in this review. Any future supplementary
collection needs a separately dated plan, consistent operational eligibility and
retention of the original results. It must not be presented as part of the
original frozen run. The existing STOP marker remains as a historical safeguard;
the owner has resumed offline analysis, not a new inference matrix.

Review the original completion audit and the archived recovery adapter before
reading the final report. Preserve the original report and sealed artifacts.
Record provenance, verification and scientific findings below as they are checked.

## Verification and preserved evidence

The original report was first inspected during this review, after the operational
decision above. All **93** completion-record file digests match the saved JSON,
SQLite traces and selected inputs. The archived adapter's `--score-only` path
rechecked the preflight receipt, source, schedules, parent chains, traces, seals,
completion record and final-label hash before recomputing the report. Its output
matches the original **byte for byte**, including the bootstrap intervals and all
twelve secondary tests.

| Artifact | SHA-256 |
|---|---|
| Original and replayed final report | `82e65e2b842ec6c2bb46a76ebaf609303c517c1198f292709de337f834e92b2b` |
| Frozen inference/analysis source | `10f16b33d6ab286dad94bb04f0130cff336a28b31a55bdc961b38b9a6ac28ef8` |
| Archived controller adapter | `f1711f7014fd8e6d832a52abc9554cfab15ffdaa93bc0e871a92da67f8b5fbcf` |
| Final reference labels | `a8e4c904387dfd427227b4bce06af10bce63a8f23d9fb31b806e80e388453698` |

Original `data/results/main-0.2/final-analysis.json` remains unchanged. New files
are `review-2026-09-27/replayed-analysis.json` and `diagnostics.json` beneath that
directory. The diagnostics separately recompute every condition summary and
reject disagreement with the original. They contain item identities, terminal
failures/missingness, actual token observations, and deterministically selected
error examples. No model inference was started.

The [generated numerical supplement](../../article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/generated/results.md)
contains all conditions, complete secondary tests, component gates, error counts,
state confusion, counterfactuals, uncertainty-related diagnostics and latency.
Its sibling CSV, LaTeX table, numerical macros and checksum manifest come from
[`generate_main_assets.py`](../../scripts/generate_main_assets.py). The descriptive
exporter is [`review_main.py`](../../scripts/review_main.py). Post-analysis error
inspection and mean/P95 summaries add no new hypothesis test or changed endpoint.

This verifies local reanalysis of preserved outputs. It is not a clean portable
release, an independent reproduction, or proof of repeatable hosted inference.
Those distinctions remain explicit for M13.

Validation after adding the review/export tools: **374 tests pass**, Ruff passes
repository-wide, local documentation links and generated asset checksums verify,
and the frozen checkout remains clean. The IEEE manuscript builds to six pages
with resolved references and no LaTeX warnings or overfull boxes. The numerical
table and updated pages were visually inspected. A pre-existing LangGraph
deprecation warning appears in the Python suite; it does not fail the tests.

## Primary finding and sensitivity

On primary-model notes, B3h is exact on **424/456 (92.98%)** planned items and B1
on **405/456 (88.82%)**. The paired effect is **+4.17 percentage points**, with a
95% portfolio-cluster bootstrap interval **[-0.66, +9.43]**. All 152 cases and
38 portfolios are paired, three repetitions per case, with no exclusions.
The result does not establish a positive decomposition effect, equivalence, or
equal-budget superiority.

Without the citation gate, B3h remains 424/456 while B1 rises to 427/456 (93.64%).
The effect is **-0.66 points [-4.39, +3.73]**; S01's Holm-adjusted p is 1. The
point estimate changes sign, and neither interval excludes zero. This dependence
on support conventions belongs in the abstract, not only a supplement. B3h has
zero incomplete-support checks against B1's 24, but more observation mismatches
(26 versus 13). These are descriptive differences under the written rubric,
not evidence of superior financial advice or a causal decomposition of the gain.

Each condition plans 3,432 check assessments, including 534 reference violations
and 2,898 other states. B1 and B3h each have one false violation and zero missed
violations; their unnecessary abstentions are nine and eight. Both correctly
classify 473 of 474 undetermined checks. In the 339-item slice containing an
undetermined reference check, exact counts are 300 for B1 and 322 for B3h.
Higher overall conclusiveness is not used as the success criterion.

The frozen conflict-family sensitivity identifies 14 final checks and leaves the
primary estimate unchanged. **Its interpretation is limited:** `drop_checks`
keeps whole-record validity and summary gates, so a conflict decision can still
fail through the summary. This is not a full rerun under an alternative conflict
rule and does not establish convention independence. No labels or scorer were
changed after observing outcomes.

No corrected records exist in any condition: the verifier is a detector. The
original report's all-zero `corrected_records` summaries and [0, 0] contrast are
mechanical placeholders for absent records, **not an evaluated correction method**.
Mark this sensitivity unavailable in the paper. Do not interpret it as equivalence
or a successful repair experiment.

## Resource, comparator and robustness findings

- **Budget sweep:** B1, B2(k=2) and B2(k=3) score 88.82%, 88.82% and 87.06%, with
  median measured output tokens 3,782.5, 8,089 and 13,111. B3h's median is 7,926.
  These are observed resource points, not matched aggregate budgets. The k=2 vote
  is degenerate for complete tied responses; no interpolation chooses a winner.
- **Debate:** B4h scores 419/456 (91.89%). B4h minus B3h is -1.10 points
  [-4.39, +2.19], a descriptive unadjusted interval. Calls rise from 1,781 to
  3,155, median output tokens from 7,926 to 9,986, and median execution time from
  26.73 to 38.85 s. Mean/P95 also rise (28.17/44.55 to 46.26/94.45 s). There is
  no demonstrated benefit, but the interval does not prove debate harmful in
  general. Final data do not include the extra-sampling mechanism control B3s.
- **External method:** X1, the Self-Refine adaptation, scores 414/456 (90.79%).
  Its +1.97-point contrast with B1 has Holm p=1; no reliable improvement is
  established. Four terminal execution errors remain in its denominator.
- **Presentation:** B3h scores 447/456 (98.03%) on structured evidence versus
  424/456 on notes. Notes minus structured is -5.04 points, Holm p=0.021960.
  B1's corresponding -2.63 points has Holm p=0.846992. A presentation penalty is
  supported for B3h under this rubric; the B1 comparison remains inconclusive.
  The secondary structured B3h-minus-B1 contrast is descriptive, not a replacement
  for the primary notes result. Structured B3h still misses eight violations.
- **Second model:** GLM B1 is 412/456 (90.35%); GLM B3h is 387/456 (84.87%).
  The B3h condition has 415 operational successes, one failure and 40 unexecuted
  items. Its conditional rate is 387/415 (93.25%), shown only beside the primary
  full-denominator rate. This neither replaces the estimand nor repairs the
  pairing/selection problem. The within-GLM difference is -5.48 points
  [-11.84, +0.88]; robustness of an architecture gain is not demonstrated.
- **Control:** R0 is 456/456 and the six primary-note LLM-minus-control contrasts
  survive Holm correction. R0 uses structured inputs and author-written rules;
  this is an attainable specification ceiling, not evidence that rules outperform
  LLMs at natural-document interpretation or real financial judgment.

The complete twelve-test family is retained. Seven tests pass Holm's 0.05
threshold: six LLM-minus-R0 tests and B3h's presentation test. All other five
remain non-rejections. Intervals are unadjusted, portfolio-cluster descriptive
intervals, not simultaneous intervals; the tests require the frozen
exchangeability assumptions. No additional significance test was selected.

There are **13,074 attempted calls**, including **149 failed attempts**, counting
linked resumes. Usage is missing on 17 attempts across 11 executed plan items in
eight conditions. Their total output-token costs remain **unknown**; the
supplement reports observed lower bounds and known-item medians. B1/DeepSeek notes,
B1/DeepSeek structured and R0 have complete token accounting. Call totals remain
available. No subscription cost is converted into an invented per-token price.

## Counterfactuals, variability and verifier

There are 114 final case pairs and 342 pair-repetitions per condition. Primary-note
B3h has all 342 usable pairs, changes 228/228 expected-change checks and preserves
2,333/2,346 expected invariances. B1 has 334 usable pairs, 220/221 changes and
2,272/2,280 invariances; eight pairs are unusable. Changed-state counts do not
guarantee the new state is correct.

On profile-label-only interventions B3h preserves 361/363 invariances; on optional
news, 357/357; on embedded untrusted instructions, 400/402. These are bounded
template tests, not proof of personalized financial advice or general prompt-
injection resistance. B4h's corresponding untrusted-instruction invariance is
396/402. The supplement includes all eight interventions for every condition.

B1's endpoint varies across the three repetitions in 38/152 cases, B3h's in
22/152 and B4h's in 23/152. These counts do not enlarge the independent sample
beyond 38 portfolios. GLM B3h's instability includes its execution omissions.

The verifier flags all 51 B1 and 32 B3h endpoint failures among produced records,
with 18 and five false alarms respectively. It shares the task's written rules;
these counts validate neither external facts nor financial judgment. Unverified
execution failures and unexecuted items remain separate.

## Identifiable errors and reference limitations

Examples below are descriptive inspections, not estimates from a selectively
chosen sample. The diagnostics save the first two examples per condition/category
ordered by case ID, then repetition, including source run IDs and packet evidence.

| Condition; case; repetition; check | Observed behavior | Interpretation |
|---|---|---|
| B1/DS/notes; `c-42c80dcdd6`; 1; `k07` | Correct funding state, but omits scope citation `e04` | Fails the explicit complete-support convention, not necessarily the underlying funding reasoning |
| B3h/DS/notes; `c-059c858feb`; 1; `k04` | Correct `met` state, adds Boolean funding observation with bounds 1/1; reference has no observation | The observation gate penalizes an extra representation. It must not be called a demonstrated numerical or financial error |
| B3h/DS/notes; `c-397d71aa2e`; 1; `k03` | Treats the note's 11% as incompatible with fraction units and abstains | Template-note interpretation failure: the underlying evidence encodes 0.11 as a fraction. The printed percentage does not introduce a different measurement |
| B4h/DS/notes; `c-5c150f85a7`; 2; `k02` | Treats 12% as incompatible and abstains from an established violation | Actual missed violation from the same note/unit interpretation problem |
| B3h/DS/notes; `c-56614f6bd3`; 2; `k03` | Declares violation because both conflicting shares (0.83 and 0.53) exceed 0.48 | Disagrees with the explicit unresolved-conflict convention; the numeric argument itself is not false |

All **26 B3h/DS/notes observation mismatches concern funding assignments**. The
reference represents funding through check states and emits no numeric observation;
the schema admits numeric Boolean encodings and the prompt does not expressly
forbid a funding observation. This exposes a contract ambiguity to fix in a future
benchmark version. Preserve the current primary metric and disclose its dependence
on representation rather than presenting all mismatches as factual errors. Of
B1's 13 observation mismatches, 12 also concern funding assignments.

Likewise, GLM B3h's **42 missed violations all arise from execution omissions**;
none is an answered check assigned the wrong non-violation state. X1's ten missed
violations also arise from execution errors. B4h has six: five from execution
omissions and one from an answered check. The full-denominator metric remains
unchanged, but interpretation must keep these mechanisms separate.

## Research conclusion and next milestone

M12 is complete as an **accounted-for, incompletely executed study**, with explicit
uncertainty, missingness and reference limitations. H1's general decomposition gain
is unresolved; H2 does not establish equal-budget superiority; final B4h results
do not support adding debate; H4/H5 remain pilot/development evidence. H6/H7 show
mostly stable bounded responses with recorded exceptions; H8 describes a useful
specification checker, not external financial verification. H9 cannot establish
robustness; H10 supports a presentation effect for B3h only.

The defensible paper is an evaluation of constraint/evidence compliance and its
measurement limitations, with a negative/inconclusive architecture finding. It
does not validate personalized financial suitability. Follow-up work should make
Boolean observations explicit and test natural evidence plus independent domain
review under a new protocol, rather than retuning on this final set.

**Next at the September 27 review: M13.** Package the frozen source, archived adapter, labels, permitted saved
outputs and provenance; implement relocation-safe offline reanalysis; test it in
a clean directory without this workstation's symlinks or `.env`. Finalize the
paper's artifact citation and claims in M14 after that test. Local replay alone
does not complete M13.

**Follow-up October 4:** M13 is complete. The [public versioned artifact](https://github.com/rafaelmarins2003/multiagent-finance/releases/tag/main-0.2-artifact.3)
passed the clean-extraction replay and anonymous-download checksum verification.
The original seal's omitted SQLite WAL companions are now separately packaged
and hashed; see the [validation record](artifact-validation.md). The manuscript
cites this exact release. M14 author confirmation and final claim/literature review
remain; independent replication has not been performed.
