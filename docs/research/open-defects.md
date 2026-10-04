# Open defects and evidence gaps — M01

Audited: 2026-09-10, against baseline Git commit
`be03b3a152ce6095bed1b3d0b2c27f9bd3c36ebd`. All entries below remain **open**.
M01 corrected reporting language and preserved the historical artifacts; it did
not repair these algorithms or perform missing financial evaluations.

M02 follow-up (2026-09-13): the [task specification](task-specification.md) and
[literature/comparison matrix](literature-matrix.md) complete the design/positioning
part of M01-D01 and M01-D13. Those entries remain open: domain review, v2 runtime
implementation and actual external comparisons are still required. M02 performs
no financial evaluation and closes no other defect.

M03 follow-up (2026-09-13): a [synthetic reference package](reference/README.md)
and [annotation protocol](annotation-guide.md) now address part of M01-D02.
They contain no evaluated model outputs or human annotations. The
[review report](reference-review-report.md) records that no independent review
occurred. M03 closed through a [bounded-scope decision](scope-decision.md) that
removes financial-quality claims instead of resolving them. M01-D02 stays open
for executed counterfactual tests and scoring; all runtime defects remain open.

M04 follow-up (2026-09-13): the [v2 diagnosis contract](diagnosis-v2.md) implements
M01-D01's versioned scope, constraint, check and summary representation for the
B1 path. Domain review was removed by the scope decision, not performed. M01-D01
remains open until M09 adapts the remaining arms. For v2 packets, M01-D10 gains
one shared untruncated packet view; its effective-input audit across arms remains
open. No execution, measurement or evaluation defect is closed by M04.

M05 follow-up (2026-09-13): the [synthetic benchmark release](benchmark-card.md)
uses stipulated packets, so the bounded study does not depend on M01-D03.
M01-D03 stays open and must be fixed before market-derived evidence enters any
packet. The release adds paired profile/scope/evidence variants for M01-D02, but
no counterfactual evaluation has been executed.

M06 follow-up (2026-09-13): [exact calculations and a packet-bound verifier](deterministic-verification.md)
address M01-D08/D16 for the bounded v2 task. The rule engine is separate from the
reference generator; it agrees on all frozen labels. B1 retains raw answers and
verification findings in results and SQLite. The legacy global-number matcher
refuses v2 inputs. These entries remain open for the remaining claims: prose is
unassessed (three authored errors deliberately demonstrate misses), and M09's
deterministic comparison arm is not yet exposed in the runner. M01-D10 still needs
the cross-arm information/tool audit. No real model-quality experiment occurred.

M07 follow-up (2026-09-13): [execution identities and measurement](execution-measurement.md)
repair the software parts of M01-D05, D06, D07 and D09 for new runs:

- repetitions, reruns and attempts are separate identities, never overwritten;
- manifests classify every field, compare routes per arm and check actual settings;
- end-to-end time is separate from node sums;
- unknown tokens or cost stay unknown.

They remain open until a live provider block confirms telemetry and the main
experiment uses these paths. Legacy artifacts are still pre-manifest. M01-D04 (B2
temperature/prompt confound) and D11 are unchanged.

IDs use the `M01-D` prefix to avoid confusion with older `D5`, `D9`, `D13`, etc.
mentioned in code. Owners are macro tasks in [TODO.md](../../TODO.md), not people.
“Blocks” identifies the affected claim or downstream experiment, not an approval
requirement or a reason to stop independent design work.

