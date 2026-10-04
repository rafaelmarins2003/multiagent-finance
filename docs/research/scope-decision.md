# M03 — Bounded-scope decision without independent financial reviewers

Date: 2026-09-13. Status: adopted design decision that closes M03 through the
alternative path in [TODO.md](../../TODO.md). It restricts planned claims and
endpoints. It reports no experiment, model output or human review.

## Decision and trigger

On 2026-09-13 the project owner stated that no reviewers with finance experience
(portfolio risk, investment policy or suitability) are available to annotate cases
independently. Nobody was contacted by tools. Independent domain review is therefore
not performed; its absence is a study limitation, not a substitute review.

The initial study becomes a **bounded study of synthetic constraint/evidence
reasoning**. It asks whether methods produce check-level diagnoses matching an exact
reference derived by written rules from stipulated input packets, including correct
local abstention, evidence links and counterfactual behavior. It makes no claim
about realistic financial judgment, explanation quality or reader benefit.

## What the synthetic reference can support

"Verifiable" means a third party can recompute the component from the frozen input
packet using the [annotation guide](annotation-guide.md)'s written rules. The
repository's [re-derivation](../../src/mafin/research/rederive.py) is one such
implementation. It was written on the same AI-assisted author side as the labels,
with the labels visible. It therefore demonstrates rule consistency, not an
independent judgment of whether the rules are financially appropriate.

| Reference component | How it is verified now | Use in the bounded study |
|---|---|---|
| Check state (`met`/`violated`/`undetermined`/`not_applicable`) | Re-derived from inputs for all 54 checks; 0 disagreements | Primary |
| Gap reason and required input | Re-derived for all 15 undetermined checks | Primary |
| Observation identity and bounds | Re-derived, including sector intervals and direct contributions | Primary |
| Minimal support set per check | Re-derived under one documented convention per packet shape | Primary, with a sensitivity analysis (see below) |
| Summary and coverage | Derived from checks by the validator | Primary |
| Nine counterfactual transitions/invariances | Validated against labels | RQ2/RQ3 |
| 55 required explanation meanings; prohibited claims | Author prose; not mechanically re-derivable; no agreement measured | Development anchors only, unless M04 represents them as structured units scored mechanically |
| Case realism, policy prudence, materiality, reader usefulness | Would require domain review or a user study | Not supported |

## Claims removed or restricted

These claims must not appear in plans, the README or the manuscript unless
the required evidence is later obtained through a dated amendment:

1. Independently judged or professionally assessed financial explanation quality,
   including an "adequate diagnosis" judged by reviewers.
2. Financial realism of the cases, policies, limits, source precedence or freshness
   conventions. They remain stipulated benchmark conventions.
3. Domain-validated materiality anchors, and the M02 margins (5 percentage points
   of benefit, 1 point of error) as financially important to investors.
4. LLM explanations add value for a reader beyond deterministic templates. That
   needs blind human assessment, which this study does not provide.
5. Usefulness to advisers or investors, which already required a separate user study.
6. Inter-annotator agreement, an expert-reviewed benchmark or a domain reference.
7. Generalization from stipulated packets to real portfolios or elicited policies.

Retained, within the synthetic bounds: an inspectable benchmark with exact rule
references; RQ1 on verifiable diagnostic correctness; RQ2 constraint sensitivity
and invariance; RQ3 local abstention and preservation of established breaches;
RQ4 debate against equivalent extra inference; reproducibility.

## Revised primary question and endpoint

**RQ1 (bounded):** With the same permitted synthetic evidence packet, observation
tools, underlying model and total generated-token allowance, does task-based
multiagent decomposition increase the proportion of **reference-exact diagnoses**
over a strong single-agent strategy, without prespecified increases in
false-violation or missed-violation rates?

A diagnosis is **reference-exact** only if all of the following hold:

1. It is a valid output under the frozen schema. Operational failures count as not
   exact and are also reported separately.
