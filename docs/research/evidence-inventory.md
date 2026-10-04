# Implementation and evidence inventory — M01

Audited: 2026-09-10. Source baseline: Git commit
`be03b3a152ce6095bed1b3d0b2c27f9bd3c36ebd`, with the existing, uncommitted README,
diagnosis proposal, illustrative cases and roadmap preserved. M01 changes status
documentation and descriptive tool output; it does not change the diagnosis,
experiment-selection or metric-calculation algorithms.

The repository contains reusable software and saved exploratory summaries. It
does **not** currently provide reproducible historical financial-quality results.
The static 43-portfolio corpus is available, and the identities of the 20 enriched
cases are recoverable. Their enriched inputs, individual outputs and traces are
missing. This corrects the earlier, overly broad statement that the historical
case artifacts were absent.

Read alongside the [constitution and roadmap](../../TODO.md),
[open defects](open-defects.md), [artifact manifest](artifact-manifest.json), and
[manuscript status](../../article/README.md).

## How evidence is classified

These stages describe different accomplishments; a later stage is not inferred
from an earlier one. Multiple stages can apply to one component.

| Stage | Meaning in this inventory |
|---|---|
| Proposed | A design, claim or planned experiment exists. |
| Implemented | Executable code exists and was inspected; this does not establish live compatibility or correct financial behavior. |
| Executed, verified offline | M01 ran the stated local check without external data acquisition or LLM inference. |
| Executed, reported historically | A manuscript, summary or provenance file reports a run, but missing raw artifacts prevent independent verification. |
| Evaluated, software only | Tests or controlled software probes support a particular implementation property. |
| Evaluated, independent diagnosis quality | Requires an independent reference and measured outcomes. No inspected artifact establishes this stage. |

## Capability inventory

| Area and source | Status and evidence | What remains unestablished |
|---|---|---|
| [Holding, Portfolio, UserProfile](../../src/mafin/data/portfolio.py) | Implemented; all 43 corpus records pass the current portfolio/profile models. Portfolio weights have a 0.99–1.01 sum tolerance. | No explicit whole-portfolio/equity-sleeve scope, investor limits, capacity or evidence requirements. Validation is structural. |
| [Agent and final output schemas](../../src/mafin/schema.py) | Implemented: typed specialist reports, Bull/Bear arguments, debate state and `PortfolioDiagnosisOutput`. | Final classification combines risk, alignment and evidence insufficiency; free-text factors are not individual evidence-linked constraint checks. |
| [Diagnosis contract](diagnosis-contract.md), [12 illustrative cases](diagnosis-cases.json) | Proposed v2 semantics; completed design artifacts. | Not a v2 runtime, expert-adjudicated reference, held-out benchmark or measured profile experiment. |
| [Specialists and moderator](../../src/mafin/agents/) | Implemented: technical, sentiment, fundamental, macro, risk, Bull, Bear and moderator, with structured-output parsing. | No independent measurement of role accuracy, helpfulness of debate, or routing competence. |
| [Graph](../../src/mafin/graph/build.py), [debate](../../src/mafin/debate/) | Implemented and dry-run compiled; graph/routing tests pass. Optional rounds and lexical stopping exist. | Compiling the graph does not execute it. Lexical agreement is not correctness; the legacy one-round setting did not evaluate adaptive stopping. |
| [Current baselines](../../src/mafin/baselines/runner.py), [configuration](../../src/mafin/config.py) | Implemented: B1, B2, B3-H, B3-R, B4-H, B4-R. A two-case plan resolves all six without inference. | No retained evaluation of these six current arms as a controlled experiment. Old B3 is not interchangeable with new B3-H. |
| [Public-source corpus](../../examples/portfolios/portfolios.json), [sample input](../../examples/sample_portfolio.json) | Available, checksummed static inputs. The sample is a separate four-holding example. | Portfolio provenance is recorded, not externally reverified in M01. Profiles are author assignments, not observed investor constraints. |
| [Synthetic workload generator](../../src/mafin/data/workload.py) | Implemented; default recipe creates 10 portfolios under three profiles, separate from the public-source corpus. Loader tests pass. | Generating paired inputs does not establish profile sensitivity or independent reference labels. |
| [Snapshot schema/builder](../../src/mafin/data/snapshot_builder.py), [providers](../../src/mafin/data/providers/), [news policy](../../src/mafin/data/news_policy.py) | Implemented: prices/indicators, fundamentals, news and macro observations; sources, retrieval metadata and gaps are represented. | Historical snapshots unavailable; live endpoints not checked. `as_of_date` does not enforce historical availability in every provider. |
| [Input compaction](../../src/mafin/data/compact.py), baseline and agent prompts | Implemented, role-specific views. | A shared snapshot does not mean every arm or role sees identical information. Moderator inputs and single-agent prompts differ. |
| [Ollama client](../../src/mafin/llm/ollama.py) | Implemented: routing integration, manual/native structured-output paths, retries and usage capture. | M01 makes no live compatibility, quality, cost or latency claim. Model names are not immutable model weights. |
| [Tracing](../../src/mafin/tracing/store.py), [manifest](../../src/mafin/tracing/manifest.py) | Implemented; mocked tests cover persistence and selected manifest checks. Current traces can store prompt/system text, capped at 200,000 characters per field with truncation flags. | Missing historical traces cannot be reconstructed. Manifest fields and comparison checks are incomplete; saved prompt text may be truncated. |
| [Analysis loader](../../src/mafin/analysis/dataset.py), [metrics](../../src/mafin/analysis/metrics.py), [tariffs](../../config/tariffs.toml), [report generation](../../src/mafin/analysis/report.py) | Implemented and tested on synthetic software fixtures. Consensus is withdrawn from the current metric calculator. | Repetitions, failed outputs, latency and cost accounting still have defects. Passing fixture tests does not reproduce the historical study. |
| [Mention grounding](../../src/mafin/analysis/grounding.py) | Implemented heuristic with tests. M01 probes demonstrate acceptance of a wrong-entity and wrong-sign numeric claim. | No semantic factual verification or validated bound on hallucination rate. Current documentation now states this limitation. |
| Two [manuscript variants](../../article/README.md), tables, figures and references | Available historical drafts and summaries; independent source hashes preserved in the manifest. | No definitive submitted PDF identified, no single manuscript-wide numeric source, no independent quality evaluation or complete claim audit. |

