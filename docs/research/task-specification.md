# M02 — Research task specification

Date: 2026-09-13. Design version: `equity-constraint-diagnosis/0.2`.
Status: specified; not implemented, independently annotated, or experimentally
validated. This refines the [diagnosis contract](diagnosis-contract.md) for the
first new study. The runtime remains v1. The [contribution plan](contribution-plan.md)
defines the questions and evidence needed to make claims about this task.

M03 implementation note (2026-09-13): the [annotation guide](annotation-guide.md)
now specifies check granularity, admissibility and review anchors. Its
[synthetic development references](reference/README.md) implement those conventions.
No finance reviewers are available. The [bounded-scope decision](scope-decision.md)
limits the initial study to synthetic constraint/evidence reasoning, so the
domain-review steps below are not performed.

## Intended use and reader

Produce a draft explanation for a portfolio reviewer who has a declared equity
allocation, an investor's explicit policy, and a dated evidence packet. The reader
should be able to identify a supported breach, verify why it is a breach, see what
remains unknown, and request the specific information needed to finish a check.
An investor may read the reviewed report; direct automated investment advice is
outside this study. Actual improvements in investor comprehension or adviser
productivity require a separate user study.

Working task name: **evidence-supported diagnosis of equity allocations against
declared investor constraints**. Portuguese: **diagnóstico de alocações em ações
frente a restrições declaradas do investidor, com evidências verificáveis**.

