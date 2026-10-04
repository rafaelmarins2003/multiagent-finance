"""The portfolio-level secondary tests frozen in analysis-plan.md, section 9.

These tests concern exchangeability of paired arm outcomes, not just equal means.
They do not replace the primary cluster-bootstrap effect estimate.
"""

from __future__ import annotations

import itertools
import math
import random
from collections import defaultdict
from typing import Any

from mafin.analysis.scoring import CaseScore, ScoringError, case_metric, paired_difference

INFERENCE_VERSION = "mafin-secondary-analysis/1"
PRIMARY_MODEL = "deepseek-v4.1-flash"
ROBUSTNESS_MODEL = "glm-5.3-flash"


def condition_name(baseline: str, k: int = 1, presentation: str = "notes",
                   model: str = PRIMARY_MODEL) -> str:
    return f"{baseline}.k{k}.{presentation}.{model}"


def validate_scores(scores: list[CaseScore]) -> None:
    """Reject duplicate repetitions, mixed conditions and missing grouping IDs."""
    if not scores or len({score.arm for score in scores}) != 1:
        raise ScoringError("a condition needs nonempty scores with one analysis identity")
    seen, portfolios = set(), {}
    for score in scores:
        key = (score.case_id, score.repetition)
        if key in seen:
            raise ScoringError(f"duplicate case/repetition: {key}")
        seen.add(key)
        if not score.portfolio_id:
            raise ScoringError(f"{score.case_id}: missing portfolio identity")
        previous = portfolios.setdefault(score.case_id, score.portfolio_id)
        if previous != score.portfolio_id:
            raise ScoringError(f"{score.case_id}: inconsistent portfolio identity")


def paired_permutation(
    left: list[CaseScore], right: list[CaseScore], *, metric: str = "exact",
    draws: int = 100_000, seed: int = 20260922,
) -> dict[str, Any]:
    """Two-sided sign swaps of entire portfolios, with case-weighted differences."""
    if draws < 1:
        raise ScoringError("permutation draws must be positive")
    validate_scores(left)
    validate_scores(right)
    first, second = case_metric(left, metric), case_metric(right, metric)
    shared = sorted(first.keys() & second.keys())
    if not shared:
        raise ScoringError("the two conditions share no case")
    clusters = defaultdict(list)
    for case in shared:
        if first[case][0] != second[case][0]:
            raise ScoringError(f"{case}: conditions disagree on portfolio identity")
        clusters[first[case][0]].append(first[case][1] - second[case][1])
    totals = [math.fsum(values) for values in clusters.values()]
    observed = math.fsum(totals) / len(shared)
    assignments = 2 ** len(totals)
    exact = assignments <= draws
    rng = random.Random(seed)
    signs = (itertools.product((-1, 1), repeat=len(totals)) if exact else
             (tuple(rng.choice((-1, 1)) for _ in totals) for _ in range(draws)))
    extreme = sum(
        abs(math.fsum(sign * value for sign, value in zip(vector, totals, strict=True))
            / len(shared)) >= abs(observed) - 1e-12
        for vector in signs
    )
    count = assignments if exact else draws
    return {
        "version": INFERENCE_VERSION, "metric": metric,
        "left": left[0].arm, "right": right[0].arm,
        "cases": len(shared), "portfolios": len(totals), "difference": observed,
        "mode": "exact" if exact else "monte_carlo", "seed": seed,
        "draws": count, "extreme": extreme,
        "p_value": extreme / count if exact else (extreme + 1) / (count + 1),
        "two_sided": "absolute_statistic", "tie_tolerance": 1e-12,
        "null": "joint_within_portfolio_exchangeability; independent_portfolio_swaps",
        "excluded_cases": sorted((first.keys() | second.keys()) - set(shared)),
    }


def holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    """Monotone step-down adjusted p-values, preserving every family member."""
    if not p_values or any(not math.isfinite(p) or not 0 <= p <= 1
                           for p in p_values.values()):
        raise ScoringError("Holm adjustment needs a nonempty family of finite p-values in [0,1]")
    adjusted, running = {}, 0.0
    for index, (name, value) in enumerate(sorted(p_values.items(), key=lambda x: (x[1], x[0]))):
        running = max(running, (len(p_values) - index) * value)
        adjusted[name] = min(1.0, running)
    return {name: adjusted[name] for name in p_values}


def secondary_contrasts() -> list[tuple[str, str, str, str]]:
    """IDs, direction and endpoint match the frozen 12-member family exactly."""
    b1, b3h, control = (condition_name(name) for name in ("b1", "b3h", "r0"))
    contrasts = [("S01", b3h, b1, "exact_without_citations")]
    for number, (arm, k) in enumerate(
        (("b1", 1), ("b2", 2), ("b2", 3), ("x1", 1), ("b3h", 1), ("b4h", 1)), 2,
    ):
        contrasts.append((f"S{number:02}", condition_name(arm, k), control, "exact"))
    for number, arm in enumerate(("b1", "b3h"), 8):
        contrasts.append((f"S{number:02}", condition_name(arm),
                          condition_name(arm, presentation="structured"), "exact"))
    for number, arm in enumerate(("b1", "b3h"), 10):
        contrasts.append((f"S{number:02}", condition_name(arm, model=ROBUSTNESS_MODEL),
                          condition_name(arm), "exact"))
    return contrasts + [("S12", condition_name("x1"), b1, "exact")]


def secondary_family(scores: dict[str, list[CaseScore]]) -> dict[str, Any]:
    """Refuse incomplete condition/plan-item coverage before testing any hypothesis."""
    contrasts = secondary_contrasts()
    expected = {condition for _, left, right, _ in contrasts for condition in (left, right)}
    if set(scores) != expected:
        raise ScoringError("secondary family requires exactly the 11 frozen conditions")
    coverage = None
    for condition, group in scores.items():
        validate_scores(group)
        if group[0].arm != condition:
            raise ScoringError("analysis identity differs from score identity")
        keys = {(score.case_id, score.portfolio_id, score.repetition) for score in group}
        if coverage is not None and keys != coverage:
            raise ScoringError(
                "secondary family requires identical planned case/repetition coverage"
            )
        coverage = keys
    results = []
    for name, left, right, metric in contrasts:
        result = paired_permutation(scores[left], scores[right], metric=metric)
        results.append({"id": name, **result, "unadjusted_interval": paired_difference(
            scores[left], scores[right], metric=metric,
        )})
    adjusted = holm_adjust({result["id"]: result["p_value"] for result in results})
    for result in results:
        result["holm_p_value"] = adjusted[result["id"]]
        result["reject_at_familywise_0_05"] = result["holm_p_value"] <= 0.05
    return {"version": INFERENCE_VERSION, "family_size": 12, "alpha": 0.05,
            "adjustment": "Holm", "intervals_are_simultaneous": False, "tests": results}