### Executable entry points

All eleven current scripts were inspected. None was used to acquire new financial
data or run an LLM during M01.

| Script | Current role and execution evidence |
|---|---|
| `scripts/smoke.py` | Graph integration entry point; `--dry-run --route-preset b4r` passed without inference. |
| `scripts/benchmark_models.py` | Structured-output compatibility micro-benchmark; implemented, no retained benchmark results or new live run. |
| `scripts/generate_snapshot.py` | Acquires external evidence; not run. Re-fetching today would create a new input, not recover an old snapshot. |
| `scripts/generate_workload.py` | Generates the separate synthetic workload recipe; no generated file is treated as evaluated ground truth. |
| `scripts/run_baselines.py` | Executes snapshots or workloads. Workload mode rebuilds external-data fields as empty; snapshot mode loads frozen evidence. Two-case/six-arm dry run passed. |
| `scripts/compare_runs.py` | Compares a subset of manifest fields. Messages now qualify this result; implementation gaps remain in M07. |
| `scripts/reproduce_paper.py` | Generates declared outputs from supplied files. Legacy invocation was checked and fails with exit 1 because results are absent. |
| `scripts/check_grounding.py` | Offline heuristic matching given results, traces and snapshots. Required historical inputs are absent; quality claims in its description were corrected. |
| `scripts/generate_article_analysis.py` | Historical, still executable analysis with embedded input patterns/prices and consensus. Can overwrite old aggregates; retained for inspection. |
| `scripts/run_enriched_subset.sh` | Current collection/execution recipe uses corpus offsets, default one-year prices, two news items and six arms. It is not an exact recipe for the old five-arm execution; pipeline failure propagation is defective. |
| `scripts/run_overnight_remaining.sh` | Sequential batch launcher, currently defaulting to concurrency 3 and one debate round. Comments about past completion are historical reports, not recovered run evidence. |

## Available inputs and historical subset membership

The corpus file records collection on **2026-05-10**, source URL/title/publisher,
composition date, broker, ticker corrections, weight attribution and inferred
profile. M01 checked its contents and schema compatibility; it did not verify
those sources, ticker corrections or redistribution rights externally. Recorded
composition dates are not evidence-retrieval cutoffs or model execution dates.

| Static property | Full corpus | IDs retained in saved enriched provenance |
|---|---:|---:|
| Portfolios | 43 | 20 |
| Distinct tickers | 88 | 68 |
| Conservative / moderate / aggressive profile | 8 / 22 / 13 | 3 / 10 / 7 |
| Short / medium / long horizon | 1 / 10 / 32 | 0 / 5 / 15 |
| Source-attributed / assumed equal weights | 16 / 27 | 8 / 12 |
| Holdings per portfolio | 5–15 | 5–15 |
| Recorded composition date range | 2024-09-01 to 2026-05-01 | 2024-09-01 to 2026-05-01 |
| Source URLs present | 43 | 20 |

