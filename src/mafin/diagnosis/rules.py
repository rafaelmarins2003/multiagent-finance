"""Deterministic v2 checks on explicit policies, without importing reference labels.

This is the foundation for the M09 rule control, not an LLM answer repair. The
reference implementation in mafin.research remains a separate software cross-check.
"""

from __future__ import annotations

from fractions import Fraction

from mafin.diagnosis.calculations import (
    Requirement,
    decimal_text,
    measure,
    select_evidence,
)
from mafin.diagnosis.inputs import PLAN_REF, Assessment, CheckStatus, DiagnosisInput
from mafin.diagnosis.outputs import CheckOutput, Gap, ModelDiagnosis, ObservationOutput

RULE_ENGINE_VERSION = "mafin-deterministic-rules/1"
SUPPORTED_POLICY_VERSIONS = {"equity-constraint-rubric/0.3"}

RESOLUTIONS = {
    "missing_input": "Fornecer o dado solicitado com origem e data.",
    "missing_constraint": "Declarar a política explícita; o perfil não a substitui.",
    "stale_input": "Fornecer evidência dentro da idade máxima declarada.",
    "future_evidence": "Fornecer evidência disponível até a data de diagnóstico.",
    "conflicting_sources": "Conciliar as fontes ou declarar uma regra de precedência.",
    "scope_unknown": "Declarar o escopo e a fração sobre os ativos financeiros investíveis.",
    "incompatible_measurement": "Fornecer a medida na janela e convenção requeridas.",
    "unsupported_calculation": "Fornecer a estatística de carteira; dados de ativos não bastam.",
    "incomplete_mapping": "Completar o mapeamento dos instrumentos para o setor.",
}


def gaps(requirements: frozenset[Requirement]) -> list[Gap]:
    return [
        Gap(reason=r.reason, required_input=r.required_input, resolution=RESOLUTIONS[r.reason])
        for r in sorted(requirements, key=lambda r: (r.reason, r.required_input))
    ]


def interval_status(low: Fraction, high: Fraction, item: Assessment) -> CheckStatus:
    limit = Fraction(item.limit)
    if item.operator == "le":
        if high <= limit:
            return "met"
        if low > limit:
            return "violated"
    elif item.operator == "ge":
        if low >= limit:
            return "met"
        if high < limit:
            return "violated"
    elif item.operator == "eq":
        if low == high == limit:
            return "met"
        if limit < low or limit > high:
            return "violated"
    else:
        raise ValueError(f"not a numeric operator: {item.operator}")
    return "undetermined"


def funding_check(packet: DiagnosisInput, item: Assessment) -> CheckOutput:
    due = select_evidence(packet, item, item.entity, "obligation_due")
    active = select_evidence(packet, item, item.entity, "obligation_active")
    assigned = select_evidence(packet, item, item.entity, "funding_assignment")
    support = {packet.scope.source_ref} | due.refs | active.refs
    requirements = active.requirements
    status: CheckStatus = "undetermined"
    if item.policy_ref is None:
        support |= {PLAN_REF} | assigned.refs
        requirements |= {Requirement("missing_constraint", "funding_policy")}
    else:
        support.add(item.policy_ref)
        if active.value == "false":
            status = "not_applicable"
        elif active.value == "true":
            support |= assigned.refs
            requirements |= frozenset(
                Requirement(r.reason, f"funding_assignment_for_{item.entity}")
                for r in assigned.requirements
            )
            if assigned.value is not None:
                status = "violated" if assigned.value == "reported_slice" else "met"
    # Due date is contextual; this explicit rule is conditional on active status,
    # not on how many days remain. An unavailable active status cannot be guessed.
    return CheckOutput(
        check_id=item.check_id, status=status, evidence_refs=sorted(support),
        gaps=gaps(frozenset(requirements)) if status == "undetermined" else [],
        rationale=f"Regra explícita de financiamento para {item.entity}: {status}.",
    )


def diagnose_deterministically(packet: DiagnosisInput) -> ModelDiagnosis:
    if packet.assessment_policy_version not in SUPPORTED_POLICY_VERSIONS:
        raise ValueError(f"unsupported assessment policy: {packet.assessment_policy_version}")
    observations, checks = [], []
    for item in packet.assessment_plan:
        if item.metric == "funding_assignment":
            checks.append(funding_check(packet, item))
            continue
        value = measure(packet, item)
        support = {packet.scope.source_ref, item.policy_ref} | value.refs
        links = []
        status: CheckStatus = "undetermined"
        if value.lower is not None and value.upper is not None:
            status = interval_status(value.lower, value.upper, item)
            observation_id = f"rule:{item.check_id}"
            links.append(observation_id)
            observations.append(ObservationOutput(
                observation_id=observation_id, entity=item.entity, metric=item.metric,
                lower=decimal_text(value.lower), upper=decimal_text(value.upper),
                unit=item.unit, scope=item.scope, window=item.required_window,
                evidence_refs=sorted({packet.scope.source_ref} | value.refs),
                derivation=value.formula,
            ))
        checks.append(CheckOutput(
            check_id=item.check_id, status=status, observation_ids=links,
            evidence_refs=sorted(support),
            gaps=gaps(value.requirements) if status == "undetermined" else [],
            rationale=f"{item.entity}: {item.metric} {item.operator} {item.limit}; {status}.",
        ))
    return ModelDiagnosis(
        observations=observations, checks=checks,
        explanation=(
            "Resultado calculado somente para as restrições explícitas do pacote. "
            "As lacunas permanecem por restrição; isto não estabelece adequação "
            "da situação financeira completa nem prudência das políticas declaradas."
        ),
    )
