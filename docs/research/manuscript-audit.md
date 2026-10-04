# M14 manuscript audit — October 4, 2026

**Technical review complete for this working draft; final author review pending.**
The authoritative manuscript is the [ICIT draft](../../article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/README.md).
The review covers its abstract, eight numbered sections, tables, bibliography,
resource limitations, and claim boundaries. No inference, reference relabeling,
analysis amendment, or change to the published M13 artifact was performed.

## Contribution and remaining scientific limits

The supported contribution is an explicit diagnosis contract and a bounded,
auditable comparison of methods for synthetic constraint/evidence reasoning. The
paper does not validate portfolio suitability, preference elicitation, investment
returns, or general multiagent superiority. The primary interval includes zero;
this is neither proof of equivalence nor proof that decomposition cannot help.

The original reviews are addressed by changing the task and evaluation, not merely
by revising prose. Some requested evidence remains outside this completed study:

| Original concern | Current evidence and manuscript treatment | Remaining boundary |
|---|---|---|
| Risk, suitability, and insufficient evidence are conflated | Section III separates observations, per-check alignment states, gaps, and scope/denominators | Comprehensive suitability is not evaluated |
| Personalization was planned but not tested | Sections III and VI report explicit policy/evidence interventions and profile-label invariance | The experiment does not infer risk tolerance or validate personalized advice |
| Reference is a vote of evaluated systems | Rule-derived labels are fixed independently of LLM answers; separate re-derivation and runtime rule control | All implementations share an author-defined specification; no independent expert annotation |
| Workload origin and distribution are unclear | Synthetic origin, holdings, dates, composition counts, portfolio splits, seed and public manifests are explicit | Fixed, selected compositions are not representative of real investors |
| External methods and ablations are missing | Original self-consistency, Self-Refine and debate are cited; adaptations and pilot-only mechanisms are identified | No exhaustive state-of-the-art comparison or complete final component ablation |
| Models, budgets and routing are confounded | Homogeneous roles, exact hosted tags/settings, measured tokens, retries and linked resumes are described | Aggregate budgets differ; interaction effects and heterogeneous routing are not established |
| No repetitions or variability | Three repetitions, 38 portfolio clusters, paired bootstrap and a fixed twelve-test family | Repetitions do not increase the number of independent portfolios; modest effects remain unresolved |
| Conclusiveness is treated as quality | Correct undetermined checks can pass; operational failures, missing evidence and unnecessary abstention are separated | The endpoint validates the explicit contract, not unrestricted explanatory prose |
| Tables and performance claims disagree | Generated tables/macros retain all conditions; prose is checked against the same frozen report | Resource totals remain unknown where the provider omitted usage |
| Domain literature and source reliability are weak | Peer-reviewed risk-appetite and financial-recommendation work added; human/source review discussed | Natural financial-source reliability and demographic fairness remain untested |
| Logging is described as reproducibility | Public artifact supports clean offline replay; author-side versus independent reproduction is distinguished | Mutable hosted models prevent a guarantee of identical future outputs |

## Numerical and provenance checks

An offline consistency check passed **59 assertions**. It checked every condition's
item-level diagnostic counts against the report and CSV; generated-file hashes;
benchmark counts, date extrema and template recovery; primary/sensitivity effects;
selected error, resource and counterfactual counts; secondary-family size and
rejections; and the absence of corrected-record evaluation. This is a consistency
audit, not an independent statistical or financial replication. The local receipt
is `article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/build/m14-audit.json`
(ignored build output).

The authoritative [frozen report](../../data/results/main-0.2/final-analysis.json)
and [diagnostics](../../data/results/main-0.2/review-2026-09-27/diagnostics.json)
remain unchanged:

- Report SHA256: `82e65e2b842ec6c2bb46a76ebaf609303c517c1198f292709de337f834e92b2b`.
- Diagnostics SHA256: `fc9312aeba8ef32d30481f2c1913a98e12a939f0a8d1c070a3f6ff32ced97cb4`.
- All four generated paper assets match their existing
  [provenance manifest](../../article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/generated/provenance.json).

Central checked quantities:

| Claim | Checked value | Interpretation |
|---|---|---|
| Benchmark | 85 portfolios, 339 cases, 2,447 checks, 254 pairs | All splits; not the final experimental sample |
| Final sample | 38 portfolios, 152 cases, 1,144 checks before repetitions | Portfolio is the resampling cluster |
| Completion | 5,016 planned; 4,970 operational successes, six errors, 40 unexecuted | Successful execution is not reference correctness |
| Primary B3h versus B1 | 424/456 versus 405/456; +4.17 pp, 95% interval [−0.66, 9.43] | Improvement and equivalence are not established |
| Without citation gate | 424/456 versus 427/456; −0.66 pp, interval [−4.39, 3.73] | Primary point-estimate sign depends on citation support |
| B4h versus B3h | 419/456 versus 424/456; −1.10 pp, descriptive interval [−4.39, 2.19] | No clear debate gain |
| Secondary family | Twelve tests, seven Holm rejections | Six LLM-minus-R0 contrasts and B3h presentation contrast |
| Incomplete-support / observation errors | B1: 24 / 13; B3h: 0 / 26 | B3h funding observations expose a representation ambiguity |
| Counterfactual B3h | 228/228 expected changes; 2,333/2,346 invariances; 342 usable pairs | Output consistency is not independent reference correctness |
| Actual inference attempts | 13,074 calls, 149 failed attempts | Includes linked attempts and failed calls |
| Unknown token usage | 17 attempts in 11 executed items across eight conditions | Complete token totals cannot be asserted |

