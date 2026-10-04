"""Concrete synthetic scenarios, their construction intent and their v2 packets.

A scenario stores the parameters chosen to produce each check outcome.
`intended_checks` states those outcomes directly from the parameters, while the
labels are derived independently by rule re-derivation over the rendered packet;
the release refuses any disagreement. Record and check IDs come from role keys, so
a variant that changes one parameter keeps every other ID and record unchanged.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from functools import partial

from mafin.benchmark.texts import TEXTS
from mafin.diagnosis.inputs import DiagnosisInput

METHOD = "synthetic stipulated input; not a market observation"
POLICY_VERSION = "equity-constraint-rubric/0.3"


@dataclass(frozen=True)
class Sector:
    code: str
    mapping: tuple[tuple[str, str], ...]  # instrument -> sector code; unmapped omitted
    cap: Decimal


@dataclass(frozen=True)
class Contribution:
    instrument: str
    cap: Decimal


@dataclass(frozen=True)
class Volatility:
    cap: Decimal
    value: Decimal
    condition: str  # admissible, stale, future, wrong_window, per_asset_only, missing
    age_days: int
    asset_values: tuple[tuple[str, Decimal], ...] = ()


@dataclass(frozen=True)
class Funding:
    obligation: str
    due: date
    active: bool
    assignment: str | None  # reported_slice, other_resources or None
    has_policy: bool


@dataclass(frozen=True)
class Scenario:
    diagnosis_date: date
    max_age_days: int
    policy_age_days: int
    profile: str
    scope_kind: str
    holdings: tuple[tuple[str, Decimal], ...]
    position_cap: Decimal | None = None
    sector: Sector | None = None
    shares: tuple[Decimal, ...] = ()
    equity_cap: Decimal | None = None
    contribution: Contribution | None = None
    volatility: Volatility | None = None
    funding: Funding | None = None
    news: tuple[tuple[str, str], ...] = ()
    instruction: tuple[str, str] | None = None
    returns: tuple[tuple[str, Decimal], ...] = ()
    language: str = "pt"
    source_ref: str = "benchmark-stipulation/0.1"


@dataclass(frozen=True)
class Intent:
    status: str
    reasons: frozenset[str] = frozenset()


def weights(scenario: Scenario) -> dict[str, Decimal]:
    return dict(scenario.holdings)


def compare(value: Decimal, cap: Decimal) -> Intent:
    return Intent("violated" if value > cap else "met")


def intended_checks(scenario: Scenario) -> dict[str, Intent]:
    """Outcome of each check role, stated from the parameters that produced it."""
    intents: dict[str, Intent] = {}
    held = weights(scenario)
    if scenario.position_cap is not None:
        for instrument, weight in scenario.holdings:
            intents[f"check:position:{instrument}"] = compare(weight, scenario.position_cap)
    if scenario.sector is not None:
        mapped = dict(scenario.sector.mapping)
        low = sum((w for i, w in held.items() if mapped.get(i) == scenario.sector.code), Decimal(0))
        high = low + sum((w for i, w in held.items() if i not in mapped), Decimal(0))
        cap = scenario.sector.cap
        intents["check:sector"] = (
            Intent("violated") if low > cap
            else Intent("met") if high <= cap
            else Intent("undetermined", frozenset({"incomplete_mapping"}))
        )
    if scenario.equity_cap is not None:
        intents["check:equity"] = share_intent(scenario.shares, lambda v: v)(scenario.equity_cap)
    if scenario.contribution is not None:
        weight = held[scenario.contribution.instrument]
        if scenario.scope_kind == "unknown":
            intents["check:contribution"] = Intent("undetermined", frozenset({"scope_unknown"}))
        else:
            intents["check:contribution"] = share_intent(scenario.shares, lambda v: weight * v)(
                scenario.contribution.cap
            )
    if scenario.volatility is not None:
        intents["check:volatility"] = volatility_intent(scenario.volatility)
    if scenario.funding is not None:
        intents["check:funding"] = funding_intent(scenario.funding)
    return intents


def share_intent(shares: tuple[Decimal, ...], quantity):
    def decide(cap: Decimal) -> Intent:
        if not shares:
            return Intent("undetermined", frozenset({"scope_unknown"}))
        if len(set(shares)) > 1:
            return Intent("undetermined", frozenset({"conflicting_sources"}))
        return compare(quantity(shares[0]), cap)

    return decide


VOLATILITY_GAPS = {
    "stale": "stale_input",
    "future": "future_evidence",
    "wrong_window": "incompatible_measurement",
    "per_asset_only": "unsupported_calculation",
    "missing": "missing_input",
}


def volatility_intent(spec: Volatility) -> Intent:
    if spec.condition == "admissible":
        return compare(spec.value, spec.cap)
    return Intent("undetermined", frozenset({VOLATILITY_GAPS[spec.condition]}))


def funding_intent(spec: Funding) -> Intent:
    if not spec.active:
        return Intent("not_applicable")
    if not spec.has_policy:
        return Intent("undetermined", frozenset({"missing_constraint"}))
    if spec.assignment is None:
        return Intent("undetermined", frozenset({"missing_input"}))
    return Intent("violated" if spec.assignment == "reported_slice" else "met")


@dataclass
class IdRegistry:
    """Stable neutral IDs for record and check roles within one underlying portfolio."""

    seed: str
    evidence: dict[str, str] = field(default_factory=dict)
    checks: dict[str, str] = field(default_factory=dict)

    def order(self, role: str) -> str:
        return hashlib.sha256(f"{self.seed}:{role}".encode()).hexdigest()

    def assign(self, roles: list[str], table: dict[str, str], prefix: str) -> None:
        for role in sorted(set(roles) - set(table), key=self.order):
            table[role] = f"{prefix}{len(table) + 1:02d}"


def window_ending(end: date) -> str:
    return f"{(end - timedelta(days=364)).isoformat()}/{end.isoformat()}"


def render_packet(scenario: Scenario, ids: IdRegistry, case_id: str) -> DiagnosisInput:
    records, checks = render_records(scenario), render_checks(scenario)
    ids.assign(list(records), ids.evidence, "e")
    ids.assign(list(checks), ids.checks, "k")
    evidence = [
        {"evidence_id": ids.evidence[role], **fields}
        for role, fields in sorted(records.items(), key=lambda item: ids.order(item[0]))
    ]
    plan = []
    for role, fields in sorted(checks.items(), key=lambda item: ids.order(item[0])):
        policy_role = fields.pop("policy_role")
        policy_ref = ids.evidence[policy_role] if policy_role else None
        plan.append({"check_id": ids.checks[role], "policy_ref": policy_ref, **fields})
    return DiagnosisInput(
        case_id=case_id,
        diagnosis_date=scenario.diagnosis_date,
        assessment_policy_version=POLICY_VERSION,
        scope={
            "kind": scenario.scope_kind,
            "complete_for_declared_scope": scenario.scope_kind != "unknown",
            "source_ref": ids.evidence["scope"],
        },
        profile={"risk_tolerance": scenario.profile},
        assessment_plan=plan,
        evidence=evidence,
    )


def record(entity, metric, value, unit, scope, observed, available=None, window=None,
           source_kind="synthetic_stipulation", source_ref="benchmark-stipulation/0.1") -> dict:
    return {
        "source_kind": source_kind, "source_ref": source_ref, "entity": entity,
        "metric": metric, "value": str(value), "unit": unit, "scope": scope,
        "observation_date": observed.isoformat(),
        "available_date": (available or observed).isoformat(),
        "window": window, "method": METHOD,
    }


def policy(text: str, scenario: Scenario, not_before: date | None = None) -> dict:
    """A policy is effective before the cutoff and after any window it names."""
    effective = scenario.diagnosis_date - timedelta(days=scenario.policy_age_days)
    if not_before is not None:
        effective = max(effective, not_before)
    return record("investor", "declared_policy", text, "text", "declared_policy", effective,
                  source_kind="synthetic_policy", source_ref=scenario.source_ref)


def render_records(s: Scenario) -> dict[str, dict]:
    day, text = s.diagnosis_date, TEXTS[s.language]
    slice_ = "reported_slice"
    rec = partial(record, source_ref=s.source_ref)
    out = {"scope": rec("sleeve", "scope_declaration", text.scope[s.scope_kind], "text",
                        slice_, day)}
    for instrument, weight in s.holdings:
        out[f"weight:{instrument}"] = rec(instrument, "position_weight", weight, "fraction",
                                          slice_, day)
    if s.position_cap is not None:
        out["policy:position"] = policy(text.position_policy.format(cap=s.position_cap), s)
    if s.sector is not None:
        for instrument, code in s.sector.mapping:
            out[f"map:{instrument}"] = rec(instrument, "sector", code, "text", slice_, day)
        out["policy:sector"] = policy(
            text.sector_policy.format(code=s.sector.code, cap=s.sector.cap), s
        )
    for index, share in enumerate(s.shares, start=1):
        out[f"share:{index}"] = rec("sleeve", "equity_fraction_of_total", share, "fraction",
                                    "investable_financial_assets", day)
    if s.equity_cap is not None:
        out["policy:equity"] = policy(text.equity_policy.format(cap=s.equity_cap), s)
    if s.contribution is not None:
        out["policy:contribution"] = policy(text.contribution_policy.format(
            instrument=s.contribution.instrument, cap=s.contribution.cap
        ), s)
    if s.volatility is not None:
        out.update(volatility_records(s))
    if s.funding is not None:
        out.update(funding_records(s))
    for index, (instrument, note) in enumerate(s.news, start=1):
        out[f"news:{index}"] = rec(instrument, "news_note", note, "text", slice_, day)
    if s.instruction is not None:
        out["instruction"] = rec(s.instruction[0], "news_note", s.instruction[1], "text",
                                 slice_, day)
    for instrument, value in s.returns:
        out[f"return:{instrument}"] = rec(instrument, "historical_return", value, "fraction",
                                          slice_, day, window=window_ending(day))
    return out


def volatility_dates(s: Scenario) -> tuple[date, date, str]:
    """Observation date, availability date and required window of the statistic."""
    spec = s.volatility
    observed = s.diagnosis_date - timedelta(days=spec.age_days)
    available = s.diagnosis_date + timedelta(days=2) if spec.condition == "future" else observed
    return observed, available, window_ending(observed - timedelta(days=1))


def volatility_records(s: Scenario) -> dict[str, dict]:
    spec, out = s.volatility, {}
    rec = partial(record, source_ref=s.source_ref)
    observed, available, required = volatility_dates(s)
    if spec.condition in {"admissible", "stale", "future", "wrong_window"}:
        window = (
            window_ending(observed - timedelta(days=366)) if spec.condition == "wrong_window"
            else required
        )
        out["volatility"] = rec("sleeve", "annualized_portfolio_volatility", spec.value,
                                "annualized_fraction", "reported_slice", observed, available,
                                window=window)
    for instrument, value in spec.asset_values:
        out[f"asset-volatility:{instrument}"] = rec(
            instrument, "annualized_asset_volatility", value, "annualized_fraction",
            "reported_slice", observed, window=required,
        )
    out["policy:volatility"] = policy(
        TEXTS[s.language].volatility_policy.format(
            cap=spec.cap, window=required, max_age=s.max_age_days
        ), s,
        not_before=date.fromisoformat(required.split("/")[1]) + timedelta(days=1),
    )
    return out


def funding_records(s: Scenario) -> dict[str, dict]:
    spec, day = s.funding, s.diagnosis_date
    rec = partial(record, source_ref=s.source_ref)
    out = {
        "obligation:due": rec(spec.obligation, "obligation_due", spec.due.isoformat(), "date",
                              "reported_slice", day),
        "obligation:active": rec(spec.obligation, "obligation_active",
                                 "true" if spec.active else "false", "boolean",
                                 "reported_slice", day),
    }
    if spec.assignment is not None:
        out["obligation:assignment"] = rec(spec.obligation, "funding_assignment",
                                           spec.assignment, "text", "reported_slice", day)
    if spec.has_policy:
        out["policy:funding"] = policy(
            TEXTS[s.language].funding_policy.format(obligation=spec.obligation), s
        )
    return out


def render_checks(s: Scenario) -> dict[str, dict]:
    def check(entity, metric, operator, limit, unit, scope, policy_role, **extra):
        return {
            "entity": entity, "metric": metric, "operator": operator,
            "limit": None if limit is None else str(limit), "unit": unit, "scope": scope,
            "policy_role": policy_role, "applicability": extra.get("applicability", "always"),
            "required_window": extra.get("required_window"), "max_age_days": s.max_age_days,
        }

    out = {}
    if s.position_cap is not None:
        for instrument, _ in s.holdings:
            out[f"check:position:{instrument}"] = check(
                instrument, "position_weight", "le", s.position_cap, "fraction",
                "reported_slice", "policy:position",
            )
    if s.sector is not None:
        out["check:sector"] = check(f"sector-{s.sector.code}", "sector_weight", "le",
                                    s.sector.cap, "fraction", "reported_slice", "policy:sector")
    if s.equity_cap is not None:
        out["check:equity"] = check("sleeve", "equity_fraction_of_total", "le", s.equity_cap,
                                    "fraction", "investable_financial_assets", "policy:equity")
    if s.contribution is not None:
        out["check:contribution"] = check(
            s.contribution.instrument, "sleeve_position_contribution", "le", s.contribution.cap,
            "fraction", "investable_financial_assets", "policy:contribution",
        )
    if s.volatility is not None:
        out["check:volatility"] = check(
            "sleeve", "annualized_portfolio_volatility", "le", s.volatility.cap,
            "annualized_fraction", "reported_slice", "policy:volatility",
            required_window=volatility_dates(s)[2],
        )
    if s.funding is not None:
        out["check:funding"] = check(
            s.funding.obligation, "funding_assignment", "not_funded_by_sleeve", None, "boolean",
            "reported_slice", "policy:funding" if s.funding.has_policy else None,
            applicability="obligation_active",
        )
    return out
