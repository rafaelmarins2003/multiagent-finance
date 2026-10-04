# ICIT 2027 manuscript

Started September 27, 2026, during M12 collection. This is the authoritative new
English manuscript for M14. It describes the bounded synthetic study, not the
historical ENIAC experiment. **Audited M12 results are now incorporated; this is
still a working paper.** The primary comparison is inconclusive, and the paper
discloses citation sensitivity, Boolean-observation ambiguity, missing token usage
and quota-related unexecuted items. M13 was publicly released October 4;
the [M14 technical audit](../../docs/research/manuscript-audit.md) is now complete.
Author confirmation, final human review and submission PDF preparation remain.

## Build and edit

From this directory, run `make pdf` (requires `latexmk`, pdfLaTeX, BibTeX, and the
standard LaTeX packages imported by `main.tex`). The output is
[`build/main.pdf`](build/main.pdf). From the repository root:

```bash
make -C article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS pdf
```

- [`main.tex`](main.tex) is the entry point; edit the files in [`sections/`](sections/).
- [`authors.tex`](authors.tex) provisionally retains Rafael Marins Florenzano and
  Rian Maia de Freitas, UNIFOR, from the previous manuscript. Confirmation is pending.
- [`references.bib`](references.bib) contains the bibliography for this study.
- `IEEEtran.cls` is the supplied conference class. The original
  `IEEE-conference-template-062824.tex` and `fig1.png` remain template examples;
  neither is the new manuscript entry point or a study result.
- `build/` is ignored by Git. Keep `\workingdrafttrue` until results and the claim
  audit and final author review are complete. Turning the flag off does not resolve
  pending author decisions.

Current validation (October 4): full `latexmk`/BibTeX build, six pages, under 2 MB;
citations and cross-references resolved, with no overfull boxes. Page previews
were inspected. This is a local compilation check, not IEEE PDF compliance
certification. The manual last-page column break was inspected; recheck its balance
after author metadata and the draft notice change. Submission PDF checks remain.

## Results and regeneration

The [scientific review](../../docs/research/main-review.md) records the decision to
retain the original missingness before reading outcomes, the byte-identical frozen
report replay, all conclusions and limitations. [Generated results](generated/results.md)
include every condition and all twelve secondary tests, component gates, state
confusion, counterfactuals, resource use, and error/variability summaries. The CSV,
LaTeX table and effect macros have a [checksum manifest](generated/provenance.json).
Regenerate these assets from the retained local evidence with:

```bash
uv run python scripts/generate_main_assets.py \
  --report data/results/main-0.2/final-analysis.json \
  --diagnostics data/results/main-0.2/review-2026-09-27/diagnostics.json \
  --output-dir article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/generated
```

