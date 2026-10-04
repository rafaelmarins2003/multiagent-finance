# Arms of the bounded study (M09)

Date: 2026-09-15. Every arm answers the same frozen v2 packet under the same
contract, with the same task definition, and is scored by the same endpoint
([metric dictionary](metric-dictionary.md)). This document records what each arm
does, what it costs, and which differences between arms are intentional.

Implementation: [`src/mafin/baselines/`](../../src/mafin/baselines/). The arm label
in the analysis is `baseline@presentation` (for example `b1@notes`).

## What every arm shares

| Held constant | Where |
|---|---|
| Task definition and conventions (statuses, admissibility, gaps, observations, citations) | `mafin-diagnosis-prompt/en-4`, [prompts.py](../../src/mafin/diagnosis/prompts.py) (OD-02) |
| Evidence | The same packet, in the block's presentation (`structured` or `notes`, OD-01) |
| Output contract | `mafin-diagnosis-record/2`; the summary is derived by code, never by the model |
| Tools | None. No arm retrieves anything; the packet is all the evidence there is |
| Retry policy, temperature, output cap, timeout | Block settings recorded in the manifest (M07) |
| Verification | M06 runs on every arm's raw record and is reported separately |

Role addenda in the multi-agent and refinement arms assign responsibility only. An
arm that also changed the conventions would measure wording, not architecture.

## The arms

| Arm | Calls per case | What it is |
|---|---|---|
| `r0` | 0 | **Deterministic rule control.** Answers from the written rules with a template explanation. No model, no tokens, no provider failure. The attainable ceiling and the practical alternative, not a competitor |
| `b1` | 1 | **Strong single agent.** One call with the shared task definition and the full packet |
| `b2` | k (default 5) | **Self-consistency** (L08). k independent samples of `b1` — same prompt, same temperature, same evidence — aggregated per check |
| `x1` | 2 to 5 | **Self-Refine** (L09), the external published comparator: generate, self-feedback, revise, up to 2 rounds |
| `b3h` / `b3r` | families + 1 | **Task decomposition.** One analyst per constraint family, then a moderator that assembles. `h` runs one model everywhere; `r` routes families to the declared role models |
| `b4h` / `b4r` | up to 3 x families + 1 | **Decomposition with debate.** Each family answer is challenged once and revised before the moderator |
| `b3n` | 2 | **Role ablation** (M10): one analyst answers every check, the moderator still assembles. The information is unchanged |
| `b3i` | families + 1 | **Information ablation** (M10): the same roles, each analyst restricted to its family's records |
| `b3s` | k x families + 1 | **Extra-inference control** (M10): independent analyst samples per family, aggregated per check, no interaction. At k = 3 its call allocation equals `b4h`'s maximum before retries |

`r0` ignores the presentation, because it reads records: `r0@notes` and
`r0@structured` hold identical answers by construction. That is the point of an
oracle-input control, and it is disclosed rather than hidden.

### Deterministic control (`r0`)

It is not the M03 re-derivation and not the M06 verifier: those read the research
package or check a record afterwards. This arm answers the packet an LLM arm
receives, through the same plan, manifest, tracing and scoring path.

- **Can assess:** every check the plan states, under the written admissibility, bound
  and gap conventions.
- **Cannot assess:** anything the plan does not state; whether a policy is prudent;
  whether a case is realistic; what an investor should do. Its prose is a template.
- On release 0.2 development it is reference-exact on all 103 cases, with every
  component at 1.0 (`tests/test_scoring.py`).

### Self-consistency (`b2`)

The v1 pair changed prompt **and** temperature **and** sample count at once, so its
difference could not be attributed. Under the v2 contract `b2` is only a sample-count
variation of `b1`.

Aggregation is per check ([`aggregate.py`](../../src/mafin/baselines/aggregate.py)):
the plurality answer wins, ties go to the earliest sample, and the winning check keeps
the gaps, citations and observation of the sample that produced it. Nothing is
synthesized — an aggregate `undetermined` that no sample gave would need a gap reason
nobody stated. The full vote table is kept in the result, so disagreement is visible
and not only its resolution.

### Self-Refine (`x1`) — external method

Madaan et al., NeurIPS 2023 ([L09](literature-matrix.md)). Implemented from the
paper's description; no author code is used or reproduced.

- **Preserved:** one model with the same settings generates, critiques its own answer
  and revises it; iteration stops when the model asks for no change; every stage is
  charged to the budget.