| ID | Defect / evidence gap | Blocks | Owner |
|---|---|---|---|
| M01-D01 | Mixed diagnosis semantics and unknown portfolio scope | Interpretable diagnostic labels | M02–M04 |
| M01-D02 | No independent reference or executed profile-counterfactual evaluation | Financial quality and personalization claims | M03, M05, M08, M10 |
| M01-D03 | Inadequate historical availability and workload provenance | Frozen, temporally valid benchmark | M05 |
| M01-D04 | B1/B2 comparison changes more than self-consistency | Causal attribution to sampling | M09, M10 |
| M01-D05 | Loader collapses independent repetitions | Variability estimates and repeated-run analysis | M07, M08 |
| M01-D06 | Incomplete manifest and comparability enforcement | Controlled pooling of runs | M07 |
| M01-D07 | Latency field has different meanings across arms | Wall-time and latency comparisons | M07, M08 |
| M01-D08 | Grounding matches values without claim semantics | Supported-claim quality metric | M06, M08 |
| M01-D09 | Failed-output and token/cost accounting gaps | Honest denominators and resource estimates | M07, M08 |
| M01-D10 | Effective information differs across arms/roles | Fair architecture comparison | M06, M09, M10 |
| M01-D11 | Debate/routing benefits lack controlled evaluation | Component and competence claims | M09, M10 |
| M01-D12 | Divergent drafts, numeric generations and unsupported wording | Submission-ready manuscript | M14 |
| M01-D13 | External methods and task literature not consolidated | Contribution and state-of-the-art comparison | M02, M09 |
| M01-D14 | Raw historical outputs and evaluation release are missing | Historical reproduction / new artifact release | M05, M07, M13 |
| M01-D15 | Shell pipelines can hide failed commands | Reliable batch execution | M07 |
| M01-D16 | Deterministic financial observations lack a validated shared layer | Correct risk/constraint inputs and non-LLM control | M04, M06, M09 |

## M01-D01 — Mixed diagnosis semantics and unknown scope

[`PortfolioDiagnosisOutput`](../../src/mafin/schema.py) has one classification
for severity, alignment and insufficient evidence. Inputs in
[`portfolio.py`](../../src/mafin/data/portfolio.py) lack explicit policy limits
and a whole-portfolio/equity-sleeve declaration. A high-risk equity allocation
can satisfy a policy and still lack evidence for another assessment. Existing
labels cannot preserve those distinctions.

Close with a versioned, domain-reviewed task/input/output contract and individual
evidence-linked checks, including local insufficiency. Legacy migration must keep
unknown scope unknown; a profile label must not manufacture a policy threshold.

## M01-D02 — Quality reference and profile experiment are absent

The old aggregate's “accuracy proxy” uses the evaluated systems' majority label;
the systems participate in their own reference. No independent annotations or
measured same-portfolio/different-profile outputs were found. The synthetic input
generator and the 12 design examples do not supply those results. Conclusiveness,
factor count and word count describe responses, not diagnostic correctness.

Close with independent expected outcomes, blind domain review where needed,
separated development/evaluation data, and paired constraint/profile tests. Score
appropriate abstention, unnecessary abstention, missed breaches and invented
breaches separately. Do not restore consensus as accuracy.

## M01-D03 — Recorded dates do not enforce historical availability

[`snapshot_builder.py`](../../src/mafin/data/snapshot_builder.py) records
`as_of_date`, but price retrieval uses a relative period without a corresponding
historical end bound; fundamentals and news retrieve currently available evidence.
The corpus's composition dates, collection date and source URLs do not establish
when every evidence item became available. Weights and profiles also include
author assumptions. Static membership of the old 20 cases is known; its selection
rationale and enriched inputs are not.

Close with a case-selection manifest, explicit evidence windows and retrieval/
publication/availability dates, source-quality rules, missingness summaries and
documented assumptions. Prevent future evidence from entering historical cases.
Use separate new snapshots rather than relabeling a current fetch as an old one.

## M01-D04 — B1/B2 is not a clean self-consistency ablation

[`runner.py`](../../src/mafin/baselines/runner.py) uses a direct B1 prompt and
structured-reasoning B2 prompts with temperature 0.4; B1 defaults to 0.2. B2 also
changes sampling and deterministic aggregation, with factor limits and added
justification text. A metadata helper's one-dimension result does not control
those interventions. Equal call count would not establish equal token/cost budget.

Close with a matched single-sample control using the same effective prompt,
temperature and aggregation conventions, plus a stated budget comparison. Keep
whole-configuration comparisons explicitly distinguished from component effects.

## M01-D05 — Analysis overwrites repetitions

[`load_experiment`](../../src/mafin/analysis/dataset.py) keys diagnoses by
normalized case ID and arm, preferring later successful rows and recording other
rows as superseded. Repetition index does not enter that identity. A local probe
using the existing analysis fixture, with one additional repetition for its two
arms and corresponding SQLite calls, supplied six case/arm observations; only
four remained, with two marked superseded.

Close by distinguishing case, arm, repetition, attempt and replacement policy.
Preserve independent repetitions and failed attempts, and test multiple completed
repetitions of the same case/arm through the full analysis path.

