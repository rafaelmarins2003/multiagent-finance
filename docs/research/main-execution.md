# M12 supervised execution

**Offline review completed — 2026-09-27 evening:** the owner resumed analysis.
The [scientific review](main-review.md) verifies all sealed artifacts and a
byte-identical frozen-source report replay. M12 is complete with the original
six failures and 40 unexecuted items retained. The proposed extra quota recovery
was never activated. No inference restarted; M13 portable reproduction is next.
The operational status and completion files remain unchanged historical evidence.

**Closure and owner pause — 2026-09-27:** the matrix completed at 18:00:34 UTC
(15:00:34 Brasília), before the owner's stop request. All eleven conditions are
closed: 4,970 successful executions, six failures, and 40 unexecuted items account
for the 5,016 planned denominator. No workers remain. Completion and an automatic
final report are saved; their scientific review remains pending. See the
[handoff](handoff-2026-09-27.md). Do not use the interrupted-run helper to restart
this completed study. The earlier launch and recovery instructions below remain
historical operational documentation.

**Initial launch: 2026-09-26 17:34 UTC (14:34 Brasília).** The three workers began
with B3h/GLM notes, B2(k=3)/DeepSeek notes and B4h/DeepSeek notes, as fixed by the
queue plan. Quality analysis is closed until the matrix completion audit passes.