- **Adapted:** our task definition and schema (shared by all arms); feedback is a
  structured concern list with packet evidence IDs, since free-text feedback could
  assert what no record supports; the stop signal is an empty concern list; the round
  limit (2) is declared before the run and never tuned per case.
- **Kept for inspection:** the initial answer and every round, so a refinement that
  made the answer worse is visible instead of hidden by its last round.
- The original pilot recorded `mafin-self-refine-prompt/en-1`. The repaired addendum
  is `en-2`, with its separate `mafin-review-prompt` version in the manifest.
  See the [repair history](reviewer-repair-plan.md) and
  [second declaration](reviewer-repair-iteration-2.md). Versions remain separate;
  the repaired method is not yet validated for the main experiment.

### Decomposition (`b3*`, `b4*`)

Decomposition is by **constraint family** — position limits, sector limits, total
exposure, risk statistics, funding — not by market-analysis persona: the task is
deciding an assessment plan's checks, so the divisible units are the checks. Families
partition the plan; a metric with no declared family forms its own, so a new metric is
never silently attached to an unrelated analyst.

Each analyst answers only its checks and returns them with citations and
observations. The moderator receives those structured reports, with evidence IDs, and
returns the record. The debate variant inserts one challenge per family and a
revision only when concerns are raised. Concerns must be grounded in packet evidence.

**The moderator's answer is the arm's answer.** When it departs from an analyst, the
departure is recorded in `moderator_deviations` and nothing is repaired: repairing it
would measure the repair, not the architecture. Aggregation in code, where it exists,
never overturns a state some analyst actually established; the deterministic control
is what decides whether a breach was established.

### Interventions (M10)

Three arms vary one factor each, so a result is attributable
([experiment matrix](experiment-matrix.md)):

- **`b3n` removes the roles, not the information.** Every check goes to one analyst
  who still sees the whole packet, and the moderator still assembles. Comparing it
  with `b3h` says whether specialization or assembly carries any effect.
- **`b3i` removes information, not the roles.** Each analyst sees the scope
  declaration, its checks' policies, the records of its own entities and the metrics
  its family needs — computed from the plan, never from labels. The case's reference
  is untouched: this restricts one agent's view, not the task. Each analyst's visible
  evidence IDs are recorded in the result.
- **`b3s` spends the debate's inference without the interaction.** Each family draws
  k independent analyst answers, aggregated per check by the same constraint-wise
  rule as `b2`. At k = 3 it matches B4h's maximum call allocation before retries.
  B4h skips revisions when there are no concerns, so realized calls and generated
  tokens differ. This control alone does not isolate interaction at equal
  expenditure. Report observed quality and generated-token budgets together.

## Budget

The controlled resource is **generated tokens** (C07), recorded per plan item by M07
and reported per arm by [`score_diagnoses.py`](../../scripts/score_diagnoses.py) next
to quality, never as a separate table nobody reads.

Accounting rules:

- Every stage counts: samples, feedback, revisions, analyst, challenger and moderator
  calls. Retries count. A truncated answer counts the tokens it produced, and the
  truncation is reported as a length stop.
- Reasoning tokens count when the provider reports them in usage. The screen's
  reasoning-on setting therefore raises this arm's budget, which is why the choice of
  setting is part of the arm definition ([model review](model-review.md)).
- System overhead — verification, aggregation, record building — generates no tokens
  and is reported as seconds, never as budget.
- An unknown token count is never read as zero: a total is reported as unknown when
  any executed item, including a failure, reported no usage.
- `r0` spends zero tokens by construction. Comparing it on budget is meaningless and
  it is excluded from budget-matched contrasts.

**Budget-matched comparison.** M11 sweeps a declared budget range rather than
enforcing a mid-run cap: `b2` is run at several sample counts, so a decomposition arm
can be compared with the single-agent arm at a similar generated-token level, and the
quality-versus-budget curve is reported instead of one point. The
[analysis plan](analysis-plan.md) fixes the contrasts; nothing here is an experiment.

## Execution status and description correction — 2026-09-22

The original 700-item pilot is complete; see its [review](pilot-review.md).
The first reviewer repair failed its development gate; the second passed all 112
validation outcomes without case failures. There are no final-split results. The
protocol is privately frozen with B2 levels 1/2/3, reusing B1 at k=1. With two
complete samples, k=2 selects the first on ties; it is not a majority improvement.
Accounting/3 includes failed cases and every linked resume in expenditure.
The call-count wording above corrects an overstatement: conditional revisions
were already implemented. No arm behavior or old output is changed by this
documentation correction.
