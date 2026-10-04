"""Packet-bound verification of structured claims, preserving the raw diagnosis.

This checker reads no labels or external snapshots. It checks planned observations,
states, gap codes and citation support. Free prose is explicitly unassessed. A
separate source-claim API verifies an explicit quotation of a dated source record;
it does not extract claims from prose or turn quotations into current measurements.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from fractions import Fraction
from typing import Literal

from mafin.diagnosis.inputs import (
    NUMERIC_UNITS,
    PLAN_REF,
    ClosedModel,
    DiagnosisInput,
    decimal_or_none,
    input_digest,
)
from mafin.diagnosis.outputs import (
    DiagnosisRecord,
    Finding,
    ModelDiagnosis,
    ObservationOutput,
    build_record,
)
from mafin.diagnosis.rules import RULE_ENGINE_VERSION, diagnose_deterministically

VERIFIER_VERSION = "mafin-evidence-verifier/1"


class VerificationFinding(Finding):
    severity: Literal["error", "info"] = "error"


class VerificationReport(ClosedModel):
    schema_version: Literal["mafin-diagnosis-verification/1"] = "mafin-diagnosis-verification/1"
    verifier_version: str = VERIFIER_VERSION
    rule_engine_version: str = RULE_ENGINE_VERSION
    input_sha256: str
    raw_record_sha256: str
    outcome: Literal["passed", "failed", "unavailable"]
    scope: Literal["planned_structured_claims"] = "planned_structured_claims"
    prose_verification: Literal["not_performed"] = "not_performed"
    findings: list[VerificationFinding]
    deterministic_record: DiagnosisRecord | None
    correction_policy: Literal["none", "replace_with_deterministic_record"]
    corrected_record: DiagnosisRecord | None


def record_digest(record: DiagnosisRecord) -> str:
    return hashlib.sha256(json.dumps(
        record.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")).hexdigest()


def identity(observation: ObservationOutput) -> tuple:
    return (
        observation.entity, observation.metric, observation.unit,
        observation.scope, observation.window,
    )


def same_bounds(left: ObservationOutput, right: ObservationOutput) -> bool:
    low, high = decimal_or_none(left.lower), decimal_or_none(left.upper)
    return (low, high) == (decimal_or_none(right.lower), decimal_or_none(right.upper))


def citation_findings(
    subject: str, kind: str, cited: list[str], required: list[str], known: set[str],
) -> list[VerificationFinding]:
    findings = []
    missing = set(required) - set(cited)
    if missing:
        findings.append(VerificationFinding(
            code=f"incomplete_{kind}_support", subject=subject,
            detail=f"missing required source IDs: {', '.join(sorted(missing))}",
        ))
    extra = (set(cited) & known) - set(required)
    if extra:
        findings.append(VerificationFinding(
            code=f"extra_{kind}_citation", subject=subject, severity="info",
            detail=f"known IDs outside the support convention: {', '.join(sorted(extra))}",
        ))
    return findings


def semantic_findings(
    packet: DiagnosisInput, output: ModelDiagnosis, calculated: ModelDiagnosis,
) -> list[VerificationFinding]:
    findings = []

    def add(code: str, subject: str, detail: str) -> None:
        findings.append(VerificationFinding(code=code, subject=subject, detail=detail))

    known = {e.evidence_id for e in packet.evidence} | {PLAN_REF}
    for obs in output.observations:
        candidates = [
            value for value in calculated.observations if identity(value) == identity(obs)
        ]
        if not candidates:
            add("observation_not_established", obs.observation_id,
                "no admissible planned measurement with this identity, scope and window")
            continue
        matching = [value for value in candidates if same_bounds(obs, value)]
        if not matching:
            add("observation_bounds_mismatch", obs.observation_id,
                "bounds differ from the exact calculation; signs and interval widths matter")
            continue
        # Different checks can use the same quantity under different age policies.
        # Choose one complete admissible derivation, without requiring every one.
        source_match = next(
            (value for value in matching if set(value.evidence_refs) <= set(obs.evidence_refs)),
            matching[0],
        )
        findings += citation_findings(
            obs.observation_id, "observation", obs.evidence_refs, source_match.evidence_refs, known,
        )

    expected = {item.check_id: item for item in calculated.checks}
    values = {item.observation_id: item for item in calculated.observations}
    actual_values = {item.observation_id: item for item in output.observations}
    for check in output.checks:
        rule = expected.get(check.check_id)
        if rule is None:
            continue  # structural finding already recorded by build_record
        if check.status != rule.status:
            add("check_state_mismatch", check.check_id,
                f"asserted {check.status}; explicit rules establish {rule.status}")
        if {g.reason for g in check.gaps} != {g.reason for g in rule.gaps}:
            add("gap_reasons_mismatch", check.check_id,
                f"expected reasons: {', '.join(sorted({g.reason for g in rule.gaps})) or 'none'}")
        if any(not g.required_input.strip() or not g.resolution.strip() for g in check.gaps):
            add("empty_gap_description", check.check_id, "gap target and resolution must be stated")
        findings += citation_findings(
            check.check_id, "check", check.evidence_refs, rule.evidence_refs, known,
        )
        allowed = [values[key] for key in rule.observation_ids]
        for key in check.observation_ids:
            value = actual_values.get(key)
            if value is not None and not any(
                identity(value) == identity(candidate) and same_bounds(value, candidate)
                for candidate in allowed
            ):
                add("check_observation_mismatch", check.check_id,
                    f"linked observation {key} does not establish this check's measurement")
    return findings


def verify_record(
    packet: DiagnosisInput, raw: DiagnosisRecord, *, replace: bool = False,
) -> VerificationReport:
    """Verify the saved raw record; optional replacement is explicitly rule-authored.

    Unknown policies and a record/packet mismatch make verification unavailable.
    They never become financial abstention or a corrected output. Neither input
    object is mutated, and no free prose is copied into a replacement.
    """
    findings: list[VerificationFinding] = []
    calculated = None
    policy = "replace_with_deterministic_record" if replace else "none"
    if (raw.input_sha256 != input_digest(packet) or raw.case_id != packet.case_id
            or raw.assessment_policy_version != packet.assessment_policy_version
            or raw.input_schema_version != packet.schema_version or raw.origin != packet.origin):
        findings.append(VerificationFinding(
            code="record_packet_mismatch", subject=raw.case_id,
            detail="record provenance does not identify this exact input packet",
        ))
    else:
        reconstructed = build_record(packet, raw.output)
        findings.extend(VerificationFinding(**f.model_dump()) for f in reconstructed.findings)
        if reconstructed != raw:
            findings.append(VerificationFinding(
                code="record_metadata_mismatch", subject=raw.case_id,
                detail="saved validity, findings or summary differ from the raw output",
            ))
        try:
            calculated = build_record(packet, diagnose_deterministically(packet))
        except ValueError as exc:
            findings.append(VerificationFinding(
                code="unsupported_verification", subject=raw.case_id, detail=str(exc),
            ))
        else:
            findings += semantic_findings(packet, raw.output, calculated.output)
    outcome = (
        "unavailable" if calculated is None
        else "failed" if any(f.severity == "error" for f in findings)
        else "passed"
    )
    return VerificationReport(
        input_sha256=input_digest(packet), raw_record_sha256=record_digest(raw),
        outcome=outcome, findings=findings, deterministic_record=calculated,
        correction_policy=policy,
        corrected_record=calculated.model_copy(deep=True) if replace and calculated else None,
    )


def diagnosis_artifact(packet: DiagnosisInput, output: ModelDiagnosis) -> dict:
    """One raw record and a separately versioned report for every v2 runtime arm."""
    raw = build_record(packet, output)
    report = verify_record(packet, raw)
    return {"output": raw.model_dump(mode="json"), "verification": report.model_dump(mode="json")}


class SourceClaim(ClosedModel):
    """Explicit claim about what a cited source says, not its financial truth.

    Dates, window and method are mandatory to prevent cross-record coincidences.
    The caller supplies this structured claim; no prose extraction is implied.
    """

    claim_id: str
    entity: str
    metric: str
    value: str
    unit: str
    scope: str
    observation_date: date
    available_date: date
    window: str | None
    method: str
    evidence_refs: list[str]


def verify_source_claim(packet: DiagnosisInput, claim: SourceClaim) -> list[Finding]:
    """All cited records must support the complete assertion; no global number index."""
    findings = []
    by_id = {record.evidence_id: record for record in packet.evidence}
    if not claim.evidence_refs:
        return [Finding(code="missing_source", subject=claim.claim_id, detail="no cited record")]
    attributes = (
        "entity", "metric", "unit", "scope", "observation_date", "available_date",
        "window", "method",
    )
    for ref in dict.fromkeys(claim.evidence_refs):
        record = by_id.get(ref)
        code, detail = None, None
        if record is None:
            code, detail = "unknown_source", f"{ref} is not an evidence record in this packet"
        else:
            changed = [key for key in attributes if getattr(claim, key) != getattr(record, key)]
            equal = claim.value == record.value
            if record.unit in NUMERIC_UNITS:
                number = decimal_or_none(claim.value)
                equal = number is not None and Fraction(number) == Fraction(record.value)
            if not equal:
                changed.append("value")
            if changed:
                code, detail = "source_claim_mismatch", f"{ref}: differs in {', '.join(changed)}"
        if code:
            findings.append(Finding(code=code, subject=claim.claim_id, detail=detail))
    return findings
