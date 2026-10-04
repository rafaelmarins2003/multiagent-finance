"""Exercise the actual dry-run interface and reject frozen-plan/configuration drift."""

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mafin.analysis.conditions import collect_conditions, condition_identity
from mafin.analysis.scoring import ScoringError
from mafin.research.main_plan import (
    block_arguments,
    block_environment,
    load_main_plan,
    validate_main_manifest,
)
from mafin.tracing.provenance import source_snapshot

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def plan():
    return load_main_plan(ROOT)


@pytest.fixture(scope="module")
def manifest(plan):
    block = next(b for b in plan["blocks"] if b["baseline"] == "b1")
    args = block_arguments(block, plan, dry_run=True)
    args.remove("--require-clean-tree")  # Unit tests also run in the owner's dirty tree.
    completed = subprocess.run(
        [sys.executable, *args], cwd=ROOT, capture_output=True, text=True,
        env=block_environment(block, plan, os.environ), check=True, timeout=30,
    )
    payload = json.loads(completed.stdout)
    assert payload["dry_run"] is True
    return payload["plan"]


def test_actual_dry_manifest_matches_the_frozen_plan(plan, manifest):
    block = validate_main_manifest(manifest, plan, source_sha256=source_snapshot()["sha256"],
                                   require_clean=False)
    assert block["id"] == "b1.k1.notes.deepseek-v4.1-flash"
    assert len(manifest["execution_schedule"]) == 456


def test_edited_plan_is_refused_before_loading_any_workload(tmp_path):
    path = tmp_path / "edited.json"
    path.write_text('{}')
    with pytest.raises(ScoringError, match="protocol freeze"):
        load_main_plan(tmp_path, path)


@pytest.mark.parametrize("change", ["temperature", "role_model", "role_cap", "role_missing",
                                   "case_missing", "ordering", "source", "dirty", "prompt"])
def test_manifest_drift_is_refused(plan, manifest, change):
    data = copy.deepcopy(manifest)
    data["git_dirty"] = False
    sha = data["source_snapshot"]["sha256"]
    if change == "temperature":
        data["temperature"] = 0.4
    elif change == "role_model":
        data["model_routes"]["b1"]["roles"]["single_llm"] = "other-model"
    elif change == "role_cap":
        data["role_settings"]["b1"]["single_llm"]["num_predict"] = 1024
    elif change == "role_missing":
        data["role_settings"]["b1"] = {}
    elif change == "case_missing":
        data["case_ids"].pop()
    elif change == "ordering":
        data["execution_schedule"].reverse()
    elif change == "source":
        sha = "unreviewed-source"
    elif change == "dirty":
        data["git_dirty"] = True
    else:
        data["diagnosis_prompt_versions"] = ["an-unfrozen-prompt"]
    with pytest.raises(ScoringError):
        validate_main_manifest(data, plan, source_sha256=sha)


def test_ambient_settings_cannot_change_the_execution_envelope(plan):
    env = block_environment(plan["blocks"][0], plan, {
        "LLM_MAX_CONCURRENCY": "3", "OLLAMA_REASONING": "false",
        "STRUCTURED_OUTPUT_MAX_RETRIES": "50", "OLLAMA_HOST": "http://localhost:11434",
    })
    assert env["LLM_MAX_CONCURRENCY"] == "1" and env["OLLAMA_REASONING"] == "true"
    assert env["STRUCTURED_OUTPUT_MAX_RETRIES"] == "2"
    assert env["OLLAMA_HOST"] == "https://ollama.com"


def write_empty(path, manifest):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"run_manifest": manifest, "results": []}))
    return path


def test_same_plan_ids_stay_separate_across_models(tmp_path, manifest):
    other = copy.deepcopy(manifest)
    other["single_model"] = "glm-5.3-flash"
    other["model_routes"]["b1"]["roles"]["single_llm"] = "glm-5.3-flash"
    other["role_settings"]["b1"]["single_llm"]["model"] = "glm-5.3-flash"
    paths = [write_empty(tmp_path / "primary/original.json", manifest),
             write_empty(tmp_path / "robustness/original.json", other)]
    items, _ = collect_conditions(paths)
    assert set(items) == {"b1.k1.notes.deepseek-v4.1-flash", "b1.k1.notes.glm-5.3-flash"}
    assert all(len(group) == 456 for group in items.values())


def test_sample_counts_and_undeclared_copies_cannot_merge(tmp_path, manifest):
    data = copy.deepcopy(manifest)
    data["baselines"] = ["b2"]
    data["model_routes"]["b2"] = data["model_routes"].pop("b1")
    data["role_settings"]["b2"] = data["role_settings"].pop("b1")
    for item in data["execution_schedule"]:
        item["baseline"] = "b2"
    data["self_consistency_samples"] = 2
    first = write_empty(tmp_path / "k2.json", data)
    data["self_consistency_samples"] = 3
    second = write_empty(tmp_path / "k3.json", data)
    items, _ = collect_conditions([first, second])
    assert set(items) == {"b2.k2.notes.deepseek-v4.1-flash", "b2.k3.notes.deepseek-v4.1-flash"}
    copied = write_empty(tmp_path / "duplicate.json", data)
    with pytest.raises(ScoringError, match="run ID"):
        collect_conditions([second, copied])


def test_heterogeneous_route_cannot_claim_a_single_model_identity(manifest):
    data = copy.deepcopy(manifest)
    data["model_routes"]["b1"]["roles"]["extra"] = "another-model"
    with pytest.raises(ScoringError, match="homogeneous"):
        condition_identity(data)
