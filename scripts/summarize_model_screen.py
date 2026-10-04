"""Summarize a model screen on benchmark development cases (OD-03).

A screen chooses which hosted models enter M09-M11. It is not the M08 evaluation:
metrics here are descriptive, unpaired across blocks and without uncertainty.
Labels are joined by input digest; only development labels are accepted.

Every rate uses planned plan items (or their planned checks) as the denominator,
so a failed or unexecuted run counts against the model instead of disappearing.
Rerun blocks (`--rerun-failed`) may be passed with their originals; the latest run
of each plan item is its outcome.

- `valid`: the record passes v2 structural validation.
- `status` / `status+gaps`: planned checks whose status (and gap reasons) equal the label.
- `support`: planned checks whose evidence references contain a label support set.
- `exact`: cases where every check matches status and gap reasons.
- `exact+cite`: `exact` and every check also has support.
- `m06`: M06 verification outcome `passed` (also compares observation bounds).
- `length_stops`: attempts the provider ended at the output cap.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from mafin.benchmark.release import RELEASES


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", nargs="+", type=Path,
                        help="run_baselines.py result files, or directories holding them")
    parser.add_argument("--release", choices=sorted(RELEASES), default="0.2")
    parser.add_argument("--json", type=Path, help="Also write the summary as JSON")
    return parser.parse_args()


def load_labels(release: str) -> dict[str, dict[str, Any]]:
    path = RELEASES[release].directory / "labels-development.json"
    return {case["case_id"]: case for case in json.loads(path.read_text())["cases"]}


def plan_outcomes(payload: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any] | None]]:
    """Each scheduled plan item with its outcome run (last of its rerun chain), or None."""
    rows = {row.get("plan_item_id") or row["run_id"]: row for row in payload["results"]}
    items = {}
    for item in payload["run_manifest"]["execution_schedule"]:
        key = item.get("plan_item_id") or item["run_id"]
        items[key] = (item, rows.get(key))
    return list(items.values())


def score_run(row: dict[str, Any] | None, label: dict[str, Any]) -> dict[str, Any]:
    """Scores against the label; a missing or failed run scores zero on every check."""
    expected = {check["check_id"]: check for check in label["checks"]}
    diagnosis = (row or {}).get("diagnosis") or {}
    record = diagnosis.get("output") or {}
    checks = {c["check_id"]: c for c in record.get("output", {}).get("checks", [])}
    status = gaps = support = 0
    for check_id, reference in expected.items():
        answer = checks.get(check_id)
        if answer is None:
            continue
        same_status = answer["status"] == reference["status"]
        same_gaps = {g["reason"] for g in answer["gaps"]} == {
            g["reason"] for g in reference["gaps"]
        }
        cited = set(answer["evidence_refs"])
        status += same_status
        gaps += same_status and same_gaps
        support += any(set(group) <= cited for group in reference["support_sets"])
    total = len(expected)
    return {
        "checks": total,
        "status": status,
        "status_gaps": gaps,
        "support": support,
        "valid": record.get("validity") == "valid",
        "exact": gaps == total,
        "exact_cite": gaps == total and support == total,
        "m06": (diagnosis.get("verification") or {}).get("outcome") == "passed",
    }


def result_files(paths: list[Path]) -> list[Path]:
    """Expand directories to the result files in them, skipping inputs and other JSON."""
    files = []
    for path in paths:
        if not path.is_dir():
            files.append(path)
            continue
        files += [candidate for candidate in sorted(path.glob("*.json"))
                  if not candidate.name.endswith(".inputs.json")]
    return files


def summarize(paths: list[Path], labels: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    payloads = []
    for path in result_files(paths):
        payload = json.loads(path.read_text())
        if not isinstance(payload, dict) or "run_manifest" not in payload:
            raise SystemExit(f"{path}: not a run_baselines.py results file")
        if payload["run_manifest"].get("baselines") != ["b1"]:
            raise SystemExit(f"{path}: a screen block runs B1 only")
        payloads.append((payload["run_manifest"].get("started_at") or "", path, payload))

    # A rerun block repeats plan items of an earlier block; the latest run is the outcome.
    outcomes: dict[tuple[str, str, str], dict[str, tuple]] = defaultdict(dict)
    blocks: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    for _, path, payload in sorted(payloads, key=lambda entry: entry[0]):
        manifest = payload["run_manifest"]
        key = (manifest["single_model"], manifest.get("presentation") or "-",
               str(manifest.get("ollama_reasoning")))
        blocks[key].append(f"{path.name}:{manifest.get('block_status')}")
        rows = {row.get("plan_item_id") or row["run_id"]: row for row in payload["results"]}
        for item in manifest["execution_schedule"]:
            plan_item = item.get("plan_item_id") or item["run_id"]
            outcomes[key][plan_item] = (path, item, rows.get(plan_item))

    groups: dict[tuple[str, str, str], dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for key, items in outcomes.items():
        group = groups[key]
        group["blocks"] = blocks[key]
        for path, item, row in items.values():
            label = labels.get(item["case_id"])
            if label is None or (row and row.get("input_sha256") != label["input_sha256"]):
                raise SystemExit(f"{path}: {item['case_id']} is not a development case")
            ok = row is not None and row["status"] == "ok"
            group["scores"].append(score_run(row if ok else None, label))
            group["outcomes"].append("ok" if ok else "not_run" if row is None else "error")
            operational = (row or {}).get("operational") or {}
            group["attempts"].append(operational.get("attempts", 0))
            group["failed_attempts"].append(operational.get("failed_attempts", 0))
            group["length_stops"].append(sum(
                (attempt.get("response_metadata") or {}).get("done_reason") == "length"
                for attempt in (row or {}).get("attempts", [])
            ))
            if ok:
                output_tokens = (operational.get("tokens") or {}).get("output_tokens", {})
                if output_tokens.get("total") is not None:
                    group["output_tokens"].append(output_tokens["total"])
                group["seconds"].append(row["end_to_end_seconds"])

    rows = []
    for (model, presentation, reasoning), group in sorted(groups.items()):
        scores, items = group["scores"], len(group["scores"])
        checks = sum(score["checks"] for score in scores)
        totals = {key: sum(score[key] for score in scores) for key in
                  ("valid", "m06", "exact", "exact_cite", "status", "status_gaps", "support")}
        seconds = sorted(group["seconds"])
        rows.append({
            "model": model,
            "presentation": presentation,
            "reasoning": reasoning,
            "planned_items": items,
            "not_run": group["outcomes"].count("not_run"),
            "errors": group["outcomes"].count("error"),
            "attempts": sum(group["attempts"]),
            "failed_attempts": sum(group["failed_attempts"]),
            "length_stops": sum(group["length_stops"]),
            "valid": totals["valid"] / items,
            "m06_passed": totals["m06"] / items,
            "exact": totals["exact"] / items,
            "exact_cite": totals["exact_cite"] / items,
            "check_status": totals["status"] / checks,
            "check_status_gaps": totals["status_gaps"] / checks,
            "check_support": totals["support"] / checks,
            "output_tokens_median": statistics.median(group["output_tokens"])
            if group["output_tokens"] else None,
            "seconds_median": statistics.median(seconds) if seconds else None,
            "seconds_max": seconds[-1] if seconds else None,
            "blocks": group["blocks"],
        })
    return rows


def fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def main() -> None:
    args = parse_args()
    rows = summarize(args.results, load_labels(args.release))
    columns = ["model", "presentation", "reasoning", "planned_items", "not_run", "errors",
               "attempts", "failed_attempts", "length_stops", "valid", "m06_passed", "exact",
               "exact_cite", "check_status", "check_status_gaps", "check_support",
               "output_tokens_median", "seconds_median", "seconds_max"]
    print("| " + " | ".join(columns) + " |")
    print("|" + "---|" * len(columns))
    for row in rows:
        print("| " + " | ".join(fmt(row[c]) for c in columns) + " |")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n")
    if any(row["not_run"] for row in rows):
        print("Some plan items have not run: resume those blocks before comparing. "
              "Errors are model or provider failures and count as not exact.", file=sys.stderr)


if __name__ == "__main__":
    main()
