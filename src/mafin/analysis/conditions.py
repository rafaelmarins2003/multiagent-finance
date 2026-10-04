"""Keep model and sample-count conditions separate without changing legacy grouping."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from mafin.analysis.blocks import PlanItems, collect, result_files
from mafin.analysis.inference import condition_name
from mafin.analysis.scoring import ScoringError


def condition_identity(manifest: dict[str, Any]) -> str:
    """The final study uses one homogeneous arm per block, including the control."""
    baselines = manifest.get("baselines") or []
    if len(baselines) != 1:
        raise ScoringError("a condition block must have exactly one baseline")
    baseline = baselines[0]
    routes = manifest.get("model_routes") or {}
    route = routes.get(baseline) or {}
    roles = route.get("roles")
    if not isinstance(roles, dict):
        raise ScoringError("condition has no resolved role models")
    model = manifest.get("single_model")
    if not isinstance(model, str) or not model:
        raise ScoringError("condition has no model identity")
    if baseline == "r0":
        if roles:
            raise ScoringError("the deterministic control cannot have model roles")
    elif not roles or set(roles.values()) != {model}:
        raise ScoringError("condition requires a homogeneous resolved model route")
    k, presentation = manifest.get("self_consistency_samples"), manifest.get("presentation")
    if type(k) is not int or k < 1 or (baseline != "b2" and k != 1):
        raise ScoringError("condition has an invalid sample count")
    if presentation not in {"notes", "structured"}:
        raise ScoringError("condition has an invalid presentation")
    return condition_name(baseline, k, presentation, model)


def collect_conditions(paths: list[Path]) -> tuple[PlanItems, dict[str, dict[str, Any]]]:
    """Group before resolving chains; unchanged plan-item IDs may exist in other conditions."""
    files = defaultdict(list)
    for path in result_files(paths):
        payload = json.loads(path.read_text())
        if not isinstance(payload, dict) or "run_manifest" not in payload:
            raise ScoringError(f"{path}: not a results block")
        files[condition_identity(payload["run_manifest"])].append(path)
    if not files:
        raise ScoringError("no condition blocks were supplied")
    items, manifests = {}, {}
    for condition, group in sorted(files.items()):
        arms, sources = collect(group)
        if len(arms) != 1:
            raise ScoringError(f"{condition}: schedule does not contain exactly one arm")
        arm = next(iter(arms))
        # A corrupt schedule must not redefine the identity declared by its manifest.
        for plan, _ in arms[arm].values():
            manifest = next(iter(sources[arm].values()))
            if (plan["baseline"] != manifest["baselines"][0]
                    or plan.get("presentation") != manifest["presentation"]):
                raise ScoringError("schedule and condition identities disagree")
        items[condition], manifests[condition] = arms[arm], sources[arm]
    return items, manifests
