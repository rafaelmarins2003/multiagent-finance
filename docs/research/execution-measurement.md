# M07 — Execution identities, measurement and comparability

Date: 2026-09-13. Status: implemented, tested offline with mocked providers and
checked in one short live block (below). No provider benchmark or model-quality
experiment was run. This repairs M01-D05, D06, D07 and D09 for new runs. It applies
to both the v1 arms and the v2 B1 path.

## Identities

| Identity | Meaning |
|---|---|
| `case_id` | Input case; benchmark identities (`portfolio_id`, `intervention`, `base_case_id`, `split`) can be attached from `index.json` with `--case-index`. They are stored in `case_metadata`, never in the prompt |
| `baseline` | Method (`b1`, `b2`, ...) |
| `presentation` | Evidence presentation of a v2 block: `structured` or `notes` (absent for v1). An analysis arm is `baseline@presentation` when a presentation exists, for example `b1@notes` |
| `repetition_index` | A **planned** repetition of the same case and arm under one configuration |
| `plan_item_id` | Hash of (case, baseline, repetition), plus the presentation when one exists; one plan item is one unit of the experiment |
| `run_id` | One full execution attempt of a plan item, assigned in the manifest schedule before execution |
| `rerun_of` | The failed or unexecuted run that a **rerun** replaces as the plan item's outcome; a rerun is never a new repetition |
| `invocation_id` | One logical LLM call by one agent |
| `attempt_id`, `attempt_index` | Each provider attempt within an invocation, including parse retries and failures |
| `sample_index`, `node_id` | B2 sample and graph node that made the attempt |

The loader groups runs into plan items. A plan item's runs must form one
`rerun_of` chain, and the last run is its outcome. Two unlinked runs of the same plan
item are rejected rather than resolved. Only a declared `pre_manifest` legacy
exploration may infer such a chain; the inferred replacement is recorded.
Scheduled runs absent from a results file become `not_run` items.

## Execution blocks, retries and reruns

One `run_baselines.py` invocation is one experimental block with a fixed configuration.

1. The manifest (`mafin-run-manifest/2`) records the full schedule before any run.
   Results are rewritten after every run.
2. **Attempts.** Structured calls get `STRUCTURED_OUTPUT_MAX_RETRIES` attempts in
   total, including the first (a native-schema attempt when configured). Parsing
   failures retry immediately. Timeouts and other transient provider errors retry
   after capped exponential backoff without jitter; the measured sleep is recorded.
3. **Overload.** A provider overload (HTTP 429/503 or an "overload" message) is not
   retried. It ends the block: `block_status = "stopped_overload"`, a deviation lists
   the unexecuted runs, and the script exits with code 3. Continue under a new manifest.
4. **Reruns.** `--rerun-failed previous.json` schedules one rerun for every failed or
   unexecuted run, linked by `rerun_of`, under a new manifest with `rerun_source`.
   The workload file and the presentation must be identical.
5. **Interruptions.** Ctrl+C writes partial results with `block_status = "interrupted"`.

Prompt change: the retry rewrite kept the original structured-output wording but
removed "limite a no máximo 5 itens por campo". That cap contradicted the v2
requirement to return every planned check. It changes v1 prompts too, so new v1
runs are not comparable with legacy runs; the source snapshot records the change.

## Order and seeds

| Seed or policy | Effect | Validation |
|---|---|---|
| `--ordering fixed` | Repetition, then case, then arm in the given order | Seed rejected |
| `--ordering counterbalanced` | Arm order rotates across (repetition, case) blocks | Seed rejected |
| `--ordering randomized --ordering-seed S` | All runs shuffled deterministically | Seed required |
| `--sample-cases N --case-selection-seed S` | Seeded sample of selected cases, kept in input order | A seed without a sample is rejected |
| `--sample-portfolios N --case-selection-seed S` | Seeded sample of whole portfolios, with every case of each; needs `--case-index` | Rejected without the index, with `--sample-cases`, or without a seed |
| `--exclude-case-ids ID ...` | Removes cases before sampling, for example cases already inspected; recorded in the manifest notes as `excluded_case_ids` | An ID absent from the selected input is rejected |
| `workload_generation_seed` | Read from the workload or its adjacent benchmark manifest | Recorded, not re-applied |
| `inference_seed_policy` | No provider seed is requested; hosted determinism is not claimed | Recorded |

