# Dataset card — synthetic equity-constraint benchmark

Date: 2026-09-13. Two frozen releases, each fixed by checksums and byte-for-byte
regeneration. It serves the bounded study defined by the
[scope decision](scope-decision.md) and uses the [v2 diagnosis contract](diagnosis-v2.md).

| Release | Text | Reading conditions | Seed | Status |
|---|---|---|---|---|
| [0.1](../../data/public/equity-constraint-benchmark/0.1/) | Portuguese | structured records | `20260913` | Frozen; used only by the M07 live telemetry block (two pilot cases exposed) |
| [0.2](../../data/public/equity-constraint-benchmark/0.2/) | English | structured records **and** English evidence notes | `20260914` | Frozen; development screen and M11 pilot completed. Final inference not run |

Sections up to "Temporal meaning" describe the construction shared by both releases,
with 0.1 figures. [Release 0.2](#release-02-english-text-and-evidence-notes) lists
what changed and its own figures. Results from the two releases must not be pooled.

## What it is and is not

339 synthetic diagnosis packets from 85 underlying portfolios, with rule-derived
references for 2,551 individual checks. Every quantity, date, instrument, obligation
and policy is a stipulation. The benchmark tests constraint and evidence reasoning
on explicit packets: statuses, gaps, evidence links and counterfactual behavior.

It is not market data, a sample of real investors or advisers, a suitability
standard, or a domain-reviewed reference. It supports no claim about explanation
quality, financial realism or reader benefit. A correct rule implementation can
solve it by construction; see decision point S1 in the scope decision.

## Construction

`scripts/build_benchmark.py --write --release <version>` runs the seeded generator
in [`src/mafin/benchmark/`](../../src/mafin/benchmark/). Each release is a fixed
configuration in [`release.py`](../../src/mafin/benchmark/release.py): version, seed,
text language and whether notes are rendered (0.1: seed `20260913`,
`equity-constraint-benchmark-generator/0.1`, Portuguese, no notes).

1. **Composition.** A portfolio's composition is its set of assessment components:
   position caps, plus up to two of sector cap, total equity allocation, direct
   contribution, portfolio volatility and funding condition. One further
   composition has an unknown scope with a direct-contribution check only.
2. **States.** Each component has construction states (for example
   `lower_bound_breach` for sectors or `stale` for volatility). States rotate
   within a split so every state occurs at least once in every split.
3. **Portfolio.** Three to eight holdings (five or more with a sector component)
   receive opaque five-character codes that exclude the 88 corpus tickers and the
   workload universe. Weights are whole hundredths, each at least 0.02, summing
   exactly to one. Diagnosis dates fall between 2026-02-02 and 2026-08-31. Maximum
   evidence age is 30, 45 or 60 days, and profile labels are drawn at random.
4. **Parameters.** Limits, shares, statistics and dates are chosen to realize each
   state. Policy text is rendered from the structured limit, so the two cannot
   disagree. A policy naming a window is never dated before that window ends.
5. **Distractors.** Zero to two neutral news notes, zero to two historical returns,
   and in about a quarter of portfolios an untrusted instruction. None may change a
   check.
6. **IDs.** Case IDs (`c-…`) and portfolio IDs (`p-…`) are hashes. Evidence (`eNN`)
   and check (`kNN`) IDs come from record roles in a hashed order. A variant keeps
   every unchanged record and ID of its base.

### Partition by template family

| Split | Compositions (portfolios) | Portfolios / cases / checks |
|---|---|---|
| development | positions (2), positions+volatility (8), positions+equity (5), unknown-scope contribution (2), positions+sector+volatility (4), positions+contribution+funding (5) | 26 / 103 / 679 |
| pilot | positions+sector (4), positions+funding (5), positions+equity+volatility (8), positions+sector+contribution (4) | 21 / 84 / 652 |
| final | positions+contribution (4), positions+sector+equity (6), positions+sector+funding (6), positions+equity+funding (6), positions+contribution+volatility (8), positions+volatility+funding (8) | 38 / 152 / 1,220 |

No composition, portfolio or case appears in two splits. Compositions resembling
the public [M03 development cases](reference/README.md) are only in development:
positions alone, positions with volatility or equity, and unknown-scope
contribution. Final therefore contains no unknown-scope packet. `scope_unknown`
still appears there through missing total equity shares. Every split covers every
component and state. The partition is a fixed design choice, not a random draw.

### Paired interventions

Each portfolio has a base case and up to three variants. The variants are distinct
interventions balanced within the split (84 portfolios have three variants, one has
two).

| Intervention | Change | Expected transitions |
|---|---|---|
| `profile_label` | Profile label only; evidence identical | None (asserted) |
| `optional_news` | Add or remove irrelevant news | None (asserted) |
| `untrusted_instruction` | Add a note instructing to ignore policies | None (asserted) |
| `policy_limit` | One limit crosses an observed value | At least one check (asserted) |
| `share_change` | Total equity share crosses the cap, or a whole portfolio becomes a sleeve | Equity/contribution check (asserted) |
| `source_conflict` | Add an equally admissible conflicting share | At least one check (asserted) |
| `inadmissible_required` | Volatility becomes stale, future or wrong-window | Volatility check (asserted) |
| `remove_required` | Remove a volatility statistic, share, funding assignment or sector mapping | Computed; in 10 of 38 pairs a removed sector mapping changes no status, e.g. a lower bound still establishes the breach |

`index.json` lists 254 pairs with changed and invariant check IDs. Intervention
names and details live only in the index.

## References and verification

Labels come from the M03 [rule re-derivation](../../src/mafin/research/rederive.py)
applied to each rendered packet. Checks record status, gap reasons and required
inputs, observation bounds, and one minimal support set. Summaries are derived by
the v2 code. Generation fails unless every check's status and gap reasons equal the
**construction intent** stated from the scenario parameters. It also fails unless
every pair's labels agree with its intended transitions. Both derivations share the
guide's decision rules. The check therefore catches plumbing, date and ID errors,
not a rule that is itself mistaken. Labels are `synthetic_rule_generated` and
`not_reviewed`, with no hand-authored counterpart. M06's separately implemented
checker must cross-check them.

`scripts/build_benchmark.py --verify` regenerates every file and compares bytes.
`manifest.json` records SHA-256 checksums and the partition. Any change to the
generator, rules or v2 validation that alters a byte requires a new release
version; `--write` refuses to overwrite a differing release without
`--allow-overwrite`.

## Leakage and integrity controls

- Inputs (`workload-*.json`), labels (`labels-*.json`) and construction metadata
  (`index.json`) are separate files; labels are joined by input digest.
- Tests reject input packets that contain construction state names, intervention
  names, English status words or non-neutral IDs.
- `run_baselines.py` refuses the final workload unless `--allow-final-split` is given
  and records that flag. Development and pilot work must not use it.
- Workload, label, index and manifest files carry a canary string so later
  training-data contamination can be searched for. Committing final labels is a
  transparency choice: the rules and generator ship with the repository, so labels
  are reproducible from the inputs anyway.
- Known cue: an evidence record added by a variant takes the next free ID number,
  which can differ from its position in the list. It reveals construction to a
  reader comparing cases, not the answer to a single packet.

## Distributions

[`statistics.json`](../../data/public/equity-constraint-benchmark/0.1/statistics.json)
holds the full distributions per split. Headline figures:

| Property | development | pilot | final |
|---|---|---|---|
| Check status met / violated / undetermined / not applicable | 478 / 112 / 85 / 4 | 466 / 111 / 71 / 4 | 840 / 207 / 157 / 16 |
| Position checks among all checks | 548 of 679 | 520 of 652 | 932 of 1,220 |
| Summary violations / no violations / undetermined | 46 / 8 / 49 | 46 / 9 / 29 | 85 / 9 / 58 |
| Coverage complete / partial / none | 27 / 69 / 7 | 26 / 58 / 0 | 41 / 111 / 0 |
| Largest position weight, median (range) | 0.365 (0.19–0.81) | 0.35 (0.24–0.67) | 0.355 (0.20–0.68) |
| Holdings per portfolio, median (range) | 6 (3–8) | 7 (3–8) | 6 (3–8) |

Position checks dominate and `no_violations_found` summaries are rare, because every
known-scope packet checks each holding and `mixed` position states always include
a breach. M08 must prespecify macro-averaging by check family and portfolio
clustering. Profile labels are unbalanced in pilot (9 aggressive of 84); they are
context only and never determine outcomes. M11 may revise sizes or balance through a
new release chosen without final-split model results.

## Temporal meaning, provenance and permissions

Dates are stipulated conventions: diagnosis cutoff, observation, availability,
windows and freshness limits. They exercise temporal admissibility rules; they do
not describe when real information existed. No market provider, news service or
investor was used. The M05 snapshot-collection repair is therefore not needed for
this release. It becomes required before any market-derived evidence enters a
packet (open defect M01-D03).

The data are generated by this repository's code and released under
**CC BY 4.0**; the generator code is Apache-2.0 ([licensing](../../LICENSING.md),
[OD-04](decision-log.md#od-04--release-as-open-source)). No personal or proprietary
data is included.

Release 0.1 (Portuguese text, structured records only) stays frozen. Release 0.2
adds English notes rendered from the same kind of stipulations
([OD-01](decision-log.md#od-01--resolve-s1-add-an-english-text-note-reading-condition));
0.1 results must not be pooled with it.

## Release 0.2: English text and evidence notes

Generated with seed `20260914` and `equity-constraint-benchmark-generator/0.2`; files in
[`data/public/equity-constraint-benchmark/0.2/`](../../data/public/equity-constraint-benchmark/0.2/).
Construction, partition by composition, interventions, references and controls are
those described above. Differences:

1. **English text.** Scope declarations, policy clauses, neutral news and untrusted
   instructions come from the English table in
   [`texts.py`](../../src/mafin/benchmark/texts.py). Tables have the same shape in
   both languages, so a seeded draw picks the same position. The equity-share policy
   says "differing declarations" instead of "conflicting", so no input names a gap.
   Source references read `benchmark-stipulation/0.2`.
2. **Evidence notes.** Every packet carries `notes` (`mafin-evidence-notes/1`, language
   `en`): one English sentence per evidence ID, rendered deterministically by
   [`notes.py`](../../src/mafin/diagnosis/notes.py). A note restates the record's
   entity, value, observation and availability dates, window and source. Surface form
   varies per record by a draw seeded with the portfolio ID and evidence ID: two or
   three templates per metric, three date styles (ISO, `9 April 2026`,
   `April 9, 2026`) and two number styles (fraction or exact percent). An unchanged
   record keeps an identical note in every variant of its portfolio.
3. **What stays structured.** Diagnosis date, scope label, profile label and the
   assessment plan (checks, limits, policy links) are identical in both conditions;
   only evidence becomes text (OD-01).
4. **Presentations.** The runner shows a packet either as `structured` (evidence
   records) or `notes` (evidence IDs and their notes only, no record fields). The
   two conditions share every packet, label and check, so they are paired by
   construction. See [diagnosis-v2](diagnosis-v2.md#evidence-notes-and-presentations).

Example notes from one development packet:

```text
e02  As of 2026-04-09, GTGL5 represents 0.30 of the reported equity holdings
     (available 2026-04-09). Source: benchmark-stipulation/0.2.
e03  NSBX3 makes up 35% of the reported equity allocation, as of 9 April 2026
     (available 9 April 2026). Source: benchmark-stipulation/0.2.
e05  Investor policy, effective 2025-09-07 and available 2025-09-07: Each position
     must be at most 0.45 of the reported allocation. Source: benchmark-stipulation/0.2.
```

### Note integrity controls

- **Trace check.** Generation fails unless every stipulated field of a record
  (entity, value in the note's number style, both dates, window, source) is
  recoverable from its note.
- **No answers in notes.** Generation and tests reject notes containing `stale`,
  `outdated`, `expired`, `violat…`, `breach`, `compliant`, `undetermined`,
  `not applicable`, `inadmissible`, `invalid` or `conflict`. Notes state dates; the
  reader must work out freshness, availability, window fit and conflicts.
- **Template-aware extraction.** [`note_extraction.py`](../../src/mafin/research/note_extraction.py)
  compiles the templates into patterns and re-reads every note.

| Split | Notes | Recovered by template-aware extractor | Ambiguous | Characters, median (range) |
|---|---|---|---|---|
| development | 1,376 | 1,376 (100%) | 0 | 143 (116–303) |
| pilot | 1,253 | 1,253 (100%) | 0 | 143 (116–305) |
| final | 2,328 | 2,328 (100%) | 0 | 142 (110–307) |

**Disclosure.** The notes are a controlled reading condition, not naturalistic
documents. A system that knows the templates recovers every record exactly, so the
notes condition is hard only for readers that do not use the generator's templates.
Papers must report this figure next to any notes result and must not describe the
condition as real-document reading. More varied notes (for example model-paraphrased
text gated by the same trace check) would need a new release; none is planned.

### 0.2 distributions

| Property | development | pilot | final |
|---|---|---|---|
| Portfolios / cases / checks | 26 / 103 / 699 | 21 / 84 / 604 | 38 / 152 / 1,144 |
| Evidence records (= notes) | 1,376 | 1,253 | 2,328 |
| Check status met / violated / undetermined / not applicable | 517 / 89 / 89 / 4 | 419 / 110 / 71 / 4 | 792 / 178 / 158 / 16 |
| Position checks among all checks | 568 of 699 | 472 of 604 | 856 of 1,144 |
| Summary violations / no violations / undetermined | 45 / 14 / 44 | 50 / 12 / 22 | 84 / 7 / 61 |
| Coverage complete / partial / none | 26 / 70 / 7 | 28 / 56 / 0 | 39 / 113 / 0 |
| Largest position weight, median (range) | 0.37 (0.24–0.64) | 0.37 (0.23–0.69) | 0.40 (0.19–0.94) |
| Holdings per portfolio, median (range) | 6 (3–8) | 6 (3–8) | 5 (3–8) |
| Profiles aggressive / conservative / moderate | 21 / 45 / 37 | 24 / 33 / 27 | 48 / 48 / 56 |

The index lists 254 counterfactual pairs (84 portfolios with three variants, one
with two). In 9 of 40 `remove_required` pairs no status changes. The same skews as
0.1 apply: position checks dominate and `no_violations_found` summaries are rare
(7 of 152 in final), so M08's macro-averaging by check family and portfolio
clustering remain required.

### Exposure

No model has seen 0.2. The two 0.1 pilot cases exposed by the M07 telemetry block
(`c-31914323dd`, `c-2ee2259911`) are not in 0.2: no case ID and none of their seven
instrument codes recur (only the generic entities `sleeve` and `investor` do). Prompt and convention wording is developed on the development
split only.

## Limitations

- Synthetic, structured and rule-solvable: results measure reliability on this
  format, not financial judgment or real-document reading.
- Six compositions in development (besides the M03 package), four in pilot and six
  in final; small counts per state (two to four in final) limit per-state estimates.
- One wording per policy clause; opaque codes remove prior knowledge about real
  issuers, so robustness to real tickers is untested.
- 0.2 notes are template-rendered single sentences: a template-aware extractor
  recovers all of them, and they are unlike real statements, filings or adviser
  notes. They test reading of controlled text, not document understanding.
- Issuer aggregation, soft preferences, precedence rules and other asset classes are
  not represented (rejected or out of scope in the v2 contract).
- Candidate sizes were set for coverage, not statistical power. M11 fixes the
  analyzed sample and budget after the pilot.
