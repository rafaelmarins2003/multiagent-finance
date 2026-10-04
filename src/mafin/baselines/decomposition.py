"""Task-based decomposition arms for the v2 contract (M09).

The decomposition is by **constraint family**, not by market-analysis persona: the
task is deciding the checks of an assessment plan, so the units that can be divided
are the checks themselves. Each analyst answers a disjoint set of checks of one
family; a moderator assembles the final record; the debate variant inserts one
challenge and one revision per family.

Every agent receives the same task definition as the single agent
([`prompts.py`](../diagnosis/prompts.py), OD-02). The addenda below assign
responsibility and nothing else: an arm that also changed the conventions would
measure the wording, not the architecture.

Every intermediate report is structured and carries packet evidence IDs, so the
moderator never receives a claim it cannot trace, and the handoff is inspectable
after the run. The moderator's answer is the arm's answer even when it departs from
an analyst: departures are recorded in the handoff report, never silently repaired.
Repairing them would measure the repair.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from mafin.agents.base import Agent
from mafin.baselines.review import REVIEW_OUTPUT, render_review_packet, render_review_system
from mafin.config import DEFAULT_LLM
from mafin.diagnosis import prompts as diagnosis_prompts
from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.outputs import ModelDiagnosis

DECOMPOSITION_PROMPT_VERSION = "mafin-decomposition-prompt/en-1"

#: Metric to family. A plan metric with no entry forms its own family, so a new
#: metric is never silently attached to an unrelated analyst.
FAMILIES: dict[str, str] = {
    "position_weight": "position_limits",
    "sector_weight": "sector_limits",
    "equity_fraction_of_total": "total_exposure",
    "sleeve_position_contribution": "total_exposure",
    "annualized_portfolio_volatility": "risk_statistics",
    "funding_assignment": "funding",
}

ANALYST_ADDENDUM = """
You are one analyst of a team. You are responsible only for the checks listed below.
Return one entry for each of them and no entry for any other check. Include the
observations your checks link to. The conventions above apply unchanged.
"""

CHALLENGER_ADDENDUM = """
You review another analyst's answer for the checks listed below. Name only concerns
you can ground in the packet: a state the evidence does not support, a missing or
wrong gap reason, a missing citation, or an observation that is not established.
Cite the evidence IDs behind each concern. Raise nothing when the answer is sound;
an objection without packet evidence is worse than none.
"""

REVISION_ADDENDUM = """
You are the analyst again, with the reviewer's concerns for your checks. Correct what
the packet shows to be wrong and keep what is right; say so in the rationale. Return
the same checks as before, with the observations they link to.
"""

MODERATOR_ADDENDUM = """
You assemble the team's final answer. The analysts' answers for their checks are
given below with their evidence IDs. Return one entry for every check in the plan,
exactly once, keeping each analyst's decision unless the packet contradicts it; when
you change one, say why in its rationale. Include every observation your checks link
to, with an observation_id you define here.
"""


class Concern(BaseModel):
    check_id: str
    concern: str
    suggested_status: str | None = None
    evidence_refs: list[str] = Field(default_factory=list)


class ChallengeSet(BaseModel):
    """A reviewer's grounded objections; an empty list means the answer stands."""

    model_config = ConfigDict(extra="forbid")
    concerns: list[Concern]


def families(packet: DiagnosisInput) -> dict[str, list[str]]:
    """Check IDs per family, in plan order; families partition the plan."""
    grouped: dict[str, list[str]] = {}
    for item in packet.assessment_plan:
        family = FAMILIES.get(item.metric, item.metric)
        grouped.setdefault(family, []).append(item.check_id)
    return grouped


#: Metrics each family legitimately needs, for the isolated-evidence intervention.
FAMILY_METRICS: dict[str, tuple[str, ...]] = {
    "position_limits": ("position_weight",),
    "sector_limits": ("position_weight", "sector"),
    "total_exposure": ("position_weight", "equity_fraction_of_total"),
    "risk_statistics": ("annualized_portfolio_volatility", "annualized_asset_volatility"),
    "funding": ("obligation_due", "obligation_active", "funding_assignment"),
}


def restrict_packet(packet: DiagnosisInput, family: str, check_ids: list[str]) -> DiagnosisInput:
    """The packet an analyst sees when evidence access is restricted to its family.

    Kept: the scope declaration, the policies of its checks, the records of its own
    entities, and the metrics its family needs. Dropped: other entities, other
    metrics and unrelated text. The filter is computed from the plan, never from
    labels, and the case's reference is untouched: this restricts one agent's view,
    not the task.

    Removing a role and removing its information are different interventions, so this
    one keeps every role in place.
    """
    plan = [item for item in packet.assessment_plan if item.check_id in set(check_ids)]
    entities = {item.entity for item in plan} | {"sleeve"}
    metrics = set(FAMILY_METRICS.get(family, ()))
    keep = {packet.scope.source_ref}
    keep |= {item.policy_ref for item in plan if item.policy_ref is not None}
    keep |= {
        record.evidence_id for record in packet.evidence
        if record.entity in entities or record.metric in metrics
    }
    evidence = [record for record in packet.evidence if record.evidence_id in keep]
    update = {"assessment_plan": plan, "evidence": evidence}
    if packet.notes is not None:
        update["notes"] = packet.notes.model_copy(update={
            "texts": {ref: text for ref, text in packet.notes.texts.items() if ref in keep},
        })
    return packet.model_copy(update=update)


