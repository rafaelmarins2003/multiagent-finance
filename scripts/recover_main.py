"""Audited M12 controller adapter; inference still runs in the unchanged checkout.

The September 27 recovery declares one inert v1 metadata difference in v2 blocks.
Run the archived copy with the frozen checkout's src on PYTHONPATH. This adapter
never enters worker processes, rewrites results, or relaxes other comparisons.
"""

from __future__ import annotations

import argparse
import json
import os
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import mafin
import mafin.analysis.conditions as conditions
from mafin.analysis.blocks import result_files
from mafin.analysis.scoring import ScoringError
from mafin.research.main_audit import (
    inspect_chain,
    read_json,
    trace_audit,
    verify_receipt,
)
from mafin.research.main_execution import Supervisor, acquire_lock
from mafin.research.main_plan import digest, load_main_plan, validate_main_manifest
from mafin.research.main_results import final_report
from mafin.tracing.manifest import git_state
from mafin.tracing.provenance import source_snapshot

FROZEN_SOURCE = "10f16b33d6ab286dad94bb04f0130cff336a28b31a55bdc961b38b9a6ac28ef8"
DECLARATION = {
    "debate_min_rounds": (
        "2026-09-27 operational amendment: original blocks recorded 1 and the first "
        "resume recorded 2 from ambient legacy DEBATE_MIN_ROUNDS. Under the exact "
        "frozen source, diagnosis-input/2 arms never consult that setting. V2 B4h "
        "performs one challenge per family and revises only when concerns exist. "
        "Original manifests remain unchanged; all other comparisons still apply."
    ),
}


@contextmanager
def legacy_metadata_adapter(plan: dict, source_sha256: str):
    """Limit the declaration to validated v2 blocks from this exact source.

    Only the controller's condition collector gets an explicit declaration. Fresh
    worker interpreters import the original collector and original inference code.
    """
    if source_sha256 != FROZEN_SOURCE:
        raise ScoringError("this recovery is restricted to the audited frozen source")
    original_collect = conditions.collect

    def collect_with_declaration(paths):
        manifests = [read_json(path)["run_manifest"] for path in result_files(paths)]
        originals = [m for m in manifests if not m.get("rerun_source")]
        if len(originals) != 1:
            raise ScoringError("recovery requires exactly one original per condition")
        for manifest in manifests:
            if (manifest.get("input_schema_versions") != ["mafin-diagnosis-input/2"]
                    or type(manifest.get("debate_min_rounds")) is not int
                    or manifest["debate_min_rounds"] not in {1, 2}):
                raise ScoringError("legacy metadata difference is outside the audited scope")
            validate_main_manifest(
                manifest, plan, source_sha256=source_sha256,
                original=originals[0] if manifest.get("rerun_source") else None,
            )
        return original_collect(paths, variations=DECLARATION)

    conditions.collect = collect_with_declaration
    try:
        yield
    finally:
        conditions.collect = original_collect


def audit_saved_blocks(root: Path, plan: dict, sha: str) -> dict:
    """Validate all saved chains and SQLite traces before any new inference."""
    evidence = {}
    for block in plan["blocks"]:
        chain = inspect_chain(root, block, plan, sha)
        for path, payload in zip(chain["paths"], chain.get("payloads", []), strict=True):
            audited = trace_audit(root, path, payload)
            seal = path.with_suffix(".seal.json")
            if seal.exists() and read_json(seal)["audit"] != audited:
                raise ScoringError("a sealed result changed before recovery")
            evidence[str(path.relative_to(root))] = audited
    return evidence


def verify_adapter_record(path: Path, preflight: Path) -> dict:
    record = read_json(path)
    if (record.get("status") != "validated"
            or record.get("source_sha256") != FROZEN_SOURCE
            or record.get("declarations") != DECLARATION
            or record.get("adapter_sha256") != digest(Path(__file__))
            or record.get("preflight_sha256") != digest(preflight)):
        raise ScoringError("recovery record does not identify this adapter and preflight")
    for artifact in record["validation"]:
        if digest(Path(artifact["path"])) != artifact["sha256"]:
            raise ScoringError("recovery validation evidence changed")
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()
    if args.score_only and not args.report:
        parser.error("--score-only requires --report")
    root = Path.cwd().resolve()
    if not Path(mafin.__file__).resolve().is_relative_to(root):
        raise SystemExit("Import mafin from the frozen execution checkout.")
    record = verify_adapter_record(args.record, args.preflight)
    record_sha256 = digest(args.record)
    plan, sha = load_main_plan(root), source_snapshot(root)["sha256"]
    receipt = verify_receipt(args.preflight, plan, sha)
    if git_state() != {"git_commit": receipt["git_commit"], "git_dirty": False}:
        raise ScoringError("the frozen inference checkout changed")
    directory = root / "data/results/main-0.2"
    with acquire_lock(directory / "supervisor.lock") as lock, legacy_metadata_adapter(plan, sha):
        if args.check:
            evidence = audit_saved_blocks(root, plan, sha)
            print(json.dumps({"status": "passed", "saved_blocks": len(evidence),
                              "recorded_outcomes": sum(a["outcomes"] for a in evidence.values()),
                              "inference_started": False}))
            return
        if not args.score_only:
            if not os.environ.get("OLLAMA_API_KEY"):
                raise SystemExit("Export OLLAMA_API_KEY; do not put it in artifacts.")
            if (directory / "STOP").exists():
                raise ScoringError("owner STOP is present; explicit resume is required")
            if args.report and args.report.exists():
                raise ScoringError("report path already exists")
            evidence = audit_saved_blocks(root, plan, sha)
            for name, expected in record["saved_blocks"].items():
                if evidence.get(name) != expected:
                    raise ScoringError("recovery evidence changed after review")
            # Pin the inert field for subsequent manifests. Inference parameters
            # remain set by the unchanged frozen worker launcher.
            os.environ["DEBATE_MIN_ROUNDS"] = "1"
            supervisor = Supervisor(root, plan, args.preflight.resolve(), lock)
            supervisor.cooldown_until = max(
                supervisor.cooldown_until,
                datetime.fromisoformat(record["owner_reported_reset_not_before"]).timestamp(),
            )
            supervisor.event("operational_recovery", record_path=str(args.record.resolve()),
                             record_sha256=digest(args.record), declarations=DECLARATION)
            supervisor.run()
            if supervisor.failure:
                raise SystemExit("Execution stopped for review; see status.json.")
            if not (directory / "completion.json").exists():
                return
        if args.report:
            if digest(args.record) != record_sha256:
                raise ScoringError("recovery record changed during execution")
            verify_adapter_record(args.record, args.preflight)
            report = final_report(root)
            report["operational_recovery"] = {
                "record_path": str(args.record.resolve()),
                "record_sha256": digest(args.record), "declarations": DECLARATION,
            }
            args.report.parent.mkdir(parents=True, exist_ok=True)
            with args.report.open("x") as stream:
                json.dump(report, stream, indent=2)
                stream.write("\n")
            print(f"Final analysis completed: {args.report}", flush=True)


if __name__ == "__main__":
    main()
