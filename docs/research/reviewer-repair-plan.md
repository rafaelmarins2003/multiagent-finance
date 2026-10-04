# M11 reviewer repair and accounting correction

Date: 2026-09-21. Declared before repair-validation inference. M11 remains open;
the main protocol is not frozen. This is a new feasibility iteration under R7.

## Evidence and bounded change

The first pilot accounted for 700 items: 687 without execution errors and 13
failures. Self-Refine failed 10/32 cases. Its 26 failed feedback attempts and the
debate arm's 7 failed challenge attempts reached the generation cap with reasoning
but no final JSON. That establishes the immediate mechanism, not a causal account
of why reasoning failed to terminate.

Code inspection found that both reviewer stages included the user instruction
"Return one entry in checks for every check_id in the plan, exactly once", while
requiring a `ChallengeSet` concern list. The Self-Refine addendum also requested an
empty list although the JSON schema required an object. Remove those output-task
conflicts: reviewers receive the same packet and conventions, explicitly review
the supplied answer, and return `{"concerns": [...]}` or `{"concerns": []}`.
Require the `concerns` field and reject extra top-level fields so a diagnosis or
empty object cannot silently mean approval. The first pilot's 97 accepted reviewer
responses all contained `concerns`; no such silent approval was observed there.

Reviewer instructions are versioned as `mafin-review-prompt/en-1`; Self-Refine is
`mafin-self-refine-prompt/en-2`. The manifest and reviewer-arm results record them.
Only `x1` and debate arms use the new reviewer instructions. The diagnosis prompt,
analyst/moderator instructions, models, reasoning setting, temperature, token cap,
timeouts, attempts, rubric, labels and endpoint remain unchanged. This correction
is a hypothesis about reliability; the live checks below must test it.

## Accounting correction

The original budget summarizer filtered out failed cases despite the protocol
requiring all expenditure to count. Correct it to include every executed case,
including failures and their retries. Unknown usage remains unknown; unexecuted
items remain separate. Filtering a reference-convention family must preserve
telemetry. The budget report now records `mafin-budget-accounting/2`.

Preserve the original reports and raw blocks. Regenerate derived reports under
`data/results/pilot-0.2/accounting-v2/` and check their totals against raw attempt
usage and their quality endpoints against the original reports. This deterministic
accounting correction changes neither the quality endpoint nor any reference label;
it requires reanalysis of every arm, not reinference of unchanged agent arms.
New reviewer arms must still complete the new inference iteration below. This is
an explicit clarification of R7's treatment of a budget-only reporting correction.

A further report audit found that counterfactual summaries keyed by case ID silently
kept only the last repetition. Pair cases within each repetition, retain per-repetition
tables, and sum their descriptive counts (`mafin-counterfactual-summary/2`). Never
pair a base case from one repetition with a variant from another. This correction
does not change the metric's definition (self-consistency under an intervention),
the endpoint, any label or the portfolio-based inferential unit. It also requires
reanalysis of saved outputs, with the original reports preserved.

## Validation declared before results

1. Run the offline suite, including contradictory-output and malformed-review
   regressions, failed-request accounting and sensitivity-report telemetry.
2. Run `x1` and `b4h` on all cases of three development portfolios drawn by seed
   `20260921`, using release 0.2 and `notes`. Select portfolios before inference,
   without choosing cases by an observed failure. Each arm must finish all planned
   items with at most 10% execution failures. Verify reviewer requests expose the
   correct packet and return the requested review schema. Quality is reported;
   a higher quality score is not a pass condition.
3. Only if both development arms pass, run both repaired arms on the original
   pilot subset: eight portfolios, seed `20260917`, 32 cases per arm. Run every case,
   including cases that succeeded previously, once. Save this iteration separately
   under `data/results/reviewer-repair-0.2/`; never replace original outcomes or
   pool the old and new versions as repetitions.
4. Each new pilot arm must account for 32 outcomes and have at most three execution
   failures. A provider stop or excessive failure rate halts the job for review.
   Keep failures as endpoint zeros. Do not raise the cap, add attempts or alter
   prompts in response to selected cases during this iteration.
5. Generate stage reports and a completion notification. M11 closes only after
   reviewing the new evidence, recomputing budget projections, auditing evidence
   exposure and filling the protocol decisions. A job finishing is not itself
   permission to freeze the protocol or execute the final split.

For both stages: `deepseek-v4.1-flash`, reasoning on, output cap 16,384, timeout
600 seconds, manual structured output, two attempts, one concurrent call per block
and at most two concurrent blocks. The source snapshot is fixed before these runs.
Record development exposure. The final split remains untouched.

## Results

Recorded 2026-09-22, after inference. The development stage finished on September
21 at 13:37:35 Brasília. X1 completed 10/12 cases and failed two (16.67%); B4h
completed all 12. X1 therefore failed the operational gate and the supervisor
correctly stopped before either pilot block. All 24 outcomes and reports remain
under `data/results/reviewer-repair-0.2/`, along with the pre-inference declaration.
The desktop stop notification was delivered (ID 2).

There were ten failed self-feedback attempts and one failed challenger attempt,
all length stops. The two failed X1 cases show repetitive checking after the
reviewer has already examined the answer, exhausting the budget without final
JSON. The output-task correction alone did not resolve the reliability problem.
Quality is 7/12 exact for X1 and 9/12 for B4h; neither figure changes the gate.

No inference settings or reference labels changed and no outcome was replaced.
A separate dated declaration is required for any subsequent repair attempt.
