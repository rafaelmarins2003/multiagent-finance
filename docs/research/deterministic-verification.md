# M06 — Deterministic observations and evidence verification

Implemented 2026-09-13 under the [bounded-scope decision](scope-decision.md).
The calculations and verifier operate on the [v2 contract](diagnosis-v2.md), using
only the packet that B1 receives. No inference, external-data retrieval, financial
review or model-quality experiment was performed.

## What is implemented

- [calculations.py](../../src/mafin/diagnosis/calculations.py) resolves admissible
  evidence and calculates exposures and bounds.
- [rules.py](../../src/mafin/diagnosis/rules.py) applies explicit constraints and
  produces a deterministic `ModelDiagnosis`. It accepts rubric `0.3`; an unknown
  policy version is refused. This is the foundation for M09's deterministic arm.
- [verification.py](../../src/mafin/diagnosis/verification.py) checks a raw record,
  preserving errors and producing a separate, versioned verification report.
- [The error analysis](verifier/README.md) provides authored valid/invalid claims,
  reproducible findings, and examples that demonstrate the verifier's limits.

The runtime implementation imports neither the M03 re-derivation nor benchmark
labels/generation code. It implements the same written rules separately. Agreement
between implementations tests the software; it is not independent domain review
and cannot rule out a shared mistake in the specification.

## Calculations and admissibility

All numerical inputs are decimal strings. Arithmetic uses exact rational values
for their finite sums and products, with exact decimal rendering. Comparisons do
not round, truncate, discard signs or introduce tolerances. For example, a direct
contribution of `0.040000000000000000000000000001` violates a cap of `0.04`.

| Quantity | Formula / evidence | Unit and denominator | Missing-data behavior |
|---|---|---|---|
| Instrument position weight | Supplied `position_weight` for that instrument | Fraction of reported slice | Missing, stale or future evidence prevents the observation |
| Sector concentration | Lower bound = sum of admissible weights mapped to that sector; upper bound = lower + weight with missing/unusable mapping | Fraction of complete, unlevered reported slice | A partial sum is a bound; unusable weights prevent a bound, rather than establishing a residual from an old allocation |
| Declared equity allocation | Explicit `equity_fraction_of_total`, without inferring it from a profile | Fraction of investable financial assets | Missing total denominator is `scope_unknown`; conflicting admissible declarations remain unresolved |
| Direct position contribution | Instrument weight × declared equity fraction | Fraction of investable financial assets | Requires both quantities and known scope; it is not the issuer's exposure through all other resources |
| Portfolio volatility | Supplied `annualized_portfolio_volatility` for the exact requested window | Annualized fraction for reported slice | No computation from individual asset volatilities; absent portfolio statistic with per-asset data gives `unsupported_calculation` |

An instrument is not an issuer. Multiple share classes remain separate positions.
The v2 vocabulary contains neither issuer mappings nor issuer concentration, and
rejects `issuer_weight` rather than assuming one instrument per issuer. It also
rejects return-series/covariance inputs because their construction convention has
not been implemented. Adding either capability requires a versioned input/rule
extension and new independent reference cases.

This clarifies M06's volatility condition: **estimating** portfolio volatility stays
disabled until aligned series/covariances and their convention exist. Comparing a
supplied synthetic portfolio statistic to an explicit limit is supported, as
already defined by rubric 0.3. It does not validate that statistic financially.

Evidence selection matches the requested entity and metric; the closed input
registry fixes its unit and scope. Availability must be on or before diagnosis.
Numeric age must be within the check's inclusive maximum, and the required window
must match exactly. Non-numeric records have the availability rule but no invented
numeric-age limit. All equally admissible sources are considered: equal decimal
spellings agree, divergent values conflict, and unusable outliers do not override
an admissible measurement. No source voting, averaging or implicit “latest wins”
rule is used. Policies and scope declarations must already be available by cutoff.

The method string is preserved in the source record. The input has no structured
`required_method` field, so the engine cannot establish compatibility with an
unencoded policy convention or validate how a supplied volatility was estimated.
The benchmark's synthetic methods are stipulations. A typed source claim, described
below, can detect misquotation of the recorded method.

For a cap `x <= L`, `[a,b]` breaches if `a > L`, meets if `b <= L`, and otherwise
is unresolved. Minimum constraints reverse the inequalities. Equality is met only
by an exact singleton at the limit, violated when the interval excludes it, and
otherwise unresolved. An established bound-based breach retains its interval but
does not gain a gap that would erase the decision.

Funding applies the declared conditional prohibition. Active and assigned to this
slice violates; active and assigned elsewhere meets; absent assignment is
unresolved; demonstrably inactive is not applicable. A missing policy remains
missing even with an assignment. Due dates are contextual: this rule is conditional
on the explicit active status, not on an inferred horizon threshold.

## Additional input and edge-case corrections

Two input-validation corrections preserve every frozen packet and digest:

1. Weight totals use exact arithmetic. The former default decimal context could
   accept a total slightly above one by rounding away excess digits.
2. A numeric measurement window cannot end after its observation date. Ordered
   dates alone did not prevent a statistic purportedly observed before its window
   had finished. A future *availability* date remains a valid packet shape, to
   test appropriate abstention.

The engine also handles admissibility combinations outside benchmark 0.1:
unusable sector mappings widen the interval with their reason codes; unusable
weights prevent sector bounds; an unavailable obligation-active declaration leaves
applicability unresolved. The M03 re-derivation refuses some of these combinations.
They are explicitly tested runtime extensions of the existing admissibility rules,
not silently added final-test cases or new benchmark labels.

