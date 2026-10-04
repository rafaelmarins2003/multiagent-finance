"""Deterministic rule control as a runner arm (M09).

The control answers a v2 packet with the deterministic rules of
[`rules.py`](../diagnosis/rules.py) and a fixed explanation template. It makes no
model call, so it consumes no generated tokens and cannot fail for provider reasons.
It runs through the same plan, manifest, tracing and scoring path as the LLM arms, so
its result is comparable item by item.

It is **not** the M03 re-derivation ([`rederive.py`](../research/rederive.py)) and not
the M06 verifier: those read the research package or check a record after the fact.
This arm answers the same packet an LLM arm receives, under the same contract.

What it can assess: every check the assessment plan states, from the packet's own
records, under the written admissibility, bound and gap conventions.

What it cannot assess: anything the plan does not state. It has no view on whether a
policy is prudent, whether the case is realistic, whether an unstated risk matters, or
what an investor should do. Its prose is a template, not an explanation written for a
reader, and the study makes no claim that either kind helps anyone
([scope decision](../../../docs/research/scope-decision.md)).
"""

from __future__ import annotations

from mafin.diagnosis.inputs import Assessment, DiagnosisInput
from mafin.diagnosis.outputs import CheckOutput, ModelDiagnosis
from mafin.diagnosis.rules import diagnose_deterministically

CONTROL_VERSION = "mafin-rule-control/1"

EXPLANATION = (
    "Rule control {version}: each check of the assessment plan was decided from the "
    "frozen packet under the written conventions. {decided} of {total} checks are "
    "decided and {undetermined} remain undetermined for a stated reason. This covers "
    "only the constraints the plan states; it does not establish that the financial "
    "situation as a whole is suitable, nor that the declared policies are prudent."
)


def _rationale(item: Assessment, check: CheckOutput) -> str:
    """One sentence per check, from the plan and the decided state."""
    target = (
        f"{item.metric} of {item.entity}" if item.metric != "funding_assignment"
        else f"funding of {item.entity}"
    )
    limit = f" {item.operator} {item.limit}" if item.limit is not None else ""
    scope = f" over {item.scope}"
    window = f" for {item.required_window}" if item.required_window else ""
    if check.gaps:
        needs = "; ".join(f"{gap.reason} ({gap.required_input})" for gap in check.gaps)
        return f"{target}{limit}{scope}{window}: undetermined. Missing: {needs}."
    return f"{target}{limit}{scope}{window}: {check.status}."


def diagnose_with_rules(packet: DiagnosisInput) -> ModelDiagnosis:
    """The deterministic answer with the control's own English template prose.

    The states, gaps, citations and observations are exactly those of the rule
    engine; only the prose differs, so that the control reads in the study's
    language without changing the reference implementation.
    """
    answer = diagnose_deterministically(packet)
    plan = {item.check_id: item for item in packet.assessment_plan}
    checks = [
        check.model_copy(update={"rationale": _rationale(plan[check.check_id], check)})
        for check in answer.checks
    ]
    statuses = [check.status for check in checks]
    decided = sum(status in {"met", "violated"} for status in statuses)
    undetermined = sum(status == "undetermined" for status in statuses)
    return answer.model_copy(update={
        "checks": checks,
        "explanation": EXPLANATION.format(
            version=CONTROL_VERSION, decided=decided, total=len(checks),
            undetermined=undetermined,
        ),
    })