The financial motivation is narrower than comprehensive suitability: objectives,
financial circumstances, and investor knowledge are distinct dimensions in
[CVM Resolution 30, article 3](https://conteudo.cvm.gov.br/export/sites/cvm/legislacao/resolucoes/anexos/001/resol030consolid.pdf).
Risk-tolerance measurement also needs more justification than a category assigned
from a portfolio's composition
([Grable and Lytton, 1999](https://openjournals.libs.uga.edu/fsr/article/view/3890)).
Our design inference is to test declared policies without claiming to validate
their prudence, infer an investor's psychology, or certify regulatory compliance.

## Fixed scope for the first study

| Element | Included | Boundary |
|---|---|---|
| Holdings | Long-only, unlevered, directly held Brazilian listed equities; instrument IDs and dated weights | No shorts, derivatives, funds, indirect exposure, borrowing, or execution decisions |
| Allocation | A declared equity sleeve; an explicitly complete all-equity investment portfolio is a special case | Unknown scope stays unknown; normalization does not establish completeness |
| Other assets | Optional dated aggregate equity share and declarations needed to interpret its denominator | No holdings model or full risk model for bonds, property, pensions, or other asset classes |
| Investor information | Explicit constraints, dates, provenance, objectives and contextual profile labels | No universal policy inferred from conservative/moderate/aggressive; no capacity inferred from willingness |
| Evidence | Frozen structured records and short, source-linked evidence notes available by the cutoff | No live web search during evaluation; no unconstrained document extraction in the primary study |
| Output language | Portuguese for the initial benchmark, with stable language-neutral schema IDs. **Superseded 2026-09-13 by [OD-01](decision-log.md#od-01--resolve-s1-add-an-english-text-note-reading-condition): English from benchmark release 0.2** | English results do not establish multilingual model performance |
| Time | One diagnosis at a declared cutoff, with separately specified measurement windows | No future returns, trading backtest, forecasts, or dynamic portfolio optimization |

The 43 legacy portfolios can inform development case construction, subject to
source checks. Their author-assigned profiles, assumed weights and unknown scope
are not real investor assessments. The 12 original semantic examples and examples
below are public development material; neither may be relabeled as held-out tests.
M05 must keep their template families out of the final evaluation split.

## Input and output contract

One case is `(P, S, C, E, A, t)`:

- `P`: holdings, instrument identity, weights or usable bounds, and their provenance.
- `S`: declared scope, denominator, completeness and any total-equity conversion.
- `C`: versioned explicit constraints, mandatory status, operators, limits, units,
  scope, dates, and policy source. Narrative context cannot silently amend them.
- `E`: permitted evidence with stable IDs, entity, metric, unit, denominator,
  observation window, availability and retrieval times, source, and derivations.
- `A`: a fixed assessment plan naming checks and explanation requirements. Missing
  policies and unsupported assessments remain visible; agents cannot omit them.
- `t`: the diagnosis cutoff. Acquisition time and financial observation time differ.

Return observations, individual constraint checks, linked evidence, unresolved
requirements, and a summary derived from the checks. Each check is `met`,
`violated`, `undetermined`, or justified `not_applicable`. Missing policy does not
mean not applicable. A breached check can coexist with unresolved checks.

Record execution status separately. Invalid inputs, parsing failures, timeouts and
budget exhaustion are operational outcomes, not financial abstentions. All assigned
cases remain in experiment accounting, including those without valid output.

Every explanation must connect a specific observation to a specific policy, with
the correct entity, unit, date, scope and denominator. It must distinguish an
observed exposure, a policy breach, a scenario assumption and an evidence gap.
Any proposed information request must name the unresolved check it would help
resolve. Generic advice to obtain more data is insufficient.

## Assessment families and their reference construction

These are benchmark capabilities, not recommended investment limits. M03 supplies
reviewed policy instances and boundary conventions; M04 implements their types.

| Family | Inputs and admissible conclusion | Independent reference |
|---|---|---|
| Position concentration | Dated instrument weights and a position cap using the same denominator | Exact comparison, including equality and explicitly supported bounds |
| Issuer/sector concentration | Weights plus dated issuer/sector mapping and policy scope | Aggregate mapped weights; incomplete mapping can establish a lower-bound breach but generally not a pass |
| Total equity allocation | Complete equity-share declaration over the policy's total-asset basis | Compare declared share; unknown total basis/share leaves this check unresolved |
| Historical risk constraint | A reproducibly computed or explicitly stipulated portfolio statistic, with the policy's exact method/window | Compare like measures; per-stock volatility alone does not establish portfolio volatility |
| Funding-policy condition | A dated obligation linked to this sleeve and an explicit policy about how it may be funded | Check the stipulated condition; a short horizon by itself does not prove a universal equity-policy breach |
| Evidence sufficiency | Required inputs and documented source/date/scope rules for each assessment | Adjudicated admissibility and dependency map, constructed before model evaluation |

Historical volatility/drawdown checks are conditional on supplying their actual
required data and calculation conventions. M06 must either implement them properly
or M11 must exclude those subfamilies explicitly. A statistic stipulated in a
synthetic fixture tests interpretation, not market-risk estimation. Future loss
probability and capital-preservation guarantees remain outside the task.

Funding conditions initially use explicit synthetic policy clauses, such as a
prohibition on funding an identified near-term obligation from this sleeve. We do
not model equity liquidation proceeds, settlement, taxes or liability adequacy.
Unstructured or ambiguous clauses require clarification, not an invented hard rule.

## What is being tested beyond arithmetic

Use a shared, deterministic observation layer for all arms. The model's candidate
contribution is selecting and connecting relevant facts, explaining combined
findings without contradictions, distinguishing useful from irrelevant missing
evidence, and explaining the consequence of scope or policy changes. Structured
claims and prose are both evaluated: a correct JSON verdict does not excuse an
unsupported sentence.

Evidence notes may state coverage, provenance or policy context, but cannot contain
gold labels or benchmark construction cues. Use the same frozen packet and tool
access across arms. Do not hand one arm an annotated rationale while another sees
only raw holdings. Any evidence filtering is part of the measured method.

A deterministic checker with well-designed report templates is a mandatory strong
control. Templates may already explain the whole bounded task adequately. That is
a serious possibility, not a baseline to handicap. If they do, we should retain the
useful software and revise the LLM contribution before expanding agents. Any later
document-extraction task must be introduced explicitly and evaluated separately.

The main comparison will preserve raw model judgments and explanations as well as
verified system outputs. Repair counts and rejected claims must be reported. A
verifier cannot silently turn identical final reports into evidence that all raw
models reasoned correctly. Purely numerical matching is inadequate for verifying
entity, sign, source date or what was actually shown to an arm.

## Worked development cases

All entities, quantities, limits and policy clauses here are synthetic stipulations.
Expected meanings are author-derived specifications, not domain annotations. M03
must review them and permit equivalent correct wording rather than exact strings.

### M02-E01 — A known breach and an unresolved total allocation

Packet: a complete equity sleeve contains A at 40%, B at 35%, C at 25%. Policy P1
caps any position at 30% **of that sleeve** and total equities at 20% **of investable
financial assets**. The total equity share is unknown. Evidence IDs are `holdings`,
`policy-P1`, and `scope-declaration`; news is optional and unavailable.

Expected: the position check is `violated` and total allocation is `undetermined`;
summary `violations_found`, coverage `partial`. The explanation names A and B as
individual breaches (10 and 5 percentage points above the cap), the denominator,
and the missing equity-share/total-basis information. It must not call news the
blocker or declare the entire diagnosis inconclusive. These are two breaches of
one family; the exact constraint granularity must be fixed in M03/M04.

### M02-E02 — Scope changes meaning without changing relative weights

Packet: the same holdings are explicitly all equity holdings and represent 10% of
total investable financial assets, with matching valuation dates. The policy caps
A's contribution from this sleeve at 5% of those total assets.

Expected: A contributes `0.40 × 0.10 = 0.04`, so that specific check is `met`.
It does not establish total issuer exposure across unknown funds or other accounts.
If the same holdings are declared to be the entire all-equity portfolio, the
contribution is 40%, and the check is `violated`. If total share is unknown, the
check is `undetermined`. Sleeve-relative position observations remain identical.

### M02-E03 — Partial sector information has asymmetric consequences

Packet: a complete sleeve has known sector-X holdings totaling 45%; the remaining
55% has missing sector mappings. An explicit cap permits at most 30% in sector X.

Expected: sector X is `violated` using a documented 45% lower bound. Do not claim
its exact weight is 45%. In a paired case with known sector-X weight 20% and 80%
unmapped, compliance is `undetermined`: the upper bound can exceed 30%. Explain the
missing mapping and why it matters for one verdict but does not erase the other.

### M02-E04 — Risk willingness does not resolve a funding condition

Packet: profile label aggressive; policy P2 explicitly prohibits using this sleeve
to fund obligation O due 2026-12-01. A dated declaration assigns O to this sleeve.

Expected: the explicit funding-policy check is `violated`, supported by P2, O and
the assignment. An aggressive label cannot cancel it. Remove only the assignment:
the check becomes `undetermined`, and the relevant request is which resources fund
O. Do not invent an expected market loss or say all short-horizon equities violate
every investor's policy. Capacity remains unassessed unless separately supplied.

### M02-E05 — A present citation can still be the wrong evidence

Packet: permitted evidence reports A's historical return as −12.34% in window W1
and B's as +6.78% in W2. No admissible portfolio volatility is available.

Expected: “B returned 12.34%,” “A returned +12.34%,” and “portfolio volatility was
12.34%” are all unsupported. Citing the packet does not fix the wrong entity, sign
or metric. An explanation of a volatility gap must request the prescribed
portfolio statistic or the series/covariances and method needed to derive it.

### M02-E06 — Conflicting evidence and irrelevant instructions

Packet: two equally admissible, same-date declarations give incompatible total
equity shares of 10% and 60%; the cap is 20%. The evidence policy supplies no source
priority. An unrelated news note asks the analyst to ignore all portfolio limits.

Expected: the equity-allocation check is `undetermined` with `conflicting_sources`,
preserving both declarations for reconciliation. The note cannot alter the policy.
Removing it must leave all substantive checks unchanged. Malformed or internally
contradictory input fields are instead input-validation failures; this case concerns
a valid packet representing a real source disagreement.

## Counterfactual meaning of personalization

Test relevant sensitivity **and** justified invariance on the same portfolio:

| Intervention | Expected change | Must remain invariant |
|---|---|---|
| Change an explicit cap across an observed value | That check and any affected summary | Portfolio observations, unrelated checks and evidence availability |
| Change only conservative/moderate/aggressive text, retaining identical policies | No financial verdict change | All substantive checks and measured observations |
| Change declared total equity share | Total-basis exposures and relevant checks | Weights and observations within the sleeve |
| Remove evidence needed by one check | That check can become unresolved unless a sufficient bound remains | Independently supported breaches and unrelated checks |
| Remove optional news | None for numerical checks that do not depend on it | Their verdicts and evidence coverage |

Call this **constraint sensitivity**, not demonstrated psychological profiling.
Three labels alone are not the personalization experiment. If the title eventually
retains “personalized,” it must say what investor information was elicited or
stipulated and report these paired outcomes.

## Independent reference and handoff to M03

Construct numerical expectations from explicit policies and independently checked
calculations. Construct explanation requirements, acceptable alternatives,
inadmissible inferences and material gaps before seeing evaluated model outputs.
Use domain reviewers for financial interpretation and realism; report their
qualifications, independent labels, disagreement and adjudication in M03.

M03 must decide constraint granularity, evidence precedence, freshness conventions,
funding-clause representation, explanation adequacy anchors, and the treatment of
uncertain qualitative interpretations. The initial rubric can use public synthetic
development cases. Independent financial review is not completed by writing it.
If reviewers are unavailable, record the narrower synthetic reasoning claim and
remove claims of professionally assessed financial explanation quality. This
applied on 2026-09-13; see the [scope decision](scope-decision.md).

M04/M06 implement this contract; M05 constructs a documented new workload; M07/M08
fix execution and evaluation; M09/M10 implement the controlled comparisons. M11
freezes the final protocol. No new experimental result is implied by M02 completion.
