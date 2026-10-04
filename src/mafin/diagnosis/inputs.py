"""Versioned v2 diagnosis input: scope, investor context, assessment plan and evidence.

A packet states dated facts and explicit policies with provenance; it carries no
reference answer. The metric vocabulary is closed. Shapes whose decision rules are
undefined are rejected here, before they can enter a dataset or reach an agent.
See docs/research/diagnosis-v2.md for the rationale of each rule.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

INPUT_SCHEMA_VERSION = "mafin-diagnosis-input/2"
PLAN_REF = "@assessment_plan"

CheckStatus = Literal["met", "violated", "undetermined", "not_applicable"]
GapReason = Literal[
    "missing_input", "missing_constraint", "stale_input", "future_evidence",
    "conflicting_sources", "scope_unknown", "incompatible_measurement",
    "unsupported_calculation", "incomplete_mapping",
]
FUNDING_ASSIGNMENTS = ("reported_slice", "other_resources")


@dataclass(frozen=True)
class MetricSpec:
    unit: str
    scope: str
    evidence: bool = True
    operators: tuple[str, ...] = ()
    windowed: bool = False
    minimum: Decimal | None = None
    maximum: Decimal | None = None
    check_unit: str | None = None  # when a check's unit differs from its records'

    @property
    def assessed_unit(self) -> str:
        return self.check_unit or self.unit


_FRACTION = {"minimum": Decimal(0), "maximum": Decimal(1)}
_NUMERIC = ("le", "ge", "eq")

METRICS: dict[str, MetricSpec] = {
    "position_weight": MetricSpec("fraction", "reported_slice", operators=_NUMERIC, **_FRACTION),
    "sector_weight": MetricSpec("fraction", "reported_slice", evidence=False, operators=_NUMERIC),
    "equity_fraction_of_total": MetricSpec(
        "fraction", "investable_financial_assets", operators=_NUMERIC, **_FRACTION
    ),
    "sleeve_position_contribution": MetricSpec(
        "fraction", "investable_financial_assets", evidence=False, operators=_NUMERIC
    ),
    "annualized_portfolio_volatility": MetricSpec(
        "annualized_fraction", "reported_slice", operators=_NUMERIC, windowed=True,
        minimum=Decimal(0),
    ),
    "funding_assignment": MetricSpec(
        "text", "reported_slice", operators=("not_funded_by_sleeve",), check_unit="boolean"
    ),
    "annualized_asset_volatility": MetricSpec(
        "annualized_fraction", "reported_slice", minimum=Decimal(0)
    ),
    "historical_return": MetricSpec("fraction", "reported_slice"),
    "sector": MetricSpec("text", "reported_slice"),
    "obligation_due": MetricSpec("date", "reported_slice"),
    "obligation_active": MetricSpec("boolean", "reported_slice"),
    "scope_declaration": MetricSpec("text", "reported_slice"),
    "declared_policy": MetricSpec("text", "declared_policy"),
    "news_note": MetricSpec("text", "reported_slice"),
}
NUMERIC_UNITS = {"fraction", "annualized_fraction"}


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Scope(ClosedModel):
    kind: Literal["equity_sleeve", "whole_investment_portfolio", "unknown"]
    weights_basis: Literal["reported_slice"] = "reported_slice"
    complete_for_declared_scope: bool
    source_ref: str


class ProfileContext(ClosedModel):
    """Descriptive context only: it never creates, relaxes or cancels a policy."""

    risk_tolerance: Literal["conservative", "moderate", "aggressive"]
    objective: str | None = None
    horizon_label: Literal["short", "medium", "long"] | None = None


class Evidence(ClosedModel):
    evidence_id: str = Field(min_length=1)
    source_kind: Literal["synthetic_stipulation", "synthetic_policy", "legacy_declaration"]
    source_ref: str = Field(min_length=1)
    entity: str = Field(min_length=1)
    metric: str
    value: str
    unit: str
    scope: str
    observation_date: date
    available_date: date
    window: str | None = None
    method: str


class Assessment(ClosedModel):
    check_id: str = Field(min_length=1)
    entity: str = Field(min_length=1)
    metric: str
    operator: Literal["le", "ge", "eq", "not_funded_by_sleeve"]
    limit: str | None
    unit: str
    scope: str
    policy_ref: str | None
    applicability: Literal["always", "obligation_active"] = "always"
    required_window: str | None = None
    max_age_days: int = Field(ge=0)


class Origin(ClosedModel):
    """Where a converted packet came from, so results can join evaluation-side files."""

    format: str
    case_id: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class EvidenceNotes(ClosedModel):
    """Text renderings of the evidence records, one per evidence ID.

    Notes present the same stipulations as the records for the reading condition
    (decision OD-01). References are defined on the records, never on this text.
    """

    version: str = Field(min_length=1)
    language: Literal["en"]
    texts: dict[str, str]


class DiagnosisInput(ClosedModel):
    schema_version: Literal["mafin-diagnosis-input/2"] = INPUT_SCHEMA_VERSION
    case_id: str = Field(min_length=1)
    diagnosis_date: date
    assessment_policy_version: str = Field(min_length=1)
    scope: Scope
    profile: ProfileContext
    assessment_plan: list[Assessment]
    evidence: list[Evidence] = Field(min_length=1)
    origin: Origin | None = None
    notes: EvidenceNotes | None = None

    @model_validator(mode="after")
    def validate_packet(self) -> DiagnosisInput:
        problems = packet_problems(self)
        if problems:
            raise ValueError("invalid diagnosis input: " + "; ".join(problems))
        return self

    @model_serializer(mode="wrap")
    def omit_absent_notes(self, handler):
        # Packets without notes serialize exactly as before notes existed, so frozen
        # digests of M03 packets and benchmark 0.1 stay valid.
        data = handler(self)
        if isinstance(data, dict) and data.get("notes") is None:
            data.pop("notes", None)
        return data

    def records(self, metric: str, entity: str | None = None) -> list[Evidence]:
        return [
            e for e in self.evidence
            if e.metric == metric and (entity is None or e.entity == entity)
        ]


def packet_problems(packet: DiagnosisInput) -> list[str]:
    problems: list[str] = []
    ids = Counter(e.evidence_id for e in packet.evidence)
    problems += [f"duplicate evidence_id {key}" for key, n in ids.items() if n > 1]
    problems += [f"reserved evidence_id {key}" for key in ids if key.startswith("@")]
    checks = Counter(item.check_id for item in packet.assessment_plan)
    problems += [f"duplicate check_id {key}" for key, n in checks.items() if n > 1]
    by_id = {e.evidence_id: e for e in packet.evidence}
    for record in packet.evidence:
        problems += evidence_problems(record)
    problems += scope_problems(packet, by_id)
    problems += holding_problems(packet)
    if packet.notes is not None:
        if set(packet.notes.texts) != set(ids):
            problems.append("notes must cover exactly the packet's evidence IDs")
        problems += [f"empty note for {key}" for key, text in packet.notes.texts.items()
                     if not text.strip()]
    for item in packet.assessment_plan:
        problems += check_problems(packet, item, by_id)
    return problems


def evidence_problems(record: Evidence) -> list[str]:
    where = f"evidence {record.evidence_id}"
    spec = METRICS.get(record.metric)
    if spec is None or not spec.evidence:
        return [f"{where}: metric {record.metric} is not an admissible evidence metric"]
    problems = []
    if (record.unit, record.scope) != (spec.unit, spec.scope):
        problems.append(
            f"{where}: {record.metric} requires unit {spec.unit} and scope {spec.scope}"
        )
    if (record.metric == "declared_policy") != (record.source_kind == "synthetic_policy"):
        problems.append(f"{where}: only declared_policy records use a policy source kind")
    if record.available_date < record.observation_date:
        problems.append(f"{where}: available before its observation date")
    if record.window is not None:
        bounds = window_bounds(record.window)
        if bounds is None:
            problems.append(f"{where}: window must be YYYY-MM-DD/YYYY-MM-DD in order")
        elif record.unit in NUMERIC_UNITS and bounds[1] > record.observation_date:
            problems.append(f"{where}: numeric measurement window ends after observation_date")
    problems += value_problems(where, record, spec)
    return problems


def value_problems(where: str, record: Evidence, spec: MetricSpec) -> list[str]:
    if spec.unit in NUMERIC_UNITS:
        value = decimal_or_none(record.value)
        if value is None:
            return [f"{where}: value must be a finite decimal string"]
        if (spec.minimum is not None and value < spec.minimum) or (
            spec.maximum is not None and value > spec.maximum
        ):
            return [f"{where}: value outside the range of {record.metric}"]
        return []
    if spec.unit == "boolean" and record.value not in {"true", "false"}:
        return [f"{where}: boolean value must be true or false"]
    if spec.unit == "date":
        try:
            date.fromisoformat(record.value)
        except ValueError:
            return [f"{where}: date value must be YYYY-MM-DD"]
    if record.metric == "funding_assignment" and record.value not in FUNDING_ASSIGNMENTS:
        return [f"{where}: funding assignment must be one of {', '.join(FUNDING_ASSIGNMENTS)}"]
    if spec.unit == "text" and not record.value.strip():
        return [f"{where}: text value is empty"]
    return []


def scope_problems(packet: DiagnosisInput, by_id: dict[str, Evidence]) -> list[str]:
    scope, problems = packet.scope, []
    declaration = by_id.get(scope.source_ref)
    if declaration is None or declaration.metric != "scope_declaration":
        problems.append("scope.source_ref must name a scope_declaration record")
    if (scope.kind == "unknown") == scope.complete_for_declared_scope:
        problems.append("only an unknown scope may be incomplete, and it must be incomplete")
    shares = packet.records("equity_fraction_of_total")
    if scope.kind == "unknown" and shares:
        problems.append("an unknown scope cannot also declare a total equity share")
    if scope.kind == "whole_investment_portfolio" and (not shares or any(
        decimal_or_none(e.value) != 1 for e in shares
    )):
        problems.append("an all-equity whole portfolio declares a total equity share of 1")
    for ref in [scope.source_ref, *(i.policy_ref for i in packet.assessment_plan)]:
        record = by_id.get(ref) if ref else None
        if record is not None and record.available_date > packet.diagnosis_date:
            problems.append(f"declaration {ref} is available only after the cutoff")
    return problems


def holding_problems(packet: DiagnosisInput) -> list[str]:
    weights = packet.records("position_weight")
    if not weights:
        return ["a diagnosis input needs at least one position_weight record"]
    counts = Counter(e.entity for e in weights)
    problems = [f"duplicate position_weight for {key}" for key, n in counts.items() if n > 1]
    values = [value for e in weights if (value := decimal_or_none(e.value)) is not None]
    total = sum((Fraction(value) for value in values), Fraction(0))
    if len(values) == len(weights) and total != 1:
        problems.append(f"position weights must sum exactly to 1, got {total}")
    mappings = Counter(e.entity for e in packet.records("sector"))
    problems += [f"duplicate sector mapping for {key}" for key, n in mappings.items() if n > 1]
    problems += [f"sector mapping for unweighted {key}" for key in mappings if key not in counts]
    return problems


def check_problems(
    packet: DiagnosisInput, item: Assessment, by_id: dict[str, Evidence]
) -> list[str]:
    where = f"check {item.check_id}"
    spec = METRICS.get(item.metric)
    if spec is None or not spec.operators:
        return [f"{where}: metric {item.metric} cannot be assessed"]
    problems = []
    if item.operator not in spec.operators:
        problems.append(f"{where}: operator {item.operator} is incompatible with {item.metric}")
    if (item.unit, item.scope) != (spec.assessed_unit, spec.scope):
        problems.append(
            f"{where}: {item.metric} requires unit {spec.assessed_unit} and scope {spec.scope}"
        )
    if spec.windowed != (item.required_window is not None):
        problems.append(f"{where}: required_window is needed exactly for windowed metrics")
    elif item.required_window is not None and window_bounds(item.required_window) is None:
        problems.append(f"{where}: required_window must be YYYY-MM-DD/YYYY-MM-DD in order")
    if packet.scope.kind == "unknown" and item.metric != "sleeve_position_contribution":
        problems.append(f"{where}: an unknown scope supports only direct-contribution checks")
    if item.metric == "sector_weight" and not item.entity.startswith("sector-"):
        problems.append(f"{where}: sector checks name their entity sector-<code>")
    if item.policy_ref is not None:
        policy = by_id.get(item.policy_ref)
        if policy is None or policy.metric != "declared_policy":
            problems.append(f"{where}: policy_ref must name a declared_policy record")
    if item.operator == "not_funded_by_sleeve":
        return problems + funding_problems(packet, item, where)
    if item.applicability != "always" or decimal_or_none(item.limit) is None:
        problems.append(f"{where}: numeric checks apply always and need a decimal limit")
    if item.policy_ref is None:
        problems.append(f"{where}: a missing policy is defined only for funding checks")
    return problems


def funding_problems(packet: DiagnosisInput, item: Assessment, where: str) -> list[str]:
    problems = []
    if item.limit is not None or item.applicability != "obligation_active":
        problems.append(f"{where}: funding checks have no limit and depend on an active obligation")
    status = packet.records("obligation_active", item.entity)
    if len(status) != 1 or len(packet.records("obligation_due", item.entity)) != 1:
        problems.append(f"{where}: needs exactly one obligation status and one due date")
    elif item.policy_ref is None and status[0].value != "true":
        problems.append(f"{where}: an inactive obligation without policy is undefined")
    return problems


def decimal_or_none(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def window_bounds(window: str) -> tuple[date, date] | None:
    try:
        start, end = (date.fromisoformat(part) for part in window.split("/"))
    except ValueError:
        return None
    return (start, end) if start <= end else None


def input_digest(packet: DiagnosisInput) -> str:
    """SHA256 of the validated JSON with sorted keys, UTF-8 and compact separators."""
    encoded = json.dumps(
        packet.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
