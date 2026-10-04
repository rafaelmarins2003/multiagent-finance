"""Operational closure of the frozen matrix, without reading reference labels."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path

from mafin.analysis.conditions import collect_conditions
from mafin.analysis.scoring import ScoringError
from mafin.research.main_plan import FROZEN_PLAN_SHA256, digest, validate_main_manifest

MAX_RESUMES = 3
STOPPED = {"stopped_overload", "interrupted", "stopped_supervisor"}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def verify_receipt(path: Path, plan: dict, source_sha256: str) -> dict:
    receipt = read_json(path)
    if (receipt.get("status") != "passed"
            or receipt.get("plan_sha256") != FROZEN_PLAN_SHA256
            or receipt.get("source_snapshot", {}).get("sha256") != source_sha256
            or receipt.get("git_dirty") is not False
            or receipt.get("planned_items") != plan["planned_items"]
            or set(receipt.get("manifests", {})) != {b["id"] for b in plan["blocks"]}
            or {check["name"] for check in receipt.get("checks", [])}
            != {"tests", "ruff", "whitespace"}):
        raise ScoringError("a passing preflight receipt for this exact source/matrix is required")
    for artifact in [receipt["source_archive"], *receipt["checks"],
                     *receipt["manifests"].values()]:
        if digest(Path(artifact.get("path") or artifact["log"])) != artifact["sha256"]:
            raise ScoringError("preflight artifact checksum differs")
    for entry in receipt["manifests"].values():
        payload = read_json(Path(entry["path"]))
        if payload.get("dry_run") is not True:
            raise ScoringError("preflight artifact is not a dry run")
        validate_main_manifest(payload["plan"], plan, source_sha256=source_sha256)
    return receipt


def chain_paths(root: Path, block: dict) -> list[Path]:
    original = root / block["output_path"]
    candidates = [original, *[original.with_name(f"resume-{n}.json")
                              for n in range(1, MAX_RESUMES + 1)]]
    found = [path for path in candidates if path.exists()]
    if found != candidates[:len(found)]:
        raise ScoringError("missing original or intermediate resume block")
    extras = set(original.parent.glob("*.json")) - set(found)
    if any(not path.name.endswith((".inputs.json", ".plan.json", ".seal.json")) for path in extras):
        raise ScoringError("unexpected result file in the frozen condition directory")
    return found


def inspect_chain(root: Path, block: dict, plan: dict, source_sha256: str) -> dict:
    """Validate finished blocks; decide closure/resume from operational status only."""
    paths = chain_paths(root, block)
    if not paths:
        return {"closed": False, "paths": [], "next_path": root / block["output_path"],
                "parent": None, "counts": {}, "resumes": 0}
    original, previous = None, None
    payloads = []
    for path in paths:
        payload = read_json(path)
        manifest = payload["run_manifest"]
        validate_main_manifest(manifest, plan, source_sha256=source_sha256, original=original)
        if manifest.get("block_status") not in STOPPED | {"completed"}:
            raise ScoringError("block is active or crashed without a terminal checkpoint")
        if not manifest.get("finished_at"):
            raise ScoringError("terminal block lacks its completion timestamp")
        if previous is not None:
            prior = previous["run_manifest"]
            if prior["block_status"] not in STOPPED:
                raise ScoringError("only a stopped block may be resumed")
            ok = {row["run_id"] for row in previous["results"] if row["status"] == "ok"}
            expected = [(p["plan_item_id"], p["run_id"])
                        for p in prior["execution_schedule"] if p["run_id"] not in ok]
            actual = [(p["plan_item_id"], p.get("rerun_of"))
                      for p in manifest["execution_schedule"]]
            if actual != expected:
                raise ScoringError("resume is not the ordered complete set of unanswered items")
        else:
            original = manifest
        if manifest["block_status"] == "completed" and (
            len(payload["results"]) != len(manifest["execution_schedule"])
        ):
            raise ScoringError("completed block has missing outcomes")
        if any(row.get("status") not in {"ok", "error"} for row in payload["results"]):
            raise ScoringError("unexpected operational outcome")
        payloads.append(payload)
        previous = payload
    grouped, _ = collect_conditions(paths)  # Includes parent hashes and all spent work.
    items = grouped[block["id"]]
    if len(items) != block["planned_items"]:
        raise ScoringError("condition denominator differs from the frozen plan")
    counts = Counter(row.get("status", "not_run") if row else "not_run"
                     for _, row in items.values())
    resumes = len(paths) - 1
    closed = (previous["run_manifest"]["block_status"] == "completed"
              or counts.get("ok", 0) == block["planned_items"] or resumes == MAX_RESUMES)
    return {"closed": closed, "paths": paths, "counts": dict(counts), "resumes": resumes,
            "next_path": paths[0].with_name(f"resume-{resumes + 1}.json"),
            "parent": paths[-1], "payloads": payloads,
            "exhausted": closed and previous["run_manifest"]["block_status"] != "completed"
            and counts.get("ok", 0) != block["planned_items"]}


def trace_audit(root: Path, path: Path, payload: dict) -> dict:
    """Refuse omitted attempts/results, inconsistent settings and missing traces."""
    manifest = payload["run_manifest"]
    database = root / manifest["trace_db"]
    inputs = root / manifest["selected_inputs_path"]
    if [case["case_id"] for case in read_json_list(inputs)] != manifest["case_ids"]:
        raise ScoringError("selected input copy does not cover the manifest")
    rows = payload["results"]
    scheduled = {p["run_id"] for p in manifest["execution_schedule"]}
    attempts = {a["attempt_id"]: (row["run_id"], a)
                for row in rows for a in row.get("attempts", [])}
    if len(attempts) != sum(len(row.get("attempts", [])) for row in rows):
        raise ScoringError("duplicated attempt identities")
    with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as connection:
        if connection.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ScoringError("trace database integrity check failed")
        recorded = connection.execute("SELECT run_id, result_json FROM baseline_results").fetchall()
        calls = connection.execute(
            "SELECT run_id, attempt_id, telemetry_json FROM llm_calls"
        ).fetchall()
        runs = connection.execute("SELECT run_id FROM experiment_runs").fetchall()
    if {run[0] for run in runs} - scheduled:
        raise ScoringError("trace has unscheduled runs")
    if {r[0] for r in recorded} != {r["run_id"] for r in rows}:
        raise ScoringError("trace results omitted from the JSON checkpoint")
    if {r[0] for r in runs} != {r["run_id"] for r in rows}:
        raise ScoringError("started run lacks an accounted-for outcome; recovery is required")
    by_run = {row["run_id"]: row for row in rows}
    for run_id, raw in recorded:
        saved = json.loads(raw)
        if any(by_run[run_id].get(key) != value for key, value in saved.items()):
            raise ScoringError("trace result differs from its JSON checkpoint")
    if {call[1] for call in calls} != set(attempts) or len(calls) != len(attempts):
        raise ScoringError("trace attempts omitted from outcome accounting")
    for run_id, attempt_id, raw in calls:
        owner, attempt = attempts[attempt_id]
        if run_id != owner or json.loads(raw) != attempt:
            raise ScoringError("attempt telemetry differs from its JSON checkpoint")
        settings = attempt.get("effective_settings")
        if settings not in manifest["role_settings"][manifest["baselines"][0]].values():
            raise ScoringError("actual client settings differ from the frozen manifest")
    return {"attempts": len(calls), "outcomes": len(rows),
            "failed_attempts": sum(a[1]["status"] != "ok" for a in attempts.values()),
            "files": {str(p.relative_to(root)): digest(p) for p in (path, database, inputs)}}


def read_json_list(path: Path) -> list:
    return json.loads(path.read_text())


def audit_matrix(root: Path, plan: dict, source_sha256: str) -> dict:
    conditions, files, outcomes = {}, {}, 0
    for block in plan["blocks"]:
        chain = inspect_chain(root, block, plan, source_sha256)
        if not chain["closed"]:
            raise ScoringError(f"{block['id']}: the planned execution is not closed")
        audits = [trace_audit(root, path, payload)
                  for path, payload in zip(chain["paths"], chain["payloads"], strict=True)]
        for path, audited in zip(chain["paths"], audits, strict=True):
            seal = path.with_suffix(".seal.json")
            if not seal.exists() or read_json(seal).get("audit") != audited:
                raise ScoringError("execution artifact is unsealed or changed since sealing")
        for audit in audits:
            files.update(audit["files"])
        conditions[block["id"]] = {
            "planned": block["planned_items"], "counts": chain["counts"],
            "resumes": chain["resumes"], "resume_allowance_exhausted": chain["exhausted"],
            "attempts": sum(a["attempts"] for a in audits),
            "failed_attempts": sum(a["failed_attempts"] for a in audits),
            "outcome_executions_including_resumes": sum(a["outcomes"] for a in audits),
            "result_files": [str(p.relative_to(root)) for p in chain["paths"]],
        }
        outcomes += sum(chain["counts"].values())
    if outcomes != plan["planned_items"]:
        raise ScoringError("matrix coverage does not match the frozen denominator")
    return {"version": "mafin-main-completion/1", "status": "closed",
            "plan_sha256": FROZEN_PLAN_SHA256, "source_sha256": source_sha256,
            "planned_items": outcomes, "conditions": conditions, "files": files,
            "final_quality_inspected": False}
