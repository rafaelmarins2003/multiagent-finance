# M02 — Publication scope and submission constraints

Checked: 2026-09-13. This is a scope assessment, not a submission or a promise of
acceptance. All three inspected 2026 main-paper submission deadlines have passed.
Use these editions to understand fit and likely space constraints; recheck the
actual future call before scheduling, formatting or submitting a new study.

## Candidate venues

| Venue / official call | Verified 2026 requirements | Fit for this project — our assessment |
|---|---|---|
| [BRACIS 2026](https://bracis.sbc.org.br/2026/bracis/), General Applications track | English; up to 15 pages including references/appendices; Springer proceedings format; double-anonymous review; JEMS3; author reviewing commitment; registration and presentation for accepted work. Extended submission deadline: 2026-05-04. | A reasonable first target category for a well-supported application/evaluation contribution using established methods. The Main Track asks for novel methods; familiar roles alone would be weak positioning there. |
| [ACM ICAIF 2026](https://icaif2026.org/call-for-papers.html) | At most 8 pages total including references, ACM `sigconf`, PDF via CMT; double-blind; no supplementary materials/appendices; no rebuttal; reviewing commitment; in-person presentation. Extended deadline: 2026-08-09. | Closest financial audience: the call covers financial benchmarks, agents, responsible AI and robo-advising. A stronger fit after independent financial reference review and convincing evaluation. Keep the main argument self-contained despite the tight page limit. |
| [ENIAC 2026](https://bracis.sbc.org.br/2026/eniac/) | At most 12 pages including references/appendices, SBC template; Portuguese or English; Portuguese papers need English title/abstract; double-anonymous; JEMS3 Main or Undergraduate track as applicable. Extended deadline: 2026-06-22. | Still a legitimate option for a rigorous bounded study. The call welcomes ongoing research and practical experiments; that does not remove the need for reproducible inputs and defensible quality claims raised by these reviews. |

Source access: the official BRACIS and ENIAC pages returned HTTP 200 through a
read-only Python `requests` fetch, although the web reader failed on those URLs.
Their call text was inspected directly. ICAIF's official call was available in the
web reader. No future-edition deadlines, fees, rankings or acceptance rates are
assumed. No registration, submission or contact with organizers was performed.

## Scope decision

Plan for a complete application/evaluation paper suitable in scope for BRACIS
General Applications or ICAIF, and choose the venue after the evidence exists.
Do not expand into trading forecasts, asset optimization or a routing paper to
make the architecture seem larger. M02 narrows the initial study to one primary
comparison and three secondary questions; routing is deferred.

A useful narrative should fit around five elements: the bounded financial task,
the independent reference and workload, fair method comparisons, paired quality
and uncertainty results, and a reproducible artifact with limitations. A conference
page limit does not justify omitting the case-selection procedure, source dates,
model assignments, budget definition or main evaluation protocol.

The main paper must explain the protocol even when an artifact is available.
Where a call disallows supplements, an external repository must not be used to
hide information necessary to assess the central claim. M14 must follow the chosen
edition's anonymity, authorship/AI-use, originality and artifact-link rules. These
are future submission requirements, not a reason to stop local development now.

## Readiness criteria before choosing a submission

- The M03 reference is workable and its financial-review status is explicit.
  Update (2026-09-13): no financial review is available. The
  [scope decision](scope-decision.md) bounds the study to synthetic reasoning,
  which weakens the ICAIF fit described above.
- M05 documents actual portfolio and policy provenance, not just case count.
- Strong deterministic and external method comparisons survive M09's adaptation
  audit; M12 answers the prespecified questions with uncertainty and repetitions.
- M13 regenerates the paper's results from permitted saved artifacts.
- M14 can explain a useful contribution even if templates or a single agent win.

If the task reduces to simple comparisons already fully explained by templates,
the project can become a better tool without yet becoming a stronger research
paper. Address that finding before selecting a venue or adding more agents.
