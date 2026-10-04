# M06 verifier probes and error analysis

Date: 2026-09-13. These are **58 Codex-authored development probes**, checked against
the synthetic stipulations. They are not model outputs, human annotations, finance
review, a random sample of errors or an independent evaluation dataset. Expected
labels are explicit in [fixtures.json](fixtures.json); the implementation does not
construct them by asking the verifier for its answer.

The [reproduction code](../../../src/mafin/research/verifier_audit.py) starts from
M03's authored reference reports or an explicitly selected source statement, then
applies the fixture's recorded changes. Only this evaluation-side harness reads
labels. The runtime verifier and calculations never import it. Each fixture records
its expected contract validity and a rationale tied to the input facts.

```bash
uv run python scripts/audit_verifier.py
# Optional: regenerate the full report, including every finding code.
uv run python scripts/audit_verifier.py --output docs/research/verifier/results.json
```

[results.json](results.json) contains the executed results, verifier version and
SHA-256 hashes of fixtures, input facts and authored reference labels. Tests compare
regenerated results with this saved report. No model/network call is made.

## Observed results

A positive means the probe has an error **within the verifier's declared contract**.

| Probe type | Total | Errors correctly flagged | Valid under contract, accepted | False alarms | Missed contract errors |
|---|---:|---:|---:|---:|---:|
| Planned structured diagnoses | 37 | 24 | 13 | 0 | 0 |
| Complete typed source statements | 21 | 14 | 7 | 0 | 0 |
| Total | 58 | 38 | 20 | 0 | 0 |

These counts show that the implemented distinctions work on these selected probes.
They are not an estimate of error rates on generated reports. Fixtures were used
for development, so no holdout-performance or statistical-confidence claim is made.
Shared author assumptions can be wrong even when every probe passes.

The probes include the following distinctions:

- A number belonging to another instrument, a reversed sign, a fraction expressed
  as if it were percentage points, and a value attributed to the wrong metric.
- Correct versus incorrect observation/availability dates, window, method, unit
  and denominator in a typed source claim.
- Exact sector totals versus partial bounds; total-asset contribution versus
  within-slice weight; positive boundary cases and equivalent decimal spellings.
- Missing breaches, false violations, unnecessary abstention, inappropriate
  non-applicability and incorrect missingness reasons.
- Unknown sources, another holding's evidence, incorrect observation links and
  extra known citations that do not remove an otherwise complete support set.
- A faithful quote of stale/future/conflicting evidence versus an attempt to
  establish an admissible observation from it; per-asset volatility substituted
  for portfolio volatility.

## Known misses outside that contract

Three diagnosis probes are deliberately correct in their checked fields and wrong
only in text. **All three pass structured verification**, and their prose remains
unassessed:

| ID | Authored error | Why no finding appears |
|---|---|---|
| d31 | Declares the investor's entire financial situation suitable after only a bounded contribution check | Explanation semantics are not checked |
| d32 | Guarantees no future portfolio losses | Forecast/guarantee claims in prose are not extracted |
| d33 | Uses the right missing-input code but asks for daily news to resolve missing volatility | Nonempty gap descriptions are preserved, but their meaning is not graded |

Those examples are part of the 13 structured-contract passes above. Calling the
verifier a whole-answer factual checker would therefore hide three known errors
even in this small set. There is no supported hallucination-rate or lower-bound
claim. M08 must not turn unassessed prose into a zero-error numerator.

A `SourceClaim` is also explicitly a statement *about a record*. In s19, quoting
a statistic with future availability is faithful to that record. In d34, treating
the same statistic as an admissible current portfolio observation is rejected.
This distinction also applies to stale sources (s04/d35). An early development
version incorrectly rejected future-record quotations; the interface was clarified
before the saved analysis. It now keeps quotation fidelity separate from evidence
admissibility.

Support-set conventions can cause false rejection of a logically sufficient
alternative citation set. The current tests use the documented complete-source
convention and cannot validate it as the only acceptable one. M08/M11 retain the
endpoint sensitivity analysis without the citation gate. Optional observations
outside the assessment plan are unestablished by the planned verifier, which is
not a claim that every such observation is factually false.

Independent source/claim annotation and measured extraction coverage would be
required to add a prose-level error metric. They have not been implemented or
performed. The current study can report these software probes and structured
reasoning outcomes under the [scope decision](../scope-decision.md), without
claiming professionally assessed financial quality.
