"""Check the complete frozen M12 matrix in a clean checkout; never invoke an LLM.

Run with uv in the isolated research checkout. It executes offline tests and Ruff,
checks every real run_baselines dry manifest, and writes an immutable receipt.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import mafin
from mafin.analysis.inference import INFERENCE_VERSION
from mafin.research.main_plan import (
    FROZEN_PLAN_SHA256,
    block_arguments,
    block_environment,
    digest,
    load_main_plan,
    validate_main_manifest,
)
from mafin.tracing.manifest import git_state
from mafin.tracing.provenance import source_snapshot, write_source_archive

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="New directory for plans, validation logs and the source archive")
    args = parser.parse_args()
    if Path.cwd().resolve() != ROOT or not Path(mafin.__file__).resolve().is_relative_to(ROOT):
        raise SystemExit("Run from the isolated checkout, importing its src/mafin package.")
    git = git_state()
    if git["git_dirty"] is not False or not git["git_commit"]:
        raise SystemExit("Preflight requires a clean checkout; preserve the owner's working tree.")
    plan, snapshot = load_main_plan(ROOT), source_snapshot(ROOT)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    checks = []
    for name, command in (("tests", ["uv", "run", "--no-sync", "pytest"]),
                          ("ruff", ["uv", "run", "--no-sync", "ruff", "check", "."]),
                          ("whitespace", ["git", "diff", "--check"])):
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
        log = output / f"{name}.txt"
        log.write_text(result.stdout + result.stderr)
        if result.returncode:
            raise SystemExit(f"{name} failed; see {log}")
        checks.append({"name": name, "command": command, "log": str(log), "sha256": digest(log)})
        print(f"Passed {name}", flush=True)
    plans = output / "plans"
    plans.mkdir()
    manifests = {}
    for block in plan["blocks"]:
        result = subprocess.run(
            [sys.executable, *block_arguments(block, plan, dry_run=True)],
            cwd=ROOT, env=block_environment(block, plan, env),
            capture_output=True, text=True, timeout=60,
        )
        log = plans / f"{block['id']}.stderr.txt"
        log.write_text(result.stderr)
        path = plans / f"{block['id']}.json"
        # Preserve rejected manifests too: the discrepancy is part of the audit.
        path.write_text(result.stdout)
        if result.returncode:
            raise SystemExit(f"Dry run failed: {block['id']}; see {log}")
        payload = json.loads(result.stdout)
        if payload.get("dry_run") is not True:
            raise SystemExit("Expected a dry-run manifest")
        validate_main_manifest(payload["plan"], plan, source_sha256=snapshot["sha256"])
        manifests[block["id"]] = {"path": str(path), "sha256": digest(path)}
        print(f"Verified {block['id']}: {block['planned_items']} scheduled outcomes", flush=True)
    if git_state() != git or source_snapshot(ROOT) != snapshot:
        raise SystemExit("Source changed during preflight; no passing receipt will be written")
    archive = output / "source.zip"
    write_source_archive(archive, snapshot, ROOT)
    record = {
        "version": "mafin-main-preflight/1", "recorded_at": datetime.now(UTC).isoformat(),
        "status": "passed", "source_root": str(ROOT), **git, "source_snapshot": snapshot,
        "source_archive": {"path": str(archive), "sha256": digest(archive)},
        "plan_sha256": FROZEN_PLAN_SHA256, "secondary_analysis_version": INFERENCE_VERSION,
        "checks": checks, "manifests": manifests, "planned_items": plan["planned_items"],
        "final_inference_started": False, "final_model_outputs_scored": False,
        "credential_values_recorded": False,
    }
    path = output / "receipt.json"
    path.write_text(json.dumps(record, indent=2) + "\n")
    print(f"Preflight passed; receipt: {path}")


if __name__ == "__main__":
    main()
