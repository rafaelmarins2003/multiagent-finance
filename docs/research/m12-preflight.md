# M12 preflight

Passed 2026-09-26 after the preserved first attempt on 2026-09-25.
This record concerns offline readiness, not execution or financial validation.
The protocol is privately frozen; it is not a public preregistration.

## Frozen analysis implementation

`src/mafin/analysis/inference.py` implements the 12 secondary contrasts in
[analysis-plan.md §9](analysis-plan.md#9-freeze-clarification--2026-09-22), with
portfolio-level sign swaps, repetition averaging, case weighting, exact
enumeration or seeded Monte Carlo and Holm correction. Unadjusted confidence
intervals remain descriptive. The primary endpoint retains the existing paired
portfolio bootstrap. Tests cover unequal cluster sizes, repetitions, exact and
Monte Carlo results, citation sensitivity, p-value adjustment and missing coverage.

`conditions.py` separates model, presentation and sample count before collecting
linked executions. It rejects inconsistent condition settings, conflicting run
copies and cross-condition resume chains. `main.py` assembles the frozen report,
including failures and all linked expenditure, the shared B1/k=1 budget point,
counterfactuals, repetition stability and predeclared sensitivities. Its complete
report is tested on development fixtures. These tests do not evaluate final
model outputs.

## Frozen execution validation

`src/mafin/research/main_plan.py` verifies the immutable execution-plan digest,
input checksums, 11 condition identities, actual model routes and role settings,
versions, all case IDs, repetitions and schedule hashes. Ambient inference
settings are overridden by the frozen settings.

`scripts/preflight_main.py` requires a clean isolated checkout and imports from
that checkout. It runs the offline suite, Ruff and whitespace checks, then checks
all 11 actual `run_baselines.py --dry-run` manifests. It writes logs, manifests,
a credential-free source archive and a receipt only after every check passes.
No LLM is invoked. A receipt describes 5,016 planned outcomes; it is not evidence
that any outcome has run.

## Preserved first failure and metadata correction

The first isolated source commit was
`e8a2780b99da306fa7c600e0a28d82fa2bd1d1f9`, with source digest
`80909ea8f49bd685df0f0e543af468f791c3168f6d9476bc3196c9cd9e05da34`.
Its 344 tests, Ruff and whitespace checks passed. The first three manifests passed;
B2 was rejected because its manifest reported temperature 0.4 instead of the
frozen 0.2. No passing receipt was produced. Logs and plans remain in
`data/results/main-0.2-preflight/validation-1/`.

The read-only audit is
`data/results/main-0.2-preflight/pilot-temperature-audit.json`. It records hashes
for both original pilot JSON blocks and SQLite databases, as well as every
recorded attempt's effective client settings. All 162 B2 attempts and all 261
B3s attempts used 0.2; the saved manifests incorrectly reported 0.4. The audit
does not establish server-internal settings. Raw pilot artifacts remain unchanged.

The [dated protocol amendment](protocol.md#m12-temperature-metadata-correction--2026-09-26)
discloses this error. The fix changes new manifest metadata only, with tests for
legacy/v2 reporting and actual v2 B1/B2/B3s settings. The new preflight also saves
rejected manifest output before validating it, preserving future discrepancies.

## Passing validation

The corrected isolated source commit is
`b024d448c4f240b9a42f665e4e1857efb72ac816`; its source digest is
`4a01a04a5bc046139e6342aa332543503edbe2850496aa9bf8c333d6cfc983ef`.
`data/results/main-0.2-preflight/checkout-2.json` records the copied-file hashes
and previous snapshot. The original repository HEAD remains
`be03b3a152ce6095bed1b3d0b2c27f9bd3c36ebd`.

The passing receipt is
`data/results/main-0.2-preflight/validation-2/receipt.json`. Its artifacts record:

- **349 tests passed** (one upstream deprecation warning), Ruff passed, and no
  whitespace errors.
- All **11 manifests passed**, each with **456 scheduled outcomes**, totaling
  **5,016**. These are dry-run plans, not completed model runs.
- The source stayed unchanged throughout validation. The logs, manifest files
  and source archive match their receipt checksums.
- Both the execution matrix and statistical analysis plan match the M11 freeze
  byte for byte. Among files present in the M11 source archive, only
  `src/mafin/tracing/manifest.py` changed, for the disclosed metadata correction.
  Five new files implement preflight, condition grouping and frozen analysis.

The successful command, run inside the isolated source checkout, was:

```bash
PYTHONPATH="$PWD/src" PYTHON_DOTENV_DISABLED=1 uv run --no-sync python scripts/preflight_main.py --output ../validation-2
```

Use a fresh output directory when repeating preflight; existing evidence is never
overwritten. The receipt covers this source snapshot. Future execution tooling
must pass renewed validation before live inference.

## Execution boundary

At this preflight's completion, M12 remained incomplete and final inference had
not started. Live execution still required a supervisor enforcing the frozen
worker queues, provider stops and bounded linked resumes, with a completion audit
keeping labels and quality reports closed during execution. The final-reference
loader and command-line report entry point also required that audit. The follow-up
below records their implementation and launch. The general-purpose scorer still
refuses the final split.

All source commits for preflight are local to
`data/results/main-0.2-preflight/source/`. The owner's original working tree and
Git history are preserved. Dependency installation is shared through a `.venv`
symlink; `PYTHONPATH` selects the isolated source and dotenv loading is disabled.

### Follow-up — 2026-09-26

The remaining supervisor and completion/report gates described above are now
implemented in the [M12 execution record](main-execution.md). The prior passing
receipt remains evidence for its original snapshot. A third preflight validates
the expanded execution source before launch; its receipt and logs are retained
separately in `data/results/main-0.2-preflight/validation-3/`. This renewed preflight
passed 365 tests, Ruff and all 11 manifests. Final execution then started at
17:34 UTC (14:34 Brasília); its operational state and launch evidence are linked
from the execution record. No interim quality analysis is permitted.
