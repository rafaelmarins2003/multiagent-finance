# Statistical analysis plan (M08 / M11)

First declared 2026-09-15, before comparative inference. **Frozen 2026-09-22**
with the [protocol](protocol.md), after pilot review and before any final-split
inference. The dated clarification below resolves resource wording and specifies
the secondary test family; it does not change the endpoint or primary contrast.
This is a private freeze, not public preregistration.

Metric definitions are in the [metric dictionary](metric-dictionary.md); the endpoint
itself is fixed by the [scope decision](scope-decision.md).

## 1. Estimand and primary contrast

- **Population.** Cases of one benchmark split, grouped by portfolio. A portfolio
  contributes a base case and its intervention variants.
- **Primary outcome.** The reference-exact diagnosis of a plan item (binary), under
  the `notes` presentation, which [OD-01](decision-log.md#od-01--resolve-s1-add-an-english-text-note-reading-condition)
  fixed as the study condition.
- **Primary contrast (RQ1).** Task-based multiagent decomposition minus the strong
  single-agent baseline, both under the same model, prompt text, evidence, allowed
  tools and per-attempt output cap (M09). Their numbers of calls and realized
  generated tokens differ. The estimate is the paired difference in reference-exact
  rate, cases as pairs; resource interpretation requires the B2 sweep in §6a.
- **Secondary contrasts.** (a) the same difference without the citation gate;
  (b) each arm against the deterministic control, which is an attainable ceiling,
  not a competitor; (c) `notes` against `structured` within an arm; (d) the
  robustness model against the primary model (M10); (e) the external published
  method (Self-Refine, [L09](literature-matrix.md)) against the single agent.
- **Direction.** RQ1 is one-sided in interest but reported two-sided. A gain that
  comes with a higher false-violation or missed-violation rate is not counted as an
  improvement; both are reported next to the endpoint.

## 2. Grouping, pairing and uncertainty

- The **portfolio is the resampling unit**. Profile variants, repeated calls and the
  several checks of a case are not independent portfolios.
- Uncertainty comes from a **cluster bootstrap over portfolios**: resample portfolios
  with replacement, recompute the paired difference over all their cases, and report
  the 2.5th and 97.5th percentiles. 10,000 resamples with a recorded seed.
- Repetitions of a case in one arm are **averaged** before pairing, so an arm with
  more repetitions does not gain weight.
- Only cases present in both arms are paired. Excluded cases are listed with the
  estimate; silent exclusion is never acceptable.
- Intervals are descriptive of sampling variability under this design. They do not
  cover reference error, model or provider drift, or prompt-wording effects.

## 3. Missing, failed and unresolved data

- A plan item that failed or never ran **scores zero** on the endpoint and is reported
  separately as an operational outcome. There is no completed-cases-only headline.
- A conditional quality rate over completed items may be reported only next to the
  full-denominator rate and labeled conditional.
- Runs whose execution envelope differs in a comparability-breaking field are **not
  pooled**; the scorer refuses them unless the variation is declared with a reason.
- Unresolved labels: none exist in the current releases. If one appears, it is
  excluded from the endpoint, counted, and reported as an exclusion.

## 4. Multiplicity

- One primary contrast, one primary outcome, one presentation: no adjustment.
- The secondary contrasts in §1(a–e) form one family of **12 tests**, enumerated
  in §9. Their p-values carry a **Holm** adjustment at familywise alpha 0.05,
  with unadjusted values shown next to them. The 95% cluster-bootstrap intervals
  remain explicitly unadjusted; they are not simultaneous intervals and cannot
  establish secondary significance on their own.
- Component metrics, the confusion matrix, the per-intervention counterfactual rates
  and the error counts are **descriptive**. They are not tested and no claim rests on
  a selected component.

The hypotheses these contrasts serve, with their controls and slices, are listed in
the [experiment matrix](experiment-matrix.md).

## 5. Prespecified sensitivity analyses

1. **Citation gate.** The endpoint with and without gate 3, because support-set
   conventions are author-defined.
2. **Convention family.** Every arm reported with and without the checks whose label
   rests on the unresolved-conflict convention (6 of the 16 development checks the
   reference leaves undetermined for conflicting sources, out of 699 checks).
3. **Raw and verified records.** The raw model record and any M06-corrected record
   are scored separately.
4. **Presentation.** `notes` and `structured` are never pooled; each arm is reported
   in both when both were run.
5. **Model.** The robustness model repeats the primary contrast (M10).

A sensitivity analysis that reverses the primary conclusion is reported in the
abstract of the result, not in an appendix.

## 6. Equivalence and non-inferiority

No equivalence or non-inferiority claim is made without a margin fixed in advance and
justified by pilot precision and stated author assumptions about error costs. The M02
margins (5 points of benefit, 1 point of error) remain planning values and must not be
described as validated financial importance. Absence of a significant difference is
reported as an inconclusive comparison, with the interval, never as equivalence.

## 6a. Budget

The controlled resource is generated tokens (C07). Quality is reported at the budget
it used, and the primary contrast is read at a comparable generated-token level: the
self-consistency arm is run at several sample counts to sweep a declared budget range,
and the quality-versus-budget curve is reported instead of a single point
([arms](baseline-arms.md#budget)). An arm that wins only by spending more is described
that way. The deterministic control spends nothing and is outside every budget-matched
contrast.

## 7. Sample size and repetitions

The final design uses all **38 portfolios / 152 cases and three repetitions per
arm**, selected by the pilot rules under OD-03. Projected half-widths are 6.10
percentage points ordinarily and 8.65 conservatively; neither is guaranteed.
No practical margin is adopted, so there is no equivalence or non-inferiority test. Repetitions
exist to measure within-arm variability, not to increase the effective sample of
independent portfolios.

The final split holds 38 portfolios, so `n` is not a free parameter: what the pilot
decides is the number of repetitions, the breadth of the matrix and the budget sweep
levels, and what it states is the precision those 38 portfolios buy. The rules that
turn each pilot number into a decision are declared before the run in the
[pilot plan](pilot-plan.md), the numbers are produced by
[`plan_main_experiment.py`](../../scripts/plan_main_experiment.py), and the result is
written into the [protocol](protocol.md), which freezes before the main run.

## 8. What this plan does not cover

Explanation quality, reader benefit, realism and expert agreement are outside the
bounded study. There is **no human evaluation procedure**: no independent domain
reviewer is available, and the [scope decision](scope-decision.md) removed the claims
that would need one. If domain review is ever reopened, the procedure must be written
and dated before any review, with blinding and agreement measurement. No LLM judge is
used at any point.

## 9. Freeze clarification — 2026-09-22

The draft's “2b–2d” reference did not identify an executable secondary family, and
its identical total-allowance wording overstated the implemented resource control.
These details are fixed here before final data, after inspecting pilot feasibility.
The primary estimate remains B3h minus B1, primary model, notes, raw record,
reference-exact endpoint. Report its effect and unadjusted 95% cluster-bootstrap
interval with 10,000 draws, seed **20260915**. Do not infer equal-budget superiority
from that comparison alone.

The single secondary family is:

| IDs | Contrast | Endpoint |
|---|---|---|
| S01 | B3h − B1, primary model, notes | Without citation gate |
| S02–S07 | B1, B2(k=2), B2(k=3), X1, B3h, B4h, each minus R0; primary model, notes | Reference-exact |
| S08–S09 | Notes − structured, respectively B1 and B3h; primary model | Reference-exact |
| S10–S11 | Robustness model − primary model, respectively B1 and B3h; notes | Reference-exact |
| S12 | X1 − B1, primary model, notes | Reference-exact |

Each test uses **paired label swaps at portfolio level**. First average repetitions
within each case. A swap negates every case difference of one portfolio together;
never swap individual variants, checks or calls. The statistic is the same
case-weighted mean difference as the bootstrap estimator. The null requires joint
exchangeability of the two arms within each portfolio and independent portfolio
swaps; it is stronger than equal means. Those assumptions are interpretive limits
of this synthetic benchmark, not a claim that portfolios were sampled from real
investors. The paired-sample permutation construction and Monte Carlo correction
follow the [SciPy reference documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.permutation_test.html).

Enumerate all sign assignments when `2**n_portfolios <= 100000`; otherwise draw
100,000 independent sign vectors using `random.Random(20260922)`. Use the absolute
statistic for a two-sided test. An absolute statistic within `1e-12` of the observed
one counts as equally extreme. Exact p is the fraction at least as extreme;
Monte Carlo p is `(extreme + 1) / (100000 + 1)`. All-zero differences give p=1.
Report the enumeration mode, seed, draws and assumption with the result. There is
no post-result switch of test or one-sided direction.

Apply [Holm's procedure (1979)](https://www.ime.usp.br/~abe/lista/pdf4R8xPVzCnX.pdf)
to these 12 p-values: sort ascending (ID breaks ties), multiply the ith by
`12 - i + 1`, take cumulative maxima, and cap at one. Show raw and adjusted p for
every member; no test is removed because its result is uninteresting. A structural
analysis error blocks the family report; declared execution failures still score
zero. No adjusted confidence interval is fabricated from a p-value.

The budget curve uses the fixed k=1/2/3 points, with B1 reused at k=1. Show all
points and all observed expenditure, including failed attempts and linked resumes.
K=2 is degenerate voting when both samples answer completely: ties select the
first. K=3 provides a nontrivial majority point. Do not fit or select an interpolated
“equal-token” winner after seeing final quality. Additional budget, debate,
within-condition robustness and component comparisons are descriptive, with their
unadjusted intervals labeled; they do not add tests to the family.

M12 must implement and verify this family on hand-checkable fixtures **before final
inference**, along with separate analysis identities for model, presentation and k.
The existing scorer's `baseline@presentation` label alone is insufficient for the
complete matrix. It must not be used to pool model or k conditions via `--declare`.
The raw-record primary endpoint and existing bootstrap definition remain unchanged.