def _assignment(packet: DiagnosisInput, check_ids: list[str]) -> str:
    plan = {item.check_id: item for item in packet.assessment_plan}
    lines = []
    for check_id in check_ids:
        item = plan[check_id]
        limit = f" {item.operator} {item.limit}" if item.limit is not None else f" {item.operator}"
        lines.append(f"- {check_id}: {item.metric} of {item.entity}{limit}")
    return "\n".join(lines)


class _DecompositionAgent(Agent):
    """Driven by the runner with explicit arguments, never as a graph node."""

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError(
            "decomposition agents receive the packet, the presentation and their "
            "assigned checks from the runner, not a graph state"
        )


class FamilyAnalystAgent(_DecompositionAgent):
    """Answers the checks of one family, with their observations and citations."""

    system_prompt = diagnosis_prompts.SYSTEM_PROMPT + ANALYST_ADDENDUM

    def __init__(self, family: str, model: str = DEFAULT_LLM, **kwargs: Any):
        self.role = f"analyst_{family}"
        self.family = family
        super().__init__(model=model, **kwargs)

    def run_diagnosis(
        self, packet: DiagnosisInput, presentation: str, check_ids: list[str],
    ) -> ModelDiagnosis:
        prompt = (
            f"{diagnosis_prompts.render_user_prompt(packet, presentation)}\n\n"
            f"Your checks ({self.family}):\n{_assignment(packet, check_ids)}"
        )
        return self._invoke_structured(prompt, schema=ModelDiagnosis)

    def revise(
        self, packet: DiagnosisInput, presentation: str, check_ids: list[str],
        answer: ModelDiagnosis, challenge: ChallengeSet,
    ) -> ModelDiagnosis:
        prompt = (
            f"{diagnosis_prompts.render_user_prompt(packet, presentation)}\n\n"
            f"Your checks ({self.family}):\n{_assignment(packet, check_ids)}\n\n"
            f"Your previous answer:\n{answer.model_dump_json(indent=2)}\n\n"
            f"Reviewer concerns:\n{challenge.model_dump_json(indent=2)}\n"
            f"{REVISION_ADDENDUM}"
        )
        return self._invoke_structured(prompt, schema=ModelDiagnosis)


class ChallengerAgent(_DecompositionAgent):
    """Reviews one family's answer and raises packet-grounded concerns."""

    role = "challenger"
    system_prompt = render_review_system(CHALLENGER_ADDENDUM)

    def run_diagnosis(
        self, packet: DiagnosisInput, presentation: str, check_ids: list[str],
        answer: ModelDiagnosis,
    ) -> ChallengeSet:
        prompt = (
            f"{render_review_packet(packet, presentation)}\n\n"
            f"Checks under review:\n{_assignment(packet, check_ids)}\n\n"
            f"The analyst's answer:\n{answer.model_dump_json(indent=2)}\n\n{REVIEW_OUTPUT}"
        )
        return self._invoke_structured(prompt, schema=ChallengeSet)


class ModeratorAgent(_DecompositionAgent):
    """Assembles the final record from the analysts' answers."""

    role = "moderator"
    system_prompt = diagnosis_prompts.SYSTEM_PROMPT + MODERATOR_ADDENDUM

    def run_diagnosis(
        self, packet: DiagnosisInput, presentation: str, reports: dict[str, ModelDiagnosis],
    ) -> ModelDiagnosis:
        handoff = {
            family: json.loads(answer.model_dump_json()) for family, answer in reports.items()
        }
        prompt = (
            f"{diagnosis_prompts.render_user_prompt(packet, presentation)}\n\n"
            f"Analyst answers:\n{json.dumps(handoff, ensure_ascii=False, indent=2)}"
        )
        return self._invoke_structured(prompt, schema=ModelDiagnosis)


def analyst_report(
    packet: DiagnosisInput, family: str, check_ids: list[str], answer: ModelDiagnosis,
) -> dict[str, Any]:
    """What the analyst returned against what it was asked for."""
    emitted = [check.check_id for check in answer.checks]
    return {
        "family": family,
        "assigned_checks": list(check_ids),
        "answered_checks": emitted,
        "extra_checks": sorted(set(emitted) - set(check_ids)),
        "missing_checks": sorted(set(check_ids) - set(emitted)),
        "cited_evidence": sorted({ref for check in answer.checks for ref in check.evidence_refs}),
    }


def moderator_deviations(
    reports: dict[str, ModelDiagnosis], final: ModelDiagnosis,
) -> list[dict[str, Any]]:
    """Checks the moderator decided differently from the analyst who owned them."""
    analyst = {
        check.check_id: (family, check)
        for family, answer in reports.items() for check in answer.checks
    }
    deviations = []
    for check in final.checks:
        if check.check_id not in analyst:
            deviations.append({"check_id": check.check_id, "family": None,
                               "analyst_status": None, "moderator_status": check.status,
                               "analyst_gaps": None,
                               "moderator_gaps": sorted(g.reason for g in check.gaps)})
            continue
        family, source = analyst[check.check_id]
        source_gaps = sorted(gap.reason for gap in source.gaps)
        final_gaps = sorted(gap.reason for gap in check.gaps)
        if source.status != check.status or source_gaps != final_gaps:
            deviations.append({
                "check_id": check.check_id, "family": family,
                "analyst_status": source.status, "moderator_status": check.status,
                "analyst_gaps": source_gaps, "moderator_gaps": final_gaps,
            })
    return deviations