Sampling by portfolio is what the analysis assumes: a portfolio's cases are variants
of one scenario, so sampling cases would split counterfactual pairs across blocks and
break the unit the cluster bootstrap resamples. Both counts are recorded in the
manifest notes (`sample_cases`, `sample_portfolios`).

## Configuration and comparability

`compare_manifests` classifies every manifest field as breaking or benign, and a test
enforces that classification. An unlisted difference breaks comparability.
Missing fields are unknown, not equal: legacy plans are incomplete. Routes and
per-role settings are compared **per arm**, so blocks running different arms remain
comparable while a model change for the same arm does not.

- **Breaking.** Concurrency, retry and backoff settings, timeout, output cap,
  temperature, reasoning, provider host, workload hash, schema/policy versions,
  diagnosis prompt and evidence-notes versions,
  routes, per-role settings, source snapshot, runtime package versions,
  verifier/rule/execution/manifest versions, retry/tool policies, execution mode,
  ordering policy, inference-seed policy and workload generation seed.
- **Benign.** Timestamps, IDs, case lists, repetitions, schedule, presentation
  (it is part of the arm identity, so blocks with different presentations are
  compared as different arms rather than flagged), ordering and
  case-selection seeds, output paths, block status, deviations, notes, git commit and
  dirty flag.
- **Actual settings.** The loader compares each attempt's `effective_settings`
  (model, temperature, output cap, reasoning, seed, timeout) with the manifest's
  role settings. An undeclared role or setting aborts analysis.
- **Declared variations.** An experiment specification can list
  `[declared_variations] field = "reason"`. The reason travels into provenance and
  annotates an intended intervention; it does not prove the intervention is isolated.
  A blanket `allow_envelope_mismatch` is reserved for `pre_manifest` data.
- **Code identity.** `source_snapshot` hashes `src/**/*.py`, `scripts/*.py`,
  `scripts/*.sh`, `pyproject.toml` and `uv.lock`. A dirty tree also writes a
  credential-free `*.source.zip`, which must match those hashes.
  `--require-clean-tree` aborts on a dirty tree; use it for frozen final runs.
  Model names are mutable provider tags; execution dates are recorded per attempt.

## Timing definitions

| Field | Definition |
|---|---|
| `end_to_end_seconds` (run) | Wall time of `run_baseline`, including retries, backoff, graph scheduling and verification |
| `sdk_invoke_seconds` (attempt) | Time inside the client call; includes unobservable provider queueing |
| `admission_queue_seconds` (attempt) | Wait for the run's concurrency gate before calling the provider |
| `parse_seconds` (attempt) | Local JSON parsing and validation; unknown (`null`) for native-schema attempts |
| `backoff_seconds` (attempt) | Measured sleep before the attempt |
| `retry_sdk_seconds_sum` | Client time of attempts after the first |
| `node_seconds_sum` | Sum of graph/agent node durations; **not** wall time under concurrency |
| `postprocessing_seconds` | M06 verification after inference |
| `provider_queue_seconds`, `scheduler_queue_seconds` | Unknown (`null`); not exposed |

New results no longer carry `total_node_latency_seconds`, which previously meant wall
time for B1/B2 and a node sum for graphs. Legacy latency is read only from
`baseline_results.elapsed_seconds`, never from node sums.

## Tokens and cost

Usage is summed over **every** attempt, including failed attempts and reruns.
An attempt without both token counts makes the arm total unknown (`null`); the
observed sum remains available as `tokens_observed_total` and
`cost_usd_observed_lower_bound`. `cost_usd_total` is a counterfactual estimate from
the declared tariff table; `billed_cost_usd` stays `null` because billing is not
exposed. A successful attempt without tokens aborts analysis unless explicitly allowed.

## Operational metrics

| Metric | Denominator and rule |
|---|---|
| `planned_items` | Plan items of the arm, including failures and `not_run` |
| `completed_items` / `failed_items` / `not_run_items` | Status of each plan item's final run |
| `reruns`, `runs_executed` | Extra runs in rerun chains; all executed runs |
| `calls_total`, `calls_ok`, `failed_attempts` | All provider attempts |
| `tokens_per_planned_item`, `cost_usd_per_planned_item` | Totals over all attempts ÷ planned items; `null` if any attempt lacks usage |
| `latency_mean/p50/p95_seconds` | End-to-end time of completed items' final runs; unmeasured runs are excluded and counted in `latency_unmeasured` |
| `conclusive_rate` (v1 descriptive) | Completed outputs with a classification in complete cases; missing classifications are `missing_outputs`, never conclusive |