The audit found one concrete wording error: Section III previously used the
generator's allowed date window (February 2–August 31) as though it were the
observed release range. The actual diagnosis dates span **February 3–August 27,
2026**, and the manuscript now reports those extrema. The benchmark card's broader
allowed window remains a valid construction description. No source data changed.

The conclusion also replaces the general causal wording “Decomposition produces
more complete citations” with the observed B3h/B1 incomplete-support result, and
the introduction no longer calls B1 “strong” without a comparative definition.

## Resource and time limitations

Section VII now has separate subsections for scope/measurement and
resource/operational limits. The account is grounded in records made before final
outcome analysis:

- [OD03](decision-log.md) records an existing flat-price Ollama Cloud subscription.
  Binding limits are provider usage quotas and concurrency of three, **not a
  marginal per-run financial budget**. The manuscript does not infer local GPU
  scarcity from these records.
- The [pilot review](pilot-review.md) selected 38 final portfolios and three
  repetitions under precision and feasibility rules. Its projected full-matrix
  execution passed a 30-hour criterion, excluding quota resets and outages. This
  projection is not the measured calendar duration.
- The [execution record](main-execution.md) and frozen completion counts attribute
  the 40 unexecuted B3h/GLM items to quota interruptions and the fixed resume cap.
  There is no evidence to attribute them to a submission deadline.
- Planned-denominator zero scores preserve operational coverage. Conditioning on
  successful execution does not recover performance for missing cases or prove
  that model quality caused the second-model difference.
- Two hosted models, selected compositions, incomplete final ablation coverage,
  unequal aggregate inference and missing usage bound the generality of the study.
  These are disclosed limits, not explanations invented for unfavorable results.

## Focused literature verification

Two domain references were added, with task differences explained in Section II:

1. [Chawla et al., EMNLP 2025 Industry Track](https://aclanthology.org/2025.emnlp-industry.189/),
   pp. 2828–2839, DOI `10.18653/v1/2025.emnlp-industry.189`. The published paper
   evaluates investment risk-appetite assessment and sensitivity to demographic
   attributes; our benchmark instead supplies explicit constraints.
2. [Wang et al., Conv-FinRe, SIGIR 2026](https://doi.org/10.1145/3805712.3808658),
   pp. 3448–3455. ACM's
   [Crossref deposit](https://api.crossref.org/works/10.1145/3805712.3808658)
   confirms the title, proceedings, July 19 publication date, pages and author list.
   ACM's web landing page returned 403; the task description was checked against
   the [authors' manuscript](https://arxiv.org/abs/2602.16990), explicitly a
   pre-camera-ready version. The bibliography uses the published proceedings
   metadata, whose author list differs from that preprint. This does not imply
   reproducing its recommendation experiment.

The earlier primary-source checks of FinQA, FinCon, original Self-Consistency,
Self-Refine, ICML debate, citation evaluation, selective classification and Holm
remain documented in the [manuscript README](../../article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/README.md#bibliography-verification).
The paper has eleven peer-reviewed research references plus the project artifact;
it does not claim an exhaustive literature review.

## Format, disclosure and remaining author work

The [official ICIT instructions](https://icit2027.ieee-ies.org/for_authors/),
rechecked October 4, retain the six-page English IEEE format, 2 MB PDF maximum,
single-blind review and October 12 regular-paper deadline. Closing time/time zone
remain unconfirmed. The AI and Industrial Informatics track is an editorial-fit
possibility; this financial benchmark has no demonstrated industrial deployment.

The draft includes an Acknowledgment identifying OpenAI Codex's assistance with
the abstract, Sections I–VIII, implementation and analysis tooling, following the
[IEEE AI-content disclosure policy](https://journals.ieeeauthorcenter.ieee.org/become-an-ieee-journal-author/publishing-ethics/guidelines-and-policies/submission-and-peer-review-policies/).
It does not claim author approval or invent institutional funding.

Local validation: full LaTeX/BibTeX build, six pages, resolved references, no
warnings or overfull/underfull boxes in the final logs, and embedded Type 1 fonts.
Results/discussion page previews were inspected. This is not an IEEE PDF eXpress
certification. A manual last-page column break was inspected; its balance must be
rechecked after author metadata and the draft notice are finalized.

Before completing M14:

1. Confirm authors, order, affiliation, contact details and any funding/thanks.
   An asynchronous author-confirmation question is pending.
2. Obtain the authors' final reading and approval of the claims and disclosure;
   confirm venue fit. Nothing has been submitted.
3. Remove the draft notice only after that review; recompile, balance the last
   columns, and complete the submission system's required PDF checks.

No new experiment is necessary to make this bounded report internally honest.
Broader financial-validity or architecture-superiority claims would require a new
protocol and evidence, rather than further polishing this manuscript.
