"""Seeded sampling of underlying portfolios and component states per split.

A composition (the set of assessment components in one packet) is the template
family. Splits share no composition, and compositions resembling the public M03
development cases appear only in development. Within a split, component states
rotate so every state of every component occurs at least once.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from itertools import pairwise

from mafin.benchmark.scenario import Contribution, Funding, Scenario, Sector, Volatility
from mafin.benchmark.texts import TEXTS

STATES = {
    "positions": ("mixed", "all_met", "boundary"),
    "sector": ("complete", "lower_bound_breach", "unresolved_mapping", "bounded_pass"),
    "equity": ("declared_met", "declared_breach", "whole_portfolio", "share_missing",
               "share_conflict"),
    "contribution": ("met", "breach", "share_missing", "share_conflict"),
    "volatility": ("met", "breach", "boundary", "stale", "future", "wrong_window",
                   "per_asset_only", "missing"),
    "funding": ("assigned_to_sleeve", "other_resources", "unassigned", "inactive",
                "policy_missing"),
}
UNKNOWN_SCOPE = "unknown_scope_contribution"

# Portfolios per composition. Development holds the compositions of the public M03
# cases (positions alone, with volatility or equity; unknown-scope contribution).
PARTITION: dict[str, dict[tuple[str, ...], int]] = {
    "development": {
        ("positions",): 2,
        ("positions", "volatility"): 8,
        ("positions", "equity"): 5,
        (UNKNOWN_SCOPE,): 2,
        ("positions", "sector", "volatility"): 4,
        ("positions", "contribution", "funding"): 5,
    },
    "pilot": {
        ("positions", "sector"): 4,
        ("positions", "funding"): 5,
        ("positions", "equity", "volatility"): 8,
        ("positions", "sector", "contribution"): 4,
    },
    "final": {
        ("positions", "contribution"): 4,
        ("positions", "sector", "equity"): 6,
        ("positions", "sector", "funding"): 6,
        ("positions", "equity", "funding"): 6,
        ("positions", "contribution", "volatility"): 8,
        ("positions", "volatility", "funding"): 8,
    },
}

PROFILES = ("conservative", "moderate", "aggressive")
CENT = Decimal("0.01")
MILLI = Decimal("0.001")


@dataclass(frozen=True)
class PortfolioSpec:
    split: str
    composition: tuple[str, ...]
    states: tuple[tuple[str, str], ...]
    index: int


def state_plan(split: str, rng: random.Random) -> list[PortfolioSpec]:
    """Every portfolio's composition and states, rotating states within the split."""
    slots: dict[str, list[str]] = {}
    specs = []
    for composition, count in PARTITION[split].items():
        components = ("contribution",) if composition == (UNKNOWN_SCOPE,) else composition
        for _ in range(count):
            states = []
            for component in components:
                if composition == (UNKNOWN_SCOPE,):
                    states.append((component, "scope_unknown"))
                    continue
                if not slots.get(component):
                    cycle = list(STATES[component])
                    rng.shuffle(cycle)
                    slots[component] = cycle
                states.append((component, slots[component].pop()))
            specs.append(PortfolioSpec(split, composition, tuple(states), len(specs)))
    missing = {
        (component, state)
        for component in {c for spec in specs for c, _ in spec.states}
        for state in STATES[component]
    } - {pair for spec in specs for pair in spec.states}
    if missing:
        raise ValueError(f"{split}: uncovered component states {sorted(missing)}")
    return specs


def percent(hundredths: int) -> Decimal:
    return (Decimal(hundredths) / 100).quantize(CENT)


def instrument_codes(rng: random.Random, count: int, reserved: set[str]) -> list[str]:
    codes: list[str] = []
    while len(codes) < count:
        code = "".join(rng.choice("BCDFGHJKLMNPQRSTVWXZ") for _ in range(4)) + rng.choice("3456")
        if code not in reserved and code not in codes:
            codes.append(code)
    return codes