Broker counts for the 43 cases: BB 10, XP 9, Ágora 8, BTG 6, Itaú 4, Terra 3,
Planner 1, Safra 1 and Santander 1. For the retained 20: Ágora 8, XP 5, BTG 4
and BB 3. Full names and all 20 case IDs are in the artifact manifest.

Profiles are synthetically inferred from the portfolio's stated nature by the
authors. A dividend or small-cap portfolio being assigned a profile is not
independent evidence of its suitability. Twenty-seven equal-weight assumptions
also mean this corpus is not simply an unchanged copy of published portfolios.
Repeated brokers, tickers and composition histories matter for future split design.

All 20 saved case IDs join uniquely to the 43 current records. They are **not**
simply the first 20 corpus entries. This recovers static membership, not the
selection rationale, the exact historical input hashes or proof that every arm
received identical enriched evidence. No automatic reconstruction is presented as
an original snapshot.

## Recoverable artifacts and the limits of recovery

[artifact-manifest.json](artifact-manifest.json) records SHA-256 checksums over
the raw bytes of **37 available baseline artifacts**, anchored to the Git commit
above. This is a file checksum, distinct from the application's `stable_hash` or
`workload_hash`. For manuscripts and the legacy config, the hash refers to the
original Git version before M01's status annotations; unchanged datasets,
aggregates, tables, figures and provenance also match their current file bytes.

The search covered this working tree, including ignored data directories, and
reachable local Git history/refs. It did not cover other machines, backups,
remote artifact stores or unreachable Git objects. The only tracked historical
data/input paths found in reachable history were the two `examples/` JSON files
and the two `data/results/article_comparison_metrics.*` aggregate files.

| Artifact group | Recovery status and evidential value |
|---|---|
| 43-case corpus and four-holding sample | Available in place; no duplicate dataset added. Supports inspection of recorded composition/profile metadata. |
| Old aggregate CSV/JSON, embedded tables and two old proxy figures | Available and preserved. Supports inspection of reported summaries, not their reconstruction or correctness. |
| Later `tables/legacy_enriched/` and `figures/legacy_enriched/` outputs | Available and preserved, including CSV/TeX, figure PDFs and provenance. Reports generation on 2026-08-12 from commit `9c1784e…`, with a dirty working tree. That commit alone cannot reconstruct the uncommitted generating code. |
| 21 individual-result filenames named by provenance | All absent. Exact paths retained in the artifact manifest. |
| 22 SQLite-trace filenames named by provenance | All absent. Exact paths retained in the manifest. One named BB May trace has no corresponding case among the retained 20; its disposition cannot be established from the available summaries. |
| Enriched snapshots / exact per-role historical prompts | Unavailable. Saved provenance does not enumerate exact snapshot paths; old prompt hashes do not recover prompt text. |
| Structural run over 43 × 5 = 215 diagnoses | Reported in the manuscripts. No raw run artifacts recovered; the 43 input records do not verify 215 completed outputs. |
| Independent labels, human annotations, profile-counterfactual results, repetitions | No corresponding executed evaluation artifacts found. The 12 design examples are a different kind of artifact. |

No unavailable data was fabricated, re-fetched or committed. Preserve any later
recovered originals outside Git until permissions, sensitive content and release
policy are established; add provenance and checksums for permitted releases.
Missing old runs do not block designing a new, independently named study.

### Historical execution qualifications

The preserved config and provenance describe five old arms, 20 retained cases and
100 retained run IDs. They record concurrency values **1 and 3**, allow the
envelope mismatch explicitly, and describe one Bull/Bear round. The statement
about 11 cases at concurrency 3 and 10 at concurrency 1 is retained as a legacy
report; it must not be silently equated to the 20 retained cases or rewritten as
two independently verified, equal-sized groups. There are 21 result files and
22 trace filenames, not 20 identical execution records.

The provenance records one superseded B4-H error on `xp-top-acoes-2025-11`, with
a later successful run kept. Its discarded and kept IDs are in the manifest.
This is evidence of the analysis selection rule, not proof that all attempts,
their costs or provider conditions were retained in the reported estimates.

Successful-call model counts recorded in the old aggregate JSON are:

| Historical arm | Recorded models and successful calls |
|---|---|
| B1 | `deepseek-v4-pro`: 20 |
| B2 | `deepseek-v4-pro`: 100 |
| B3 | `deepseek-v4-pro`: 80; `nemotron-3-super`: 40 |
| B4-H | `deepseek-v4-pro`: 160 |
| B4-R | `deepseek-v4-pro`: 80; `nemotron-3-super`: 40; `minimax-m2.7`: 40 |

