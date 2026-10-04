"""Exact observations from v2 evidence, independent of research reference code.

All arithmetic starts from decimal strings. Fractions avoid context-dependent
rounding at policy boundaries; conversion back to decimal is exact for these
finite sums and products. No market acquisition or volatility estimation occurs.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction

from mafin.diagnosis.inputs import (
    NUMERIC_UNITS,
    Assessment,
    DiagnosisInput,
    Evidence,
    GapReason,
)


@dataclass(frozen=True)
class Requirement:
    reason: GapReason
    required_input: str


@dataclass(frozen=True)
class Measurement:
    """A sourced value or bound, or the precise requirements preventing one."""

    lower: Fraction | None = None
    upper: Fraction | None = None
    refs: frozenset[str] = frozenset()
    requirements: frozenset[Requirement] = frozenset()
    formula: str = "declared_value/1"


@dataclass(frozen=True)
class Selection:
    value: str | None
    refs: frozenset[str]
    requirements: frozenset[Requirement]


def decimal_text(value: Fraction) -> str:
    """Render a finite decimal exactly, without display rounding or trailing zeros."""
    with localcontext() as context:
        context.prec = len(str(abs(value.numerator))) + value.denominator.bit_length() + 2
        result = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    return result.rstrip("0").rstrip(".") if "." in result else result


def admissibility(
    packet: DiagnosisInput, item: Assessment, record: Evidence,
) -> frozenset[GapReason]:
    reasons: set[GapReason] = set()
    if record.available_date > packet.diagnosis_date:
        reasons.add("future_evidence")
    if record.unit in NUMERIC_UNITS and (
        packet.diagnosis_date - record.observation_date
    ).days > item.max_age_days:
        reasons.add("stale_input")
    if item.required_window is not None and record.window != item.required_window:
        reasons.add("incompatible_measurement")
    return frozenset(reasons)


def select_evidence(
    packet: DiagnosisInput, item: Assessment, entity: str, metric: str,
    *, missing: GapReason = "missing_input",
) -> Selection:
    candidates = packet.records(metric, entity)
    if not candidates:
        return Selection(None, frozenset(), frozenset({Requirement(missing, metric)}))
    accepted, rejected = [], set()
    for record in candidates:
        reasons = admissibility(packet, item, record)
        rejected.update(Requirement(reason, metric) for reason in reasons)
        if not reasons:
            accepted.append(record)
    if not accepted:
        return Selection(None, frozenset(e.evidence_id for e in candidates), frozenset(rejected))
    # Compare numeric spellings by value; 0.1 and 0.10 are the same assertion.
    values = {
        Fraction(e.value) if e.unit in NUMERIC_UNITS else e.value for e in accepted
    }
    refs = frozenset(e.evidence_id for e in accepted)
    if len(values) != 1:
        return Selection(None, refs, frozenset({Requirement("conflicting_sources", metric)}))
    return Selection(accepted[0].value, refs, frozenset())


def direct_measurement(packet: DiagnosisInput, item: Assessment) -> Measurement:
    missing: GapReason = (
        "scope_unknown" if item.metric == "equity_fraction_of_total" else "missing_input"
    )
    selected = select_evidence(packet, item, item.entity, item.metric, missing=missing)
    if item.metric == "annualized_portfolio_volatility" and not selected.refs:
        asset_refs = frozenset(
            e.evidence_id for e in packet.records("annualized_asset_volatility")
        )
        if asset_refs:
            return Measurement(refs=asset_refs, requirements=frozenset({
                Requirement("unsupported_calculation", item.metric),
            }))
    value = Fraction(selected.value) if selected.value is not None else None
    return Measurement(value, value, selected.refs, selected.requirements)


def position_contribution(packet: DiagnosisInput, item: Assessment) -> Measurement:
    formula = "position_weight_times_equity_fraction/1"
    if packet.scope.kind == "unknown":
        return Measurement(requirements=frozenset({
            Requirement("scope_unknown", "equity_fraction_of_total"),
        }), formula=formula)
    weight = select_evidence(packet, item, item.entity, "position_weight")
    share = select_evidence(
        packet, item, "sleeve", "equity_fraction_of_total", missing="scope_unknown",
    )
    refs, requirements = weight.refs | share.refs, weight.requirements | share.requirements
    if weight.value is None or share.value is None:
        return Measurement(refs=refs, requirements=requirements, formula=formula)
    value = Fraction(weight.value) * Fraction(share.value)
    return Measurement(value, value, refs, formula=formula)


def sector_concentration(packet: DiagnosisInput, item: Assessment) -> Measurement:
    """Instrument weights grouped by sector, never implicitly grouped by issuer.

    Missing or unusable mappings widen bounds. Unusable weights prevent bounds:
    the stale composition cannot define today's residual allocation. Provenance
    includes rejected records when they explain a gap, never as accepted values.
    """
    weights = packet.records("position_weight")
    refs = frozenset(e.evidence_id for e in [*weights, *packet.records("sector")])
    formula = "sector_mapped_weight_plus_unknown_remainder/1"
    blocked = frozenset(
        Requirement(reason, f"position_weight_for_{e.entity}")
        for e in weights for reason in admissibility(packet, item, e)
    )
    if blocked:
        return Measurement(refs=refs, requirements=blocked, formula=formula)
    # The residual bound requires a complete allocation. Enforce this precondition
    # in exact arithmetic at the calculation boundary as well as in the schema.
    if sum((Fraction(e.value) for e in weights), Fraction(0)) != 1:
        raise ValueError("sector bounds require position weights summing exactly to 1")
    low, unknown = Fraction(0), Fraction(0)
    requirements: set[Requirement] = set()
    unmapped = []
    for weight in weights:
        mapping = select_evidence(packet, item, weight.entity, "sector")
        if mapping.value is None:
            unknown += Fraction(weight.value)
            if not mapping.refs:
                unmapped.append(weight.entity)
            else:
                requirements.update(
                    Requirement(gap.reason, f"sector_for_{weight.entity}")
                    for gap in mapping.requirements
                )
        elif mapping.value == item.entity.removeprefix("sector-"):
            low += Fraction(weight.value)
    if unmapped:
        requirements.add(Requirement("incomplete_mapping", "sector_for_" + "_".join(unmapped)))
    return Measurement(low, low + unknown, refs, frozenset(requirements), formula)


def measure(packet: DiagnosisInput, item: Assessment) -> Measurement:
    if item.metric == "sector_weight":
        return sector_concentration(packet, item)
    if item.metric == "sleeve_position_contribution":
        return position_contribution(packet, item)
    if item.metric in {
        "position_weight", "equity_fraction_of_total", "annualized_portfolio_volatility",
    }:
        return direct_measurement(packet, item)
    raise ValueError(f"no numeric calculation for {item.metric}")
