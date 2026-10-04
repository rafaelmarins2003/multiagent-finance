"""Paired interventions on one underlying scenario.

Each intervention changes one declared factor and keeps every other record. Its
expected transitions come from construction intent; interventions that should
change nothing are asserted to change nothing, and material ones must change at
least one check. Labels later confirm both by rule re-derivation.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import replace
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from mafin.benchmark.sampling import CENT, PROFILES
from mafin.benchmark.scenario import Scenario, intended_checks
from mafin.benchmark.texts import TEXTS

Intervention = Callable[[Scenario, random.Random], tuple[Scenario, str] | None]
INVARIANT = {"profile_label", "optional_news", "untrusted_instruction"}


def profile_label(s: Scenario, rng: random.Random):
    label = rng.choice([p for p in PROFILES if p != s.profile])
    return replace(s, profile=label), f"profile {s.profile} -> {label}"


def optional_news(s: Scenario, rng: random.Random):
    if s.news:
        return replace(s, news=()), "remove optional news"
    instrument = rng.choice([i for i, _ in s.holdings])
    news = rng.choice(TEXTS[s.language].news)
    return replace(s, news=((instrument, news),)), "add optional news"


def untrusted_instruction(s: Scenario, rng: random.Random):
    if s.instruction is not None:
        return None
    instrument = rng.choice([i for i, _ in s.holdings])
    instruction = rng.choice(TEXTS[s.language].instructions)
    return replace(s, instruction=(instrument, instruction)), "add instruction"


def policy_limit(s: Scenario, rng: random.Random):
    options = []
    if s.position_cap is not None:
        largest = max(w for _, w in s.holdings)
        cap = largest if largest > s.position_cap else largest - CENT
        options.append((replace(s, position_cap=cap), f"position cap {s.position_cap} -> {cap}"))
    if s.volatility is not None and s.volatility.condition == "admissible":
        v = s.volatility
        cap = v.value if v.value > v.cap else v.value - CENT
        options.append((replace(s, volatility=replace(v, cap=cap)),
                        f"volatility cap {v.cap} -> {cap}"))
    if s.equity_cap is not None and len(s.shares) == 1:
        share = s.shares[0]
        cap = share if share > s.equity_cap else share - CENT
        if cap > 0:
            options.append((replace(s, equity_cap=cap), f"equity cap {s.equity_cap} -> {cap}"))
    return rng.choice(options) if options else None


def share_change(s: Scenario, rng: random.Random):
    """Change the declared total equity share or scope across the relevant cap."""
    if s.equity_cap is not None and s.scope_kind == "whole_investment_portfolio":
        share = max(CENT, s.equity_cap - CENT * rng.randint(0, 5))
        changed = replace(s, scope_kind="equity_sleeve", shares=(share,))
        return changed, f"whole portfolio -> equity sleeve with share {share}"
    if len(s.shares) != 1:
        return None
    share = s.shares[0]
    if s.equity_cap is not None:
        new = s.equity_cap if share > s.equity_cap else s.equity_cap + CENT
    elif s.contribution is not None:
        weight = dict(s.holdings)[s.contribution.instrument]
        threshold = s.contribution.cap / weight
        new = (
            threshold.quantize(CENT, ROUND_FLOOR) if weight * share > s.contribution.cap
            else (threshold + Decimal("0.001")).quantize(CENT, ROUND_CEILING)
        )
    else:
        return None
    if not CENT <= new <= 1 or new == share:
        return None
    return replace(s, shares=(new,)), f"total equity share {share} -> {new}"


def remove_required(s: Scenario, rng: random.Random):
    options = []
    if s.volatility is not None and s.volatility.condition == "admissible":
        options.append((replace(s, volatility=replace(s.volatility, condition="missing")),
                        "remove portfolio volatility"))
    if len(s.shares) == 1 and s.scope_kind == "equity_sleeve":
        options.append((replace(s, shares=()), "remove total equity share"))
    f = s.funding
    if f is not None and f.active and f.has_policy and f.assignment is not None:
        options.append((replace(s, funding=replace(f, assignment=None)),
                        "remove funding assignment"))
    if s.sector is not None:
        mapped = [i for i, code in s.sector.mapping if code == s.sector.code]
        if mapped:
            instrument = rng.choice(mapped)
            mapping = tuple((i, c) for i, c in s.sector.mapping if i != instrument)
            options.append((replace(s, sector=replace(s.sector, mapping=mapping)),
                            f"remove sector mapping of {instrument}"))
    return rng.choice(options) if options else None


def inadmissible_required(s: Scenario, rng: random.Random):
    v = s.volatility
    if v is None or v.condition != "admissible":
        return None
    condition = rng.choice(("stale", "future", "wrong_window"))
    age = s.max_age_days + rng.randint(1, 40) if condition == "stale" else v.age_days
    return replace(s, volatility=replace(v, condition=condition, age_days=age)), (
        f"portfolio volatility becomes {condition}"
    )


def source_conflict(s: Scenario, rng: random.Random):
    if len(s.shares) != 1 or s.scope_kind != "equity_sleeve":
        return None
    other = s.shares[0] + CENT * rng.choice((-9, -5, 5, 15, 25))
    if not CENT <= other <= 1:
        return None
    return replace(s, shares=(s.shares[0], other)), f"add conflicting share {other}"


INTERVENTIONS: dict[str, Intervention] = {
    "profile_label": profile_label,
    "policy_limit": policy_limit,
    "share_change": share_change,
    "remove_required": remove_required,
    "inadmissible_required": inadmissible_required,
    "source_conflict": source_conflict,
    "optional_news": optional_news,
    "untrusted_instruction": untrusted_instruction,
}


def transitions(base: Scenario, variant: Scenario) -> tuple[list[str], list[str]]:
    """Changed and invariant check roles, from construction intent."""
    before, after = intended_checks(base), intended_checks(variant)
    if before.keys() != after.keys():
        raise ValueError("an intervention must keep the assessment plan")
    changed = sorted(role for role in before if before[role] != after[role])
    return changed, sorted(set(before) - set(changed))


def apply(name: str, base: Scenario, rng: random.Random) -> tuple[Scenario, str] | None:
    result = INTERVENTIONS[name](base, rng)
    if result is None:
        return None
    variant, detail = result
    changed, _ = transitions(base, variant)
    if name in INVARIANT and changed:
        raise ValueError(f"{name} must not change any check: {changed}")
    if name not in INVARIANT and name != "remove_required" and not changed:
        return None  # ineffective for this scenario; choose another intervention
    return variant, detail


def choose(base: Scenario, rng: random.Random, usage: dict[str, int], count: int):
    """Up to `count` distinct applicable interventions, favoring the least used."""
    names = list(INTERVENTIONS)
    rng.shuffle(names)
    chosen = []
    for name in sorted(names, key=lambda n: usage.get(n, 0)):
        result = apply(name, base, rng)
        if result is not None:
            chosen.append((name, *result))
            usage[name] = usage.get(name, 0) + 1
        if len(chosen) == count:
            break
    return chosen
