"""M03 annotation formats and cross-file integrity checks.

Validation checks structure, identity, provenance links and derived summaries. It
does not establish financial correctness, source truth or independent human review.
These development packet types deliberately do not adapt to the v1 agent runtime.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

RUBRIC_VERSION = "equity-constraint-rubric/0.3"
CheckStatus = Literal["met", "violated", "undetermined", "not_applicable"]
Reason = Literal[
    "missing_input", "missing_constraint", "stale_input", "future_evidence",
    "conflicting_sources", "scope_unknown", "incompatible_measurement",
    "unsupported_calculation", "incomplete_mapping",
]


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Scope(ClosedModel):
    kind: Literal["equity_sleeve", "whole_investment_portfolio", "unknown"]
    weights_basis: Literal["reported_slice"] = "reported_slice"
    complete_for_declared_scope: bool
    source_ref: str


class Evidence(ClosedModel):
    evidence_id: str
    source_kind: Literal["synthetic_stipulation", "synthetic_policy"]
    source_ref: str
    entity: str
    metric: str
    value: str
    unit: str
    scope: str
    observation_date: date
    available_date: date
    window: str | None = None
    method: str


class Assessment(ClosedModel):
    check_id: str
    entity: str
    metric: str
    operator: Literal["le", "ge", "eq", "not_funded_by_sleeve"]
    limit: str | None
    unit: str
    scope: str
    policy_ref: str | None
    applicability: Literal["always", "obligation_active"] = "always"
    required_window: str | None = None
    max_age_days: int = Field(ge=0)


class InputCase(ClosedModel):
    case_id: str
    diagnosis_date: date
    scope: Scope
    profile_label: Literal["conservative", "moderate", "aggressive"]
    assessment_plan: list[Assessment]
    evidence: list[Evidence]

    @model_validator(mode="after")
    def validate_ids(self) -> InputCase:
        evidence_ids = unique_ids(self.evidence, "evidence_id")
        unique_ids(self.assessment_plan, "check_id")
        require_refs([self.scope.source_ref], evidence_ids, "scope")
        policies = {e.evidence_id for e in self.evidence if e.source_kind == "synthetic_policy"}
        for check in self.assessment_plan:
            if check.policy_ref is not None:
                require_refs([check.policy_ref], policies, check.check_id)
        return self


class InputSet(ClosedModel):
    format: Literal["mafin-reference-inputs/1"]
    cases: list[InputCase]

    @model_validator(mode="after")
    def validate_ids(self) -> InputSet:
        unique_ids(self.cases, "case_id")
        return self


class Observation(ClosedModel):
    observation_id: str
    entity: str
    metric: str
    lower: str
    upper: str
    unit: str
    scope: str
    window: str | None = None
    evidence_refs: list[str] = Field(min_length=1)
    derivation: str

    @model_validator(mode="after")
    def validate_bounds(self) -> Observation:
        try:
            low, high = Decimal(self.lower), Decimal(self.upper)
        except InvalidOperation as exc:
            raise ValueError("observation bounds must be decimal strings") from exc
        if not low.is_finite() or not high.is_finite() or low > high:
            raise ValueError("observation requires finite ordered bounds")
        return self


class Gap(ClosedModel):
    reason: Reason
    required_input: str
    resolution: str


class CheckReference(ClosedModel):
    check_id: str
    status: CheckStatus
    observation_ids: list[str]
    support_sets: list[list[str]] = Field(min_length=1)
    unresolved_requirements: list[Gap]
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_gaps(self) -> CheckReference:
        if (self.status == "undetermined") != bool(self.unresolved_requirements):
            raise ValueError("only undetermined checks require unresolved requirements")
        if any(not group for group in self.support_sets):
            raise ValueError("support sets must be nonempty")
        return self


class RequiredClaim(ClosedModel):
    claim_id: str
    meaning: str = Field(min_length=1)
    check_ids: list[str]
    support_sets: list[list[str]] = Field(min_length=1)


class Summary(ClosedModel):
    alignment: Literal["violations_found", "no_violations_found", "undetermined"]
    coverage: Literal["complete", "partial", "none"]
    decidable: int = Field(ge=0)
    required_applicable: int = Field(ge=0)


class ReferenceCase(ClosedModel):
    case_id: str
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    basis: Literal["synthetic_rule_derived"]
    authoring_id: Literal["codex_assisted_development"]
    human_review_status: Literal["not_reviewed"]
    observations: list[Observation]
    checks: list[CheckReference]
    summary: Summary
    required_claims: list[RequiredClaim]
    prohibited_claims: list[str]


class ReferenceSet(ClosedModel):
    format: Literal["mafin-development-references/1"]
    rubric_version: Literal["equity-constraint-rubric/0.3"]
    split: Literal["development"]
    cases: list[ReferenceCase]

    @model_validator(mode="after")
    def validate_ids(self) -> ReferenceSet:
        unique_ids(self.cases, "case_id")
        return self


class ReviewerDecision(ClosedModel):
    """An annotator's uncertainty is separate from a financial 'undetermined'."""

    check_id: str
    label: CheckStatus | None
    confidence: Literal["certain", "uncertain", "cannot_judge"]
    support_sets: list[list[str]]
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_uncertainty(self) -> ReviewerDecision:
        if (self.confidence == "cannot_judge") != (self.label is None):
            raise ValueError("cannot_judge requires a null label; other decisions need a label")
        if self.label is not None and (not self.support_sets or any(
            not group for group in self.support_sets
        )):
            raise ValueError("a proposed label requires nonempty evidence support")
        return self


