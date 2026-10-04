# Second reviewer validation declaration

Date: 2026-09-22, before inference. M11 remains open and the final split is excluded.
The [first repair](reviewer-repair-plan.md#results) failed development validation:
X1 had 2/12 execution failures, B4h 0/12. Do not retry those cases to replace that
result. Original and repair-1 artifacts remain preserved.

## Hypothesis and bounded change

The failed feedback traces repeatedly recheck citations and already resolved
possible defects until the 16,384-token cap. The reviewer system still began with
the diagnosis author's task. `mafin-review-prompt/en-2` frames the shared diagnosis
contract as the supplied answer's criteria, then defines a finite ordered review:
visit each assigned check once, record concrete mismatches, accept an empty concern
list, and finish after the last check. This is not evidence that wording caused
or will resolve the looping; validation tests that hypothesis.

The complete diagnosis contract remains verbatim inside the reviewer instructions.
No financial convention, reference, packet, diagnosis/analyst/moderator/revision
prompt, model, reasoning setting, temperature, output cap, timeout, retry allowance,
Self-Refine round limit or scoring endpoint changes. Both X1 and B4h use the shared
review wording. Self-Refine's own addendum remains `en-2`; the shared review version
identifies this new intervention. No case-specific corrections are introduced.

## Selection and execution

1. Run the offline suite and require Ruff and whitespace checks to pass.
2. Draw **six development portfolios (24 cases)**, seed **20260922**, excluding every case
   from the three portfolios used in repair 1. Run all their variants for both
   X1 and B4h. Save the dry-run schedules and excluded IDs before inference.
   This subset is disjoint from repair 1, not claimed unexposed to all earlier
   development work. Selection does not use quality or failure labels.
3. For each arm require every planned outcome accounted for and at most **10%**
   execution failures, counting retries only within the unchanged allowance.
   Audit the recorded reviewer task, concern schema and evidence exposure. Report
   quality, but do not use it to pass or fail this operational gate.
4. Only if both pass, run both arms on all **32 original pilot cases**, eight
   portfolios, seed 20260917. This replaces neither original outcomes nor the
   unexecuted repair-1 pilot plan. Keep all versions separate. Require at most
   three execution failures per arm; failures score zero.
5. Save blocks, source/input archives, declaration copies, logs and reports under
   `data/results/reviewer-repair-2-0.2/`. Stop on an operational/provider error,
   changed source, missing outcomes or threshold breach. Send a completion or
   stop notification. Do not change prompts, caps or attempts while it runs.

Settings: `deepseek-v4.1-flash`, reasoning on, temperature 0.2, 16,384 generated
tokens per attempt, timeout 600 seconds, manual structured output, two attempts,
one concurrent call per block and at most two simultaneous blocks. The unchanged
caps bound expenditure; a completed case is not necessarily a correct diagnosis.

This is one further prompt correction, not an automatic search until a subset
passes. If it fails, stop prompt iterations and record the comparator as infeasible
under these settings. A materially different model, inference policy or external
comparator would require its own methodological decision and matched controls.
Passing still requires full-pilot review and budget/protocol decisions before M11
can close. No final-split run or protocol freeze is delegated to the supervisor.

## Results

Completed **2026-09-22 at 13:37:40 Brasília**. The declaration above and its
pre-inference archive remain unchanged. Both operational gates passed:

| Stage | X1 outcomes / errors | B4h outcomes / errors |
|---|---:|---:|
| Development | 24 / 0 | 24 / 0 |
| Pilot | 32 / 0 | 32 / 0 |

All **112 planned outcomes** are present. There were nevertheless **11 failed
attempts**, recovered under the original retry allowance (four in development,
seven in pilot). Zero case failures in these subsets is not a guarantee that
truncation cannot recur. All 450 recorded request packet views, reviewer contracts
and concern schemas passed the exposure audit, with no unknown check/evidence IDs.
The executed source SHA-256 is
`915417f3560b359d198e9b93cb2ee0997919ea7da8058075ab97d82f04c2b101`.

| Pilot arm | Reference-exact | Without citation gate | Generated tokens, all attempts | Failed attempts |
|---|---:|---:|---:|---:|
| X1 | 30/32 | 32/32 | 288,464 | 5 |
| B4h | 31/32 | 31/32 | 340,191 | 2 |

These quality numbers are descriptive, not the operational acceptance criterion.
B4h's 76 accepted pilot reviews raised **no concerns**, so it performed no analyst
revisions. Its result does not demonstrate a benefit from corrective debate. X1
raised concerns in two of 34 accepted reviews and revised two cases, improving
28/32 initial diagnoses to 30/32. Both repairs completed citations; no check state
changed. This does not establish improved risk reasoning or financial quality.

The original pilot, failed repair 1 and this iteration remain separate. Different
run times and mutable hosted model tags prevent attributing their differences
causally to the prompt correction alone. Evidence is under
`data/results/reviewer-repair-2-0.2/`: `development-audit.json`, `pilot-audit.json`,
the two `*-exposure.json` audits, `refinement-audit.json`, raw blocks and traces.
The supervisor's `awaiting_review` status records execution completion; the later
human-readable review and freeze are recorded separately in the protocol.
