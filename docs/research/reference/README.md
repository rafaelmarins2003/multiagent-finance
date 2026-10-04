# M03 development reference package

Date: 2026-09-13. Rubric `equity-constraint-rubric/0.3`.
This is public, author-created synthetic development material. No actual investor,
market-data acquisition, evaluated model output or human rating is represented.
No finance reviewers are available; the [scope decision](../scope-decision.md)
limits claims based on this package to synthetic constraint/evidence reasoning.
Read the [annotation guide](../annotation-guide.md) and
[review/limitations report](../reference-review-report.md) before using it.

## Files and separation

| File | Purpose | May an evaluated agent receive it? |
|---|---|---|
| [inputs.json](inputs.json) | 28 self-contained packets: declared scope, contextual profile, assessment plan and source-linked facts | Yes, the selected case's task input only, once M04 has an explicit adapter |
| [labels.json](labels.json) | 54 check references, observations, supporting sources, 55 required meanings, prohibited conclusions and derived summaries | No; development authors can inspect it, but it is never runtime evidence |
| [case-index.json](case-index.json) | Case purpose, nine construction families, origin mapping and nine counterfactual pairs | No; IDs and construction descriptions can disclose the intervention/answer |
| [calibration.json](calibration.json) | Eight authored good/bad response examples and expected rubric outcomes | Training material only, never held-out evaluation or human ratings |
| [annotations.json](annotations.json) | Empty human-annotation collection; future real independent/adjudication records go here or in a separately versioned review artifact | No |
| `*.schema.json` | Exported input, label and human-annotation formats | Input schema may be used by adapters; reference/review schema is evaluation-side material |

Only `inputs.json` contains task evidence. Case IDs are opaque sequence identifiers;
families and intervention metadata live in the index. There is no input-to-agent
adapter yet. Do not pass this folder to a general file-reading tool or point a
workload loader at the directory. File separation helps prevent leakage but does
not prove the eventual runtime isolates labels; M04/M05 must test the actual path.

The original [12 semantic examples](../diagnosis-cases.json) remain intact. This
package expands their position policy into individual holding checks and adds
M02/M03 scenarios; its denominators therefore differ. They are development examples
of the same task, not independent benchmark samples. A construction family means
a shared scenario template, not the entire financial assessment type. M05 must
partition near duplicates and variants together while still testing each task type.

## Reference format

[reference.py](../../../src/mafin/research/reference.py) defines the Pydantic types.
The exported schemas are [inputs](inputs.schema.json), [labels](labels.schema.json)
and [annotations](annotations.schema.json). These are M03 research formats, not
the v2 portfolio/diagnosis runtime schemas scheduled for M04.

Numerical inputs and observation bounds are decimal strings. Equal bounds denote
an exact stipulated or derived value; different bounds denote an interval.
Unavailable observations are not replaced with zero. A check can instead have no
usable observation and specific unresolved requirements. The observation's
`derivation` is an auditable description, not executable code.

Each reference contains:

- `case_id`, `input_sha256`, reference basis, authoring identity and human-review
  status. The current label format allows only `synthetic_rule_derived` and
  `not_reviewed`; it cannot be relabeled as expert-reviewed by flipping a flag.
- Observations with entity/metric/unit/scope/window, bounds and evidence IDs.
- Exactly the planned checks, their status, observation links, evidence support,
  rationale and, for `undetermined`, specific gap/resolution records.
- Required explanation meanings and prohibited material claims. Claim lists are
  reference anchors, not an exhaustive natural-language matching dictionary.
- The summary and coverage numerator/denominator derived from all reference checks.

`support_sets` is a list of alternative sufficient source combinations. Within a
combination, all sources are needed; any one complete combination suffices. Extra
citations cannot compensate for missing support, and a cited source must support
the assertion's particular meaning. All current authored entries provide one set;
independent review may identify valid alternatives. A whole-packet absence claim
uses the frozen packet and `@assessment_plan` as described in the guide.

The digest is SHA-256 of `InputCase.model_dump(mode="json")`, serialized as UTF-8
with sorted object keys, `ensure_ascii=False`, and separators `(',', ':')`.
Array order and validated default fields are included. It is **not** a raw-file
checksum or the legacy workload hash. The exported input cases already include
defaults. Changing evidence, scope, policy or a contextual profile invalidates
the stored identity and requires a new reviewed reference version.

## Human annotations

An annotation records reviewer pseudonym, timestamp with timezone,
case/digest/rubric version, phase,
per-check proposed labels, confidence, evidence and rationale, plus realism and
rubric issues. A `certain` judgment can correctly label a financial check
`undetermined`. `cannot_judge` instead uses a null label: the annotator cannot
establish the reference. Such entries are not financial abstention labels.

Independent records have no `supersedes`. Adjudication records point to the
retained independent records from at least two different reviewers of the same
packet. Review qualifications, training, blinding, assignments and conflicts
must be recorded with the actual review; the validator cannot verify a person's
identity or expertise. Public artifacts should use pseudonyms rather than private
contact information. An empty collection means **no annotations**, not agreement.

The schemas provide a collection format, not a fake completed review. To create
an actual record, copy the selected `case_id`, digest and plan IDs into a blank
form, independently fill each decision and its rationale, and retain the original
submission. Do not prefill the decision with this package's author labels. Free-text
`rubric_issues` records proposed missing meanings and source alternatives. Promoting
adjudicated labels to a future domain-reference release requires an explicit
versioned format with annotation provenance, not silent replacement of this file.

## Offline verification

From the repository root:

```bash
uv run python scripts/validate_reference.py
uv run pytest tests/test_reference.py tests/test_rederive.py
```

The command verifies schema/export agreement, case and check identity, input
digests, source/observation references, gap/status consistency, derived summaries,
counterfactual label relationships, and any human records. It also re-derives
every check's state, gaps, observation bounds and minimal support set from the
input packets using the guide's written rules and
[support conventions](../annotation-guide.md#mechanical-re-derivation-and-support-conventions),
and fails on any disagreement with `labels.json`. It does not evaluate
agents, retrieve sources, grade prose, or certify the truth of a citation.
Tests additionally recompute selected numerical examples from their input facts
and probe corrupted references, label leakage fields and invalid review records.

To regenerate schemas after an intentional format revision, use each model's
`model_json_schema()` and update its format/rubric version and migration notes.
Do not automatically regenerate changed reference labels to make validation pass.
Trace the input/policy change and independently review affected expectations first.

The full market-data benchmark, deterministic financial checker, output grader,
agreement statistics and inference experiment remain M04–M12 work. These authored
files must not be described as that completed benchmark or its results.