class Annotation(ClosedModel):
    annotation_id: str = Field(min_length=1)
    annotator_id: str = Field(min_length=1)
    recorded_at: datetime
    case_id: str
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rubric_version: Literal["equity-constraint-rubric/0.3"]
    phase: Literal["independent", "adjudication"]
    supersedes: list[str]
    decisions: list[ReviewerDecision]
    realism: Literal["plausible", "implausible", "cannot_judge"]
    realism_notes: str
    rubric_issues: list[str]

    @model_validator(mode="after")
    def validate_timestamp(self) -> Annotation:
        if self.recorded_at.utcoffset() is None:
            raise ValueError("annotation recorded_at must include a timezone")
        return self


class AnnotationSet(ClosedModel):
    format: Literal["mafin-human-annotations/1"]
    annotations: list[Annotation]


class CaseIndexEntry(ClosedModel):
    case_id: str
    family_id: str
    origin: str
    purpose: str


class Counterfactual(ClosedModel):
    base_case_id: str
    variant_case_id: str
    intervention: str
    changed_check_ids: list[str]
    invariant_check_ids: list[str]


class CaseIndex(ClosedModel):
    format: Literal["mafin-reference-index/1"]
    split: Literal["development"]
    status: Literal["synthetic_rule_derived_not_human_reviewed"]
    cases: list[CaseIndexEntry]
    counterfactual_pairs: list[Counterfactual]


def unique_ids(items: list, field: str) -> set[str]:
    ids = [getattr(item, field) for item in items]
    if any(not value for value in ids) or len(ids) != len(set(ids)):
        raise ValueError(f"empty or duplicate {field}")
    return set(ids)


def require_refs(refs: list[str], allowed: set[str], context: str) -> None:
    if not set(refs) <= allowed:
        raise ValueError(f"{context}: unknown reference {sorted(set(refs) - allowed)}")


