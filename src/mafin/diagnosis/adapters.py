"""Adapters into and out of the v2 diagnosis input.

Research packets convert field by field and keep their M03 digest as origin; the
adapter never reads labels. Legacy v1 portfolio/profile records migrate only with
caller-supplied dates and provenance, to an unknown scope without constraints.
Old five-class diagnoses have no v2 equivalent and are never converted.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from mafin.diagnosis.inputs import (
    INPUT_SCHEMA_VERSION,
    DiagnosisInput,
    Evidence,
    Origin,
    ProfileContext,
    Scope,
)
from mafin.research import reference

WORKLOAD_FORMAT = "mafin-diagnosis-workload/2"
LEGACY_POLICY_VERSION = "legacy-v1-no-declared-policy"


def from_reference_input(case: reference.InputCase) -> DiagnosisInput:
    return DiagnosisInput(
        case_id=case.case_id,
        diagnosis_date=case.diagnosis_date,
        assessment_policy_version=reference.RUBRIC_VERSION,
        scope=case.scope.model_dump(),
        profile=ProfileContext(risk_tolerance=case.profile_label),
        assessment_plan=[item.model_dump() for item in case.assessment_plan],
        evidence=[record.model_dump() for record in case.evidence],
        origin=Origin(
            format="mafin-reference-inputs/1",
            case_id=case.case_id,
            sha256=reference.input_digest(case),
        ),
    )


def migrate_v1_case(
    portfolio: list[dict[str, Any]],
    profile: dict[str, Any],
    *,
    case_id: str,
    diagnosis_date: date,
    weights_date: date,
    source_ref: str,
) -> DiagnosisInput:
    """Legacy weights and sectors become dated declarations; nothing else is inferred."""
    declared = dict(
        source_kind="legacy_declaration", source_ref=source_ref, scope="reported_slice",
        observation_date=weights_date, available_date=weights_date,
        method="legacy v1 declaration; scope, completeness and total equity share unknown",
    )
    evidence = [Evidence(
        evidence_id="scope", entity="reported_slice", metric="scope_declaration", unit="text",
        value="Legacy v1 record: scope and completeness unknown; weights describe the "
        "reported slice only.", **declared,
    )]
    for index, holding in enumerate(portfolio, start=1):
        ticker = str(holding["ticker"]).strip().upper()
        evidence.append(Evidence(
            evidence_id=f"w-{index}", entity=ticker, metric="position_weight",
            value=str(Decimal(str(holding["weight"]))), unit="fraction", **declared,
        ))
        if holding.get("sector"):
            evidence.append(Evidence(
                evidence_id=f"sector-{index}", entity=ticker, metric="sector",
                value=str(holding["sector"]), unit="text", **declared,
            ))
    return DiagnosisInput(
        case_id=case_id,
        diagnosis_date=diagnosis_date,
        assessment_policy_version=LEGACY_POLICY_VERSION,
        scope=Scope(kind="unknown", complete_for_declared_scope=False, source_ref="scope"),
        profile=ProfileContext(
            risk_tolerance=profile["risk_tolerance"],
            objective=profile.get("objective"),
            horizon_label=profile.get("horizon"),
        ),
        assessment_plan=[],
        evidence=evidence,
    )


def diagnosis_graph_state(packet: DiagnosisInput) -> dict[str, Any]:
    """v2 state: the packet replaces v1 portfolio/profile and external-data views."""
    return {
        "portfolio": [],
        "profile": {},
        "market_data": {},
        "fundamental_data": {},
        "sentiment_data": {},
        "macro_data": {},
        "diagnosis_input": packet.model_dump(mode="json"),
        "analyses": [],
        "debate_rounds": [],
        "debate_status": {},
        "diagnosis": None,
    }


def build_workload(packets: list[DiagnosisInput], *, source: str) -> dict[str, Any]:
    return {
        "format": WORKLOAD_FORMAT,
        "input_schema_version": INPUT_SCHEMA_VERSION,
        "source": source,
        "cases": [
            {"case_id": packet.case_id, "diagnosis_input": packet.model_dump(mode="json")}
            for packet in packets
        ],
    }


def workload_packets(workload: dict[str, Any]) -> list[tuple[DiagnosisInput, dict[str, Any]]]:
    if workload.get("format") != WORKLOAD_FORMAT:
        raise ValueError(f"expected workload format {WORKLOAD_FORMAT}")
    packets = []
    for case in workload.get("cases", []):
        packet = DiagnosisInput.model_validate(case["diagnosis_input"])
        if case.get("case_id") != packet.case_id:
            raise ValueError(f"workload case_id {case.get('case_id')} != {packet.case_id}")
        packets.append((packet, case.get("metadata", {})))
    return packets