v2 quality scoring is M08. Use `load_experiment(..., operational_only=True)` for v2
execution accounting.

## Verification and limits

Offline tests cover:

- Parse retries and overload stops.
- Ordering and sampling seeds, rerun schedules, manifest field classification and
  per-arm comparison.
- Source archives and actual-setting checks.
- Repetitions, rerun chains and unlinked duplicates.
- `not_run` accounting and conflicting copies.
- Legacy `pre_manifest` loading and golden token/cost/latency totals.
- A parallel B3-H graph writing every attempt and node to the run ledger.

A small offline integration block runs `run_baselines.py` over two pilot cases × two
counterbalanced repetitions, with a mocked provider answering through the M06 rules.
It produces a complete manifest, a source archive, selected inputs and SQLite traces.
The loader recovers known totals: 4 items, 4 attempts, 120 tokens per item.

A second block is stopped by an injected overload and completed with
`--rerun-failed`; the two manifests remain comparable.

Limits:

- No live provider run has verified real usage metadata, error messages or queueing.
  Overload detection relies on error text.
- The concurrency gate is per run, not global across processes.
- Hosted model tags may change between dates.
- The source snapshot excludes configuration, tariffs and documentation, which do not
  change execution.
- B2 remains v1-only and uses `SELF_CONSISTENCY_TEMPERATURE` (M01-D04, M09).

## Live integration block (2026-09-13)

With the owner's approval, one block ran against the configured provider.

- **Configuration:** Ollama Cloud `deepseek-v4-pro`; manual structured output with
  2 attempts; temperature 0.2; output cap 2048 tokens; timeout 240 s; concurrency 3.
- **Code and manifest:** clean tree at commit `3987166`, so no source archive;
  manifest `012cb3b85f8e4139`. That commit was later removed from the branch at the
  owner's request (the owner makes the commits) and survives only in the local
  reflog. The manifest's `source_snapshot` file hashes are the durable code identity.
- **Plan:** B1 on two pilot cases, `c-31914323dd` and its `policy_limit` variant
  `c-2ee2259911` (portfolio `p-872d47ca`), × two repetitions, fixed order.
- **Artifacts:** `data/results/m07_live_block_20260913T224144Z.json` and its SQLite
  trace are local and gitignored, because they contain full prompts and responses.

| Check | Observed |
|---|---|
| Block and manifest | `completed`, no deviations; loader reports a complete configuration; `compare_runs.py` matches the results and SQLite manifests |
| Plan items / attempts | 4 completed / 4 attempts, no retries, errors, backoff or overload |
| Usage telemetry | Present in every attempt: 4,606 input and 606–715 output tokens; SQLite and inline copies agree |
| Response metadata | `model`, `model_name`, `model_provider`, `created_at`, `done_reason`, `total_duration`, `prompt_eval_count`, `eval_count`; `load_duration` and `eval_duration` are null. No model digest or revision is exposed, so the tag and dates are the only model identity |
| Timing | End-to-end 3.0–3.5 s (mean 3.2 s); client time ≈ end-to-end; parse and verification ≈ 1 ms; admission queue ≈ 0 |
| Accounting | 21,021 tokens; counterfactual cost US$0.0411 from `config/tariffs.toml`; billed cost unknown; no unmeasured latency |

Contract observations, **not** a quality evaluation (four outputs, one portfolio):

- One of four outputs was structurally invalid: checks linked observation IDs that
  the output never defined. The two repetitions of the base case differed in
  validity, so run-to-run variation at temperature 0.2 is visible.
- Every output failed M06 verification with `incomplete_check_support`. The model
  cited the weight and policy records but omitted the scope declaration, which the
  written support convention requires; the prompt does not state that requirement.
  This is the citation-gate sensitivity foreseen by the
  [scope decision](scope-decision.md). M08/M09 must decide on development cases,
  not these pilot cases, whether all arms receive the support convention or the
  endpoint reports the gate separately. **Decided 2026-09-13
  ([OD-02](decision-log.md#od-02--share-the-citation-support-convention-with-every-arm)):**
  all arms receive the convention, and the with/without-gate sensitivity analysis stays.

Integrity note: these two pilot cases, and model outputs on them, were inspected for
telemetry and contract behavior. M11 must disclose that exposure. Prompt or rubric
changes must not be tuned on them.

Still unverified live: overload, timeout and parse-retry error texts (none occurred),
graph and B2 arms, and concurrency above one call per run.