2. Every planned check appears once, with the reference state.
3. Each check cites at least one complete reference support set. Citing an ID
   absent from the packet fails; extra valid IDs are reported as citation precision.
   Every arm is told the support convention
   ([OD-02](decision-log.md#od-02--share-the-citation-support-convention-with-every-arm)).
4. Each `undetermined` check reports the reference gap reasons; decided checks
   report none.
5. Every structured observation asserted matches a reference observation's identity
   and bounds. Asserting an exact value for an interval, or an observation without
   a reference counterpart (such as portfolio volatility from one stock), fails.
6. The summary and coverage follow from the output's own checks and match the reference.

The endpoint and every component below are implemented in
[`scoring.py`](../../src/mafin/analysis/scoring.py) and defined in the
[metric dictionary](metric-dictionary.md) (M08, 2026-09-15).

Report separately: the full 4×4 check-state confusion matrix, false violations,
missed violations, unwarranted decisions, unnecessary abstentions, wrong
non-applicability, gap-reason, citation and observation errors, and operational
failures. Support-set conventions are author-defined, so M08/M11 must prespecify
the endpoint both with and without gate 3 as a sensitivity analysis.

Generated prose is preserved and reported descriptively. Prose-level factual errors
can be a secondary measure only through the M06 verifier. M06 must first measure
that verifier's false alarms and misses on synthetic claims labeled by the author
against stipulated facts, with that labeling disclosed. No LLM judge is used: its
required agreement with independent human annotations cannot be measured.

The M02 margins remain planning values. M11 must freeze margins justified by
pilot precision and explicitly stated author assumptions about error costs, and
describe them as such rather than as validated financial importance.

## Consequence for the deterministic control (C11)

The packets are structured and the reference is rule-derived. A correct rule
implementation on the same packet is expected to attain the reference-exact
endpoint; the M03 re-derivation shows this for all 28 development cases. The
bounded study cannot claim that LLMs outperform or should replace deterministic
checks on this task. The retained question is how reliably LLM methods perform
verifiable constraint/evidence reasoning, and which errors each method makes, with
the deterministic control as an attainable ceiling and practical alternative.

**Decision point S1, due before M09 builds the decomposition arm:** using M04/M05
evidence, decide whether that reliability benchmark is a sufficient contribution.
The alternative is to also present the same stipulations as source-linked
Portuguese notes, a separately documented reading intervention, compared against
the structured deterministic control as an oracle-input baseline. Neither option
is selected here; C11 requires recording the choice before expanding agents.

**Resolved 2026-09-13 ([OD-01](decision-log.md#od-01--resolve-s1-add-an-english-text-note-reading-condition)):**
the owner chose the notes option, written in English. The structured records remain
a control condition and the deterministic control's input.

The M03 re-derivation must not become the M06 observation layer or the M09
deterministic control. Those must be implemented separately on the v2 schemas;
agreement between them is a software cross-check. A shared implementation would
make the control's score a tautology and hide reference errors.

## Effects on downstream tasks

| Task | Change under this decision |
|---|---|
| M04 | Output must represent checks, gaps, support sets and structured observations well enough to score the endpoint mechanically. Define or reject each shape the re-derivation reports as unsupported before it enters a dataset. |
| M05 | Primary claim needs stipulated packets, not market truth. If public holdings or market-derived values seed packets, their temporal-availability rules still apply. Final cases need unseen template families; development gold is public. |
| M06 | Verifier error analysis uses author-labeled synthetic claims, disclosed as such. |
| M08 | Implement the reference-exact scorer and its components. A human rating pipeline and agreement statistics are not required for the primary endpoint; LLM judges are excluded. |
| M09 | Deterministic control expected at the ceiling; resolve decision point S1 first. |
| M10 | Designs unchanged; outcomes use the exact endpoint components. |
| M11 | Freeze margins, support-set sensitivity analysis and the bounded claim wording. |
| M12 | No explanation-quality or reader-benefit result can be reported. |
| M14 | Title, abstract and limitations state the synthetic scope and the absence of domain review. |

Revised working title: **Verifiable Constraint and Evidence Reasoning in Synthetic
Equity-Allocation Diagnoses: Evaluating Single-Agent and Multiagent LLM Methods**.
Use a results-specific title only after M12.

Venue implication: the [venue assessment](venue-assessment.md) described ICAIF as a
stronger fit after independent financial review; that condition is not met.
BRACIS General Applications and ENIAC remain plausible categories for a bounded
evaluation. Recheck future calls before choosing.

## Reopening domain review

- Before the M11 freeze, qualified reviewers can be added through a dated amendment
  using the existing guide, form and annotation format. They must label a fresh
  subset without author gold. Removed claims return only with that evidence.
- After the freeze, review results form a separately labeled secondary analysis.
  Final-test outcomes must not decide which claims to reinstate.
- Labels stay `synthetic_rule_derived` and `not_reviewed`; nothing in this decision
  relabels them.

Constitution impact: C01's requirement that domain review refine the contract
before the main experiment is amended in TODO.md with this date and rationale.
C05 and C10 are unchanged. Claims involving realistic financial judgment still
require independent annotation.
