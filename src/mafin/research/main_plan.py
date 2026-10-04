"""Validate the privately frozen M12 matrix without loading reference labels.

The literal plan digest identifies the 2026-09-22 freeze. A future methodological
amendment must explicitly change that digest; an edited plan cannot silently run.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from mafin.analysis.conditions import condition_identity
from mafin.analysis.inference import secondary_contrasts
from mafin.analysis.scoring import ScoringError
from mafin.tracing.schedule import build_schedule, plan_item_id
from mafin.tracing.store import stable_hash

FROZEN_PLAN_SHA256 = "8cade2393f2822f418c0223618f0f96666b694e02aa6d330a571c1f1bb408b9f"
SCHEDULE_KEYS = ("case_id", "repetition_index", "baseline", "presentation", "order")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def schedule_digest(schedule: list[dict]) -> str:
    normalized = [{key: item[key] for key in SCHEDULE_KEYS} for item in schedule]
    content = json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(content).hexdigest()


def load_main_plan(root: Path, path: Path | None = None) -> dict[str, Any]:
    path = path or root / "docs/research/main-execution-plan.json"
    if digest(path) != FROZEN_PLAN_SHA256:
        raise ScoringError("execution plan differs from the private protocol freeze")
    plan = json.loads(path.read_text())
    for name in ("workload", "case_index"):
        source = plan[name]
        if digest(root / source["path"]) != source["sha256"]:
            raise ScoringError(f"frozen {name} checksum differs")
    content = (root / plan["workload"]["path"]).read_text()
    workload = json.loads(content)
    case_ids = [case["case_id"] for case in workload["cases"]]
    expected = {c for _, a, b, _ in secondary_contrasts() for c in (a, b)}
    blocks = plan["blocks"]
    if (workload["split"] != "final" or len(case_ids) != len(set(case_ids))
            or len(case_ids) != plan["cases"]):
        raise ScoringError("final workload case identities differ")
    if {block["id"] for block in blocks} != expected or len(blocks) != len(expected):
        raise ScoringError("matrix does not match the frozen analysis family")
    queues = [item for queue in plan["fixed_worker_queues"] for item in queue]
    if sorted(queues) != sorted(expected) or len(plan["fixed_worker_queues"]) != 3:
        raise ScoringError("worker queues do not cover the matrix exactly once")
    for block in blocks:
        schedule = build_schedule(
            case_ids, [block["baseline"]], plan["repetition_indices"],
            presentation=block["presentation"], policy=block["ordering_policy"],
            seed=block["ordering_seed"],
        )
        if (schedule_digest(schedule) != block["normalized_schedule_sha256"]
                or len(schedule) != block["planned_items"]):
            raise ScoringError(f"{block['id']}: frozen schedule differs")
    # Derived metadata only: these fields do not alter the frozen plan on disk.
    return {**plan, "_case_ids": case_ids, "_workload_hash": stable_hash(content)}


def expected_prompts(baseline: str) -> list[str]:
    prompts = ["mafin-diagnosis-prompt/en-4"]
    if baseline in {"b3h", "b4h"}:
        prompts.append("mafin-decomposition-prompt/en-1")
    if baseline == "x1":
        prompts.append("mafin-self-refine-prompt/en-2")
    if baseline in {"x1", "b4h"}:
        prompts.append("mafin-review-prompt/en-2")
    return sorted(prompts)


def validate_main_manifest(
    manifest: dict[str, Any], plan: dict[str, Any], *, source_sha256: str,
    require_clean: bool = True, original: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check actual resolved routes, settings and schedules, not only CLI arguments.

    Resume parent hashes and the complete chain are checked by the block collector.
    The original schedule remains the denominator; a resume may only be its subset.
    """
    identity = condition_identity(manifest)
    block = next((b for b in plan["blocks"] if b["id"] == identity), None)
    if block is None:
        raise ScoringError(f"unplanned condition: {identity}")
    expected = {
        **plan["settings"], "provider_host": "https://ollama.com",
        "input_kind": "workload", "workload_hash": plan["_workload_hash"],
        "input_schema_versions": ["mafin-diagnosis-input/2"],
        "diagnosis_schema_versions": ["mafin-diagnosis-output/2"],
        "assessment_policy_versions": ["equity-constraint-rubric/0.3"],
        "notes_versions": ["mafin-evidence-notes/1"],
        "diagnosis_prompt_versions": expected_prompts(block["baseline"]),
        "execution_schema_version": "mafin-execution/2",
        "manifest_schema_version": "mafin-run-manifest/2",
        "verifier_version": "mafin-evidence-verifier/1",
        "rule_engine_version": "mafin-deterministic-rules/1",
        "execution_mode": "live", "ordering_policy": block["ordering_policy"],
        "ordering_seed": block["ordering_seed"], "workload_generation_seed": 20260914,
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise ScoringError(f"{identity}: {key} differs from the frozen execution settings")
    if manifest.get("source_snapshot", {}).get("sha256") != source_sha256:
        raise ScoringError("executed source differs from the checked preflight snapshot")
    if require_clean and (manifest.get("git_dirty") is not False or not manifest.get("git_commit")):
        raise ScoringError("main experiment requires a clean source commit")
    if manifest.get("case_ids") != plan["_case_ids"]:
        raise ScoringError("main experiment requires every final case in workload order")
    roles = manifest.get("role_settings", {}).get(block["baseline"], {})
    route = manifest["model_routes"][block["baseline"]]["roles"]
    expected_roles = {
        "r0": set(), "b1": {"single_llm"}, "b2": {"single_llm"},
        "x1": {"single_llm", "self_feedback", "self_revision"},
        "b3h": {"family_analyst", "moderator"},
        "b4h": {"family_analyst", "challenger", "moderator"},
    }[block["baseline"]]
    if set(roles) != set(route) or set(route) != expected_roles:
        raise ScoringError("resolved role settings differ from the model route")
    for settings in roles.values():
        for key, value in (("model", block["model"]), ("temperature", 0.2),
                           ("reasoning", True), ("num_predict", 16384),
                           ("timeout_seconds", 600.0), ("inference_seed", None)):
            if settings.get(key) != value:
                raise ScoringError(f"role {key} differs from the frozen settings")
    schedule = manifest.get("execution_schedule") or []
    if not schedule or len({item["run_id"] for item in schedule}) != len(schedule):
        raise ScoringError("schedule has no runs or duplicate run identities")
    for item in schedule:
        if (item["baseline"] != block["baseline"]
                or item.get("presentation") != block["presentation"]
                or item.get("plan_item_id") != plan_item_id(
                    item["case_id"], item["baseline"], item["repetition_index"],
                    item.get("presentation"),
                )):
            raise ScoringError("schedule item has an inconsistent condition or plan identity")
    if original is None:
        if (manifest.get("rerun_source") or any(item.get("rerun_of") for item in schedule)
                or manifest.get("repetitions") != plan["repetition_indices"]
                or schedule_digest(schedule) != block["normalized_schedule_sha256"]):
            raise ScoringError("original execution schedule differs from the frozen schedule")
    else:
        allowed = {item["plan_item_id"] for item in original["execution_schedule"]}
        if not manifest.get("rerun_source") or any(
            item["plan_item_id"] not in allowed or not item.get("rerun_of") for item in schedule
        ):
            raise ScoringError("resume schedule contains an unplanned or unlinked item")
    return block


def block_environment(block: dict[str, Any], plan: dict[str, Any], ambient: dict[str, str]) -> dict:
    """Override ambient inference settings; never serialize credentials."""
    settings = plan["settings"]
    return {
        **ambient, "OLLAMA_HOST": "https://ollama.com",
        "DEFAULT_LLM": block["model"], "B4H_LLM": block["model"],
        **{key.upper(): str(value).lower() if isinstance(value, bool) else str(value)
           for key, value in settings.items() if key not in {
               "temperature", "retry_policy", "inference_seed_policy",
           }},
    }


def block_arguments(block: dict[str, Any], plan: dict[str, Any], *, dry_run: bool) -> list[str]:
    args = [
        "scripts/run_baselines.py", "--workload", plan["workload"]["path"],
        "--case-index", plan["case_index"]["path"], "--baselines", block["baseline"],
        "--single-model", block["model"], "--presentation", block["presentation"],
        "--self-consistency-samples", str(block["self_consistency_samples"]),
        "--repetitions", str(block["repetitions"]), "--ordering", block["ordering_policy"],
        "--ordering-seed", str(block["ordering_seed"]), "--allow-final-split",
        "--require-clean-tree", "--output", block["output_path"],
        "--trace-db", str(Path(block["output_path"]).with_suffix(".sqlite3")),
    ]
    return args + (["--dry-run"] if dry_run else [])
