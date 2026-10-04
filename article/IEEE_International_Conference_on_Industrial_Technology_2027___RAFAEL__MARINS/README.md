# ICIT 2027 manuscript

Started September 27, 2026, during M12 collection. This is the authoritative new
English manuscript for M14. It describes the bounded synthetic study, not the
historical ENIAC experiment. **Audited M12 results are now incorporated; this is
still a working paper.** The primary comparison is inconclusive, and the paper
discloses citation sensitivity, Boolean-observation ambiguity, missing token usage
and quota-related unexecuted items. M13 has a tested local release candidate;
external hosting and final M14 review remain.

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
  audit are complete. Turning the flag off does not resolve pending research text.

Current validation: full `latexmk`/BibTeX build, six pages, approximately 177 kB;
citations and cross-references resolved, with no overfull boxes. Page previews
were inspected. This is a local compilation check, not IEEE PDF compliance
certification. Final column balance and publication compliance remain M14 work.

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
passed byte-for-byte comparison on September 30. The archive and its reproduction
receipt are local under `data/results/artifacts/`; the
[validation record](../../docs/research/artifact-validation.md) gives their hashes
and test limits. No public artifact URL or
independent reproduction is claimed. The original report and frozen code remain
unchanged.

## Venue and delivery target

The [official ICIT 2027 author instructions](https://icit2027.ieee-ies.org/for_authors/),
checked September 27, specify English, IEEE two-column format, six pages including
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
| Portable reproducibility and artifact URL | [M13 local candidate](../../docs/research/artifact-guide.md), public URL pending | Clean-extraction replay matches all paper assets; no third-party reproduction or public download yet |

## Original-review coverage

| Concern | Response in this draft | Work still needed |
|---|---|---|
| Risk, suitability, and inconclusiveness mixed | Per-check states, evidence gaps, explicit allocation denominators | Interpret empirical error types after M12 |
| Personalization promised but not tested | Policy/evidence interventions and profile-label invariance are distinguished | Report transitions with independent reference correctness; do not call label invariance personalized advice |
| Circular system-consensus reference | Rule-derived labels fixed independently of evaluated answers | State common-specification limits; no invented expert validation |
| Unclear workload and provenance | Synthetic origin, holdings, dates, compositions, splits, seeds, and counts | Local M13 package contains manifests and replay instructions; publish a stable download before submission |
| Missing external comparison/ablations | Original self-consistency and Self-Refine references; explicit adaptation details | Report final X1 comparison; identify pilot-only mechanism evidence without claiming final ablation coverage |
| Confounded models and inference budgets | Homogeneous models, explicit settings, measured-token analysis | Report actual spend and uncertainty; no equal-budget superiority from B3h minus B1 alone |
| No variability and unclear retries | Three repetitions, portfolio clustering, planned denominators, retained attempts | Reconcile the complete run and any recovery amendment before interpreting results |
| Reliance on preprints and incorrect technique attribution | Nine peer-reviewed proceedings/journal references, including original self-consistency | Complete a focused final literature/venue-fit review |
| Conflicting tables, unsupported general conclusions | New single manuscript, no reused legacy performance tables | Generate final assets from one audited analysis and check every claim |

## Next manuscript work

M12 reconciliation, the complete numerical supplement, results text, abstract and
empirical conclusion below are now drafted. Items 1–4 of the original checklist
are recorded as completed in the M12 review. Items 5–8 remain open, together with
the final audit of every prose claim against the generated evidence.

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
4. **Drafted; final claim audit remains.** Replace `06-results.tex`, rewrite the abstract and conclusion from those results,
   and integrate actual limitations/deviations. Do not infer quality from the live
   completion monitor or from the original paper's consensus aggregates.
5. Publish the tested M13 archive at a stable artifact URL, cite its checksum, and
   keep every displayed performance number tied to its regenerated assets. The
   clean-extraction replay has passed locally; do not point reviewers to private
   `data/results/` paths as if public.
6. Confirm authors, affiliation, author order, and any funding or acknowledgments.
   Recheck relevant publication requirements, including disclosure of writing
   assistance, before the final author review. No funding is assumed.
7. Review the closest investor-constraint and financial recommendation literature
   once more. The draft does not yet claim an exhaustive literature review or
   novelty over every 2026 benchmark. Verify publisher status before adding newer
   works such as Conv-FinRe; do not label an unverified preprint peer reviewed.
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

No previous manuscript bibliography or historical performance result is imported.
