"""Relocate audited I/O in memory while retaining every frozen content check."""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy

from mafin.research import main_audit, main_results
from mafin.research.main_plan import load_main_plan
from mafin.tracing.provenance import source_snapshot

from .integrity import ArtifactError, Inventory, digest, read_json

FROZEN_SOURCE = "10f16b33d6ab286dad94bb04f0130cff336a28b31a55bdc961b38b9a6ac28ef8"
REPORT_SHA = "82e65e2b842ec6c2bb46a76ebaf609303c517c1198f292709de337f834e92b2b"


@contextmanager
def relocated_io(inventory: Inventory, receipt_path):
    original_read, original_trace = main_audit.read_json, main_audit.trace_audit

    def read_receipt(path):
        value = original_read(path)
        if path == receipt_path:
            value = deepcopy(value)
            for entry in [value["source_archive"], *value["checks"], *value["manifests"].values()]:
                key = "path" if "path" in entry else "log"
                entry[key] = str(inventory.historical(entry[key]))
        return value

    def trace(root, path, payload):
        # Only I/O addresses change in a temporary view, never on disk. The frozen
        # trace validator still compares every result/attempt and hashes raw files.
        view = {**payload, "run_manifest": dict(payload["run_manifest"])}
        for key in ["trace_db", "selected_inputs_path"]:
            view["run_manifest"][key] = str(inventory.historical(view["run_manifest"][key]))
        return original_trace(root, path, view)

    main_audit.read_json, main_audit.trace_audit = read_receipt, trace
    try:
        yield
    finally:
        main_audit.read_json, main_audit.trace_audit = original_read, original_trace


def verify_completion(root, inventory: Inventory):
    audit = read_json(inventory.file("study/data/results/main-0.2/completion.json"))
    status = read_json(inventory.file("study/data/results/main-0.2/status.json"))
    if status.get("status") != "completed" or status.get("active"):
        raise ArtifactError("The original matrix is not completed")
    receipt = inventory.historical(audit["preflight_path"])
    if digest(receipt) != audit["preflight_sha256"]:
        raise ArtifactError("The original completion receipt changed")
    if any(status.get(key) != audit.get(key) for key in ["source_sha256", "preflight_sha256"]):
        raise ArtifactError("Status and completion provenance disagree")
    source = source_snapshot(root)["sha256"]
    if source != FROZEN_SOURCE or source != audit["source_sha256"]:
        raise ArtifactError("The frozen study source changed")
    plan = load_main_plan(root)
    with relocated_io(inventory, receipt):
        main_audit.verify_receipt(receipt, plan, source)
        verified = main_audit.audit_matrix(root, plan, source)
    if any(audit.get(key) != value for key, value in verified.items()):
        raise ArtifactError("Current evidence differs from the original completion audit")
    if digest(inventory.file("study/data/results/main-0.2/events.jsonl")) != audit["events_sha256"]:
        raise ArtifactError("The original operational event history changed")
    return audit


@contextmanager
def portable_completion(inventory: Inventory):
    original = main_results.verify_completion
    main_results.verify_completion = lambda root: verify_completion(root, inventory)
    try:
        yield
    finally:
        main_results.verify_completion = original
