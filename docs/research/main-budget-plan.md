# Completing the M11 resource projection

Declared 2026-09-22, while reviewer iteration 2 is on development and before its
pilot or any final inference. This makes the estimator and candidate matrix explicit;
it does not freeze the protocol or authorize final execution.

## Estimator

For R5, use arithmetic mean generated tokens per planned executed case, including
all retries and failed cases. Divide B2's measured k=5 mean by five to project one
sample. On the same 32 pilot cases, choose the largest positive integer k below
B3h's mean and the smallest above it. Choose the smallest k above repaired B4h's
mean as the optional additional level. Deduplicate levels. If no positive k lies
below B3h, report that bracketing failed rather than inventing a match.

The old plan did not specify which summary statistic selected k. Means count all
expenditure; medians are a reported sensitivity, not an alternative chosen according
to the outcome. For B3h both select k=1 and k=2. Projected linear scaling is an
assumption, not a promise of realized equal budgets. Report actual final tokens.

Project both per-item medians (the original planning statistic) and means (tail-cost
sensitivity) over the whole candidate matrix. Use original full precision blocks
for primary B1/B3h, original matched B2 for its sample-cost projection, the new
reviewer pilot for X1/B4h, and the appropriate original robustness/structured blocks
for secondary conditions. Do not pool old and repaired reviewer versions.

For wall time, simulate three sequential block workers, assigning the longest
projected block first to the least-loaded worker. Each block keeps one concurrent
LLM call. Report this feasible packing of the projected block durations alongside
the ideal lower bound `max(longest_block, total_duration / 3)`. This is still a
forecast: queueing, tag drift, usage resets and outages are not predictable. Repeated
calls are not guaranteed to have independent costs.

Check the 30-hour R3 rule against both median-based and mean-based packed estimates.
If either exceeds 30 hours, apply the already-declared repetition reduction before
the freeze and recompute. Do not reduce repetitions because of quality results.

## Candidate matrix

Every block uses all 38 final portfolios / 152 cases, with three repetitions as
selected by R3. R0 has the same three scheduled repetitions but zero inference;
these duplicates never increase the independent sample size.

- Primary model, notes: R0, B1 (also the k=1 budget point), B2 at the other selected
  k levels, X1, B3h, B4h.
- Second model, notes: B1 and B3h only, matching the primary-contrast robustness
  question actually piloted. No second-model debate claim.
- Primary model, structured: B1 and B3h only, matching the presentation comparison.
- B3n/B3i/B3s remain development/pilot mechanism arms under R4.

Each stochastic arm gets 456 planned outcomes. Do not run an extra identical
method solely to rename B1 as B2(k=1). Label that shared budget point explicitly.
Conditions and B2 sample counts get distinct block identities; do not pool their
execution envelopes. Any further breadth change requires another declaration.

## Required report

Record input block/report paths and checksums, the formula-derived sweep levels,
projected tokens/calls/seconds per block, both packed wall-time estimates, unknown
measurements and the 30-hour decision. The old 2.3-hour R0/B1/B3h-only estimate is
not a full-matrix forecast. Fill and freeze the protocol only after the reviewer
pilot passes and this full report is reviewed.