def cents(rng: random.Random, count: int, minimum: int = 2) -> list[Decimal]:
    """Weights in whole hundredths, each at least `minimum`, summing exactly to one."""
    free = 100 - minimum * count
    bars = sorted(rng.sample(range(free + count - 1), count - 1))
    bounds = [-1, *bars, free + count - 1]
    return [percent(b - a - 1 + minimum) for a, b in pairwise(bounds)]


def sample_scenario(
    spec: PortfolioSpec,
    rng: random.Random,
    reserved: set[str],
    *,
    language: str = "pt",
    source_ref: str = "benchmark-stipulation/0.1",
) -> Scenario:
    states = dict(spec.states)
    minimum = 5 if "sector" in states else 3
    for _ in range(1000):
        count = rng.randint(minimum, 8)
        holdings = list(zip(instrument_codes(rng, count, reserved), cents(rng, count), strict=True))
        try:
            return build(spec, states, holdings, rng, language, source_ref)
        except Infeasible:
            continue
    raise ValueError(f"no feasible scenario for {spec}")


class Infeasible(Exception):
    pass


def build(spec, states, holdings, rng, language="pt", source_ref="benchmark-stipulation/0.1"):
    diagnosis_date = date(2026, 2, 2) + timedelta(days=rng.randint(0, 210))
    fields: dict = {
        "diagnosis_date": diagnosis_date,
        "max_age_days": rng.choice((30, 45, 60)),
        "policy_age_days": rng.randint(20, 400),
        "profile": rng.choice(PROFILES),
        "scope_kind": "unknown" if spec.composition == (UNKNOWN_SCOPE,) else "equity_sleeve",
        "holdings": tuple(holdings),
        "language": language,
        "source_ref": source_ref,
    }
    weights = dict(holdings)
    if "positions" in states:
        fields["position_cap"] = position_cap(states["positions"], weights, rng)
    if "sector" in states:
        fields["sector"] = sector(states["sector"], weights, rng)
    if "equity" in states:
        fields.update(equity(states["equity"], rng))
    if "contribution" in states:
        fields.update(contribution(states["contribution"], weights, rng))
    if "volatility" in states:
        fields["volatility"] = volatility(states["volatility"], fields["max_age_days"], weights,
                                          rng)
    if "funding" in states:
        fields["funding"] = funding(states["funding"], diagnosis_date, rng)
    instruments = list(weights)
    fields["news"] = tuple(
        (rng.choice(instruments), text)
        for text in rng.sample(TEXTS[language].news, rng.randint(0, 2))
    )
    if rng.random() < 0.25:
        fields["instruction"] = (rng.choice(instruments), rng.choice(TEXTS[language].instructions))
    fields["returns"] = tuple(
        (instrument, (Decimal(rng.randint(-3000, 4000)) / 10000).quantize(Decimal("0.0001")))
        for instrument in rng.sample(instruments, rng.randint(0, 2))
    )
    return Scenario(**fields)


def position_cap(state: str, weights: dict[str, Decimal], rng) -> Decimal:
    ordered = sorted(set(weights.values()))
    if state == "boundary":
        return ordered[-1]
    if state == "all_met":
        return min(Decimal(1), ordered[-1] + CENT * rng.randint(1, 10))
    if len(ordered) < 2:
        raise Infeasible
    return rng.choice(ordered[:-1])  # at least the largest weight breaches