These summaries show heterogeneous B3 versus homogeneous B4-H; they do not
establish complete per-role routes, exact prompts, temperatures, model revisions
or failed-attempt model counts. Today's routes must not be retroactively assigned
to the old runs. Current shell-script defaults for price windows, news counts,
timeouts and retries are recipes, not proof of historical per-case settings.

### Numerical generations that must not be merged

There are at least two saved analysis generations, plus manually embedded
manuscript values. For example:

| B3 statistic | Primary manuscript results table | Saved generated analysis |
|---|---:|---:|
| Mean latency (s) | 212.7 | 263.4 |
| P50 latency (s) | 209.0 | 246.1 |
| P95 latency (s) | 367.2 | 369.6 |
| Tokens per case | 31,748 | 31,512 |

The old aggregate JSON also records B3 mean latency about 263.448 seconds and
31,511.8 tokens per case. It records USD 0.260662005 **total** priced cost over
20 cases, with 125,884 unpriced tokens. Its pricing convention differs from the
later generated table's **USD 0.0533 per case**, which includes a tariff for
Nemotron and different rates. These are different denominators and tariff
assumptions, not directly comparable estimates of a provider bill. M01 neither
chooses a preferred number nor overwrites a historical result.

The manuscript's B4-R median latency is slightly higher than B4-H's, while its
mean and P95 are lower. A general latency-improvement claim is therefore already
too broad even within that table; mixed concurrency and metric semantics further
limit the interpretation. The saved generated artifacts report different values.

The saved provenance incorrectly says independent synthetic and blind human
evaluation replaced consensus. It is preserved byte-for-byte as a historical
record; current generator descriptions have been corrected to say those
evaluations are proposed. The [article status note](../../article/legacy-status-note.tex)
qualifies the historical abstracts, body and tables pending M14.

## Verification performed for M01

Checks were offline unless stated otherwise; no external services or models were
invoked. Model-route plans can depend on local environment settings and are not
new experiment records.

| Check | Observed outcome and limit |
|---|---|
| `uv run pytest` before edits and after changes | 77 passed; one existing LangChain pending-deprecation warning. Software tests, not diagnostic evaluation. |
| `uv run ruff check .` | Passed. |
| `uv run python scripts/smoke.py --dry-run --route-preset b4r` | Compiled graph and printed resolved routes; no inference. |
| `uv run python scripts/run_baselines.py --workload examples/portfolios/portfolios.json --limit-cases 2 --baselines b1 b2 b3h b3r b4h b4r --dry-run` | Planned the first two corpus cases across all six current arms. |
| Legacy reproduction command below | Exit 1: `Nenhum arquivo de resultados encontrado para legacy_enriched.` No regenerated historical outputs. |
| Corpus/schema and provenance join | 43 valid v1 portfolio/profile records; all 20 saved IDs found uniquely; distributions above computed from files. |
| Local synthetic defect probes | Route-only model change still passes manifest comparison; six input case/arm observations collapse to four after adding a repetition; an absent diagnosis counts as conclusive; numeric matching accepts wrong entity/sign. See the defect register. |
| Artifact and documentation integrity | Baseline byte hashes, preserved numerical artifacts, unchanged parsed legacy config and local documentation links checked. |
| LuaLaTeX manuscript check, output under `/tmp/mafin-m01/` | Primary draft single-pass compilation succeeded (8 pages); this is not a complete bibliography/claim audit. Secondary draft fails at its existing missing `Template_SBC/template-latex/sections/Metodologia.pdf` figure reference. The shared status note is included before that failure. |

```bash
uv run python scripts/reproduce_paper.py \
  --experiment config/experiments/legacy_enriched.toml --sensitivity \
  --tables-dir /tmp/mafin-m01/tables \
  --figures-dir /tmp/mafin-m01/figures \
  --metrics-out /tmp/mafin-m01/metrics.json
```

To independently verify preserved artifact identities from the repository root:

```bash
uv run python - <<'PY'
import hashlib
import json
import subprocess
from pathlib import Path

manifest = json.loads(Path('docs/research/artifact-manifest.json').read_text())
commit = manifest['baseline_git_commit']
for item in manifest['available_artifacts']:
    original = subprocess.check_output(['git', 'show', f"{commit}:{item['path']}"])
    assert len(original) == item['size_bytes']
    assert hashlib.sha256(original).hexdigest() == item['sha256']
    if item['working_tree_state_at_audit'] == 'unchanged':
        assert Path(item['path']).read_bytes() == original
print(f"Verified {len(manifest['available_artifacts'])} artifact identities")
PY
```

M01 establishes an auditable starting point. M02 defines the contribution, and
the linked defect owners address the required implementation/evaluation work.
Historical preservation does not require retaining an unsupported research claim
or forcing multiagent complexity into the new study.