Run that command from the repository root. It makes no model calls. The
[M13 artifact guide](../../docs/research/artifact-guide.md) gives a second workflow:
from the `main-0.2-artifact.3` archive alone, regenerate the original report,
diagnostics, these four assets and their provenance manifest. A clean extraction
passed byte-for-byte comparison on September 30. The archive, checksum and
reproduction receipt are [public GitHub release assets](https://github.com/rafaelmarins2003/multiagent-finance/releases/tag/main-0.2-artifact.3);
anonymous downloads matched every original hash on October 4. The
[validation record](../../docs/research/artifact-validation.md) gives their hashes
and test limits. Independent reproduction has not been performed. The manuscript
cites the versioned release; use its attached artifact for the frozen source,
since GitHub's automatic tag-source archives may contain earlier repository code.

## Venue and delivery target

The [official ICIT 2027 author instructions](https://icit2027.ieee-ies.org/for_authors/),
rechecked October 4, specify English, IEEE two-column format, six pages including
references, a 2 MB PDF limit, and single-blind review. The regular-paper deadline
is October 12, 2026; the exact closing time and time zone still need confirmation.

Retain the earlier internal target: reviewed draft October 4–5, submission
preparation by October 6, and October 7 as reserve. See the
[delivery plan](../../docs/research/submission-plan.md). The AI and Industrial
Informatics track is a possible fit, an editorial judgment rather than confirmed
acceptance of this topic. Do not manufacture an industrial deployment claim.

## Claim-to-evidence map

The frozen protocol and its amendments take precedence over older proposal wording.
In particular, equal per-attempt caps do **not** mean equal aggregate token budgets,
and the final matrix is **not** a complete component-ablation experiment.

| Manuscript content | Authoritative local evidence | Current boundary |
|---|---|---|
| Scope and diagnosis states | [Scope decision](../../docs/research/scope-decision.md), [v2 contract](../../docs/research/diagnosis-v2.md) | Explicit synthetic constraints; no domain-reviewed financial suitability |
| Dataset counts, construction, notes, split | [Benchmark card, release 0.2](../../docs/research/benchmark-card.md#release-02-english-text-and-evidence-notes), [release manifest](../../data/public/equity-constraint-benchmark/0.2/manifest.json) | Earlier sections of the card describe release 0.1; do not copy their check counts |
| Model-independent reference | [Reference documentation](../../docs/research/reference/README.md), [scope decision](../../docs/research/scope-decision.md) | Independence from LLM answers, not independent domain annotation |
| Algorithm structure and adaptations | [Baseline arms](../../docs/research/baseline-arms.md), [frozen protocol](../../docs/research/protocol.md) | X1 is a paper-based adaptation; pilot mechanism arms are outside the final matrix |
| Matrix and settings | [Execution plan](../../docs/research/main-execution-plan.json), [protocol](../../docs/research/protocol.md) | 5,016 is the planned count, not the count of successful or exact diagnoses |
| Endpoint and inference | [Metric dictionary](../../docs/research/metric-dictionary.md), [analysis plan, freeze clarification](../../docs/research/analysis-plan.md#9-freeze-clarification--2026-09-22) | Raw primary records; planned denominator; 38 portfolio clusters; twelve secondary tests |
| Frozen source and operational deviations | [Execution record](../../docs/research/main-execution.md) and retained preflight/recovery records | Reconciled, with six failures and 40 unexecuted items retained; mutable hosted model tags |
| Final effects, resources, counterfactual results | [M12 review](../../docs/research/main-review.md), [generated results](generated/results.md) | No established general architecture gain; citation sensitivity, representation ambiguity and unknown token totals disclosed |
| Portable reproducibility and artifact URL | [M13 public release](https://github.com/rafaelmarins2003/multiagent-finance/releases/tag/main-0.2-artifact.3), [validation record](../../docs/research/artifact-validation.md) | Clean-extraction replay matches all paper assets; anonymous downloads pass checksum verification; no third-party reproduction |

## Original-review coverage

| Concern | Response in this draft | Work still needed |
|---|---|---|
| Risk, suitability, and inconclusiveness mixed | Per-check states, evidence gaps, explicit allocation denominators and error analysis | Comprehensive financial suitability remains untested |
| Personalization promised but not tested | Policy/evidence interventions and profile-label invariance are distinguished and reported | Output transitions are not independent correctness or personalized advice |
| Circular system-consensus reference | Rule-derived labels fixed independently of evaluated answers | State common-specification limits; no invented expert validation |
| Unclear workload and provenance | Synthetic origin, holdings, dates, compositions, splits, seeds, and counts | M13 public release contains manifests and replay instructions, and is cited in the manuscript |
| Missing external comparison/ablations | Original self-consistency and Self-Refine references, explicit adaptations, final X1 results and pilot-only mechanisms identified | No exhaustive state-of-the-art comparison or complete final ablation coverage |
| Confounded models and inference budgets | Homogeneous models, explicit settings and actual measured-token analysis | No equal-budget superiority from B3h minus B1 alone; missing token totals remain unknown |
| No variability and unclear retries | Three repetitions, portfolio clustering, planned denominators, retained attempts and audited recovery amendment | Limited independent portfolio coverage and quota-related missingness remain |
| Reliance on preprints and incorrect technique attribution | Eleven peer-reviewed research references, including original self-consistency and two domain works verified October 4 | Focused review, not an exhaustive novelty claim; industrial venue fit requires author judgment |
| Conflicting tables, unsupported general conclusions | New single manuscript, generated assets from frozen analysis and technical claim audit | Final human author review remains |

## Next manuscript work

M12 reconciliation, the numerical supplement, results, abstract and conclusion are
audited in the [M14 review](../../docs/research/manuscript-audit.md). Items 1–5 and
the focused literature review (item 7) are complete. Item 6 and final author/PDF
preparation in item 8 remain. No experimental results or artifact assets changed.

1. **Done.** Reconcile the operational closure of M12 and document any provider-quota recovery
   amendment before interpreting final quality. The September 27 delivery plan's
   proposed quota exception is not an implemented method and is not claimed here.
2. **Done.** Generate, from saved analysis, completion/error counts for all eleven conditions;
   reference-exact and citation-free rates; the primary paired effect and interval;
   and actual tokens/calls, including failed attempts and linked resumes. Use
   separate identities for model, presentation, and sample count.
3. **Done.** Generate the fixed twelve-contrast secondary table with raw and Holm-adjusted
   p-values, counterfactual tables, the state confusion matrix, gap/error slices,
   and verifier findings. Select compact main-paper displays by research question,
   keeping full prespecified reporting in the artifact. Do not omit unfavorable tests.
4. **Technical audit done October 4; final author review remains.** Replace `06-results.tex`, rewrite the abstract and conclusion from those results,
   and integrate actual limitations/deviations. Do not infer quality from the live
   completion monitor or from the original paper's consensus aggregates.
5. **Done October 4.** Published the tested M13 archive, checksum and replay receipt
   at the versioned GitHub release. Server-side digests and anonymous downloads
   match all three local originals. The paper cites the release and uses the
   generated assets reproduced from it.
6. Confirm authors, affiliation, author order, and any funding or acknowledgments.
   Recheck relevant publication requirements, including disclosure of writing
   assistance, before the final author review. No funding is assumed.
7. **Done October 4.** Review the closest investor-constraint and financial
   recommendation literature. Added Chawla et al. (EMNLP 2025 Industry) and
   Conv-FinRe (SIGIR 2026), with publication metadata verified and task differences
   explained. The draft does not claim an exhaustive review or novelty over every
   2026 benchmark. Verification details and access limits are in the M14 audit.
8. Fit the completed paper within six pages without altering IEEE margins or
   typography; verify PDF requirements, final references, all evidence links, and
   consistency between text, tables, and figures. Remove draft notices only then.

## Bibliography verification

Primary sources checked September 27, 2026:

- [D'Acunto et al., Review of Financial Studies 2019](https://academic.oup.com/rfs/article-abstract/32/5/1983/5427774).
- [FinQA, EMNLP 2021](https://aclanthology.org/2021.emnlp-main.300/).
- [FinCon, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/f7ae4fe91d96f50abc2211f09b6a7e49-Abstract-Conference.html).
- [Self-Consistency, ICLR 2023](https://iclr.cc/virtual/2023/poster/11718).
- [Self-Refine, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91edff07232fb1b55a505a9e9f6c0ff3-Abstract-Conference.html).
- [Multiagent Debate, ICML 2024](https://proceedings.mlr.press/v235/du24e.html).
- [ALCE, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/).
- [Selective Classification, NeurIPS 2017](https://proceedings.neurips.cc/paper_files/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html).
- [Holm's original 1979 paper, university-hosted copy](https://www.ime.usp.br/~abe/lista/pdf4R8xPVzCnX.pdf).

Domain additions verified October 4, 2026:

- [Chawla et al., EMNLP 2025 Industry Track](https://aclanthology.org/2025.emnlp-industry.189/).
- [Conv-FinRe, SIGIR 2026](https://doi.org/10.1145/3805712.3808658), via ACM's
  [Crossref publication metadata](https://api.crossref.org/works/10.1145/3805712.3808658)
  and the [authors' manuscript](https://arxiv.org/abs/2602.16990). The ACM landing
  page returned 403; see the M14 audit for metadata/version distinctions.

No previous manuscript bibliography or historical performance result is imported.
