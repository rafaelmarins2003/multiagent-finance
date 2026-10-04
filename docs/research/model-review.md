# Model review for the English benchmark (OD-03)

Date: 2026-09-13. Status: catalog reviewed and screening protocol fixed before any
screening run. Results are added below as blocks complete. This review chooses which
hosted models enter M09–M11; M11 freezes the final choice.

It follows [OD-03](decision-log.md#od-03--compute-on-the-ollama-cloud-subscription-review-models):
inference on the owner's Ollama Cloud subscription, at most three concurrent calls,
and stop-and-resume at usage limits. Money is not a criterion.

## Catalog snapshot

Retrieved from `https://ollama.com/api/tags` and `/api/show` with the project's
account on 2026-09-13. Tags are mutable: the provider exposes no model digest for
cloud models, so the tag and retrieval date are the only identity (see the
[M07 live block](execution-measurement.md#live-integration-block-2026-09-13)).
Parameter counts are those reported by `/api/show`, not verified.

| Model tag | Updated | Parameters | Context | Capabilities | Screen decision |
|---|---|---|---|---|---|
| `glm-5.3` | 2026-08-28 | 753B | 1,048,576 | thinking, tools | Screen |
| `glm-5.3-flash` | 2026-08-26 | 321B | 1,048,576 | thinking, tools, vision | Screen |
| `glm-5.2` | 2026-06-16 | 756B | 1,048,576 | thinking, tools | Superseded by `glm-5.3` |
| `glm-5.1` | 2026-04-07 | 756B | 202,752 | thinking, tools | Superseded by `glm-5.3` |
| `kimi-k3` | 2026-07-27 | 2,812B | 1,048,576 | thinking, tools, vision | Screen |
| `kimi-k2.7-code` | 2026-06-12 | 1,042B | 262,144 | thinking, tools, vision | Code-specialized; not screened |
| `kimi-k2.6` | 2026-04-20 | 1,042B | 262,144 | thinking, tools, vision | Superseded by `kimi-k3` |
| `deepseek-v4-pro:0813` | 2026-08-13 | 1,650B | 1,048,576 | thinking, tools | Screen (current default route) |
| `deepseek-v4.1-flash` | 2026-09-10 | 763B | 1,048,576 | thinking, tools, vision | Screen |
| `deepseek-v4-flash:0731` | 2026-07-31 | 304B | 1,048,576 | thinking, tools | Superseded by `deepseek-v4.1-flash` |
| `minimax-m3` | 2026-06-01 | not reported | 512,000 | thinking, tools, vision | Screen |
| `minimax-m2.7` | 2026-03-18 | 229B | 196,608 | thinking, tools | Superseded by `minimax-m3` (in the tariff table) |
| `nemotron-3-ultra` | 2026-06-04 | 550B | 262,144 | thinking, tools | Screen |
| `nemotron-3-super` | 2026-03-11 | 120B | 262,144 | thinking, tools | Screen (in the tariff table) |
| `nemotron-3-nano:30b` | 2025-12-15 | 32B | 262,144 | thinking, tools | Small; not screened |
| `qwen3.5:397b` | 2026-02-16 | 397B | 262,144 | thinking, tools, vision | Screen |
| `mistral-large-3:675b` | 2025-12-02 | 675B | 262,144 | tools, vision | Screen (only non-thinking model) |
| `gpt-oss:120b` | 2025-08-05 | 117B | 131,072 | thinking, tools | Screen |
| `gpt-oss:20b` | 2025-08-05 | 21B | 131,072 | thinking, tools | Small; not screened |
| `gemma4:31b` | 2026-04-02 | 33B | 262,144 | thinking, tools, vision | Screen (small-model reference) |

Twelve models are screened: the newest member of each family, the current default
route, the model already in the tariff table, and one small model as a reference
point. (The owner later narrowed the screen to `glm-5.3-flash` and
`deepseek-v4.1-flash`; the ten other candidates were never run. The table records the
catalog review, not runs.)

**Context and output needs (release 0.2).** The longest user prompt is 15,313
characters (structured) and 8,812 (notes), plus a 3,312-character system prompt and
the JSON schema: well under 20,000 tokens. Every candidate's context suffices. The
rule-derived answer for the largest plan is 4,545 characters of compact JSON; model
answers add rationales, so the screen raises the output cap to 8,192 tokens so that
truncation does not stand in for capability.

## Screening protocol

Fixed before the first screening run.

**Data.** Release 0.2 **development** split only. Pilot and final cases are never
used to choose models. The `notes` presentation is the screen condition because it
is the harder, OD-01 condition. `structured` runs only as a control for finalists.

**Configuration.** B1 with `mafin-diagnosis-prompt/en-1` (`en-2`, `en-3` and `en-4` after amendments 2–4); manual structured output
with 2 attempts; temperature 0.2; output cap 8,192; timeout 240 s; reasoning
disabled (`OLLAMA_REASONING=false`). These equal the current defaults except the
output cap. Reasoning is held off so that models are compared at the same setting.
Whether finalists run with reasoning is a separate M09/M11 decision. *(Amended
below: two reasoning settings, cap 16,384, timeout 600 s.)*

**Execution.** One `run_baselines.py` block per model and stage (per reasoning setting after the amendment), with the same
seeded case sample for every model. At most three blocks run at once, in separate
processes, each making one call at a time. A usage limit or overload ends a block;
it is completed later with `--rerun-failed` under identical settings. Result files
and traces stay local under `data/results/model-screen-0.2/` (gitignored).

**Stages.**

1. **Stage A — availability and contract.** 3 development cases
   (`--sample-cases 3 --case-selection-seed 20260914`), one repetition, every
   screened model. A model advances if at least 2 of 3 records are structurally
   valid.
2. **Stage B — development screen.** 24 development cases
   (`--sample-cases 24 --case-selection-seed 20260915`), one repetition, the
   Stage A survivors (at most six, chosen by Stage A `check_status_gaps`, then
   validity). The top candidates also run the same 24 cases with `structured`.

**Metrics.** [`scripts/summarize_model_screen.py`](../../scripts/summarize_model_screen.py)
joins development labels and reports, per model and presentation: structural
validity, M06 verification passed, case exactness with and without the citation
gate, check-level status, status plus gap reasons, and support, together with
attempts, failures, output tokens and latency. Failed or unexecuted plan items score
zero. These are descriptive screening figures on a small sample, without uncertainty
estimates; they are not the M08 endpoint and are not reported as model results.

**Choice rule.** Primary model: highest Stage B `exact_cite` in `notes`, with ties
broken by `check_status_gaps` and then by failed attempts. Robustness model: the best
model from a different family. The choice may be overridden only for recorded
availability or stability problems (for example repeated overload stops). M11 may
revisit the choice with pilot evidence under its frozen protocol, never with final
results.

**Integrity.** Development cases also guide prompt wording (OD-02). A prompt
changed after Stage B invalidates Stage B for the choice; the screen is then
repeated on a new development sample.

## Deviation and amendment (2026-09-13, before any result was used)

**Stage A, attempt 1 (stopped).** Started under the protocol above with the output
cap at 8,192. Seven blocks had started when it was stopped:
`deepseek-v4-pro:0813`, `deepseek-v4.1-flash`, `kimi-k3` and `minimax-m3` 3/3 ok,
`qwen3.5:397b` and `nemotron-3-ultra` 1 ok each. `glm-5.3` failed both cases after two
attempts each. With reasoning disabled it still reasons in the visible answer
("Let me analyze this packet carefully…"). It wrote 6,732 tokens and stopped once;
the other three attempts hit the 8,192 cap.

**Parser defect.** For the attempt that stopped normally, the answer object was
present, but the manual parser took the *first* decodable JSON object, a quoted
observation fragment. The parser now takes the last top-level JSON object that
validates against the schema. Re-parsing every attempt-1 response with it changes
only that `glm-5.3` attempt (now parses); the three length-stopped attempts still
fail. The change applies to every model and arm and is covered by a test. Earlier
blocks differ in `source_snapshot`, so the manifest comparison flags them.

**Amendment.** Attempt 1 showed that "reasoning disabled" is not a uniform setting:
some thinking models ignore it and reason inline until the cap. Comparing models only
with reasoning off would measure that quirk. Before any screening result was used:

- Stage A restarts from scratch for all twelve models under **two settings**:
  reasoning off (`OLLAMA_REASONING=false`) and reasoning on (`OLLAMA_REASONING=true`,
  provider thinking kept outside the answer). A model without thinking support
  records its reasoning-on block as failed.
- Output cap 16,384 tokens and timeout 600 s for both settings, so that cap and
  timeout do not bind for normal answers. Thinking tokens count toward the cap and
  toward output tokens.
- A (model, setting) pair advances if at least 2 of 3 records are valid. Stage B
  runs each advancing pair (at most eight, ranked by Stage A `check_status_gaps`,
  then validity, then fewer output tokens).
- The choice rule applies to (model, setting) pairs. The robustness model is the
  best pair from a different family. A reasoning-on primary makes thinking tokens
  part of the controlled token resource in M09–M11.
- Attempt-1 files were not used for the choice and were later deleted (see below).

## Stage A with prompt `en-1` (not used for the choice; files deleted)

All 24 blocks completed without overload: 72 plan items and 73 attempts, one
retry, one output-cap stop (`glm-5.3`, reasoning off). The advance rule passed
22 of 24 pairs. `gpt-oss:120b` and `nemotron-3-super` with reasoning on had only
1 of 3 valid records, mostly checks linking undefined observations.
`mistral-large-3:675b` accepted the reasoning-on request although it reports no
thinking capability.

Errors shared across models pointed to the prompt rather than the models:

| Case / check | Reference | Answers of 24 pairs | Cause |
|---|---|---|---|
| `c-6abbe8f0ae` / `k01` (direct contribution, no total equity share) | undetermined, `scope_unknown` | 20 undetermined with `missing_input`; 4 violated | The guide's reason precedence ("a missing total-basis quantity is `scope_unknown`") was not in the prompt |
| `c-b3c70c3253` / `k09` (portfolio volatility for another window) | undetermined, `incompatible_measurement` | 18 correct; 4 `missing_input`; 2 met | Gap codes were listed without meanings |
| Observations (most pairs) | Observations only for admissible bounded measurements, citing scope and value records | Observations asserted from conflicting records or for undetermined checks; value records cited without the scope declaration | Observation identity and support conventions were not in the prompt |

These conventions are part of the task definition that every arm must receive, as
the citation convention is (OD-02). Other disagreements looked like model errors
and prompted no change: `c-b3c70c3253` / `k08`, a sector cap whose mapped lower
bound 0.13 already exceeds 0.12 (6 answered met); and `c-a13cf49780` / `k04`, where
4 answered met.

`k04` also exposes a rubric convention. The two conflicting total equity shares
(0.11 and 0.41) both satisfy the 0.53 cap, yet rubric 0.3 labels the check
`undetermined`, because an unresolved conflict decides nothing. Models that answer
met apply a defensible "every resolution agrees" rule. The rubric stays frozen; M08
must report this case family separately and M14 must state the convention.

## Amendment 2 (2026-09-13, before Stage B)

- The prompt becomes `mafin-diagnosis-prompt/en-2`. It adds gap-code meanings, the
  guide's reason precedence and the observation conventions (identity, bounds,
  inadmissible records, support, links), restated from the annotation guide and
  M06 rules. No new rule was introduced. The reference, labels and M06 are unchanged.
- Stage A is repeated with `en-2` under the amended protocol (both reasoning settings,
  same three cases). Only this repetition feeds Stage B.
- The three Stage A cases (`c-a13cf49780`, `c-b3c70c3253`, `c-6abbe8f0ae`) have now
  been inspected in detail. None is in Stage B's 24-case sample (seed `20260915`,
  16 portfolios). Three Stage B cases are other variants of two Stage A portfolios
  (`p-1a88d16b`, `p-97191e32`), so they share most records with inspected cases.

## Execution handed to the owner (2026-09-13)

- The owner is revising the candidate models. At the owner's request, the `en-2`
  Stage A repetition was stopped at 23 of 24 blocks, before any summary was
  produced. Its files were moved aside to
  `data/results/model-screen-0.2/stage-a-en2-interrupted/` and are not used.
- All `en-1` screening files (attempt 1 and the full `en-1` Stage A) were deleted at
  the owner's request. The findings above remain as the documented reason for `en-2`.
- The owner runs the screen with [`scripts/run_model_screen.sh`](../../scripts/run_model_screen.sh).
  It runs one block per (model, reasoning setting) with the protocol settings (cap
  16,384, timeout 600 s, at most three blocks at once), skips completed blocks and
  resumes stopped blocks with `--rerun-failed`. Models are passed on the command line
  to `--single-model`; `.env` model variables do not affect the screen.
- The catalog table and the screened-model list are updated to the models actually run
  when results arrive.

## Stage A with prompt `en-2` (owner's models; not used for the choice)

The owner narrowed the candidates to the two models configured in `.env`:
`glm-5.3-flash` and `deepseek-v4.1-flash`. The other ten catalog candidates are
not screened. The two models come from different families, so one can be primary
and the other the robustness model. The owner ran the four blocks with
`scripts/run_model_screen.sh a glm-5.3-flash deepseek-v4.1-flash`. All completed:
12 plan items, 12 attempts, no retries, errors or output-cap stops.

| Model | Reasoning | Valid | Exact | Exact + citation | Check status + gaps | Output tokens (median) | Seconds (median) |
|---|---|---|---|---|---|---|---|
| `deepseek-v4.1-flash` | off | 2/3 | 2/3 | 1/3 | 0.955 | 1,522 | 10.1 |
| `deepseek-v4.1-flash` | on | 3/3 | 3/3 | 1/3 | 1.000 | 2,897 | 26.0 |
| `glm-5.3-flash` | off | 3/3 | 3/3 | 2/3 | 1.000 | 2,644 | 17.1 |
| `glm-5.3-flash` | on | 3/3 | 3/3 | 2/3 | 1.000 | 4,860 | 17.0 |

Compared with `en-1`, statuses and gap reasons became almost exact on these three
cases. The invalid `deepseek-v4.1-flash` (reasoning off) record linked three
undefined observations.

**Prompt contradiction.** All four pairs failed the citation gate on
`c-6abbe8f0ae` / `k01`, a direct contribution with no total equity share record.
The reference cites the scope declaration, the policy and the position weight
(`e12`); every answer omitted the weight. The prompt's contribution rule says to
cite the position weight, but its undetermined-check rule said "cite nothing extra
when the needed record is absent", and the models followed the latter. The guide's
support table has the same two applicable rows. The remaining citation misses were
model errors: one sector bound citing too few weights and mappings (`deepseek`,
reasoning on), and one funding check missing the obligation due date (`deepseek`,
reasoning off).

## Amendment 3 (2026-09-13, before Stage B)

- The prompt becomes `mafin-diagnosis-prompt/en-3`. The contribution rule now says the
  position weight is cited even when no share record exists. The undetermined rule
  says an absent record cannot be cited, but the other rules still apply to existing
  records. The annotation guide's support table is clarified the same way. No label,
  rule or M06 behavior changes.
- Stage A is repeated with `en-3` for the two models; `en-2` files are kept aside under
  `data/results/model-screen-0.2/stage-a-en2/` and are not used. Stage B then runs
  every pair that passes the Stage A validity rule (at most four pairs, below the cap
  of eight). To save a round trip, the owner may start Stage B for all four pairs right
  after Stage A. A pair that fails Stage A is then excluded from the choice even though
  its Stage B block ran.

## Stages A and B with prompt `en-3` (not used for the choice)

The owner ran both stages for the four pairs on 2026-09-14 (UTC). All eight blocks
completed: 108 plan items, one attempt each, no retries, errors or output-cap stops.
Every pair passed Stage A with 3 of 3 valid records.

Stage A (3 cases):

| Model | Reasoning | Valid | Exact | Exact + citation | Check status + gaps | Output tokens (median) | Seconds (median) |
|---|---|---|---|---|---|---|---|
| `deepseek-v4.1-flash` | off | 3/3 | 2/3 | 1/3 | 0.955 | 1,534 | 8.9 |
| `deepseek-v4.1-flash` | on | 3/3 | 3/3 | 1/3 | 1.000 | 3,836 | 29.7 |
| `glm-5.3-flash` | off | 3/3 | 3/3 | 2/3 | 1.000 | 4,974 | 36.3 |
| `glm-5.3-flash` | on | 3/3 | 3/3 | 2/3 | 1.000 | 3,265 | 25.7 |

Stage B (24 cases, seed `20260915`):

| Model | Reasoning | Valid | M06 passed | Exact | Exact + citation | Check status + gaps | Check support | Output tokens (median) | Seconds (median) |
|---|---|---|---|---|---|---|---|---|---|
| `deepseek-v4.1-flash` | off | 23/24 | 14/24 | 15/24 | 14/24 | 0.936 | 0.965 | 1,248 | 10.2 |
| `deepseek-v4.1-flash` | on | 24/24 | 16/24 | 18/24 | 16/24 | 0.965 | 0.983 | 2,880 | 21.0 |
| `glm-5.3-flash` | off | 24/24 | 15/24 | 16/24 | 16/24 | 0.953 | 0.988 | 3,818 | 25.0 |
| `glm-5.3-flash` | on | 24/24 | 17/24 | 17/24 | 17/24 | 0.959 | 0.994 | 3,568 | 23.2 |

**Shared errors.** Three families of disagreement were shared by three or four pairs.
In each, the model rationales applied a reading that the prompt and the annotation guide
allowed, but the reference does not use:

| Family | Checks (pairs wrong) | Reference | Answers | Ambiguity |
|---|---|---|---|---|
| Portfolio volatility with no portfolio record, where a per-asset **return** record is present | `c-9fa53a9548`/`k05`, `c-c950198e4d`/`k05`, `c-813dae66f0`/`k02`, `c-9fe4cc0fdb`/`k02` (4 each), `c-36561899b9`/`k03` (3) | `missing_input` | `unsupported_calculation`, sometimes with `incompatible_measurement` | Prompt and guide said "per-asset statistics"; the reference counts only per-asset volatility. The prompt's `incompatible_measurement` covered records whose metric differs; the reference uses it only for records of the check's own entity and metric |
| Same, with a portfolio record for another window | `c-dd5d677c3a`/`k02` (both `glm` settings) | `incompatible_measurement` | adds `unsupported_calculation` | As above |
| Funding check whose plan defines no policy | `c-6002d3011a`/`k05` (4) | undetermined, `missing_constraint` | violated, citing `@assessment_plan` | The prompt's funding rule did not say it needs a funding policy |
| Direct contribution with no total equity share record | `c-6002d3011a`/`k03` (3); Stage A `c-6abbe8f0ae`/`k01` (3) | cites the position weight | weight named in the rationale but not cited | `en-3` said to cite the weight, but then "with an unknown scope, cite only the scope declaration and the policy"; the gap for a missing share is `scope_unknown`, so the two read alike |

No rubric, label or M06 rule is in question here. The reference code
([calculations.py](../../src/mafin/diagnosis/calculations.py) and
[rederive.py](../../src/mafin/research/rederive.py)) applies one convention in each
family; the prompt and guide wording did not pin it down.

**Model-specific errors** (no prompt change). These are cases that fail for a reason
outside the families above:

- `glm-5.3-flash`, reasoning on: none.
- `glm-5.3-flash`, reasoning off: 2. One sector bound omitted weights and mappings;
  one total equity share check added `unsupported_calculation`.
- `deepseek-v4.1-flash`, reasoning on: 2. Both funding checks omitted the obligation due
  date, as reasoning off also did in Stage A.
- `deepseek-v4.1-flash`, reasoning off: 7. Two stale portfolio volatilities were
  answered met. There were three sector-bound errors, one of them an invalid record with
  gaps on a met check. The other two were the due-date omissions and one direct
  contribution answered undetermined instead of violated.

The descriptive ordering is `glm-5.3-flash` on, then `glm-5.3-flash` off and
`deepseek-v4.1-flash` on (16/24 each), then `deepseek-v4.1-flash` off. This result was
produced before the prompt revision below, so under the integrity rule it does not
decide the choice.

## Amendment 4 (2026-09-15, after Stage B with `en-3`)

- The prompt becomes `mafin-diagnosis-prompt/en-4`. It adds four clarifications and no
  new rule:
  - `unsupported_calculation` applies when the same statistic exists for individual
    assets (per-asset volatility for portfolio volatility); records of other
    statistics, such as returns, do not change the reason.
  - `incompatible_measurement` needs a record of the check's own entity and metric.
  - Funding consequences hold under the check's funding policy. Without a policy, the
    check is undetermined with `missing_constraint`, whatever the obligation records
    show.
  - For a direct contribution, the weight is cited even when the gap is
    `scope_unknown`. Only a scope declaration of kind `unknown` limits the citation to
    scope and policy.

  The annotation guide is clarified the same way. No label, reference output or M06
  behavior changes, and both releases still verify.
- `en-3` files are kept aside under `stage-a-en3/` and `stage-b-en3/` and are not used.
- Stage A is repeated with `en-4` (same three cases and validity rule).
- **Stage B2** replaces Stage B: 24 development cases with seed `20260916`, drawn after
  excluding the 27 cases of the Stage A and Stage B samples. Those were inspected to
  revise the prompt. The runner option `--exclude-case-ids` removes them before sampling
  and records them in the manifest. The sample contains no inspected case and covers 16
  portfolios; 9 of its cases share a portfolio with an inspected case. Its labels
  include `unsupported_calculation` (3 checks), `scope_unknown` (4) and
  `missing_constraint` (1), so it exercises the clarified conventions.
- The `structured` control runs the same Stage B2 cases for all four pairs, so it
  needs no second round. The choice still uses `notes` only.
- **Stopping rule.** Stage B2 decides the choice under the rule above. If B2 shows
  another disagreement shared by every pair, it is analyzed and any prompt fix goes to
  M09, but the screen is not repeated again. The choice can be revisited only in M11
  with pilot evidence under the frozen protocol. This bounds prompt iteration on
  development cases.
- Commands (the owner runs them):

  ```bash
  scripts/run_model_screen.sh a glm-5.3-flash deepseek-v4.1-flash
  scripts/run_model_screen.sh b2 glm-5.3-flash deepseek-v4.1-flash
  SCREEN_PRESENTATION=structured scripts/run_model_screen.sh b2 glm-5.3-flash deepseek-v4.1-flash
  uv run python scripts/summarize_model_screen.py data/results/model-screen-0.2/stage-a
  uv run python scripts/summarize_model_screen.py data/results/model-screen-0.2/stage-b2
  ```

## Results

The owner ran Stage A and Stage B2 with `en-4` on 2026-09-15 (local time). All blocks
completed: 12 + 96 + 96 plan items, one attempt each, no retries, errors or output-cap
stops. The first Stage A attempt was interrupted at the keyboard and resumed with
`--rerun-failed`, which is the M07 block policy; the three interrupted blocks recorded
no result before the resumption. Every pair passed Stage A with 3 of 3 valid records.

**Stage A (3 cases, prompt `en-4`).** The three families that amendment 4 addressed
disappeared for three pairs, which answered all three cases exactly, with citations
and with M06 passed. `deepseek-v4.1-flash` with reasoning off answered 1 of 3: a sector
cap met where the reference has violated, and two citation omissions (a position weight,
an obligation due date).

**Stage B2 (24 uninspected development cases, seed `20260916`).** The choice uses the
`notes` rows.

| Model | Reasoning | Presentation | Valid | M06 passed | Exact | Exact + citation | Check status + gaps | Check support | Output tokens (median) | Seconds (median) |
|---|---|---|---|---|---|---|---|---|---|---|
| `deepseek-v4.1-flash` | on | notes | 24/24 | 21/24 | 24/24 | **23/24** | 1.000 | 0.994 | 3,722 | 11.3 |
| `glm-5.3-flash` | on | notes | 24/24 | 22/24 | 23/24 | **23/24** | 0.994 | 1.000 | 5,121 | 29.4 |
| `glm-5.3-flash` | off | notes | 24/24 | 22/24 | 24/24 | 22/24 | 1.000 | 0.988 | 5,050 | 31.2 |
| `deepseek-v4.1-flash` | off | notes | 23/24 | 14/24 | 16/24 | 14/24 | 0.951 | 0.945 | 1,212 | 3.4 |
| `glm-5.3-flash` | on | structured | 23/24 | 21/24 | 22/24 | 22/24 | 0.988 | 1.000 | 3,914 | 24.0 |
| `deepseek-v4.1-flash` | on | structured | 24/24 | 21/24 | 23/24 | 21/24 | 0.994 | 0.988 | 2,480 | 7.5 |
| `glm-5.3-flash` | off | structured | 23/24 | 20/24 | 22/24 | 21/24 | 0.988 | 0.994 | 3,941 | 27.4 |
| `deepseek-v4.1-flash` | off | structured | 23/24 | 16/24 | 16/24 | 16/24 | 0.951 | 0.970 | 1,150 | 3.3 |

**Choice.** Primary: **`deepseek-v4.1-flash` with reasoning on**. Robustness:
**`glm-5.3-flash` with reasoning on**. The two leaders tie at 23/24 `exact_cite` in
`notes`, and the pre-registered tie-break (`check_status_gaps`, then failed attempts)
gives `deepseek-v4.1-flash`: 1.000 against 0.994, with no failed attempt on either side.
The robustness model is the best pair of the other family. Both ran every block without
an availability or stability problem, so no override applies. A reasoning-on primary
makes thinking tokens part of the controlled token resource in M09–M11 (OD-03).

**What each leader missed.** The tie-break separates two different single-case misses,
and the disclosure matters more than the ranking:

- `deepseek-v4.1-flash`, reasoning on: every status and gap reason exact; one sector
  bound omitted two of the weights and mappings it must cite.
- `glm-5.3-flash`, reasoning on: every citation set complete; one direct contribution
  (`c-710d90c1f6`/`k07`) answered violated where the reference has undetermined with
  `conflicting_sources`. Two admissible total equity shares disagree (0.40 and 0.45) and
  both breach the 0.122 cap, so the model applied the "every resolution agrees" rule.
  This is the frozen rubric convention already recorded under `en-1`; M08 reports this
  case family separately and M14 states the convention.

`glm-5.3-flash` with reasoning off missed two citation sets and `deepseek-v4.1-flash`
with reasoning off failed 10 cases, mostly sector bounds and their citations, plus one
invalid record (gaps on a met check) and one stale volatility answered met.

**Stopping rule.** No disagreement was shared by all four `notes` pairs, so the rule does
not trigger and the screen is not repeated. Sector-bound citations are the one recurring
weakness, concentrated in the reasoning-off blocks.

**Presentation control.** `notes` is not harder than `structured` for these models: each
pair scored the same or better on `notes` (for example 23/24 against 21/24 for
`deepseek-v4.1-flash` with reasoning on). The extractor recovers 100% of these notes, so
the notes condition does not hide the values; it only removes the record fields around
them. This is a descriptive observation on 24 development cases, not an M08 result.

**Operational note.** `deepseek-v4.1-flash` answers in about a third of the time and with
roughly 70% of the output tokens of `glm-5.3-flash` at the same setting. Money is not a
criterion (OD-03), but token use is the controlled resource (C07), so M09 records it.

These figures are descriptive screening numbers on a small development sample, without
uncertainty estimates. They are not the M08 endpoint and must not be reported as model
results.
