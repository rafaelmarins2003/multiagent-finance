# M02 — Literature and comparison matrix

Checked: 2026-09-13. This is a targeted positioning review, not a systematic review,
an exhaustive search, or a ranking of current models. Sources support task and
comparison design; none validates our system. Adaptation decisions below are our
inferences from the cited methods.

## Search and inclusion record

Started from the existing manuscript bibliography and diagnosis contract. Searched
for investor risk measurement, robo-advising, portfolio suitability, financial LLM
recommendation, evidence/citation evaluation, selective prediction, original
self-consistency, single-agent refinement, financial agent teams, and debate
evaluation. Checked publisher/proceedings pages, original papers and author records.
Hugging Face paper search was used only for discovery:

```bash
hf papers search 'portfolio suitability investor constraints' --limit 5 --format json
hf papers search 'investor risk profile financial advice evaluation' --limit 6 --format json
```

The first search primarily found optimization papers, which do not answer our
diagnosis question. The second surfaced Conv-FinRe, a close task neighbor requiring
explicit discussion. Follow-up web queries included `FinCon NeurIPS 2024`,
`Self-Consistency ICLR 2023`, `Self-Refine`, `Generating Text with Citations`,
`FinQA`, `Stop Overvaluing Multi-Agent Debate`, and publication checks for each
legacy financial-agent reference. General web results were used for discovery only;
the matrix links primary evidence. Commercial companion sites were not treated as
publication records.

Inclusion means the source directly informs a task dimension, an independently
assessable target, a relevant comparison mechanism, or the novelty boundary. Excluded
as direct baselines: return optimizers, financial QA datasets lacking investor
constraints, and systems whose essential action/reward loop would disappear in a
static diagnosis adapter. They can still supply related-work context.

Verification depth: publisher/author abstracts and publication metadata for all
included works; additionally the original self-consistency method text, FinCon's
task formulation, and HedgeAgents' proceedings front matter. Full implementation,
license, prompt and algorithm audits of comparison candidates belong to M09. No
external implementation has been installed, run or declared reproduced in M02.

## Task, investor information and evaluation