## M01-D06 — Manifest comparison does not certify comparability

[`compare_manifests`](../../src/mafin/tracing/manifest.py) enforces only
`COMPARABILITY_BREAKING_FIELDS`. A local probe that changed only `model_routes`
returned `comparable=True` and classified the difference as benign. Missing fields
shared by all loaded legacy envelopes can also evade mismatch detection. A dirty
working-tree flag does not identify its contents; retry backoff and timeout fields
are recorded but not enforced. The manifest's general temperature does not capture
B2's actual 0.4. `--seed` records metadata but does not randomize case selection.

Close with complete effective settings, code/prompt/schema identities, required
field validation and comparison-specific rules for intentional interventions.
Changing models in a routing experiment is intentional, but must be declared and
checked against the experiment design. Do not simply reject every model difference
or accept all unlisted differences. M01 changes CLI descriptions only; the returned
`comparable` and `benign_differences` semantics still need repair.

## M01-D07 — Latency mixes elapsed wall time and summed node time

[`summarize_execution`](../../src/mafin/graph/metrics.py) sums node durations.
[`_run_single_llm`](../../src/mafin/baselines/runner.py) stores elapsed wall time
for B2's potentially concurrent samples in the same `total_node_latency_seconds`
field. The analysis treats this field uniformly. Concurrent node duration sums,
case wall time and per-call durations answer different questions. The legacy
study also mixed concurrency 1 and 3.

Close with separate, consistently measured fields and explicit retry/backoff,
queueing and failure treatment. Fix concurrency for a declared experiment and
report mean, median and tails precisely; a mean improvement is not an improvement
of every latency statistic.

## M01-D08 — Numeric coincidence is not factual support

[`SnapshotIndex`](../../src/mafin/analysis/grounding.py) searches all snapshot
values and many conversions/aggregates, without binding entity, metric, sign or
time window. It also includes values absent from a compacted agent prompt.
Both signs are tried after number extraction. A local probe with PETR4 return
−12.34% and VALE3 return +6.78% classified “VALE3 retornou 12,34%” and
“PETR4 retornou +12,34%” as supported by a derived PETR4 number.

Close with typed claims linked to actual exposed evidence, financial units,
entities, sign and derivations, and independent evaluation of verifier errors.
Measure both false acceptance and false rejection. M01 removed the unsupported
claim that this heuristic gives a lower bound on hallucination.

M06 implements typed source statements and planned-observation verification from
the exact v2 packet, with an [author-labeled error analysis](verifier/README.md).
The historical heuristic is not repaired into a prose-quality metric; it is
excluded from v2. M08 must preserve the verifier's restricted scope and must not
treat unassessed prose as error-free.

## M01-D09 — Errors can look conclusive; failed-call costs are incomplete

[`compute_metrics`](../../src/mafin/analysis/metrics.py) counts every label other
than `inconclusiva` as conclusive, including `None` from a missing diagnosis.
Missing latency becomes zero. A fixture probe with one absent diagnosis and one
inconclusive result produced 50% conclusiveness; latencies missing and 20 seconds
produced a mean of 10 seconds. Neither is honest missing/error accounting.

Token and price totals currently loop over successful calls. Failed calls with
usage can be omitted, while absent usage is counted separately but does not make
the incomplete monetary estimate a bill. Selectively superseded runs also lose
their calls from retained-run analysis.

Close with explicit attempted/completed/valid/failed/abstained denominators,
nullable measurements, all available attempt usage, unknown-cost disclosure and
separate observed usage versus counterfactual tariff estimates. Verify zero is
distinguished from unknown throughout tables and summaries.

## M01-D10 — Arms do not share an audited evidence view

[`compact.py`](../../src/mafin/data/compact.py),
[`baseline prompts`](../../src/mafin/baselines/prompts.py) and the
[`moderator`](../../src/mafin/agents/moderator.py) expose different inputs. The
moderator relies on specialist reports rather than receiving the entire external
risk evidence. Raw workload mode in `run_baselines.py` initializes external
evidence as empty even when other metadata exists. A common source file is not
proof of common information access.

Close with a shared permitted evidence contract, recorded effective prompt/tool
inputs and tested view construction. Make intentional role filtering an explicit
part of the intervention. Preserve raw and verified outputs for evaluation.

## M01-D11 — Debate and routing claims exceed the controls

