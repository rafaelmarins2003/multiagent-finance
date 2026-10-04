# M02 — Research questions and contribution plan

Date: 2026-09-13. Status: design decisions for the next study, not findings or a
frozen experimental protocol. Depends on the [task specification](task-specification.md),
[literature matrix](literature-matrix.md), and [venue assessment](venue-assessment.md).

**Amendment (2026-09-13, M03):** no finance reviewers are available. The
[bounded-scope decision](scope-decision.md) supersedes parts of this plan. The
original M02 text below is kept for traceability; where they differ, the decision governs:

- RQ1 becomes the bounded question on **reference-exact diagnoses** from
  stipulated synthetic packets; reviewer-judged adequacy is not the primary outcome.
- The practical-effect margins are not financially validated. M11 freezes margins
  from pilot precision and stated author assumptions.
- Explanation quality, reader benefit, improvement over templates and expert
  agreement are unsupported claims. RQ2–RQ4 remain, scored by exact components.
- Working title: **Verifiable Constraint and Evidence Reasoning in Synthetic
  Equity-Allocation Diagnoses: Evaluating Single-Agent and Multiagent LLM Methods**.
- Decision point S1 (C11) must be resolved before M09 builds the decomposition arm.

**Owner decisions (2026-09-13, [decision log](decision-log.md)):**

- S1 is resolved by English source-linked notes, with structured records as a
  control condition.
- Every arm receives the citation convention.
- Execution runs under Ollama Cloud subscription limits (parallelism ≤ 3). Money is
  not the constraint; the controlled resource is still generated tokens, and models
  will be reviewed.
- Open-source licensing: Apache-2.0 for code, CC BY 4.0 for data and documentation.

## Proposed contribution

Develop and release an independently assessable benchmark for explaining alignment
between a declared equity allocation and explicit investor constraints. The benchmark
separates observed exposures, individual policy checks, and evidence sufficiency;
it includes paired policy, scope, and evidence interventions. Compare deterministic
reports, strong single-agent methods, and task-based agent decomposition under a
declared inference budget, measuring supported explanation quality and diagnostic
errors independently of model consensus.

That paragraph is a proposal. Until M12/M13 complete, write “we plan to evaluate,”
not “we show.” Working paper title: **Evidence-Supported Equity-Constraint Diagnosis:
Evaluating Single-Agent and Multiagent Methods**. Use a results-specific title only
after the evidence exists.

The candidate contribution combines a useful task/reference artifact with controlled
evidence about when additional inference helps. New field names, familiar analyst
roles, and another trading-firm simulation do not establish novelty. A narrower
task alone does not establish novelty either. M14 must refresh the related-work
comparison and explain what our released cases and measurements add.

## Primary question

**RQ1:** With the same permitted evidence, observation tools, underlying model and
total generated-token allowance, does task-based multiagent decomposition improve
the proportion of independently judged adequate diagnoses over a strong
single-agent strategy, without a practically important increase in diagnostic errors?

The primary contrast is one decomposed, non-debate arm against one single-agent
strategy chosen using development/pilot data only. Candidates for that comparator
are one-pass generation, controlled self-consistency, and a Self-Refine adaptation.
Freeze the choice and configuration before final evaluation; publish all candidate
development comparisons so the selection is auditable. The deterministic report
control remains mandatory regardless of which LLM comparator is selected.

The decomposition should follow the task's needs (exposure/evidence assessment,
policy checks, synthesis) rather than preserve every legacy analyst role. M09
defines the actual graph. This is a comparison of a specified decomposition
strategy, not proof that any gain is caused by agents in general. M10 additionally
compares the same stages in a single-agent workflow and role-neutral replicas with
matched scheduling where feasible, to distinguish specialist instructions,
partitioning and extra inference from the orchestration itself.

### Outcome and practical target

Proposed primary outcome: **adequate-diagnosis rate** over all assigned cases and
repetitions. A diagnosis is adequate only if it has a valid output, accounts for
all required checks correctly, explains the required material findings and gaps,
links them to admissible evidence, and contains no material unsupported financial
claim. M03 must define reviewable anchors for “material” and “adequate,” allow
equivalent wording, and measure annotator agreement. Word count is not a proxy.

