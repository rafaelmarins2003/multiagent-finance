"""Compare execution manifests field by field.

Versioned manifests classify every field as comparability-breaking or benign; model
routes and role settings are compared per arm, and an unlisted difference breaks
comparability. Legacy plans lack most fields and are reported as incomplete, never
as equivalent. A passing result covers the recorded configuration only; it does
not establish that the experiment design isolates a causal factor. Exit 4 indicates
a breaking difference or incomplete configuration.

    uv run python scripts/compare_runs.py data/results/a.json data/results/b.json
    uv run python scripts/compare_runs.py --trace-db data/traces/run.sqlite3
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from mafin.tracing import compare_manifests


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="*", type=Path, help="Result JSON files to compare.")
    parser.add_argument(
        "--trace-db",
        type=Path,
        action="append",
        default=[],
        help="Trace database whose stored manifests should be compared.",
    )
    return parser.parse_args()


def manifests_from_results(paths: list[Path]) -> dict[str, dict[str, Any]]:
    manifests: dict[str, dict[str, Any]] = {}
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        manifest = payload.get("run_manifest")
        if manifest is None:
            # Execuções anteriores ao manifesto guardavam só o plano; comparar o
            # que existe é melhor do que fingir que não há diferença.
            manifest = {**(payload.get("plan") or {}), "pre_manifest": True}
        manifests[path.name] = manifest
    return manifests


def manifests_from_traces(paths: list[Path]) -> dict[str, dict[str, Any]]:
    manifests: dict[str, dict[str, Any]] = {}
    for path in paths:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            rows = connection.execute(
                "select manifest_id, manifest_json from run_manifests"
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []
        finally:
            connection.close()
        for manifest_id, manifest_json in rows:
            manifests[f"{path.name}:{manifest_id}"] = json.loads(manifest_json)
    return manifests


def main() -> None:
    args = parse_args()
    manifests = {
        **manifests_from_results(args.results),
        **manifests_from_traces(args.trace_db),
    }
    if len(manifests) < 2:
        print("Nothing to compare: fewer than two manifests found.", file=sys.stderr)
        raise SystemExit(1)

    report = compare_manifests(manifests)
    print(f"Comparing {len(manifests)} runs: {', '.join(manifests)}\n")

    missing = {name: fields for name, fields in report["missing_comparability_fields"].items()
               if fields}
    if missing:
        print("Incomplete configuration (missing fields are unknown, not equal):")
        for name, fields in missing.items():
            print(f"  {name}: {', '.join(fields)}")
        print()

    if report["benign_differences"]:
        print("Other differences (not enforced by this check; review their impact):")
        for field, values in report["benign_differences"].items():
            print(f"  {field}: {values}")
        print()

    if report["comparable"]:
        print("RECORDED CONFIGURATIONS MATCH for every controlled field.")
        return

    print("NOT COMPARABLE. These fields differ and change what is measured:")
    for field, values in report["comparability_breaking"].items():
        print(f"  {field}:")
        for run_id, value in values.items():
            print(f"      {run_id}: {value}")
    print(
        "\nPooling these runs into one statistic mixes the effect under study with the "
        "effect of the execution configuration."
    )
    raise SystemExit(4)


if __name__ == "__main__":
    main()