The legacy B3 used multiple models; B4-H used one. Their difference combines debate
and models. Adding debate also adds calls/tokens. Heterogeneous routing changes
model prices, and current role assignments have no independent competence study.
Lexical convergence can reflect repeated wording; one historical round cannot
evaluate adaptive stopping. Existing software supports experiments, not their
claimed outcomes.

Close with matched-model debate comparisons, declared resource controls and,
if competence routing remains a claim, a same-model-pool assignment control.
Predefine stopping evaluations and preserve negative results. A simpler arm
winning is an acceptable outcome under the constitution.

## M01-D12 — Manuscript variants and numeric generations disagree

The two [manuscript trees](../../article/README.md) differ in all seven section
files. Their hardcoded tables do not automatically incorporate saved generated
tables/figures. B3 latency/token values and cost denominators/tariffs differ across
artifacts, as detailed in the inventory. Historical abstracts and interpretations
still require rewriting; reviewer-reported table-scope, terminology, figure and
reference problems require a consolidated editorial audit rather than assuming
the current drafts exactly match the submitted PDF.

M01's single-pass LuaLaTeX check succeeds for the primary draft. The secondary
draft fails on the existing reference to
`Template_SBC/template-latex/sections/Metodologia.pdf` in its architecture section;
that figure is unavailable. It remains a build defect rather than being silently
replaced with an invented illustration.

Close under M14 with one declared manuscript target, generated numerical sources,
claim-to-evidence checks and a clean build. Preserve archival originals and avoid
“repairing” old values without their raw evidence. M01's visible status notes
and qualified results openings are interim documentation, not a revised paper.

## M01-D13 — Contribution and external comparisons remain undefined

The executable baseline set is internal. No external architecture adapted to the
same task and evaluated under a common protocol was found. The manuscript
bibliographies are available, but task-specific suitability/alignment literature,
peer-reviewed versions and original technique citations have not been consolidated
into a contribution/comparison matrix.

Close with M02's primary-source literature review and explicit task-fit decisions,
then M09's applicable external implementations and controls. External methods need
common inputs and evaluation; adding citations alone does not answer the reviewer.

## M01-D14 — Historical raw data and a new release artifact are absent

The [artifact manifest](artifact-manifest.json) identifies 21 missing result files
and 22 missing SQLite traces from saved provenance; enriched snapshots were not
recovered either. No independent annotations, repeated main runs or full analysis
bundle are available. Current ignore rules intentionally exclude raw data and logs.

For history, retain this bounded recovery finding and incorporate permitted
recovered originals if they become available. Their absence need not be “closed”
by fabrication. For the new study, close with a documented storage/release policy,
checksums, permitted frozen inputs, outputs/attempts, annotations, analysis code
and reconstruction instructions tested from a clean environment.

## M01-D15 — Batch pipeline status can hide failure

[`run_enriched_subset.sh`](../../scripts/run_enriched_subset.sh) uses `set -u`
and `if ! command ... | tee ...` without `pipefail`. Bash normally reports the
last pipeline command's status, so a successful `tee` can conceal a failed
snapshot or baseline command. This was identified by source inspection; no live
failure was induced. The overnight wrapper's own shell settings do not establish
the child script's pipeline behavior.

Close with reliable exit propagation, explicit per-case outcome records, missing
output checks and an offline failure-injection integration check. Never report a
batch as completed merely because its logging command succeeded.

## M01-D16 — Financial calculations need a validated shared layer

Current providers compute per-asset indicators such as moving averages and
volatility; that does not establish portfolio covariance-based risk. Some
concentration arithmetic is left to the model or appears inside the generic
grounding heuristic. There is no shared, independently validated policy checker
or deterministic end-to-end reference baseline.

Close with explicit units, denominators, windows and supported calculations,
reviewed edge cases and a deterministic control. Avoid inventing arbitrary profile
limits or using a weighted average of individual volatilities as portfolio
volatility. Evaluate the LLM's added interpretation separately from arithmetic
the rule layer already solves.

M06 now supplies the shared v2 observation/check layer and independently checks
it against the frozen reference implementation. It preserves unknown scope and
never estimates portfolio volatility from per-asset values. Issuer aggregation
and covariance inputs remain unsupported. M09 still needs to expose the rule
control under the same runner/accounting protocol as the comparison arms.
