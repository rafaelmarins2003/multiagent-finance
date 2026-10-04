# Defining portfolio diagnosis before changing the agents

Date: 2026-09-10. Repository reviewed: `be03b3a152ce6095bed1b3d0b2c27f9bd3c36ebd`.

Status: research design and proposed contract. This document does not change the
running agents, establish expert agreement, or report a new LLM experiment. The
[companion cases](diagnosis-cases.json) are synthetic semantic examples with
stipulated inputs and expected answers, not independently annotated financial data.

Refinement (2026-09-13): the [M02 task specification](task-specification.md) fixes
the first study's reader, supported assessment families, six further worked cases,
and expected policy/evidence interventions. The [contribution plan](contribution-plan.md)
defines the research questions and evidence requirements. This contract supplies
the general semantics; M02 narrows the initial experimental scope. Neither changes
the current runtime or replaces M03's independent reference review. Update: no
reviewers were available, and the [M03 scope decision](scope-decision.md) restricts
the initial study to synthetic constraint/evidence reasoning.

## Decision

Separate three questions in the primary research output:

1. What exposure or risk characteristic can be established from this evidence?
2. Which explicit investor constraints does it meet or violate?
3. Which assessments remain unresolved, and exactly what prevents a conclusion?

Use **diagnosis of an equity allocation against declared investor constraints** as
the first research scope. Permit whole-investment-portfolio conclusions only when
the corresponding scope and evidence are explicitly supplied. Retain a summary
status for presentation, derived from the detailed findings rather than chosen
freely by an LLM.

This is a meaningful clarification of the task. It does not by itself demonstrate
that multiple agents are necessary or improve diagnosis.

## What the existing design gets right and leaves ambiguous

The original design is not devoid of these distinctions. `RiskAnalysisOutput`
already separates `overall_risk`, `profile_alignment`, and `data_gaps`; the final
diagnosis retains a textual `profile_alignment`. The prompts also prohibit treating
missing data as financial losses. These are useful foundations.

The main problems occur at the final decision and its evaluation:

| Current element | Actual limitation |
|---|---|
| `estavel` | Combines compatibility with an assertion about absence of important risks; it is not a measured claim about price stability. |
| `atencao` | Lacks an operational threshold separating it from the other classes. |
| `risco_elevado` | The moderator defines it relative to the investor, so it already overlaps with suitability rather than denoting purely intrinsic asset risk. |
| `desalinhada` | Can coexist with elevated risk and missing evidence. No rule establishes which label wins. |
| `inconclusiva` | Applies to the entire diagnosis, although only some assessments may lack evidence. |
| Free-text factors | Do not identify which constraint, quantity, scope, or evidence establishes a violation. |
| `confidence` | A model-reported number; neither schema validation nor agreement between agents makes it a calibrated probability of correctness. |
| Weights summing to one | Establish normalization within the supplied list, not that the list contains all the investor's assets. |

See [output schemas](../../src/mafin/schema.py),
[moderator](../../src/mafin/agents/moderator.py),
[risk agent](../../src/mafin/agents/risk.py), and
[portfolio inputs](../../src/mafin/data/portfolio.py).

A single categorical output is not inherently invalid. It could be a legitimate
triage label if its target, precedence, and reference labels were defined. The
current protocol does not provide those definitions. Consequently, two systems can
agree on the underlying facts but choose different labels, or agree on a label for
incompatible reasons. Counting their agreement cannot resolve that ambiguity.

This inspection establishes a specification and construct-validity problem. It
does **not** establish that every historical diagnosis was financially wrong. The
enriched snapshots, individual results, and traces are absent from this checkout,
and those answers were not independently adjudicated here. The static 43-portfolio
corpus does exist under `examples/portfolios/`; saved provenance identifies the
20 enriched case IDs. The [M01 inventory](evidence-inventory.md) documents this
distinction and corrects the earlier, broader statement that case artifacts were absent.

## Domain grounding and boundaries of the claim