Report the outcome's components separately: false violations, missed violations,
required-fact omissions, claim support, warranted/unnecessary abstention and
operational failures. A single joint score must not hide the source of a change.
Report raw outputs and outputs after verification as separate endpoints; the
primary architecture comparison uses raw outputs. Reviewer blinding should remove
system names and standardize presentation without editing substantive answers.

Initial planning target, **not a finance-validated standard**: a 5 percentage-point
absolute improvement in adequate diagnoses (five additional adequate reports per
100 cases), with no more than a 1 percentage-point increase in either false-violation
or missed-violation rate. M03 must review the practical meaning of these margins;
M11 must freeze justified margins and sample size before final outcomes. They must
not be loosened after observing final arm rankings. Financial errors can have
unequal consequences; report both directions even if a later loss function is used.

Estimate paired differences and uncertainty clustered by underlying portfolio or
construction family; repeated calls and profile variants are not independent
portfolios. M08 defines denominators, missing-output handling, intervals and
multiplicity. An improvement claim requires uncertainty consistent with the frozen
practical target and error limits. If resources cannot distinguish those effects,
report an imprecise estimate and narrow the claim. Nonsignificance is not equivalence.

### Resource being controlled

For the primary architecture comparison, use the same model identifier/version
and a per-case cap `B` on **aggregate generated tokens across every model call**,
including intermediate reports, feedback, aggregation and retries. Select numerical
`B` values and per-stage allocation on development data; M11 freezes them. A single
agent may spend its allowance on multiple samples or revisions. Equal call counts
are not the control, and a cap does not imply equal realized token use.

Use a common input packet that fits every arm's context without differential
truncation. Record actual input/output tokens, calls, failed attempts, verified
repairs, monetary accounting and end-to-end wall time. More agent interactions can
repeat input tokens, so equal generated-token caps do **not** establish equal total
compute, total tokens, cost, or latency. Show quality/resource curves at prespecified
budgets; add a total-token or cost-matched analysis if the corresponding claim is
retained. Treat hidden/unreported usage as unknown, not zero. M07 must establish
whether the provider can enforce and measure the chosen cap before RQ1 is executable.

Fix structured-output mode, context/output limits, common generation settings,
retry policy and concurrency within a comparison. If an algorithm needs a different
sampling setting, state it as an intervention or compare the bundled strategies;
do not call it an isolated architecture effect. Provider blocking, timeouts and
cutoff rules must be common. Repeated observations retain their own IDs; all retry
costs and failures stay visible.

## Secondary questions

| Question | Experiment | Outcome and claim boundary |
|---|---|---|
| RQ2: Is the diagnosis sensitive to relevant investor constraints and invariant to irrelevant profile wording? | Paired cap changes on fixed observations; label-only changes with identical policy; scope changes analyzed separately | Correct affected-check transitions, unchanged unrelated checks and observations. Establishes constraint sensitivity, not measured investor psychology |
| RQ3: Does the system preserve known findings while handling insufficient or conflicting evidence? | Necessary evidence removal, optional evidence removal, stale/wrong-entity evidence, source conflict and sufficient lower bounds | Correct local abstention, unnecessary abstention, unsupported assertions, preservation of established breaches. Failure to execute is reported separately |
| RQ4: Does debate help beyond equivalent additional inference? | Non-debate decomposition plus a fixed debate stage versus non-debate decomposition given the same extra allowance for independent review/refinement | Paired quality/error and resource differences; retain unfavorable outcomes. A debate arm with a larger budget alone estimates a bundled system change |

Keep these three secondary questions in the core plan. Model routing is **deferred
from the initial paper** unless resources support a separately controlled study.
Cheap-model substitution, random/permuted assignment and competence-based routing
would all be needed before attributing gains to routing by competence. Existing
B3-R/B4-R software can remain available without becoming a required paper claim.

## Claim-to-evidence map