def input_digest(case: InputCase) -> str:
    """SHA256 of validated JSON: sorted keys, UTF-8, no ASCII escaping/whitespace."""
    encoded = json.dumps(
        case.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def derive_summary(checks: list[CheckReference]) -> Summary:
    applicable = [check for check in checks if check.status != "not_applicable"]
    decidable = sum(check.status in {"met", "violated"} for check in applicable)
    if any(check.status == "violated" for check in applicable):
        alignment = "violations_found"
    elif applicable and decidable == len(applicable):
        alignment = "no_violations_found"
    else:
        alignment = "undetermined"
    coverage = "none" if not decidable else (
        "complete" if decidable == len(applicable) else "partial"
    )
    return Summary(
        alignment=alignment, coverage=coverage, decidable=decidable,
        required_applicable=len(applicable),
    )


def validate_reference_set(inputs: InputSet, references: ReferenceSet) -> None:
    packets = {case.case_id: case for case in inputs.cases}
    if set(packets) != {case.case_id for case in references.cases}:
        raise ValueError("input/reference case IDs differ")
    for reference in references.cases:
        packet = packets[reference.case_id]
        if input_digest(packet) != reference.input_sha256:
            raise ValueError(f"{packet.case_id}: input digest mismatch")
        checks = unique_ids(reference.checks, "check_id")
        if checks != {check.check_id for check in packet.assessment_plan}:
            raise ValueError(f"{packet.case_id}: assessment plan/check IDs differ")
        evidence = {item.evidence_id for item in packet.evidence} | {"@assessment_plan"}
        observations = unique_ids(reference.observations, "observation_id")
        unique_ids(reference.required_claims, "claim_id")
        for observation in reference.observations:
            require_refs(observation.evidence_refs, evidence, observation.observation_id)
        for check in reference.checks:
            require_refs(check.observation_ids, observations, check.check_id)
            for group in check.support_sets:
                require_refs(group, evidence, check.check_id)
        for claim in reference.required_claims:
            require_refs(claim.check_ids, checks, claim.claim_id)
            for group in claim.support_sets:
                if not group:
                    raise ValueError("claim support sets must be nonempty")
                require_refs(group, evidence, claim.claim_id)
        if reference.summary != derive_summary(reference.checks):
            raise ValueError(f"{packet.case_id}: summary does not follow check labels")


def validate_annotations(inputs: InputSet, annotations: AnnotationSet) -> None:
    packets = {case.case_id: case for case in inputs.cases}
    ids = unique_ids(annotations.annotations, "annotation_id")
    by_id = {item.annotation_id: item for item in annotations.annotations}
    independent_keys: set[tuple[str, str, str]] = set()
    for annotation in annotations.annotations:
        if annotation.case_id not in packets:
            raise ValueError("annotation has an unknown case")
        packet = packets[annotation.case_id]
        if annotation.input_sha256 != input_digest(packet):
            raise ValueError("annotation input digest mismatch")
        if unique_ids(annotation.decisions, "check_id") != {
            check.check_id for check in packet.assessment_plan
        }:
            raise ValueError("annotation must account for every planned check")
        evidence = {item.evidence_id for item in packet.evidence} | {"@assessment_plan"}
        for decision in annotation.decisions:
            for group in decision.support_sets:
                require_refs(group, evidence, decision.check_id)
        if annotation.phase == "independent":
            key = (annotation.annotator_id, annotation.case_id, annotation.input_sha256)
            if key in independent_keys or annotation.supersedes:
                raise ValueError("duplicate independent annotation or unexpected supersedes")
            independent_keys.add(key)
        else:
            require_refs(annotation.supersedes, ids, annotation.annotation_id)
            originals = [by_id[item] for item in annotation.supersedes]
            if len({item.annotator_id for item in originals}) < 2 or any(
                item.phase != "independent" or item.case_id != annotation.case_id
                or item.input_sha256 != annotation.input_sha256 for item in originals
            ):
                raise ValueError("adjudication requires two independent reviewers of this input")


def validate_case_index(index: CaseIndex, references: ReferenceSet) -> None:
    cases = {case.case_id: case for case in references.cases}
    if unique_ids(index.cases, "case_id") != set(cases):
        raise ValueError("case index/reference IDs differ")
    for pair in index.counterfactual_pairs:
        require_refs([pair.base_case_id, pair.variant_case_id], set(cases), "counterfactual")
        if pair.base_case_id == pair.variant_case_id:
            raise ValueError("counterfactual must join different cases")
        left = {check.check_id: check.status for check in cases[pair.base_case_id].checks}
        right = {check.check_id: check.status for check in cases[pair.variant_case_id].checks}
        changed, invariant = set(pair.changed_check_ids), set(pair.invariant_check_ids)
        if changed & invariant or changed | invariant != left.keys() | right.keys():
            raise ValueError("counterfactual must partition all planned checks")
        if any(left.get(key) == right.get(key) for key in changed):
            raise ValueError("expected counterfactual transition is absent")
        if any(left.get(key) != right.get(key) for key in invariant):
            raise ValueError("expected counterfactual invariance is broken")