**Recovery update — 2026-09-27:** the owner resumed at 00:05 UTC after a graceful
shutdown pause. A session quota stop at 02:50 UTC exposed a difference in an unused
legacy debate field. The [dated protocol amendment](protocol.md#m12-recovery-of-inert-legacy-metadata--2026-09-27)
documents the restricted controller adapter and preserves the original inference
checkout. The audited controller restarted at 03:02 UTC; all three workers were
active by 03:03 UTC. Live `status.json` is authoritative for execution state.

Implemented 2026-09-26, before final inference. The exact matrix, estimands,
prompts, models, inference limits and case ordering remain frozen on 2026-09-22.
The [protocol amendment](protocol.md#m12-execution-instrumentation--2026-09-26)
declares the new operational controls. This document is not an outcome report.

## Execution and recovery

`scripts/run_main.py` requires a passing preflight for the exact source snapshot
and clean local commit. It runs the three fixed worker queues in
`main-execution-plan.json`, with one block per worker and one model call at a time
inside each block. Every block is checked again through the real dry-run CLI
before launch. Inference settings override ambient environment variables.

Each original block and resume gets a separate JSON result, SQLite database, input
copy, dry-run plan and log. The original schedule is written before the first
case. A worker stops between cases when requested, preserving the in-flight case
and its attempts. It never overwrites an existing execution artifact.

On a provider overload, admission stops globally and other workers finish their
current case before stopping. Transient overloads wait **600 seconds**; explicit
usage/quota/payment limits wait **3,600 seconds**, then a new linked resume may
start. This is an operational cooldown, not a forecast of the provider's reset.
HTTP 402 and explicit usage/quota errors now use the same stop-block path as
429/503. These pauses affect calendar duration, which remains distinct from
measured execution time. Timestamped events record every stop, wait and restart.

Stopped blocks resume only through `--rerun-failed`. Each resume covers the entire
ordered set of unanswered items from its immediate parent. At most **three
resumes** are allowed; successful results are never repeated. Missing outputs
after exhaustion remain in the denominator and score zero. Case failures in a
normally completed block are retained without launching a replacement block.
Every linked execution contributes to expenditure.

An exclusive file lock prevents competing supervisors. Workers inherit the lock,
so a supervisor crash cannot admit replacements while orphan workers still run.
An abrupt crash that leaves an active manifest, orphan trace attempts or an
unaccounted started run stops for explicit recovery review. It never silently
discards expenditure or manufactures a successful checkpoint. Graceful stops use
the ordinary linked-resume path.

## Completion and analysis gate

`src/mafin/research/main_audit.py` checks the complete frozen denominator and every
chain, then compares JSON outcomes and attempt telemetry against SQLite. Actual
client settings must agree with the manifest. Result files, input copies and
databases are sealed by checksum after each process exits; the completion audit
requires those seals to remain intact. A condition is closed only after a
normally completed block, all successful outcomes, or exhausted resume allowance.
Closure therefore does not imply model success.

Only after all 5,016 planned outcomes are accounted for does the supervisor write
`completion.json`. The separate final loader rechecks the preflight, completion
audit, event history and sealed evidence before reading `labels-final.json`.
It also verifies the label digest against the M11 freeze. The existing general
scorer still refuses final labels. An optional `--report` runs the frozen
statistical report after completion; no interim quality report is produced.

## Commands and monitoring

Use the isolated checkout at `data/results/main-0.2-preflight/source/`, with its
source on `PYTHONPATH`, dotenv disabled and the cloud credential exported only in
the process environment. The renewed receipt is saved in `../validation-3/`.

```bash
PYTHONPATH="$PWD/src" PYTHON_DOTENV_DISABLED=1 uv run --no-sync python scripts/run_main.py \
  --preflight ../validation-3/receipt.json \
  --report data/results/main-0.2/final-analysis.json
```

Read `data/results/main-0.2/status.json` for operational progress. It contains
worker PIDs, conditions, outcome counts, observed tokens, missing token telemetry
and cooldown deadlines; it contains no financial diagnoses or quality scores.
`events.jsonl` is the timestamped operational history. Results are shared with
the owner's results directory through a symlink inside the isolated checkout.
The original source working tree and Git history are not committed or reset.

To stop gracefully, create `data/results/main-0.2/STOP`, or send SIGTERM to the
supervisor. Wait for `status.json` to show `stopped` and no active workers.
To resume, remove the STOP file and run the same command with the same preflight.
`needs_review` requires inspecting the recorded failure first. A completed matrix
cannot be relaunched. Reanalysis uses a fresh report path:

```bash
PYTHONPATH="$PWD/src" PYTHON_DOTENV_DISABLED=1 uv run --no-sync python scripts/score_main.py \
  --output data/results/main-0.2/reanalysis.json
```

## Verification and limits

Development-only scripted-provider tests exercise checkpoint-before-first-call,
case-boundary stopping, overload and quota stops, linked retries and spend,
three-resume exhaustion, failed-case retention, missing trace data, crash refusal,
fixed worker queues, global cooldowns, inherited locking, immutable seals, and
the final-label gate. No final model answer informs these tests.

Provider catalog availability is checked without inference before launch.
Hosted model tags remain mutable; neither that check nor reproducible reporting
establishes identical future model behavior. The projected 15.45–18.77 execution
hours exclude provider cooldowns and outages. The study remains synthetic
constraint/evidence reasoning, without financial suitability validation.

## Launch evidence

- Clean isolated commit: `4f9a40d25a475b7edc6988a4abb07190ce7ce312`.
- Source digest: `10f16b33d6ab286dad94bb04f0130cff336a28b31a55bdc961b38b9a6ac28ef8`.
- Renewed preflight: **365 tests passed**, Ruff and all 11 actual dry-run manifests
  passed; `data/results/main-0.2-preflight/validation-3/receipt.json` records hashes.
- `data/results/main-0.2-preflight/checkout-3.json` identifies the clean copy and
  previous snapshot. The original repository HEAD remains unchanged.
- `data/results/main-0.2/launch.json` records the command, timestamp, preflight
  digest and launch process. Credentials were supplied only through the environment.
- `status.json`, `events.jsonl` and `supervisor.log` record operational execution.
  `completion.json` and `final-analysis.json` will exist only after their respective
  gates pass. Their absence during the run is expected.

## Recovery controller and replay

`data/results/main-0.2/recovery-2026-09-27/` archives the adapter, its eight
regressions, passing 373-test/Ruff logs, audited hashes for all six saved blocks,
and the validated recovery record. It declares only the inert legacy
`debate_min_rounds` difference; all actual v2 execution checks remain strict.
Workers still run the original clean source and passing `validation-3` receipt.
Do not edit that checkout or old artifacts to reconcile their metadata.

The updated `data/results/main-0.2/retomar.sh` launches the archived controller in
the background and supports `--check` without launching inference. After a safe
pause, use that helper instead of the original unadapted controller. The adapter
can reproduce the final report only after closure, from the frozen source cwd:

```bash
PYTHONPATH="$PWD/src" PYTHON_DOTENV_DISABLED=1 uv run --no-sync python \
  data/results/main-0.2/recovery-2026-09-27/adapter.py \
  --preflight ../validation-3/receipt.json \
  --record data/results/main-0.2/recovery-2026-09-27/record.json \
  --score-only --report data/results/main-0.2/reanalysis.json
```

The original unadapted scorer will reject the documented metadata difference;
that rejection is intentional. No intermediate financial-quality report is read.
