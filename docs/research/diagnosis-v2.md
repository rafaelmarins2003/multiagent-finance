# M04 — Versioned v2 diagnosis contract and compatibility

Date: 2026-09-13. Status: implemented and tested offline with mocked LLM calls.
No inference, market acquisition or diagnostic-quality evaluation was performed.
This implements the [diagnosis contract](diagnosis-contract.md) and
[task specification](task-specification.md) within the
[bounded-scope decision](scope-decision.md).

## Versions

| Identifier | Meaning |
|---|---|
| `mafin-diagnosis-input/2` | [DiagnosisInput](../../src/mafin/diagnosis/inputs.py): cutoff, scope, profile context, assessment plan, dated evidence, optional origin, optional evidence notes |
| `mafin-evidence-notes/1` | [EvidenceNotes](../../src/mafin/diagnosis/notes.py): one deterministic English note per evidence ID (release 0.2 onward) |
| `mafin-diagnosis-prompt/en-4` | The English B1 prompt with the shared reference conventions: citation support, gap-reason choice and observations ([prompts.py](../../src/mafin/diagnosis/prompts.py)). Earlier model-screen runs used `en-1` (citation convention only), `en-2` (before a citation contradiction was fixed) and `en-3` (before the per-asset, funding-policy and unknown-scope wording was made precise); all replace the unversioned Portuguese adapter prompt |
| `mafin-diagnosis-output/2` | [ModelDiagnosis](../../src/mafin/diagnosis/outputs.py): what a model returns (observations, one entry per check, gaps, evidence references, explanation) |
| `mafin-diagnosis-record/2` | DiagnosisRecord: the model output plus input digest, versions, validity, findings and the code-derived summary |
| `mafin-diagnosis-workload/2` | A list of v2 packets loadable by `scripts/run_baselines.py` |
| `legacy-portfolio-profile/1`, `mafin-diagnosis-output/1` | Existing portfolio/profile inputs and five-class `PortfolioDiagnosisOutput`; unchanged |

M06 adds a separate `mafin-diagnosis-verification/1` report alongside the original
record. See [deterministic verification](deterministic-verification.md) for its
scope, raw-output preservation and optional rule-authored replacement.

`assessment_policy_version` names the decision and admissibility conventions a
packet was built for. Research packets use `equity-constraint-rubric/0.3`.
Individual policy clauses keep their provenance in `declared_policy` records.

The input digest is SHA-256 of the validated JSON, with sorted keys, UTF-8 and
compact separators. It differs from the M03 research digest, which a converted
packet keeps in `origin.sha256` so results can be joined to evaluation files.

## Input rules

The metric vocabulary is closed. Each metric has one unit and scope; an unknown
metric, or a derived-only metric (`sector_weight`, `sleeve_position_contribution`)
submitted as an evidence record, is rejected. Units are never converted.

| Rule | Why |
|---|---|
| Position weights are unique per instrument and sum exactly to 1 (decimal) | Weights describe the reported slice; no renormalization or hidden residual. All 43 corpus records and generated workloads satisfy it |
| `scope.source_ref` names a `scope_declaration` record | Scope is an evidence-backed declaration |
| Only an `unknown` scope is incomplete, and it must be | See the shape decisions below |
| An unknown scope declares no total equity share; an all-equity whole portfolio declares share 1 explicitly | Contradictory or implicit declarations are input errors; otherwise a missing record would read as `scope_unknown` |
| Scope and policy declarations are available by the cutoff | A policy published later cannot govern the diagnosis |
| Checks use a registered operator, unit, scope and a decimal limit (numeric) or no limit (funding) | Incompatible measurements are rejected before any agent runs |
| Windowed metrics require `required_window`; windows are ordered ISO date pairs | Exact window matching needs a parseable convention |
| Funding checks have exactly one obligation status and due date; assignments are `reported_slice` or `other_resources` | Closed vocabulary for the funding rule |
| Sector mappings are unique and belong to weighted instruments; sector checks name `sector-<code>` | Bounds are computed over the declared holdings |
| Evidence IDs are unique and cannot start with `@` | `@assessment_plan` is reserved |
| Extra fields are forbidden | Answer fields cannot be smuggled into a packet |

