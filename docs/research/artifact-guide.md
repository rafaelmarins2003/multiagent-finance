# Reproduce the main equity-constraint study

Artifact `main-0.2-artifact.3`, prepared September 30 and
[publicly released October 4, 2026](https://github.com/rafaelmarins2003/multiagent-finance/releases/tag/main-0.2-artifact.3).
Download the attached archive, checksum and replay receipt from that release.
The packaging-time version of this guide ships as the artifact's `README.md`;
its historical local-candidate status is superseded by the public release record.
The archive's bytes remain unchanged. It contains no model weights and needs no
Ollama account to reanalyze the saved experiment.

## What this reproduces

The completed matrix contains 5,016 planned items: 4,970 operational successes,
six execution errors and 40 unexecuted items. All remain in the denominator.
The primary B3h-minus-B1 effect is +4.17 percentage points, with 95% interval
[-0.66, +9.43]; without the citation gate it is -0.66 points [-4.39, +3.73].
The artifact reproduces the frozen report, descriptive diagnostics and paper
tables from retained inputs and model outputs. It does not regenerate hosted model
responses, validate financial suitability, or imply independent replication.

## Contents and provenance

- `study/src/`, `study/scripts/`, `study/pyproject.toml`, `study/uv.lock`: exact frozen
  inference/analysis source from the preflight archive. Source digest:
  `10f16b33d6ab286dad94bb04f0130cff336a28b31a55bdc961b38b9a6ac28ef8`.
- `study/data/public/`: synthetic benchmark inputs, labels, index and manifests.
  Release 0.2 is the final experiment; 0.1 is included for historical software tests.
- `study/data/results/main-0.2/`: all original/resumed JSON blocks and SQLite
  traces, selected input copies, seals, completion and operational records. Every
  one of the 93 originally sealed data files keeps its original bytes. The 31
  SQLite WAL and shared-memory companion pairs are separately inventoried here;
  21 WAL files still contain committed data and are needed for portable replay.
- `study/data/results/main-0.2-preflight/validation-3/`: passing preflight receipt,
  source archive, test/lint evidence and all eleven dry-run manifests.
- `study/data/results/main-0.2/recovery-2026-09-27/`: original controller adapter
  and its validation record for the unused legacy metadata difference.
- `study/docs/research/`: protocol, amendments, reference conventions, analysis
  plan, study review and related research documentation. Historical repository
  links may point outside this deliberately bounded artifact.
- `reproduction/`: separate portability tools plus the reviewed descriptive
  exporter and table generator. These do not replace the frozen source.
- `expected/`: archived diagnostics and generated tables used as equality checks.
  Scoring is recomputed from raw records; these expected values are not its inputs.
- `artifact.json`: file sizes, SHA-256 inventory, exclusions and an explicit mapping
  from historical paths to packaged files. No undeclared host-path fallback exists.

The original report SHA-256 is
`82e65e2b842ec6c2bb46a76ebaf609303c517c1198f292709de337f834e92b2b`.
All original absolute paths remain in historical metadata to preserve checksums.
They are never opened by the portable replay. Only the preflight's I/O addresses
and two trace-file addresses are relocated in temporary memory; all frozen audit,
parent-chain, scoring, bootstrap and multiplicity checks remain active.
The original execution seals hashed the main SQLite files but did not hash their
WAL companions. This package adds companion-file checksums and checks every copied
database's committed-result count before archiving. The limitation of the earlier
seals is recorded rather than silently changing those original artifacts.

## Setup and offline reanalysis

Use `uv` and Python 3.13 for the tested environment. Other supported Python
versions have not been established to reproduce the exact bytes. Allow roughly
3 GB for extracted evidence, plus dependencies and temporary output. Setup may
download pinned dependencies; the **reanalysis itself is offline**. No `.env`,
existing project environment, development cache or API key is needed.

From the directory holding the downloaded archive and its adjacent checksum:

```bash
sha256sum -c main-0.2-artifact.3.tar.gz.sha256
tar -xzf main-0.2-artifact.3.tar.gz
cd main-0.2-artifact.3
uv sync --project study --frozen --python 3.13
uv run --project study --no-sync python reproduce.py \
  --artifact . --output reproduced
```

The replay refuses an existing output directory. For another attempt, choose a
new name. It verifies the complete packaged inventory and audited execution,
recomputes all conditions and twelve secondary tests, then requires byte equality
for the final report, descriptive review, four generated assets and their provenance
manifest. The
scoring process blocks network operations. It never starts an inference worker.
Expect several minutes on a workstation; the bootstrap and permutation tests
comprise most CPU time. `reproduced/reproduction.json` records the actual runtime,
input manifest digest, output digests and equality results.

To audit files, schedules and traces without running statistics:

```bash
uv run --project study --no-sync python reproduce.py \
  --artifact . --output verified-only --verify-only
```

Outputs are `final-analysis.json`, `diagnostics.json`, `conditions.csv`,
`results.md`, `results-table.tex`, `values.tex`, `provenance.json` and
`reproduction.json`. The
manuscript's `generated/` directory consumes the CSV/LaTeX/numerical files. The
third-party IEEE template and manuscript are excluded from this evidence archive.

## Distinct procedure for new inference

A fresh hosted inference run is a new experiment with mutable model tags and
provider availability. It requires credentials, quota, network access and separate
output directories. It cannot guarantee the same responses, tokens or statistics.
Never reopen or overwrite `study/data/results/main-0.2/` or use the old recovery
helper on the completed matrix.

The frozen launch matrix is `study/docs/research/main-execution-plan.json`; it
records all eleven conditions, schedule seeds, model tags and execution limits.
To inspect an individual new run without model calls, from `study/`:

```bash
uv run python scripts/run_baselines.py \
  --workload data/public/equity-constraint-benchmark/0.2/workload-final.json \
  --case-index data/public/equity-constraint-benchmark/0.2/index.json \
  --baselines b1 --single-model deepseek-v4.1-flash --presentation notes \
  --self-consistency-samples 1 --repetitions 3 --allow-final-split --dry-run
```

This inspects a plan only, and does not assert that ambient settings match the
frozen matrix. Before launching a new study, create a separate checkout and dated
protocol, resolve every setting against the retained plan, set fresh output/trace
paths and record new provenance. The original study used reasoning, temperature
0.2, a 16,384-token per-attempt output cap, 600-s timeout, at most two attempts per
call, one concurrent call per block and three concurrent blocks. Preserve every
attempt and failure. No extra inference is part of M13.

## Scope, omissions and licenses

The copied source and reproduction software are Apache-2.0. Synthetic inputs,
reference labels, research documentation and project-owned experimental evidence
are CC BY 4.0 under the owner's open-release decision; see `LICENSE`,
`LICENSE-DATA` and `LICENSING.md`. No provider weights or third-party financial
portfolios are redistributed. Installed dependencies retain their own licenses.
Ollama's [service terms, section 7](https://ollama.com/terms), checked September 30,
state that it claims no ownership over users' inputs or outputs. That statement
is not a license for third-party works or weights.

Excluded: credentials, `.env`, environments/caches, broker portfolio examples,
model weights, manuscript/templates, raw development/pilot inference and
unsealed launcher output. Pilot summaries and the frozen decisions are documented;
this release reproduces the final study, not every development experiment.
Known credential values are scanned before packaging without recording their
contents. Historical local path names, model tags and timing metadata are retained
for provenance. The package has no real investor records or live market/news data.

Important scientific limits travel with the artifact: the reference is independent
of evaluated model answers but author-defined; funding-observation semantics are
ambiguous; citation conventions affect the main point estimate; no corrected-record
experiment exists; conflict-family exclusion retains the whole-record summary gate;
and GLM B3h's quota omissions limit model-comparison claims. Unknown usage on
17 attempts remains unknown. See `study/docs/research/main-review.md`.
