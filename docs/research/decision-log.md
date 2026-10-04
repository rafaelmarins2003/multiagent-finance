# Research decision log

Dated owner decisions that change plans, scope or claims. Each entry records the
decision, how it is interpreted, what it affects, and what remains open. Entries
do not report results; implementation happens in the tasks named below.

## 2026-09-13 — Decisions after M07

Context: [scope decision](scope-decision.md) point S1, the citation-support finding
from the [live M07 block](execution-measurement.md#live-integration-block-2026-09-13),
compute resources for M09–M12 and artifact licensing for M13.

### OD-01 — Resolve S1: add an English text-note reading condition

**Decision.** The owner chose the second S1 option: present the same stipulated
evidence also as source-linked text notes. The notes, and the reformulated
benchmark, are written in **English**, which better suits international publication.

**Interpretation, confirmed by the owner on 2026-09-13.**

- English applies to all new benchmark text: notes, policy and scope declarations,
  agent prompts and explanations. Schema identifiers stay unchanged.
- The M03 reference package, benchmark release 0.1, the Portuguese v2 prompts and
  the Portuguese live-block outputs stay frozen as development history. They are
  not translated in place, relabeled, or pooled with English results.

**Notes design, confirmed by the owner on 2026-09-13.** Only evidence becomes text.
The diagnosis date, scope, profile context and assessment plan stay structured,
because they define the task and keep scoring mechanical.

**Consequences, to be designed in the named tasks.**

- **M04/M05:** each case has two presentations of identical stipulations.
  - `structured`: the current evidence records.
  - `notes`: English notes rendered deterministically from those records, keeping
    their evidence IDs.
  - References are defined on the stipulations, so both presentations share them.
- **Presentation as an intervention.** The deterministic control receives structured
  records as an oracle-input comparison. LLM arms run on notes and, as a control, on
  structured records. This separates reading errors from reasoning errors. M08/M11
  choose and freeze which presentation defines the primary endpoint.
- **Reading difficulty must not be overstated.**
  - Rendering must be versioned and use documented surface variation: phrasings,
    ordering, and number and date formats.
  - Every value in a note must trace to its record, and notes must not leak labels
    or construction names.
  - M05 must measure how easily a template-aware extractor recovers the records.
- **C11.** The contribution becomes reliability of reading plus constraint and
  evidence reasoning, measured against an input-level rule ceiling. Any claim of LLM
  value beyond rules must come from a measured comparison in the notes condition.
- **Downstream.**
  - M05 release 0.2: English, notes and new splits generated without model results.
  - M06: trace notes to records.
  - M08: scoring per presentation.
  - M09: English prompts for all arms.
  - M10: presentation as an intervention.
  - M14: English manuscript.
- **Task specification.** Its Portuguese output-language row is superseded.

**Implementation status (2026-09-13).** Release 0.2 and the presentation condition
are implemented; no model has run on them.

- [Release 0.2](benchmark-card.md#release-02-english-text-and-evidence-notes): English
  text, one `mafin-evidence-notes/1` note per record, seed `20260914`, same
  construction and partition as 0.1. Release 0.1 still regenerates byte for byte.
- Surface variation per record: 2–3 templates per metric, three date styles and two
  number styles. Generation fails on an untraceable note or an answer word.
- The template-aware extractor recovers 100% of the 4,957 notes with no ambiguity.
  This is disclosed in the dataset card and must accompany every notes result.
- `structured`/`notes` presentations, the English prompt (now
  `mafin-diagnosis-prompt/en-4`) and `baseline@presentation` arm identities are
  described in
  [diagnosis-v2](diagnosis-v2.md#evidence-notes-and-presentations).
- Not yet done: the deterministic control as a runner arm (M09), scoring per
  presentation (M08) and the choice of primary presentation (M08/M11).

### OD-02 — Share the citation support convention with every arm

**Decision.** The shared task definition states the minimal support convention the
reference uses. For example, position checks cite the scope declaration, the policy
and the weight record. The convention was written in the
[annotation guide](annotation-guide.md#mechanical-re-derivation-and-support-conventions).

**Consequences.**

- Gate 3 of the reference-exact endpoint stays.
- Because the convention is author-defined, the prespecified sensitivity analysis
  with and without the citation gate also stays.
- Wording is developed on **development** cases. The two exposed pilot cases
  (`c-31914323dd`, `c-2ee2259911`) must not guide it and are disclosed in M11
  ([pilot plan](pilot-plan.md#exposure-and-integrity); they belong to release 0.1 and
  are absent from 0.2).

**Implementation status (2026-09-13).** The English prompt states the convention
for every check family, including `@assessment_plan` when no policy exists and the
unusable records that explain an undetermined check. Since M09 (2026-09-15) every
arm reuses the same text, with role addenda that assign responsibility and change no
convention ([arms](baseline-arms.md)). The model screen's first Stage A on three development
cases showed that arms also need the guide's gap-reason precedence and observation
conventions; `en-2` adds them ([model review](model-review.md#amendment-2-2026-09-13-before-stage-b)).
`en-3` removes a contradiction for direct contributions without a total equity share
record, where the position weight is still cited. After Stage B, `en-4` (2026-09-15)
makes precise three conventions that every pair misread: only the same statistic for
individual assets makes a portfolio statistic `unsupported_calculation`; a funding
check without a policy is undetermined with `missing_constraint`; and only a scope
declaration of kind `unknown` limits a contribution's citations
([amendment 4](model-review.md#amendment-4-2026-09-15-after-stage-b-with-en-3)).

### OD-03 — Compute on the Ollama Cloud subscription; review models

**Decision.**

- Inference uses the owner's existing Ollama Cloud subscription, a flat monthly fee
  of about R$100. Monetary cost per run is not a constraint.
- The binding constraints are the subscription's usage limits and a maximum
  parallelism of 3. When a limit is reached, execution stops and resumes after reset.
- Replacing the current models with more recent ones should be considered after
  comparing the current catalog.

**Consequences.**

- **Block handling.** A limit or overload ends the block under the M07 policy.
  Resumption uses `--rerun-failed` or a new block with the same configuration; a
  pause must never change concurrency, retries or models. The ordering policy limits
  time-of-day drift between blocks.
- **Concurrency.** `LLM_MAX_CONCURRENCY` never exceeds 3 and stays fixed within a
  comparison.
- **Sample size.** M11 chooses sample sizes and repetitions for statistical
  precision and feasible wall-clock time under the limits, not for monetary budget.
  The controlled resource remains generated tokens (C07).
- **Cost reporting.** Tariff-based costs remain counterfactual. Billed marginal cost
  is covered by the subscription and is not attributed per run.
- **Model review (open).** Before implementing M09, compare the current Ollama Cloud
  catalog with the current route (`deepseek-v4-pro` by default; `minimax-m2.7` and
  `nemotron-3-super` in the tariff table). M11 freezes the choice. Criteria:
  - availability under the subscription;
  - structured-output reliability on development cases;
  - a context window covering the longest packet plus schema without truncation;
  - an output cap sufficient for full check lists;
  - English proficiency;
  - published model information and version stability.

  One model serves the primary comparison; a second supports M10 robustness. The
  live M07 block (Portuguese, `deepseek-v4-pro`) is not comparable with later runs.

**Implementation status (2026-09-15).** The catalog was reviewed, a screening protocol
fixed and the screen run on development cases ([model review](model-review.md#results)).
The owner narrowed the candidates to `glm-5.3-flash` and `deepseek-v4.1-flash`, from
different families, each with reasoning off and on. Stage B with `en-3` exposed prompt
ambiguities and was discarded for the choice; Stage B2 with `en-4`, on 24 development
cases never used for prompt work, decided it: primary `deepseek-v4.1-flash` with
reasoning on, robustness `glm-5.3-flash` with reasoning on. M11 may revisit the choice
with pilot evidence under its frozen protocol.

**Pilot status (2026-09-17).** The study is sized under these limits by the
[pilot plan](pilot-plan.md): five resumable stages, one block per arm, at most three
concurrent, with the rule that turns each measured figure into a protocol decision
declared before the run. The [protocol](protocol.md) carries the frozen configuration
and the numbers still open. Nothing has run against a model since the screen.

### OD-04 — Release as open source

**Decision.** The owner wants a fully open-source release.

**Licenses, confirmed by the owner on 2026-09-13 and applied in
[LICENSING.md](../../LICENSING.md), [LICENSE](../../LICENSE) and
[LICENSE-DATA](../../LICENSE-DATA).**

| Material | License | Reason |
|---|---|---|
| Code: `src/`, `scripts/`, `tests/`, `config/` | Apache-2.0 | Permissive, widely accepted, explicit patent grant |
| Synthetic benchmark, research documentation and generated project artifacts: `data/public/`, `docs/research/`, `data/results/article_comparison_metrics.*` | CC BY 4.0 | Standard for datasets and documentation; requires attribution only |

Excluded until rights are checked:

- `examples/portfolios/`: portfolio compositions taken from third-party broker
  publications, with redistribution unverified since M01.
- Third-party LaTeX templates under `article/`.
- Dependencies keep their own licenses.

`pyproject.toml` declares `Apache-2.0`. M13 must keep the license statement and
exclusions current in the released artifact and its dataset card.