Brazil's CVM Resolution 30 distinguishes investment objectives, financial
circumstances, and knowledge of risks. Its article 3 includes the intended holding
period, risk preferences, investment purpose, declared income and assets, and future
resource needs. The current three-field profile covers only part of that
information. This supports making the research claim narrower than a comprehensive
client suitability assessment.
[CVM Resolution 30, consolidated text, article 3](https://conteudo.cvm.gov.br/export/sites/cvm/legislacao/resolucoes/anexos/001/resol030consolid.pdf).

Risk willingness and ability to absorb losses are distinct inputs in the European
suitability framework as well. This is comparative domain evidence, not a claim
that European requirements govern this Brazilian research prototype.
[ESMA, MiFID II article 25(2)](https://www.esma.europa.eu/publications-and-data/interactive-single-rulebook/mifid-ii/article-25-assessment-suitability-and).

A categorical self-description is also not a validated measurement of risk
tolerance. Grable and Lytton developed a multidimensional assessment instrument;
their study motivates taking profile measurement seriously but does not supply
universal portfolio concentration or volatility limits for our three categories.
[Grable and Lytton, Financial Services Review, 1999](https://openjournals.libs.uga.edu/fsr/article/view/3890).

Our design inference is to make constraint provenance explicit. A limit may come
from a declared investment policy, a documented adviser assessment, or a synthetic
benchmark policy. An LLM must not invent a percentage from the word
`conservative`. Research authors must justify benchmark limits and seek domain
review before presenting them as realistic suitability rules.

The resulting output means **alignment with the specified constraints over the
specified scope**. It does not establish optimality, profitability, capital
preservation, or satisfaction of all dimensions of a regulated suitability process.
Declaring a constraint is not proof that the constraint itself is prudent.

## Target definition

Given a portfolio slice `P`, scope `S`, dated evidence `E`, and a versioned set of
investor constraints `C`, return:

`diagnosis(P, S, E, C) = (risk_observations, constraint_checks, evidence_coverage)`.

For the initial implementation, restrict holdings to long-only, unlevered equities
and weights within the supplied slice. Borrowing, derivatives, short positions,
and indirect fund exposures require a later exposure model; the current normalized
weights cannot represent them adequately.

### Portfolio scope is part of the input

| Field | Meaning |
|---|---|
| `scope.kind` | `equity_sleeve`, `whole_investment_portfolio`, or `unknown`. An equity sleeve is the equity allocation within a broader portfolio. |
| `scope.weights_basis` | Initially `reported_slice`: each weight has that slice as its denominator. |
| `scope.complete_for_declared_scope` | Whether the supplied holdings exhaust the declared slice; require an explicit declaration and provenance. |
| `scope.equity_fraction_of_total` | Optional value in `[0, 1]`, with source and valuation date. Needed for total equity-allocation checks. |
| `scope.total_basis` | Definition of the denominator, initially total investable financial assets; it must match the constraint. |
| `scope.other_assets` | Optional allocation information. Unknown is different from zero or cash. |

An all-equity list can represent the whole investment portfolio, but only through
an explicit scope declaration. A broader whole portfolio containing other asset
classes requires expanding the input representation before full portfolio checks.

Example: a stock with weight `0.40` in an equity sleeve representing `0.10` of total
investable assets contributes `0.04` of those assets. If the same list is the whole
portfolio, its weight is `0.40` of the total. If the sleeve share is unknown, that
conversion is unavailable. Neither the 4% contribution nor a small equity share
establishes that the entire financial situation is suitable; other exposures and
obligations remain relevant.

Product-level and portfolio-level evaluation also differ in ESMA's examples, which
require explanations to connect the investor information to the assessment rather
than use generic statements of compatibility.
[ESMA suitability-report Q&A 1765](https://www.esma.europa.eu/publications-data/questions-answers/1765).

Legacy records must migrate to `scope.kind = unknown` unless their original sources
establish a scope. Do not silently assume `whole_investment_portfolio`, and do not
renormalize an incomplete list into a purported complete allocation.

### Investor inputs and explicit constraints

Retain the existing risk-tolerance label and objective text as descriptive context.
Replace ambiguous horizons with a date or duration, and link obligations to the
assets intended to fund them. Keep willingness to take risk separate from financial
capacity when the latter is included in the task.

Every assessable constraint needs:

- `constraint_id`, `dimension`, and the entity or allocation to which it applies;
- a metric and measurement definition, operator, limit, unit, and denominator;
- `scope`, effective date, and any validity period;
- `source_kind`, `source_ref`, and `policy_version`;
- whether it is mandatory or a soft preference.

Examples include a maximum position weight within the equity sleeve, a maximum
total equity allocation, or a cash amount that must be available by a stated date.
Position concentration and issuer concentration are different metrics: combining
share classes or related instruments requires an issuer mapping.

Do not equate a stated maximum tolerable loss with annualized volatility. They have
different units of interpretation and require different assessment methods. A
historical drawdown observation is likewise not a guarantee about future losses.

Soft preferences may generate observations or tradeoffs. They cannot cancel a
known mandatory violation. Undefined requirements remain explicitly unassessed;
they must not quietly disappear from a comprehensive alignment claim.

### Observations precede suitability judgments

An observation records `observation_id`, entity, metric, value or interval, unit,
scope, period, calculation method, and evidence references. Its nature is explicit:
`measured`, `estimated`, or `qualitative`. An unavailable observation states why it
cannot be computed. Risk is multidimensional; the first version should not require
a universal low/moderate/high score.

Weights and sector mappings support concentration descriptions. They do not alone
establish future loss probabilities. Individual stock volatilities do not determine
portfolio volatility without the dependence structure. The current price provider
returns per-ticker statistics and discards the return series; portfolio volatility
therefore needs additional data or must remain unassessed. In the usual covariance
formulation, portfolio variance is `w.T @ covariance @ w`, with an explicitly defined
window, adjustment, annualization, and portfolio construction convention.
[CFA Institute, Portfolio Risk and Return: Part I](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/portfolio-risk-return-part-1).

An analytical example makes the missing information concrete: two equally weighted
stocks each with 30% volatility have portfolio volatility of 30% at correlation
`+1`, approximately 21.2% at correlation `0`, and 0% at correlation `-1` under this
idealized variance model. The individual volatilities and weights are identical in
all three cases. The missing correlation is consequential, not merely an optional
source of explanatory detail.

For a fixed portfolio, evidence set, and measurement window, changing only an
investor's permitted volatility changes a constraint judgment, not the measured
volatility. If the requested measurement horizon changes, a newly specified
statistic may also change: these are distinct interventions in an experiment.

### Each judgment has its own evidence requirements

Each `constraint_check` contains its constraint ID, observation IDs, status,
evidence references, explanation, and unresolved requirements. Status is one of:

- `met`: admissible evidence establishes compliance with that constraint;
- `violated`: admissible evidence establishes a breach;
- `undetermined`: a required datum, policy definition, or scope is unavailable or
  unusable;
- `not_applicable`: the protocol establishes that the constraint does not apply,
  with an explicit reason. This is not a substitute for missing data.

Evidence admissibility depends on source provenance, entity/metric/unit matching,
temporal validity, scope, and the calculation's input coverage. Record reason codes
such as `missing_input`, `missing_constraint`, `stale_input`, `conflicting_sources`,
`scope_unknown`, `incompatible_measurement`, and `unsupported_calculation`.

A referenced source existing somewhere in the snapshot is insufficient. The source
must support this particular claim and be in the evidence made available to that
experimental arm. Derived evidence stores the formula and its input references.
An agent statement is not a substitute for primary input evidence.

With incomplete information, distinguish a usable bound from an unavailable exact
value. A known sector weight already above a cap establishes a violation even if
some other sectors are missing. A partial sum below the cap generally cannot
establish compliance. Declare the bound's scope and assumptions.

Evidence sufficiency is local. News is unnecessary for a position-weight check.
Removing news must not invalidate a supported concentration finding. Conversely,
missing an allocation denominator can prevent a whole-portfolio allocation check
even when all the stock prices are known.

### Derive the summary from a fixed assessment plan

The input protocol declares the required constraints before any agent runs. The
model cannot improve apparent completeness by omitting difficult checks.

| Required applicable checks | `alignment.status` | Constraint evidence coverage |
|---|---|---|
| At least one `violated` | `violations_found` | `complete` or `partial`, depending on other checks |
| All `met`, with at least one required applicable check | `no_violations_found` | `complete` |
| No violation established and at least one `undetermined` | `undetermined` | `partial` or `none` |
| No required applicable checks or no defined assessment policy | `undetermined` | `none` |

`no_violations_found` always names the constraints and scope it covers. It must not
be rendered as an unrestricted assertion that the investment is safe or suitable.
A known violation and unresolved checks coexist: for example,
`violations_found + partial` preserves both facts.

Compute coverage over required applicable checks: `complete` if all are decidable,
`partial` if some are decidable, and `none` if none are decidable. No checks means
`none`, not a vacuous success. Report coverage of risk observations separately if
needed. Missing optional information must not alter the constraint denominator.

Parsing errors, provider failures, and invalid inputs belong to an operational
status. They are not financial abstentions and must not be relabeled `undetermined`.
After an operational failure, partial artifacts can be retained without presenting
them as a completed diagnosis. Conflicting constraints require input clarification
or protocol adjudication, not arbitrary selection by a moderator.

Selective-prediction research provides a precedent for evaluating abstention
alongside error and coverage. Here, classification error must not be confused with
financial investment risk, and this contract does not inherit a statistical
guarantee from that literature.
[Geifman and El-Yaniv, NeurIPS 2017](https://proceedings.neurips.cc/paper_files/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html).

## Worked example

All quantities and limits in this example are hypothetical benchmark inputs, not
recommended investment limits. A complete equity sleeve has weights 40%, 35%, and
25%. A stipulated portfolio volatility estimate is 30% annualized over a specified
window. The investor policy permits a 50% position weight and 40% volatility for
that same sleeve and measurement convention.

The output contains two observations, two `met` checks, and
`no_violations_found + complete` for those checks. It still does not establish the
investor's overall financial suitability. If a benchmark calls 30% volatility
"high," that descriptive tag requires its own rubric and remains high for both
investors below.

Change only the permitted volatility to 20%: the observed volatility stays 30%, the
volatility check becomes `violated`, and the summary becomes `violations_found`.
Remove the volatility evidence instead: the position check stays `met`, the
volatility check becomes `undetermined`, and coverage becomes `partial`.

Finally, reduce the permitted position weight to 30% while keeping volatility
missing. The position breach remains established, so the correct summary is
`violations_found + partial`. A single global "inconclusive" label would hide a
decision-relevant finding.

## Acceptance cases and what they establish

The [12 companion cases](diagnosis-cases.json) cover permissive and restrictive
policies on identical observations, evidence removal, a violation with another
unresolved check, whole-portfolio versus sleeve allocation, an unknown denominator,
stale evidence, exact-boundary comparison, irrelevant missing news, and an absent
constraint policy.

In that compact fixture format, the base constraints are templates. A case's
`required_constraints` selects its assessment plan; limit and observation overrides
apply by ID. Evidence admissibility is stipulated for these semantic examples.
In particular, the stale-data case tests the consequence of inadmissibility, not a
date-parsing or freshness-detection implementation.

Their expected outcomes are derived from the definitions here. They test semantic
consistency and arithmetic; they do not validate the realism of the policies or
prove diagnostic performance. Finance reviewers must separately assess whether
the task, case construction, and rules represent useful investor-alignment work.

Before real experiments, also test:

- duplicate instruments, weight totals, contradictory scope declarations, and units;
- known sector-limit violations from lower bounds versus unjustified passes;
- missing risk capacity or funding obligations when these are required;
- horizons and cash needs without unsupported assumptions about equity safety;
- explanatory claims with the correct number but wrong ticker, sign, or date;
- operational failure handling and rejection of nonexistent evidence references.

Measure constraint-level errors, false and missed violations, unsupported claims,
and appropriate/unnecessary abstention. Counterfactual evaluation must include both
expected changes and expected invariances. A model that flips every label is not
necessarily personalized. The old five-class scores are not directly comparable
to these new targets.

## Minimum implementation sequence

| Order | Concrete change | Repository impact and completion criterion |
|---|---|---|
| 1 | Add versioned scope and constraint inputs, plus a separate versioned diagnosis contract. | `data/portfolio.py`, a dedicated diagnosis module, and fixtures. Preserve old records as v1; unknown facts stay unknown. Validate measurement units, dates, IDs, and applicable scope. |
| 2 | Carry context through every input path. | `data/snapshot.py`, `graph/state.py`, `scripts/run_baselines.py`, workload generation, and compacted prompts. A round trip must retain scope, policy version, and evidence IDs. The current workload loader rebuilds an empty evidence state, so editing only Pydantic classes will not work. |
| 3 | Compute simple observations and rule checks deterministically. | Start with position weights, known sector weights, and declared total equity share. Require a return-series/covariance implementation before enabling portfolio-volatility checks on real inputs. Add admissibility checks and summary derivation. |
| 4 | Integrate the new contract into B1 and one homogeneous specialist arm. | Update prompts, risk analysis, and moderation together. Give both arms the same evidence and definitions. Preserve references through specialist summaries. Apply a common verifier after generation. |
| 5 | Update aggregation and evaluation. | `baselines/single.py`, result summaries, metrics, reports, and tests. B2 needs constraint-wise adjudication, including an explicit treatment of disagreement; majority voting must not overwrite a deterministically established breach. Retain raw samples and raw versus verified outputs. |
| 6 | Validate the study target, then scale experiments. | Domain-review the rubric and label realistic cases independently. Freeze the protocol, run a pilot, and only then add debate/routing comparisons. Rewrite manuscript claims to match the implemented and evaluated task. |

Store `diagnosis_schema_version` and `assessment_policy_version` in results and run
manifests. Do not automatically translate old classifications into the new targets:
they do not contain enough structured information for a lossless migration.

For causal architecture experiments, all arms must receive equivalent allowed
evidence, definitions, and tool access. If a deterministic verifier repairs outputs,
report the raw model output and the verified system output separately. Otherwise a
perfect rule layer could conceal errors and make architectures appear equivalent.

## Does this leave a useful role for an LLM?

Simple arithmetic threshold checks do not require an LLM, and the deterministic
baseline should solve them exactly. They make an effective diagnostic control, but
a paper claiming multi-agent superiority on those checks alone would be weak.

The remaining empirical question is whether LLMs help extract and connect relevant
evidence, explain constraints, distinguish material gaps, and handle reviewed
qualitative findings without adding errors. Structured, precomputed inputs can
initially isolate explanation and judgment quality. A later extraction study can
use text documents, with extraction errors measured separately.

The study makes sense if its contribution is a well-defined, evidence-grounded
evaluation of investor-constraint diagnosis. Splitting a JSON field into three
fields is an enabling change, not sufficient research novelty. Whether specialist
agents or debate improve that task remains an experimental question.
