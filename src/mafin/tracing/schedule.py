"""Execution schedules: case selection, plan items, run identities, ordering and reruns.

A plan item is one (case, arm, repetition). Every scheduled run has its own run ID
assigned before execution, so absent outputs remain visible. A rerun of a failed or
unexecuted run keeps the plan item and points to that run; it is never a new
repetition. Seeds are accepted only where they change the result.
"""

from __future__ import annotations

import random
import uuid
from typing import Any

from mafin.tracing.store import stable_hash

ORDERING_POLICIES = ("fixed", "randomized", "counterbalanced")


def exclude_cases(cases: list[Any], case_ids: list[str] | None) -> list[Any]:
    """Cases without the given IDs, kept in input order; an unknown ID is an error."""
    if not case_ids:
        return cases
    excluded = set(case_ids)
    unknown = sorted(excluded - {case["case_id"] for case in cases})
    if unknown:
        raise ValueError(f"excluded cases are not in the selected input: {unknown}")
    return [case for case in cases if case["case_id"] not in excluded]


def select_portfolios(
    cases: list[Any], portfolios: dict[str, str], sample: int | None, seed: int | None
) -> list[Any]:
    """Seeded sample of whole portfolios, kept in input order.

    The portfolio is the unit of the analysis (its cases are variants of one
    scenario), so a block that samples cases would split counterfactual pairs across
    blocks and break the cluster the bootstrap resamples. A case whose portfolio is
    unknown is an error: sampling it would produce an ungroupable result.
    """
    if sample is None:
        if seed is not None:
            raise ValueError("a case-selection seed without a sample would have no effect")
        return cases
    if seed is None:
        raise ValueError("--sample-portfolios requires --case-selection-seed")
    unknown = sorted({case["case_id"] for case in cases if case["case_id"] not in portfolios})
    if unknown:
        raise ValueError(
            "--sample-portfolios needs the portfolio of every case; "
            f"--case-index does not cover: {unknown}"
        )
    ordered = list(dict.fromkeys(portfolios[case["case_id"]] for case in cases))
    if not 0 < sample <= len(ordered):
        raise ValueError(f"cannot sample {sample} of {len(ordered)} portfolios")
    chosen = {ordered[index] for index in random.Random(seed).sample(range(len(ordered)), sample)}
    return [case for case in cases if portfolios[case["case_id"]] in chosen]


def select_cases(cases: list[Any], sample: int | None, seed: int | None) -> list[Any]:
    """Seeded sample of cases, kept in input order; no seed without a sample."""
    if sample is None:
        if seed is not None:
            raise ValueError("a case-selection seed without --sample-cases would have no effect")
        return cases
    if seed is None:
        raise ValueError("--sample-cases requires --case-selection-seed")
    if not 0 < sample <= len(cases):
        raise ValueError(f"cannot sample {sample} of {len(cases)} cases")
    chosen = sorted(random.Random(seed).sample(range(len(cases)), sample))
    return [cases[index] for index in chosen]


def plan_item_id(
    case_id: str, baseline: str, repetition_index: int, presentation: str | None = None
) -> str:
    identity = {"case_id": case_id, "baseline": baseline, "repetition_index": repetition_index}
    if presentation is not None:
        identity["presentation"] = presentation
    return stable_hash(identity)[:16]


def new_run_id(case_id: str, baseline: str, repetition_index: int) -> str:
    return f"{case_id}_{baseline}_r{repetition_index}_{uuid.uuid4().hex[:10]}"


def build_schedule(
    case_ids: list[str],
    baselines: list[str],
    repetitions: list[int],
    *,
    policy: str = "fixed",
    seed: int | None = None,
    presentation: str | None = None,
) -> list[dict[str, Any]]:
    """Runs in execution order.

    `fixed` runs repetition, then case, then arm in the given order. `counterbalanced`
    rotates the arm order across (repetition, case) blocks. `randomized` shuffles all
    runs with the ordering seed, which is required there and rejected elsewhere.
    """
    if policy not in ORDERING_POLICIES:
        raise ValueError(f"unknown ordering policy {policy!r}")
    if (policy == "randomized") != (seed is not None):
        raise ValueError("an ordering seed is required for, and only for, randomized order")
    if len(set(repetitions)) != len(repetitions) or any(r < 1 for r in repetitions):
        raise ValueError("repetition indexes must be distinct positive integers")
    items = []
    blocks = [(repetition, case_id) for repetition in repetitions for case_id in case_ids]
    for block, (repetition, case_id) in enumerate(blocks):
        arms = list(baselines)
        if policy == "counterbalanced":
            shift = block % len(arms)
            arms = arms[shift:] + arms[:shift]
        for baseline in arms:
            items.append(_item(case_id, baseline, repetition, block=block, rerun_of=None,
                               presentation=presentation))
    if policy == "randomized":
        random.Random(seed).shuffle(items)
    return _ordered(items)


def rerun_schedule(previous: dict[str, Any]) -> list[dict[str, Any]]:
    """Reruns for every scheduled run of a results payload that failed or never ran."""
    manifest = previous.get("run_manifest") or {}
    schedule = manifest.get("execution_schedule")
    if not schedule:
        raise ValueError("reruns need a results file with a versioned execution schedule")
    status = {row["run_id"]: row["status"] for row in previous.get("results", [])}
    items = [
        _item(item["case_id"], item["baseline"], item["repetition_index"],
              block=item.get("block"), rerun_of=item["run_id"],
              presentation=item.get("presentation"))
        for item in schedule if status.get(item["run_id"], "not_run") != "ok"
    ]
    return _ordered(items)


def _item(case_id: str, baseline: str, repetition: int, *, block, rerun_of,
          presentation: str | None) -> dict[str, Any]:
    item = {
        "run_id": new_run_id(case_id, baseline, repetition),
        "plan_item_id": plan_item_id(case_id, baseline, repetition, presentation),
        "case_id": case_id, "baseline": baseline, "repetition_index": repetition,
        "rerun_of": rerun_of, "block": block,
    }
    if presentation is not None:
        item["presentation"] = presentation
    return item


def _ordered(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**item, "order": index} for index, item in enumerate(items)]
