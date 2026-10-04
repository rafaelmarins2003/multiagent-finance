"""Unlock final reference scoring only after verified operational closure."""

from __future__ import annotations

from pathlib import Path

from mafin.analysis.conditions import collect_conditions
from mafin.analysis.main import matrix_report
from mafin.analysis.scoring import Reference, ScoringError
from mafin.diagnosis.inputs import DiagnosisInput
from mafin.research.main_audit import audit_matrix, read_json, verify_receipt
from mafin.research.main_plan import digest, load_main_plan
from mafin.tracing.provenance import source_snapshot

FINAL_LABEL_SHA256 = "a8e4c904387dfd427227b4bce06af10bce63a8f23d9fb31b806e80e388453698"


def verify_completion(root: Path) -> dict:
    directory = root / "data/results/main-0.2"
    status = read_json(directory / "status.json")
    if status.get("status") != "completed" or status.get("active"):
        raise ScoringError("final analysis requires completed operational execution")
    audit = read_json(directory / "completion.json")
    receipt = Path(audit["preflight_path"])
    if digest(receipt) != audit.get("preflight_sha256"):
        raise ScoringError("completion audit names a changed preflight receipt")
    if (status.get("source_sha256") != audit.get("source_sha256")
            or status.get("preflight_sha256") != audit.get("preflight_sha256")):
        raise ScoringError("completion and operational status disagree")
    plan, source = load_main_plan(root), source_snapshot(root)["sha256"]
    verify_receipt(receipt, plan, source)
    verified = audit_matrix(root, plan, source)
    if any(audit.get(key) != value for key, value in verified.items()):
        raise ScoringError("completion audit differs from the current immutable evidence")
    if digest(directory / "events.jsonl") != audit.get("events_sha256"):
        raise ScoringError("operational event history changed after completion")
    return audit


def load_final_reference(root: Path) -> tuple[Reference, dict]:
    """This is the only new final loader; its audit runs before any label read."""
    audit = verify_completion(root)
    directory = root / "data/public/equity-constraint-benchmark/0.2"
    path = directory / "labels-final.json"
    if digest(path) != FINAL_LABEL_SHA256:
        raise ScoringError("final labels differ from the M11 freeze")
    labels = read_json(path)
    workload = read_json(directory / "workload-final.json")
    index = read_json(directory / "index.json")
    packets = {case["case_id"]: DiagnosisInput.model_validate(case["diagnosis_input"])
               for case in workload["cases"]}
    cases = {case["case_id"]: {**case, "checks_by_id": {
        check["check_id"]: check for check in case["checks"]}} for case in labels["cases"]}
    if labels["release"] != "0.2" or labels["split"] != "final" or set(cases) != set(packets):
        raise ScoringError("final reference does not match the frozen workload")
    portfolios = {case["case_id"]: case["portfolio_id"]
                  for case in index["cases"] if case["case_id"] in cases}
    pairs = [pair for pair in index.get("counterfactual_pairs", [])
             if pair["base_case_id"] in cases and pair["variant_case_id"] in cases]
    return Reference("0.2", "final", cases, packets, portfolios, pairs), audit


def final_report(root: Path) -> dict:
    reference, audit = load_final_reference(root)
    paths = [root / path for condition in audit["conditions"].values()
             for path in condition["result_files"]]
    items, _ = collect_conditions(paths)
    report = matrix_report(items, reference)
    report["completion_audit_sha256"] = digest(root / "data/results/main-0.2/completion.json")
    report["final_label_sha256"] = FINAL_LABEL_SHA256
    return report