def sector(state: str, weights: dict[str, Decimal], rng) -> Sector:
    instruments = list(weights)
    rng.shuffle(instruments)
    code = rng.choice("ABCDEF")
    other = rng.choice([c for c in "ABCDEF" if c != code])
    unmapped_count = 0 if state == "complete" else rng.randint(1, 2)
    unmapped = instruments[:unmapped_count]
    in_code = instruments[unmapped_count: unmapped_count + rng.randint(1, 2)]
    mapping = tuple(sorted(
        (i, code if i in in_code else other) for i in instruments if i not in unmapped
    ))
    low = sum(weights[i] for i in in_code)
    high = low + sum(weights[i] for i in unmapped)
    if state == "complete":
        cap = low + CENT * rng.choice((-2, -1, 0, 1, 3))
    elif state == "lower_bound_breach":
        cap = low - CENT * rng.randint(1, 5)
    elif state == "unresolved_mapping":
        cap = low + (high - low) * percent(rng.randint(0, 80))
        cap = cap.quantize(CENT, ROUND_FLOOR)
        if not low <= cap < high:
            raise Infeasible
    else:
        cap = high + CENT * rng.randint(0, 5)
    if not Decimal("0.01") <= cap <= 1:
        raise Infeasible
    return Sector(code, mapping, cap)


def equity(state: str, rng) -> dict:
    share = percent(rng.randint(10, 80))
    if state == "whole_portfolio":
        return {"scope_kind": "whole_investment_portfolio", "shares": (Decimal("1.00"),),
                "equity_cap": percent(rng.randint(10, 90))}
    if state == "declared_met":
        cap = min(Decimal(1), share + CENT * rng.randint(0, 20))
    elif state == "declared_breach":
        cap = share - CENT * rng.randint(1, 9)
    else:
        cap = percent(rng.randint(10, 60))
    shares = {
        "share_missing": (),
        "share_conflict": (share, (share + Decimal("0.30")) % Decimal(1) or Decimal("0.05")),
    }.get(state, (share,))
    return {"shares": tuple(shares), "equity_cap": cap}


def contribution(state: str, weights: dict[str, Decimal], rng) -> dict:
    instrument = max(weights, key=lambda i: (weights[i], i))
    share = percent(rng.randint(10, 60))
    value = weights[instrument] * share
    if state in {"met", "scope_unknown", "share_missing", "share_conflict"}:
        cap = (value + MILLI * rng.randint(0, 20)).quantize(MILLI, ROUND_CEILING)
    else:
        cap = (value - MILLI * rng.randint(1, 20)).quantize(MILLI, ROUND_FLOOR)
    if cap <= 0:
        raise Infeasible
    shares = {
        "scope_unknown": (),
        "share_missing": (),
        "share_conflict": (share, share + Decimal("0.25")),
    }.get(state, (share,))
    return {"shares": tuple(shares), "contribution": Contribution(instrument, cap)}


def volatility(state: str, max_age: int, weights: dict[str, Decimal], rng) -> Volatility:
    value = percent(rng.randint(12, 45))
    condition = {"met": "admissible", "breach": "admissible", "boundary": "admissible"}.get(
        state, state
    )
    if state == "breach":
        cap = value - CENT * rng.randint(1, 10)
    elif state == "boundary":
        cap = value
    else:
        cap = value + CENT * rng.randint(-10, 15) if condition != "admissible" else (
            value + CENT * rng.randint(1, 15)
        )
    age = rng.randint(max_age + 1, max_age + 40) if state == "stale" else rng.randint(0, max_age)
    assets = ()
    if state == "per_asset_only":
        assets = tuple(
            (instrument, percent(rng.randint(15, 60)))
            for instrument in sorted(rng.sample(list(weights), min(2, len(weights))))
        )
    return Volatility(cap, value, condition, age, assets)


def funding(state: str, diagnosis_date: date, rng) -> Funding:
    due = diagnosis_date + timedelta(days=rng.randint(30, 240))
    obligation = f"OB-{rng.randint(10, 99)}"
    return {
        "assigned_to_sleeve": Funding(obligation, due, True, "reported_slice", True),
        "other_resources": Funding(obligation, due, True, "other_resources", True),
        "unassigned": Funding(obligation, due, True, None, True),
        "inactive": Funding(obligation, due, False, rng.choice(("reported_slice", None)), True),
        "policy_missing": Funding(obligation, due, True, rng.choice(("reported_slice", None)),
                                  False),
    }[state]