## What verification means

`verify_record(packet, raw)` revalidates the output structure and recomputes the
planned observations/checks from the packet. It detects:

- Changed input identity, policy version or saved record metadata.
- Missing, duplicated or unplanned checks and malformed observation links/bounds.
- Incorrect check states, incorrect gap reason sets and empty gap descriptions.
- Observations with unsupported identities or incorrect exact values/bounds.
- An observation linked to a check whose measurement it does not establish.
- Unknown citations or missing members of the required support convention.

Observation support includes scope and the calculation's input records. Check
support also includes policy; `@assessment_plan` supports the missing-policy case,
never a financial value. Dates, windows, source methods and provenance are
recoverable through those source IDs in the digest-bound packet. A quoted stale
source can explain a gap, but cannot establish an admissible current observation.

The verifier checks **planned structured claims**. An additional observation with
no planned counterpart is flagged as not established by this verifier, even if it
could be a valid optional statistic. Observations may be omitted where the contract
permits it; any supplied check link is verified. Support sets follow the author's
complete-source convention, which can be stricter than minimal logical support.
Extra known IDs are informational findings, so they remain available for citation
precision without changing the current pass gate. M08 must still implement the
endpoint with and without its citation gate as a sensitivity analysis.

`SourceClaim` is a second, narrower interface: an explicit claim about what cited
records say, with entity, metric, signed value, unit, scope, observation date,
availability date, window and method. Every cited record must match the entire
statement. Matching a number elsewhere in the packet is insufficient. Faithful
quotations of stale, future or conflicting records can pass this interface; that
does not authorize using their values in a current diagnosis. Admissibility and
conflict resolution belong to the planned-observation/check verifier.

**Free prose is not verified.** Explanations, rationales, derivation text and the
meaning of nonempty gap descriptions are preserved but unassessed. There is no
automatic claim extractor or LLM judge. The source-claim interface takes explicitly
structured claims; it does not claim coverage over natural-language reports.
Neither a pass nor the absence of findings establishes overall factual accuracy,
financial prudence or explanation quality.

The v1 `SnapshotIndex` remains a historical heuristic and now refuses v2 packets
and snapshots. Its old numeric-coincidence results are not reused as v2 quality
measurements. Price claims are outside the current v2 vocabulary; signed-return
and position-weight probes test the corresponding cross-entity failure mode.

## Raw, checked and replaced records

B1 now saves two siblings under `diagnosis`:

| Field | Meaning |
|---|---|
| `output` | Original parsed `DiagnosisRecord`, including the model's mistakes and its own code-derived summary |
| `verification` | `mafin-diagnosis-verification/1`: input and raw-record digests, verifier/rule versions, findings, scope, outcome and the separately calculated deterministic record |

`passed` means only the structured checks above passed; `failed` means they found
an error; `unavailable` means verification could not be performed, such as for an
unknown policy or a record belonging to another packet. Provider/parsing failures
still produce no diagnosis and must remain operational failures.

Both the direct agent path and baseline runner use the same artifact builder.
SQLite preserves the raw record and report. Verification runs after the model;
computed answers are not inserted into its prompt. The inference timer covers the
model call, while the outer runner's elapsed time also includes verification.
M07 must standardize and expose these timing components and require comparable
verifier versions when pooling runs.

No answer is repaired automatically. An explicit offline `--replace-with-rules`
option writes a separate `corrected_record`, replacing the entire output with
rule-authored content while preserving the original and its failed verdict. This
is an output from a deterministic system, not evidence that the LLM became more
accurate. M08 must score raw and replaced outputs separately; counting only the
replacement would conceal model errors and make the primary comparison trivial.

Given one saved input JSON object and its raw record JSON object:

```bash
uv run python scripts/verify_diagnosis.py \
  --packet /tmp/packet.json --record /tmp/raw-record.json \
  --output /tmp/verification.json
```

Add `--replace-with-rules` only to request that separate replacement. The CLI
refuses to overwrite either input. Exit codes are 0 for a structured pass, 1 for
findings and 2 for unavailable verification; replacing an answer does not change
the raw verdict or exit code. This command never invokes a model.

## Verification evidence and remaining work

The independently implemented rules agree with all 54 checks from the 28-case M03
package and all 2,551 checks from the 339-case M05 release, including source sets,
gap targets/reasons, observation identity/bounds and summaries. This is a software
cross-check on frozen inputs, including the final partition; no evaluated model
was given any final case or answer. No reference label was changed.

The [58 authored probes](verifier/README.md) measure the checker's behavior on
controlled examples, including its intentional lack of prose coverage. Regression
tests additionally cover exact boundaries, temporal failures, input binding,
explicit replacement and a mocked B1/SQLite round trip retaining wrong answers.
The final commands and outcomes are recorded in [M06's completion record](../../TODO.md#m06--implement-deterministic-observations-and-evidence-verification).

Remaining limits: synthetic evidence and author-defined conventions; no independent
financial review; no semantic check that policy prose agrees with the structured
operator/limit; no guarantee that source data are true; no prose factual score;
no issuer aggregation or portfolio-volatility estimation. M08 owns comparative
quality scoring and statistical denominators. M09 owns the runnable deterministic
comparison arm and must resolve decision S1 before expanding the multiagent path.