M06 additionally makes weight summation exact beyond the default decimal precision
and rejects numeric measurement windows ending after their observation date. The
frozen benchmark and M03 packets retain their original bytes and digests.

An empty assessment plan is valid. Its derived summary is `undetermined` with
coverage `none`, not a vacuous pass. Profile labels, objectives and horizon labels
are context only and never create, relax or cancel a policy.

### Shapes the M03 re-derivation refused

The [annotation guide](annotation-guide.md#mechanical-re-derivation-and-support-conventions)
listed shapes without a written convention. M04 decides each one:

| Shape | M04 decision |
|---|---|
| Incomplete but known scope | Rejected |
| Record scope differs from the metric's required scope | Rejected (metric registry) |
| Scope or policy declaration available after the cutoff | Rejected |
| Missing policy outside funding checks | Rejected |
| Unknown scope with checks other than direct contribution | Rejected |
| Sector bounds without a complete allocation summing to one | Rejected (weights must sum to one; unknown scope has no sector checks) |
| Unresolved obligation status | Rejected (exactly one status record) |
| Inactive obligation without policy | Rejected |
| Assignment to resources other than the sleeve | **Defined**: `other_resources` meets the rule, with the same support convention as a violation. The re-derivation implements and tests it |

Rejection narrows what datasets can contain; it does not claim those shapes are
unimportant. Adding one later requires a written rule, re-derivation support and
new fixtures.

## Output, record and status

A model output has no summary. `build_record` compares the output with the plan:

- **Structural defects** make the record `invalid` and suppress the summary:
  a missing, duplicate or unplanned check; gaps on a decided check or none on an
  `undetermined` one; duplicate observations; non-decimal or unordered bounds;
  a link to an observation the output does not define.
- **Content findings** keep the record `valid`: a cited ID absent from the packet.
  It remains visible for M08 scoring and is not repaired.
- A valid record's summary is derived from the output's own check states. The
  scope decision's summary gate therefore holds by construction for valid outputs.

Execution status stays in the result envelope (`ok` or `error`). A provider or
parsing failure produces no record. It cannot be counted as `undetermined`, and
the summary counts it only under `status_by_baseline`. An invalid output appears
as `invalid_output` in `alignment_by_baseline`.

## Evidence notes and presentations

Decision [OD-01](decision-log.md#od-01--resolve-s1-add-an-english-text-note-reading-condition)
adds a text reading condition so the task is not only a structured-record exercise.

- **Field.** `DiagnosisInput.notes` is optional: `{version, language: "en", texts}`,
  where `texts` maps every evidence ID, and nothing else, to a non-empty note.
  A packet without notes serializes exactly as before, so M03 and release 0.1
  digests are unchanged.
- **Rendering.** [`notes.py`](../../src/mafin/diagnosis/notes.py) renders one sentence
  per record from metric templates, with a template, date style and number style
  drawn from a `Random` seeded by the caller's seed and the evidence ID. Notes
  restate records; they never say whether evidence is stale, conflicting or
  sufficient. `trace_problems` checks that every stipulated field is recoverable.
- **Presentations.** `structured` shows the evidence records. `notes` shows
  `evidence_notes: [{evidence_id, note}]` and no record fields. Diagnosis date,
  scope, profile and assessment plan are shown in both. Labels, verification and
  scoring do not depend on the presentation: the model still cites evidence IDs,
  and M06 rules read the packet's records, never the prose.
- **Choosing.** `run_baseline(..., presentation=...)` and
  `run_baselines.py --presentation {structured,notes}`. v1 cases take no
  presentation. A v2 packet without notes defaults to `structured`; a packet with
  notes requires an explicit choice, and `notes` requires notes. One block uses one
  presentation, and reruns must keep it.
- **Arm identity.** Results record `presentation`, `diagnosis_prompt_version` and
  `notes_version`. The analysis loader names an arm `baseline@presentation`
  (`b1@notes`, `b1@structured`), so the two conditions are never pooled.
- **Prompt.** `mafin-diagnosis-prompt/en-4` is English and states the conventions
  the reference uses, shared by every arm. Citation support (OD-02): scope
  declaration and governing policy (or `@assessment_plan`), plus the records that
  decide each check family. Gap reasons: meanings and the guide's precedence.
  Observations: identity, bounds, no observation from inadmissible records, support
  and links. It was written from the guide and development cases, not the exposed 0.1
  pilot cases. Portuguese prompts and the results produced with them remain frozen.

## Runtime path

| Stage | v2 behavior |
|---|---|
| Workload loading | `mafin-diagnosis-workload/2` validates every packet and checks its case ID |
| Snapshot | `PortfolioDataSnapshot.diagnosis_input` is optional; when present, graph state is the v2 state. Market fields remain v1 context, not v2 evidence |
| Graph state | `diagnosis_input` holds the packet; v1 portfolio/profile and external-data views are empty |
| Prompt | [prompts.py](../../src/mafin/diagnosis/prompts.py): the whole packet without truncation, omitting case ID, origin, policy version and notes; the `notes` presentation replaces evidence records with notes |
| Agent | `ConstraintDiagnosisAgent` (role `single_llm`) parses `ModelDiagnosis` through the existing structured-output path |
| Tracing | Run metadata stores input/output schema versions, policy version, input digest, presentation, prompt version and notes version; calls store the prompt and schema name |
| Results | `diagnosis.output` is the DiagnosisRecord; the envelope repeats schema versions and the digest |
| Manifest | Records input, diagnosis, policy, prompt and notes versions plus the block presentation; schema, prompt and notes versions break comparability |
| v1 analysis | `load_experiment` and scripts built on it reject v2 results; scoring them is M08 |

Build a workload from research packets only (the command rejects label files):

```bash
uv run python scripts/build_diagnosis_workload.py --output data/workloads/m03_dev_v2.json
uv run python scripts/run_baselines.py --workload data/workloads/m03_dev_v2.json \
  --baselines b1 --limit-cases 2 --dry-run
```

### Supported arms

Only B1 implements v2. `run_baselines.py` aborts the plan, and `run_baseline` and
the graph raise, for any other arm on a v2 packet. Running v1 prompts on a v2 case
would silently change the task.

- B2 needs constraint-wise aggregation of samples; majority voting over a
  five-class label is undefined for check lists (M09).
- The specialist graph (B3/B4) is not adapted. The contribution plan says the v2
  decomposition follows the task, not the legacy analyst roles. Decision point S1
  must be resolved before M09 builds that arm. Reference-preserving intermediate
  reports are therefore an M09 requirement, not M04 code.

The B1 prompt is a functional adapter, not the audited strong single-agent
comparator. It states the task's decision rules, which all arms must share.

## Migration policy

- **Results:** v1 results stay v1. New v1 results carry `mafin-diagnosis-output/1`;
  missing versions in older files mean v1. No five-class label is converted into
  check judgments.
- **Inputs:** `migrate_v1_case` needs a caller-supplied diagnosis date, weights date
  and source reference. It produces an unknown, incomplete scope, dated
  `legacy_declaration` weights and sector mappings, profile context, and an empty
  plan. It never creates a total equity share, a completeness claim or a policy.
- **Research packets:** `from_reference_input` copies fields exactly and never reads
  labels, the case index or calibration files.

## Verification and limits

Offline tests cover the following:

- All 28 research packets convert without changing task fields.
- 25 rejected input shapes, and legacy migration of the 43-record corpus and a
  generated workload.
- Code-derived summaries match all 28 reference summaries.
- Structural and content findings.
- A 28-case B1 round trip through workload loading, prompt, parser, SQLite tracing
  and result records, with an authored answer as the mocked model response. The
  12 original semantic examples are included through their M03 expansions.
- Operational failures, invalid outputs, refused arms, snapshots, manifests and the
  v1 loader guard.

These tests establish software behavior. Mocked answers do not show that any model
can produce them. The decision logic for observations and checks is implemented in
M06's [deterministic layer](deterministic-verification.md). Market-provider data is not yet
representable as v2 evidence; M05 must define that conversion if it uses real data.
