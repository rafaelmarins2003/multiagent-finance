# M11 pilot execution report

Updated: 2026-09-22. Status: **M11 completed and protocol privately frozen**.
The original failures and failed first repair remain preserved. The second reviewer
validation passed all 112 outcomes without case failures; see its
[results and limits](reviewer-repair-iteration-2.md#results).

The original job finished September 21 at 12:17:56 Brasília: all 700 outcomes are
accounted for, with 687 execution successes and 13 failures. See the
[completed-pilot review](pilot-review.md) for corrected accounting, results,
exposure/error audits and the final protocol decisions. Original artifacts are preserved.

This records the feasibility pilot of release 0.2 under the
[declared pilot rules](pilot-plan.md). It is not a final-split result or a validation
of financial suitability. The final split has not been run.

## Preflight and provenance

- The full suite passes 299 tests; Ruff and `git diff --check` pass.
- All five stages were planned and checked: 252, 192, 128, 64 and 64 plan items,
  respectively (700 total). Model, presentation, pilot-only selection, reasoning,
  output cap and timeout match the declaration.
- Execution uses at most three parallel blocks and one concurrent call per block.
  This corrects a launcher defect found before inference, as recorded in the pilot
  plan. Dry-run and live settings now agree, and failed/stopped blocks propagate a
  nonzero launcher exit status.
- A copy of the declaration, protocol, analysis plan, experiment matrix, arm
  definitions and launcher was saved before inference under
  `data/results/pilot-0.2/declaration/`, with SHA-256 hashes and a UTC timestamp.
  This is a local record, not public preregistration.
- The working tree is dirty. Each live block archives its executed source and
  records the source hash, selected inputs, settings, schedule and attempts.
  The final experiment still requires a clean tree and a frozen protocol.

## Stage completion

| Stage | Status | Available evidence |
|---|---|---|
| `precision` | Completed | 252 outcomes: 251 without execution error, 1 failed |
| `arms` | Completed; R7 threshold exceeded | 192 outcomes: 180 without execution error, 12 failed |
| `repeats` | Completed | 128 outcomes without execution error |
| `robustness` | Completed | 64 outcomes without execution error |
| `structured` | Completed | 64 outcomes without execution error |

The rule control completed 84/84 cases, with 604/604 exact reference checks,
31/31 expected counterfactual changes and 422/422 invariances. It made zero LLM
calls. This checks consistency of the deterministic path with the synthetic
reference; it is not independent domain validation.

Local artifacts: `data/results/pilot-0.2/stage-precision/` contains the run blocks,
traces and logs; `data/results/pilot-0.2/control.json` contains the control's score.
Execution success here means the run produced an output; it does not establish
reference-exactness. All five original stages are complete.

### Failure audit

The supervisor stopped after the `arms` stage at 22:08:57 Brasília time on
2026-09-20. It preserved all 444 executed outcomes and did not start the remaining
256 plan items. The desktop notification service accepted the stop alert at
22:09:21 (notification ID 4).

| Arm | Cases with execution errors | Failure fraction |
|---|---|---|
| `x1` Self-Refine | 10 / 32 | 31.25% |
| `b4h` decomposition with debate | 2 / 32 | 6.25% |
| `b3h` decomposition without debate | 1 / 84 | 1.19% |
| Other executed arms | 0 / 296 | 0% |

Across 1,256 provider attempts, 42 failed (including retries that later recovered).
Every failed attempt has all four properties: `done_reason=length`, 16,384 output
tokens, nonempty reasoning content and an empty final answer. The parser therefore
reports no JSON object, and a case fails when both allowed attempts exhaust their
budget. There are no recorded provider/overload errors. This establishes output
budget exhaustion as the immediate failure mechanism, not why the model keeps
reasoning under these prompts.

Failed attempts by role: 26 self-feedback, 7 challenger, 3 moderator, 3 single-agent,
and 3 family-analyst attempts. All 97 accepted reviewer responses explicitly contain
the `concerns` field. The audit is saved at
`data/results/pilot-0.2/failure-audit.json`; raw traces and responses are unchanged.

Self-Refine's 31.25% case failure rate exceeds the declared 10% operational-failure
threshold. Further work must diagnose the reviewer prompts and generation budget
on development cases, document the amendment, and run a new pilot iteration for
affected arms under R7. The [dated repair plan](reviewer-repair-plan.md) records the
subsequent development attempt and its failure. No original outcomes were replaced.

## Original execution job (completed)

A detached local supervisor (`data/results/pilot-0.2/continue-pilot.py`) was set to wait for
the already-running `precision` blocks, then runs `arms`, `repeats`, `robustness`
and `structured` in the declared order. It produces per-stage score reports and
the precision/repetition planning report. It finished and is awaiting review.
Its guards cover a provider stop,
launcher error, changed source snapshot, unexpected workload/settings, missing
outcomes or an arm with more than 10% operational failures. It does not freeze
the protocol or run the final split.

On 2026-09-21 the owner instructed continuation. The supervisor now acknowledges
only the exact archived Self-Refine failure block and executes the remaining 256
items with unchanged experimental settings. All original outcomes remain in place.
It still stops on any new/changed threshold breach or operational stop, and still
requires the same source hash. The original supervisor, stop state, notification
state and the dated continuation decision are preserved under
`data/results/pilot-0.2/continuation-2026-09-21/`. Completing execution does not clear
R7 or close M11. The completion notification was delivered.

Inspect its state with:

```bash
cat data/results/pilot-0.2/job-status.json
tail -n 10 data/results/pilot-0.2/job.log
```

State `awaiting_review` means the declared stages and reports finished; it does not
mean M11 is complete. State `stopped` explains the issue requiring review. After a
usage reset, stopped blocks resume using the stage commands in the pilot plan and
their linked-rerun mechanism. Do not launch a second live copy of an active stage.
The supervisor is a local execution artifact; run manifests and archived source
identify the actual methods and scripts used by each block.

## Still required to close M11

All original blocks, stage scores, representative errors, exposure checks and the
initial planning analysis are now reviewed. Resolve reviewer reliability under
R7 and run its declared new iteration. Fill all five open protocol
decisions (repetitions, B2 sweep, projected precision, any justified practical margin,
and feasible breadth), then date and freeze the protocol. Any provider stop must be
resumed through the linked-rerun mechanism under the same settings.

## M11 closure — 2026-09-22

The second reviewer validation completed at 13:37:40 Brasília, clearing R7 for its
corrected method. It does not erase the original failures or establish a causal
prompt/debate benefit. All five decisions are fixed in the
[protocol](protocol.md#9-decisions-from-the-pilot--frozen). The full matrix projects
15.45–18.77 hours of execution, excluding provider resets/outages. Three repetitions
fit the 30-hour rule. All 315 tests pass; accounting/3 reanalysis verifies unchanged
numerical quality/budget values for all 836 M11 outcomes. M12 preflight remains;
the final split has not run. Freeze copies/hashes are under
`data/results/protocol-freeze-2026-09-22/`.
