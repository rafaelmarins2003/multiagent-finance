"""Mechanical re-derivation of synthetic reference components from task packets.

Applies the annotation guide's decision rules to the packet shapes used by rubric
0.3, reading only `InputCase`. It shows that authored check labels follow written
rules; it is not domain review, an M06 runtime checker or an M09 control. Shapes
without a documented convention raise `UnsupportedShape` instead of guessing.
Required/prohibited explanation meanings are prose and are not re-derived.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from mafin.research.reference import (
    Assessment,
    CheckStatus,
    Evidence,
    InputCase,
    InputSet,
    ReferenceCase,
    ReferenceSet,
)

NUMERIC_UNITS = {"fraction", "annualized_fraction"}
PLAN_REF = "@assessment_plan"


class UnsupportedShape(ValueError):
    """The packet needs a convention the guide does not yet define."""


@dataclass(frozen=True)
class DerivedCheck:
    status: CheckStatus
    gaps: frozenset[tuple[str, str]]  # (reason, required_input)
    support: frozenset[str]
    bounds: tuple[Decimal, Decimal] | None = None


@dataclass(frozen=True)
class Lookup:
    """One quantity read under admissibility and conflict rules."""

    value: str | None
    gaps: frozenset[tuple[str, str]]
    refs: frozenset[str]


def rederive_case(packet: InputCase) -> dict[str, DerivedCheck]:
    return {item.check_id: rederive_check(packet, item) for item in packet.assessment_plan}


def rederive_check(packet: InputCase, item: Assessment) -> DerivedCheck:
    if packet.scope.kind != "unknown" and not packet.scope.complete_for_declared_scope:
        raise UnsupportedShape(f"{packet.case_id}: incomplete known scope")
    for ref in [packet.scope.source_ref, item.policy_ref]:
        if ref is not None and evidence(packet, ref).available_date > packet.diagnosis_date:
            raise UnsupportedShape(f"{packet.case_id}: declaration after cutoff")
    if item.metric == "funding_assignment":
        return funding(packet, item)
    if item.policy_ref is None:
        raise UnsupportedShape(f"{packet.case_id}: missing policy for {item.metric}")
    if item.applicability != "always":
        raise UnsupportedShape(f"{packet.case_id}: applicability {item.applicability}")
    if packet.scope.kind == "unknown" and item.metric != "sleeve_position_contribution":
        raise UnsupportedShape(f"{packet.case_id}: unknown scope for {item.metric}")
    base = frozenset({packet.scope.source_ref, item.policy_ref})
    if item.metric == "sector_weight":
        return sector(packet, item, base)
    if item.metric == "sleeve_position_contribution":
        return contribution(packet, item, base)
    if item.metric == "equity_fraction_of_total":
        found = lookup(packet, item, item.entity, item.metric, item.scope, "scope_unknown")
    elif item.metric in {"position_weight", "annualized_portfolio_volatility"}:
        found = lookup(packet, item, item.entity, item.metric, item.scope)
        per_asset = frozenset(
            e.evidence_id for e in packet.evidence if e.metric == "annualized_asset_volatility"
        )
        if item.metric == "annualized_portfolio_volatility" and not found.refs and per_asset:
            found = Lookup(None, frozenset({("unsupported_calculation", item.metric)}), per_asset)
    else:
        raise UnsupportedShape(f"{packet.case_id}: metric {item.metric}")
    if found.value is None:
        return DerivedCheck("undetermined", found.gaps, base | found.refs)
    value = Decimal(found.value)
    return decide(item, (value, value), base | found.refs, frozenset())


def lookup(
    packet: InputCase,
    item: Assessment,
    entity: str,
    metric: str,
    scope: str,
    missing: str = "missing_input",
) -> Lookup:
    candidates = [e for e in packet.evidence if e.entity == entity and e.metric == metric]
    if any(e.scope != scope for e in candidates):
        raise UnsupportedShape(f"{packet.case_id}: {metric} record outside scope {scope}")
    if not candidates:
        return Lookup(None, frozenset({(missing, metric)}), frozenset())
    refs = frozenset(e.evidence_id for e in candidates)
    admissible, reasons = [], set()
    for record in candidates:
        failures = inadmissible(packet, item, record)
        reasons |= failures
        if not failures:
            admissible.append(record)
    if not admissible:
        return Lookup(None, frozenset((reason, metric) for reason in reasons), refs)
    values = {Decimal(e.value) if e.unit in NUMERIC_UNITS else e.value for e in admissible}
    used = frozenset(e.evidence_id for e in admissible)
    if len(values) > 1:
        return Lookup(None, frozenset({("conflicting_sources", metric)}), used)
    return Lookup(admissible[0].value, frozenset(), used)


def inadmissible(packet: InputCase, item: Assessment, record: Evidence) -> set[str]:
    reasons = set()
    if record.available_date > packet.diagnosis_date:
        reasons.add("future_evidence")
    age = (packet.diagnosis_date - record.observation_date).days
    if record.unit in NUMERIC_UNITS and age > item.max_age_days:
        reasons.add("stale_input")
    if item.required_window is not None and record.window != item.required_window:
        reasons.add("incompatible_measurement")
    return reasons


def decide(
    item: Assessment,
    bounds: tuple[Decimal, Decimal],
    support: frozenset[str],
    straddle_gaps: frozenset[tuple[str, str]],
) -> DerivedCheck:
    low, high = bounds
    limit = Decimal(item.limit) if item.limit is not None else None
    if limit is None:
        raise UnsupportedShape(f"{item.check_id}: numeric operator without limit")
    if item.operator == "le":
        status = "violated" if low > limit else "met" if high <= limit else "undetermined"
    elif item.operator == "ge":
        status = "violated" if high < limit else "met" if low >= limit else "undetermined"
    elif item.operator == "eq":
        excluded = limit < low or limit > high
        status = "violated" if excluded else "met" if low == high == limit else "undetermined"
    else:
        raise UnsupportedShape(f"{item.check_id}: operator {item.operator}")
    if status == "undetermined" and not straddle_gaps:
        raise UnsupportedShape(f"{item.check_id}: interval without a gap convention")
    gaps = straddle_gaps if status == "undetermined" else frozenset()
    return DerivedCheck(status, gaps, support, bounds)


def sector(packet: InputCase, item: Assessment, base: frozenset[str]) -> DerivedCheck:
    """Mapped weight is a lower bound; unmapped weight widens the upper bound."""
    code = item.entity.removeprefix("sector-")
    weights = [e for e in packet.evidence if e.metric == "position_weight"]
    maps = {e.entity: e for e in packet.evidence if e.metric == "sector"}
    entities = [e.entity for e in weights]
    if any(e.scope != item.scope for e in [*weights, *maps.values()]):
        raise UnsupportedShape(f"{packet.case_id}: sector input outside scope {item.scope}")
    if len(entities) != len(set(entities)) or not set(maps) <= set(entities):
        raise UnsupportedShape(f"{packet.case_id}: duplicate weights or unweighted mapping")
    if any(inadmissible(packet, item, e) for e in [*weights, *maps.values()]):
        raise UnsupportedShape(f"{packet.case_id}: inadmissible sector input")
    if sum(Decimal(e.value) for e in weights) != 1:
        raise UnsupportedShape(f"{packet.case_id}: sector bounds need a complete allocation")
    low = sum((Decimal(e.value) for e in weights if e.entity in maps
               and maps[e.entity].value == code), Decimal(0))
    unmapped = [e for e in weights if e.entity not in maps]
    high = low + sum((Decimal(e.value) for e in unmapped), Decimal(0))
    support = base | {e.evidence_id for e in [*weights, *maps.values()]}
    gaps = frozenset(
        {("incomplete_mapping", "sector_for_" + "_".join(e.entity for e in unmapped))}
    ) if unmapped else frozenset()
    return decide(item, (low, high), frozenset(support), gaps)


def contribution(packet: InputCase, item: Assessment, base: frozenset[str]) -> DerivedCheck:
    """Direct contribution = sleeve weight x sleeve share of the total-asset basis."""
    if packet.scope.kind == "unknown":
        return DerivedCheck(
            "undetermined", frozenset({("scope_unknown", "equity_fraction_of_total")}), base
        )
    weight = lookup(packet, item, item.entity, "position_weight", "reported_slice")
    share = lookup(packet, item, "sleeve", "equity_fraction_of_total", item.scope, "scope_unknown")
    support = base | weight.refs | share.refs
    if weight.value is None or share.value is None:
        return DerivedCheck("undetermined", weight.gaps | share.gaps, support)
    value = Decimal(weight.value) * Decimal(share.value)
    return decide(item, (value, value), support, frozenset())


def funding(packet: InputCase, item: Assessment) -> DerivedCheck:
    """An explicit rule about funding an obligation from this sleeve."""
    if item.operator != "not_funded_by_sleeve" or item.applicability != "obligation_active":
        raise UnsupportedShape(f"{packet.case_id}: funding shape {item.operator}")
    due = lookup(packet, item, item.entity, "obligation_due", item.scope)
    active = lookup(packet, item, item.entity, "obligation_active", item.scope)
    assignment = lookup(packet, item, item.entity, "funding_assignment", item.scope)
    context = frozenset({packet.scope.source_ref}) | due.refs | active.refs
    if active.value not in {"true", "false"}:
        raise UnsupportedShape(f"{packet.case_id}: unresolved obligation status")
    if item.policy_ref is None:
        if active.value != "true":
            raise UnsupportedShape(f"{packet.case_id}: inactive obligation without policy")
        gaps = frozenset({("missing_constraint", "funding_policy")})
        return DerivedCheck("undetermined", gaps, context | {PLAN_REF} | assignment.refs)
    context |= {item.policy_ref}
    if active.value == "false":
        return DerivedCheck("not_applicable", frozenset(), context)
    if assignment.value is None:
        gaps = frozenset(
            (reason, f"funding_assignment_for_{item.entity}") for reason, _ in assignment.gaps
        )
        return DerivedCheck("undetermined", gaps, context | assignment.refs)
    statuses = {item.scope: "violated", "other_resources": "met"}  # M04 vocabulary
    if assignment.value not in statuses:
        raise UnsupportedShape(f"{packet.case_id}: funding assignment {assignment.value}")
    return DerivedCheck(statuses[assignment.value], frozenset(), context | assignment.refs)


def evidence(packet: InputCase, evidence_id: str) -> Evidence:
    return next(e for e in packet.evidence if e.evidence_id == evidence_id)


def compare_case(packet: InputCase, reference: ReferenceCase) -> list[str]:
    """List every disagreement between authored check labels and the rules."""
    derived = rederive_case(packet)
    plan = {item.check_id: item for item in packet.assessment_plan}
    observations = {o.observation_id: o for o in reference.observations}
    problems = []
    for check in reference.checks:
        expected, item = derived[check.check_id], plan[check.check_id]
        where = f"{packet.case_id}/{check.check_id}"
        if check.status != expected.status:
            problems.append(f"{where}: status {check.status} != rule {expected.status}")
        gaps = frozenset((g.reason, g.required_input) for g in check.unresolved_requirements)
        if gaps != expected.gaps:
            problems.append(f"{where}: gaps {sorted(gaps)} != rule {sorted(expected.gaps)}")
        if expected.support not in {frozenset(group) for group in check.support_sets}:
            problems.append(f"{where}: no support set equals rule {sorted(expected.support)}")
        linked = [observations[key] for key in check.observation_ids]
        if expected.bounds is None:
            if linked:
                problems.append(f"{where}: observation without a derivable bound")
            continue
        if len(linked) != 1:
            problems.append(f"{where}: expected exactly one linked observation")
            continue
        observation = linked[0]
        actual = (Decimal(observation.lower), Decimal(observation.upper))
        identity = (observation.entity, observation.metric, observation.unit,
                    observation.scope, observation.window)
        if actual != expected.bounds:
            problems.append(f"{where}: bounds {actual} != rule {expected.bounds}")
        if identity != (item.entity, item.metric, item.unit, item.scope, item.required_window):
            problems.append(f"{where}: observation identity differs from the plan")
        if frozenset(observation.evidence_refs) != expected.support - {item.policy_ref}:
            problems.append(f"{where}: observation evidence differs from rule support")
    return problems


def validate_rederivation(inputs: InputSet, references: ReferenceSet) -> int:
    """Raise with all disagreements; return the number of re-derived checks."""
    packets = {case.case_id: case for case in inputs.cases}
    problems = [p for ref in references.cases for p in compare_case(packets[ref.case_id], ref)]
    if problems:
        raise ValueError("reference re-derivation disagreements:\n" + "\n".join(problems))
    return sum(len(ref.checks) for ref in references.cases)
