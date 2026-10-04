"""Recompute the sealed study, review and paper tables in an offline directory."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
import sys
from pathlib import Path

from .integrity import ArtifactError, Inventory, digest, json_bytes, read_json, same_bytes


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def deny_network(event: str, args) -> None:
    if event in {"socket.connect", "socket.connect_ex", "socket.getaddrinfo", "socket.bind"}:
        raise ArtifactError("Network use is forbidden during offline reproduction")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    root, output = args.artifact.resolve(), args.output.resolve()
    if output.exists():
        raise SystemExit("Use a new output directory; previous reproductions are preserved")
    inventory = Inventory(root)
    if output.is_relative_to(root / "study"):
        raise SystemExit("Output must not be inside the frozen study")
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    sys.addaudithook(deny_network)
    print("Verifying packaged files and historical path mappings...", flush=True)
    inventory.verify()
    sys.path.insert(0, str(root / "study/src"))
    from mafin.analysis.conditions import collect_conditions
    from mafin.analysis.main import matrix_report
    from mafin.research import main_results
    from mafin.research.main_plan import load_main_plan
    from mafin.tracing.provenance import runtime_versions

    from .audit import FROZEN_SOURCE, REPORT_SHA, portable_completion

    study = root / "study"
    os.chdir(study)
    original_path = inventory.file("study/data/results/main-0.2/final-analysis.json")
    if digest(original_path) != REPORT_SHA:
        raise ArtifactError("This release requires the original reviewed report")
    original = read_json(original_path)
    recovery = original["operational_recovery"]
    record_path = inventory.historical(recovery["record_path"])
    record = read_json(record_path)
    adapter_path = inventory.historical(record["adapter_path"])
    if (
        digest(record_path) != recovery["record_sha256"]
        or digest(adapter_path) != record["adapter_sha256"]
        or record["status"] != "validated"
        or record["source_sha256"] != FROZEN_SOURCE
    ):
        raise ArtifactError("Archived recovery provenance differs")
    adapter = load_module("archived_recovery", adapter_path)
    if (
        record["declarations"] != adapter.DECLARATION
        or recovery["declarations"] != adapter.DECLARATION
    ):
        raise ArtifactError("The archived operational declaration differs")
    for entry in record["validation"]:
        if digest(inventory.historical(entry["path"])) != entry["sha256"]:
            raise ArtifactError("Archived recovery validation differs")
    completion = read_json(inventory.file("study/data/results/main-0.2/completion.json"))
    if record["preflight_sha256"] != completion["preflight_sha256"]:
        raise ArtifactError("Recovery and completion name different preflight receipts")
    plan = load_main_plan(study)
    print("Auditing all schedules, resume chains, SQLite attempts and seals...", flush=True)
    with adapter.legacy_metadata_adapter(plan, FROZEN_SOURCE), portable_completion(inventory):
        reference, audit = main_results.load_final_reference(study)
        if args.verify_only:
            output.mkdir(parents=True)
            (output / "verified.json").write_bytes(
                json_bytes(
                    {
                        "status": "verified",
                        "planned_items": audit["planned_items"],
                        "inference_started": False,
                    }
                )
            )
            print("Complete artifact audit passed; no scoring or inference requested.", flush=True)
            return
        paths = [study / p for c in audit["conditions"].values() for p in c["result_files"]]
        items, _ = collect_conditions(paths)
        print(
            "Recomputing the primary effect, intervals and all twelve secondary tests...",
            flush=True,
        )
        report = matrix_report(items, reference)
        report["completion_audit_sha256"] = digest(
            inventory.file("study/data/results/main-0.2/completion.json")
        )
        report["final_label_sha256"] = main_results.FINAL_LABEL_SHA256
        report["operational_recovery"] = recovery  # Historical provenance, not a live file address.
        report_bytes = json_bytes(report)
        same_bytes(report_bytes, original_path, "final report")
        print(
            "Final report matches. Recomputing descriptive review and manuscript assets...",
            flush=True,
        )
        review_script = inventory.file("reproduction/review_main.py")
        review = load_module("archived_review", review_script)
        diagnostics = review.diagnostics(items, reference, report)
        diagnostics["provenance"] = {
            "original_report_sha256": digest(original_path),
            "replay_report_sha256": digest(original_path),
            "completion_sha256": report["completion_audit_sha256"],
            "source_sha256": FROZEN_SOURCE,
            "review_script_sha256": digest(review_script),
            "final_labels_sha256": report["final_label_sha256"],
            "inference_started": False,
        }
        diagnostics_bytes = json_bytes(diagnostics)
        same_bytes(diagnostics_bytes, inventory.file("expected/diagnostics.json"), "diagnostics")
        generator_path = inventory.file("reproduction/generate_main_assets.py")
        generator = load_module("archived_asset_generator", generator_path)
        assets = generator.generate(report, diagnostics)
        for name, value in assets.items():
            same_bytes(value.encode(), inventory.file(f"expected/generated/{name}"), name)
        generated_provenance = {
            "report_sha256": digest(original_path),
            "diagnostics_sha256": hashlib.sha256(diagnostics_bytes).hexdigest(),
            "generator_sha256": digest(generator_path),
            "files": {
                name: hashlib.sha256(value.encode()).hexdigest() for name, value in assets.items()
            },
        }
        provenance_bytes = json_bytes(generated_provenance)
        same_bytes(
            provenance_bytes,
            inventory.file("expected/generated/provenance.json"),
            "generated provenance",
        )
    output.mkdir(parents=True)
    (output / "final-analysis.json").write_bytes(report_bytes)
    (output / "diagnostics.json").write_bytes(diagnostics_bytes)
    for name, value in assets.items():
        (output / name).write_text(value)
    (output / "provenance.json").write_bytes(provenance_bytes)
    receipt = {
        "version": "mafin-portable-reproduction/1",
        "status": "passed",
        "artifact_manifest_sha256": digest(root / "artifact.json"),
        "runtime": runtime_versions(),
        "inference_started": False,
        "network_blocked": True,
        "planned_items": audit["planned_items"],
        "sealed_files": len(audit["files"]),
        "conditions": len(report["conditions"]),
        "secondary_tests": 12,
        "matches": ["final-analysis.json", "diagnostics.json", *assets, "provenance.json"],
        "files": {p.name: digest(p) for p in sorted(output.iterdir())},
        "historical_paths_opened": False,
    }
    (output / "reproduction.json").write_bytes(json_bytes(receipt))
    print(f"PASS: all report, diagnostic and table bytes reproduced in {output}", flush=True)
