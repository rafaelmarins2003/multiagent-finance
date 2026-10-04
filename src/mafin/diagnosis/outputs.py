"""Versioned v2 diagnosis output and the system record built around it.

A model returns observations, one entry per planned check, evidence references,
gaps and an explanation. Code, not the model, derives the summary from the checks.
Structural defects make the output invalid and suppress the summary; a cited ID
absent from the packet is kept as a content finding for later scoring. Operational
failures never produce a record, so they cannot look like financial abstention.
"""

from __future__ import annotations

from collections import Counter
from typing import Literal

from pydantic import BaseModel, Field

from mafin.diagnosis.inputs import (
    PLAN_REF,
    CheckStatus,
    ClosedModel,
    DiagnosisInput,
    GapReason,
    Origin,
    decimal_or_none,
    input_digest,
)

OUTPUT_SCHEMA_VERSION = "mafin-diagnosis-output/2"
RECORD_SCHEMA_VERSION = "mafin-diagnosis-record/2"
V1_OUTPUT_SCHEMA_VERSION = "mafin-diagnosis-output/1"
V1_INPUT_SCHEMA_VERSION = "legacy-portfolio-profile/1"

STRUCTURAL = {
    "missing_check", "duplicate_check", "unknown_check", "gap_status_mismatch",
    "duplicate_observation", "unknown_observation_link", "invalid_bounds",
}


class Gap(BaseModel):
    reason: GapReason
    required_input: str
    resolution: str


class ObservationOutput(BaseModel):
    observation_id: str
    entity: str
    metric: str
    lower: str
    upper: str
    unit: str
    scope: str
    window: str | None = None
    evidence_refs: list[str] = Field(default_factory=list)
    derivation: str


class CheckOutput(BaseModel):
    check_id: str
    status: CheckStatus
    observation_ids: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    gaps: list[Gap] = Field(default_factory=list)
    rationale: str


class ModelDiagnosis(BaseModel):
    """What a model returns. It has no summary field: the summary is derived."""

    observations: list[ObservationOutput] = Field(default_factory=list)
    checks: list[CheckOutput]
    explanation: str


class Summary(ClosedModel):
    alignment: Literal["violations_found", "no_violations_found", "undetermined"]
    coverage: Literal["complete", "partial", "none"]
    decidable: int = Field(ge=0)
    required_applicable: int = Field(ge=0)


class Finding(ClosedModel):
    code: str
    subject: str
    detail: str


class DiagnosisRecord(ClosedModel):
    record_schema_version: Literal["mafin-diagnosis-record/2"] = RECORD_SCHEMA_VERSION
    input_schema_version: str
    output_schema_version: Literal["mafin-diagnosis-output/2"] = OUTPUT_SCHEMA_VERSION
    assessment_policy_version: str
    case_id: str
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    origin: Origin | None
    validity: Literal["valid", "invalid"]
    findings: list[Finding]
    summary: Summary | None
    output: ModelDiagnosis


def derive_summary(statuses: list[str]) -> Summary:
    """Alignment and coverage over required applicable checks; no vacuous pass."""
    applicable = [status for status in statuses if status != "not_applicable"]
    decidable = sum(status in {"met", "violated"} for status in applicable)
    if "violated" in applicable:
        alignment = "violations_found"
    elif applicable and decidable == len(applicable):
        alignment = "no_violations_found"
    else:
        alignment = "undetermined"
    if not decidable:
        coverage = "none"
    else:
        coverage = "complete" if decidable == len(applicable) else "partial"
    return Summary(
        alignment=alignment, coverage=coverage, decidable=decidable,
        required_applicable=len(applicable),
    )


def output_findings(packet: DiagnosisInput, output: ModelDiagnosis) -> list[Finding]:
    findings: list[Finding] = []

    def add(code: str, subject: str, detail: str) -> None:
        findings.append(Finding(code=code, subject=subject, detail=detail))

    planned = [item.check_id for item in packet.assessment_plan]
    emitted = Counter(check.check_id for check in output.checks)
    for check_id in planned:
        if check_id not in emitted:
            add("missing_check", check_id, "planned check absent from the output")
    for check_id, count in emitted.items():
        if count > 1:
            add("duplicate_check", check_id, f"emitted {count} times")
        if check_id not in planned:
            add("unknown_check", check_id, "not in the assessment plan")

    observations = Counter(o.observation_id for o in output.observations)
    for observation_id, count in observations.items():
        if count > 1:
            add("duplicate_observation", observation_id, f"emitted {count} times")
    evidence_ids = {e.evidence_id for e in packet.evidence} | {PLAN_REF}
    for observation in output.observations:
        low, high = decimal_or_none(observation.lower), decimal_or_none(observation.upper)
        if low is None or high is None or low > high:
            add("invalid_bounds", observation.observation_id, "bounds need ordered decimals")
        for ref in sorted(set(observation.evidence_refs) - evidence_ids):
            add("unknown_evidence_ref", observation.observation_id, f"{ref} is not in the packet")

    for check in output.checks:
        if (check.status == "undetermined") != bool(check.gaps):
            add("gap_status_mismatch", check.check_id, "gaps belong exactly to undetermined checks")
        for ref in sorted(set(check.observation_ids) - set(observations)):
            add("unknown_observation_link", check.check_id, f"{ref} is not an output observation")
        for ref in sorted(set(check.evidence_refs) - evidence_ids):
            add("unknown_evidence_ref", check.check_id, f"{ref} is not in the packet")
    return findings


def build_record(packet: DiagnosisInput, output: ModelDiagnosis) -> DiagnosisRecord:
    findings = output_findings(packet, output)
    valid = not any(finding.code in STRUCTURAL for finding in findings)
    statuses = {check.check_id: check.status for check in output.checks}
    summary = (
        derive_summary([statuses[item.check_id] for item in packet.assessment_plan])
        if valid else None
    )
    return DiagnosisRecord(
        input_schema_version=packet.schema_version,
        assessment_policy_version=packet.assessment_policy_version,
        case_id=packet.case_id,
        input_sha256=input_digest(packet),
        origin=packet.origin,
        validity="valid" if valid else "invalid",
        findings=findings,
        summary=summary,
        output=output,
    )