| ID / primary source | Publication status checked | Relevant contribution and limitation for our task | Design consequence |
|---|---|---|---|
| L01. [CVM Resolution 30, consolidated text](https://conteudo.cvm.gov.br/export/sites/cvm/legislacao/resolucoes/anexos/001/resol030consolid.pdf), articles 2–3 | Official Brazilian regulatory text; not a research paper | Distinguishes objectives, financial circumstances and knowledge in suitability assessment. It is not a benchmark or a universal table of portfolio limits. | State which investor dimensions are supplied; make no comprehensive suitability claim. |
| L02. Grable and Lytton, [Financial risk tolerance revisited: the development of a risk assessment instrument](https://openjournals.libs.uga.edu/fsr/article/view/3890), 1999 | Financial Services Review 8(3), peer-reviewed journal article | Develops a multidimensional risk-tolerance instrument. It does not establish our three profile labels or concentration thresholds. | Treat profile measurement and policy provenance as separate from checking a declared cap. |
| L03. D'Acunto, Prabhala and Rossi, [The Promises and Pitfalls of Robo-Advising](https://academic.oup.com/rfs/article-abstract/32/5/1983/5427774), 2019 | Review of Financial Studies 32(5), peer-reviewed journal article | Studies adoption of portfolio advice tailored to holdings/preferences and investor outcomes. Constructing or changing a portfolio differs from explaining an existing allocation. | Ground the intended use in the advice literature; do not infer investor benefit from text quality alone. |
| L04. Wang et al., [Conv-FinRe: A Conversational and Longitudinal Benchmark for Utility-Grounded Financial Recommendation](https://arxiv.org/abs/2602.16990v2), 2026 | Author-declared acceptance at SIGIR 2026 Resource Track in the original paper record; the inspected version is pre-camera-ready. Publisher full text was inaccessible. | Uses investor information and longitudinal context to distinguish behavior matching from preference-based utility in stock rankings. Its target is not static constraint violations or local evidence sufficiency. | A close neighbor: avoid claims that investor-aware evaluation is new. Compare targets and references explicitly; do not reuse rankings as our gold diagnoses. |
| L05. Geifman and El-Yaniv, [Selective Classification for Deep Neural Networks](https://proceedings.neurips.cc/paper_files/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html), 2017 | NeurIPS proceedings, peer-reviewed | Evaluates prediction error together with selective coverage. Its statistical setting differs from evidence insufficiency at individual financial checks. | Separate error, coverage and abstention. Do not claim its guarantees apply to our LLM outputs. |
| L06. Chen et al., [FinQA: A Dataset of Numerical Reasoning over Financial Data](https://aclanthology.org/2021.emnlp-main.300/), 2021 | EMNLP proceedings, peer-reviewed | Expert-authored financial questions with reasoning programs demonstrate a reference independent of evaluated models. Financial-report QA lacks investor policies and allocation scope. | Preserve calculations and evidence paths; use as benchmark-design context, not a replacement dataset. |
| L07. Gao et al., [Enabling Large Language Models to Generate Text with Citations](https://aclanthology.org/2023.emnlp-main.398/), 2023 | EMNLP proceedings, peer-reviewed; introduces ALCE | Separates answer correctness and citation quality. Citation existence alone does not establish that the cited evidence supports a claim. | Assess supported claims and completeness separately. Financial unit/entity/date checking and human validation remain necessary. |

## Single-agent and multiagent methods

| ID / primary source | Publication status checked | Mechanism and task mismatch | Comparison decision |
|---|---|---|---|
| L08. Wang et al., [Self-Consistency Improves Chain of Thought Reasoning in Language Models](https://arxiv.org/html/2203.11171v4), 2023 | ICLR 2023 camera-ready version; [conference-hosted slides](https://iclr.cc/media/iclr-2023/Slides/11718.pdf) corroborate venue | Samples reasoning paths and aggregates final answers. Open-ended diagnoses require explicit aggregation semantics. | Core sampling comparator, with unchanged sample prompt and constraint-wise aggregation documented as an adaptation. Original citation for the technique. |
| L09. Madaan et al., [Self-Refine: Iterative Refinement with Self-Feedback](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91edff07232fb1b55a505a9e9f6c0ff3-Abstract-Conference.html), 2023 | NeurIPS main-conference proceedings, peer-reviewed | One model generates, critiques and revises an answer. No financial diagnosis reference is provided. | Core external single-agent candidate; preserves the refinement mechanism on our fixed packet and schema. |
| L10. Yao et al., [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629v3), 2023 | ICLR 2023 camera-ready paper; original paper describes publication version | Interleaves reasoning with environment/tool actions. Supplying all observations in one prompt removes much of the tool-selection problem. | Conditional if M09 retains useful read-only evidence/calculation tools. All arms must have equivalent permitted access. |
| L11. Du et al., [Improving Factuality and Reasoning in Language Models through Multiagent Debate](https://proceedings.mlr.press/v235/du24e.html), 2024 | ICML proceedings, peer-reviewed | Multiple instances propose and exchange answers over rounds. Not evidence of financial correctness. | Core external debate-method candidate for RQ4, with budget-matched independent revision as a control. |
| L12. Yu et al., [FinCon: A Synthesized LLM Multi-Agent System with Conceptual Verbal Reinforcement for Enhanced Financial Decision Making](https://proceedings.neurips.cc/paper/2024/hash/f7ae4fe91d96f50abc2211f09b6a7e49-Abstract-Conference.html), 2024 | NeurIPS main-conference proceedings, peer-reviewed | Manager/analyst hierarchy plus feedback across sequential investment decisions. Its task uses trading/portfolio actions and profit-and-loss reward. | Closest financial hierarchy candidate; a static adapter must be called FinCon-inspired, since it omits the sequential reinforcement mechanism. |
| L13. Xiao et al., [TradingAgents: Multi-Agents LLM Financial Trading Framework](https://arxiv.org/abs/2412.20138v7), 2025 version | Original record reports an oral presentation at “Multi-Agent AI in the Real World”; main-conference archival publication not verified here | Analysts, Bull/Bear debate and risk management culminate in trading decisions. The legacy project's architecture is closely related. | Conditional financial diagnostic adaptation; document which roles and stages survive. Do not compare its trading returns to diagnosis quality. |
| L14. Li et al., [HedgeAgents: A Balanced-aware Multi-agent Financial Trading System](https://doi.org/10.1145/3701716.3715232), 2025 | Published in the **Companion Proceedings** of the ACM Web Conference 2025, pp. 296–305; [proceedings PDF front matter](https://openreview.net/pdf/ba41f2bbe664d580769fb4af662a9fe8845888b8.pdf) and DOI metadata checked | Multi-asset hedging experts coordinated by a fund manager. Its essential hedging/action setting exceeds our direct-equity diagnosis scope. | Related work; exclude as a core executable baseline. Do not label it a main-track WWW paper on the evidence inspected. |
| L15. Zhao et al., [AlphaAgents: Large Language Model based Multi-Agents for Equity Portfolio Constructions](https://arxiv.org/abs/2508.11152v1), 2025 | Preprint; peer-reviewed publication not verified in this review | Equity selection under differing risk tolerances. Already prevents a broad novelty claim about risk-aware financial agent teams. | Related work; stock-picking performance is not a diagnosis reference. |
| L16. Zhang et al., [Stop Overvaluing Multi-Agent Debate](https://arxiv.org/abs/2502.08788v3), 2025 | Position preprint; accepted publication not verified in this review | Challenges weak baselines and evaluation setups for debate. Its findings cannot establish our architecture's performance. | Evaluation motivation only; do not use as the original self-consistency citation or as proof heterogeneity always helps. |
| L17. Becker et al., [Stay Focused: Problem Drift in Multi-Agent Debate](https://aclanthology.org/2026.findings-eacl.268/), 2026 | Findings of EACL proceedings, peer-reviewed | Studies debate moving away from the original problem, with expert analysis and mitigation methods. | Recent context for preserving correct findings across debate rounds; a drift detector is not our financial-quality judge. |

## External comparison shortlist and adaptation requirements

The core plan uses original published methods plus task-specific controls. These
are candidates for M09, not an assertion that the newest or strongest possible
financial diagnosis architecture has been found. No inspected external system is
an unmodified solution to exactly this input/output contract.

| Candidate | Preserve | Adapt openly | Required control or feasibility decision |
|---|---|---|---|
| Self-consistency (L08) | Independent samples and answer aggregation | Vote over explicit constraint states; define ties and selection/synthesis of explanations; retain every sample | Match sample prompt, model and settings to the single-sample control. Voting is a method output, never the reference answer |
| Self-Refine (L09) | Generate → self-feedback → revise with the same model | Feedback rubric concerns correct checks, support and omissions; feedback sees only permitted evidence | Include initial and final outputs and charge all stages to the budget; no gold feedback |
| Multiagent debate (L11) | Independent initial answers, cross-agent exchange and fixed update rounds | Apply to the same diagnosis schema; preserve evidence IDs and pre/post answers | Compare to independent revision with equal allowance; distinguish this symmetric method from legacy Bull/Bear roles |
| FinCon-inspired static hierarchy (L12) | Analyst reports and manager synthesis | Replace trading action with diagnosis and remove reward-driven episodic updates | Audit overlap with our decomposition. If equivalent, it is an architectural ancestor, not an independent comparator. No “full FinCon reproduced” claim |
| TradingAgents-inspired diagnostic adapter (L13) | Financial specialist reports, adversarial review and final synthesis where meaningful | Remove trade execution/selection; explicit constraints replace free-form risk appetite | Include only if stages still meaningfully solve the task under equivalent evidence/budget; otherwise document exclusion rather than compare an artificial straw man |
| ReAct (L10) | Actual action/observation loop | Tools query the frozen packet and deterministic calculations, without live retrieval | Defer if tool use is vacuous with the chosen packet; do not give this arm extra information |

Before selecting an external implementation, M09 must record its source revision,
license, original algorithm stages, adapter diff, removed mechanisms, input/output
translation, resource settings, and why the adaptation is still informative. A
paper-faithful implementation from the original description is acceptable if named
as such; it must not be called a reproduced upstream artifact. Resolve overlap
among adapted arms before paying to run duplicates. Refresh recent task-matched
methods at the M11 protocol freeze.

The first paper must include at least one informative external single-agent method
and one external multiagent/debate method on the same task, in addition to internal
and deterministic controls. A non-equivalent financial trading system need not be
forced into the experiment merely to use a recognizable name. If the retained
claim specifically asserts superiority over financial agent architectures, an
informative financial adaptation is necessary or that claim must be removed.

## Citation corrections for the new paper

The new design cites **Wang et al., ICLR 2023** directly for self-consistency (L08).
Zhang et al. (L16) is retained only for its evaluation argument. This corrects the
technique attribution in the research plan. The archived manuscript bibliography
and its full literature narrative are not rewritten by M02; M14 must apply the
following changes to the new manuscript rather than retroactively validate it:

- Replace the secondary self-consistency attribution with the original L08 record.
- Use the published NeurIPS entry for FinCon, including its correct full author
  list; the existing bibliography omits Yuechen Jiang and should not be copied.
- Replace the HedgeAgents preprint-only entry with its published **Companion
  Proceedings** record, without silently upgrading its track.
- Distinguish TradingAgents' presentation record, unverified preprint publication
  statuses and operational provider documentation from peer-reviewed research.
- Include investor/task sources L01–L04 and reference/evidence work L05–L07; cite
  original methods L08–L11 and current debate analysis L17 where relevant.
- Check the final published version of Conv-FinRe before copying authors/pages/DOI
  into the manuscript. M02 verified author-declared SIGIR acceptance, not final
  proceedings metadata. Prefer the published version once verified.

ArXiv hosting does not itself mean a work was not peer reviewed: several original
camera-ready papers are available there. Conversely, an arXiv DOI or a repository's
popularity does not prove acceptance. Preserve the status actually verified.

## Positioning that follows from this review

Investor-aware recommendations, financial multiagent workflows, citation evaluation
and selective prediction all have substantial prior work. Our proposed addition is
a bounded diagnosis/reference artifact joining explicit constraint violations,
allocation-scope interpretation and local evidence gaps, with controlled method
comparisons. This is a candidate distinction, not an exhaustive “first” claim.

The relevant empirical outcome is whether that combination exposes consequential
errors and useful differences beyond a strong deterministic report. This review
supports conducting the study; it cannot establish in advance that the result is
novel enough for a particular venue or that multiagent decomposition will win.