| Proposed claim | Required evidence | What would not establish it | Tasks |
|---|---|---|---|
| The benchmark measures a useful, bounded diagnosis task. **Restricted (scope decision):** a synthetic constraint/evidence reasoning task with exact rule references; usefulness for real review is not claimed | Independent rubric review, documented case construction, evidence dependencies, annotation agreement, released reference and limitations | A schema, 12 author-written cases, or successful parsing alone | M03–M06, M13 |
| Decomposition provides a practical quality benefit. **Restricted:** a reference-exact correctness difference under bounded RQ1, without a financial-benefit claim | RQ1 contrast and controls, adequate comparator, repeated held-out runs, effect estimates and error guardrails | Internal consensus, more factors, longer reports, or more tokens | M07–M12 |
| Diagnoses respond to the declared investor policy | RQ2 transitions and invariances using identical underlying evidence | Comparing unrelated portfolios with assigned profile labels | M05, M08, M10–M12 |
| The system handles uncertainty appropriately | RQ3 local evidence interventions and independent expectations, with errors separate | Higher conclusiveness or more uses of “inconclusive” | M03, M08, M10–M12 |
| Debate adds value | RQ4 controls for extra inference and same model/evidence; preserved pre/post debate outputs | A cheaper heterogeneous route or a single longer run | M09–M12 |
| The software/report improves over simple rules. **Removed:** blind human assessment of explanatory value is unavailable | Strong deterministic checker plus templates; blind assessment of explanatory value and errors | Deliberately impoverished templates or arithmetic-only scoring | M03, M06, M09–M12 |
| Results are reproducible within declared limits | Frozen inputs, independent references, preserved outputs/failures/repetitions, pinned analysis and an offline regeneration command | SQLite existence, schema validation, or screenshots of tables | M05, M07, M13 |

## Results that challenge the premise

- If templates explain the task adequately and LLMs add no measured benefit, prefer
  the deterministic product. Do not manufacture ambiguity or weaken the control to
  rescue an agent paper. The benchmark/error analysis may remain publishable only
  if it adds substantive reusable evidence beyond its simple rules.
- If a strong single-agent method matches or beats decomposition at the frozen
  practical margins, use it as the default. A rigorously supported negative result
  about extra orchestration is useful; an underpowered tie is not that result.
- If debate degrades correct findings or only helps with a larger budget, report
  that outcome and remove the corresponding superiority claim.
- If domain reviewers cannot agree on the target or the packet does not support
  an independent reference, repair the task before main inference. Model agreement
  cannot resolve an ambiguous annotation target.
- If financial reviewers are unavailable, M03 records a scope reduction to exact
  synthetic constraint/evidence reasoning. Do not silently retain claims of expert
  financial quality or actual adviser usefulness. **Invoked on 2026-09-13**; see the
  [scope decision](scope-decision.md).

## Connection to the reviews

| Reviewer concern | M02 decision | Still needed |
|---|---|---|
| Personalization promised but untested | Explicit constraint sensitivity and label-only invariance in RQ2 | Actual paired evaluation |
| Circular accuracy; inconclusive handling | Independent targets, local insufficiency and separate failure outcomes | Reference, metrics and runs |
| Missing external baselines and ablations | Original methods and explicit adaptation shortlist; RQ1/RQ4 controls | Implement, audit and execute comparisons |
| Unclear portfolio origin, profiles and scope | Declared scope and synthetic-policy provenance are part of each case | Frozen documented workload and source audit |
| Uncontrolled model/budget/latency differences | One primary model and aggregate generated-token budget; other resources reported | M07 instrumentation repairs and repeated runs |
| Overreliance on preprints and weak domain grounding | Task literature and original method citations, with verified publication status | Refresh literature and rewrite the paper in M14 |
| Planned, implemented and evaluated work mixed | Every artifact states its status and downstream evidence requirements | Continue this discipline through release and writing |

M02 resolves the direction and design questions. It does not close the runtime or
evaluation defects recorded in M01. The next task is M03: make the independent
reference and its financial-review limitations concrete before changing schemas.
