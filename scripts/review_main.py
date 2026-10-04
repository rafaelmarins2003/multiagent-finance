"""Export descriptive M12 diagnostics without invoking models.

Run from the frozen checkout with its src on PYTHONPATH. This supplements the
original report; it does not change endpoints, rules, records or hypotheses.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import statistics
from collections import Counter
from pathlib import Path

from mafin.analysis.conditions import collect_conditions
from mafin.analysis.scoring import score_run, summarize
from mafin.research.main_plan import digest, load_main_plan
from mafin.research.main_results import load_final_reference
from mafin.tracing.provenance import source_snapshot


def verified_reports(original: Path, replay: Path, completion: Path) -> dict:
    if original.read_bytes() != replay.read_bytes():
        raise ValueError("Original and frozen-source replay must match byte for byte")
    report = json.loads(original.read_text())
    if report["completion_audit_sha256"] != digest(completion):
        raise ValueError("Report refers to a different completion audit")
    return report


def example(packet, reference_check: dict, record: dict, check) -> dict:
    output = record.get("output") or {}
    answer = next((c for c in output.get("checks", [])
                   if c["check_id"] == check.check_id), None)
    linked = set((answer or {}).get("observation_ids", []))
    return {
        "reference": reference_check,
        "answer": answer,
        "asserted_observations": [o for o in output.get("observations", [])
                                  if o["observation_id"] in linked],
        "scope": packet.scope.model_dump(mode="json"),
        "planned_check": next(c.model_dump(mode="json") for c in packet.assessment_plan
                              if c.check_id == check.check_id),
        "evidence": [e.model_dump(mode="json") for e in packet.evidence],
    }


def diagnostics(items: dict, reference, report: dict) -> dict:
    conditions, examples = {}, []
    for name, group in sorted(items.items()):
        scores, identities, failures = [], [], []
        selected = Counter()
        observed_tokens = missing_attempts = corrected = 0
        error_kinds = Counter()
        observation_mismatches = Counter()
        for planned, row in sorted(group.values(), key=lambda pair: (
            pair[0]["case_id"], pair[0]["repetition_index"],
        )):
            case, repetition = planned["case_id"], planned["repetition_index"]
            score = score_run(row, reference, case, name, repetition)
            scores.append(score)
            diagnosis = (row or {}).get("diagnosis") or {}
            record = diagnosis.get("output") or {}
            corrected += bool((diagnosis.get("verification") or {}).get("corrected_record"))
            identity = {"case_id": case, "portfolio_id": score.portfolio_id,
                        "repetition": repetition, "plan_item_id": planned["plan_item_id"],
                        "run_id": (row or {}).get("run_id"), "outcome": score.outcome}
            identities.append({**identity, "exact": score.exact, "gates": score.gates,
                               "exact_without_citations": score.exact_without_citations})
            if score.outcome != "ok":
                failures.append({**identity, "error": (row or {}).get("error")})
            for execution in (row or {}).get("_execution_history", [row] if row else []):
                tokens = (execution.get("operational") or {}).get("tokens", {})
                output = tokens.get("output_tokens", {})
                observed_tokens += output.get("observed", 0)
                missing_attempts += output.get("missing_attempts", 0)
                for attempt in execution.get("attempts", []):
                    if attempt["status"] != "ok":
                        error_kinds[attempt.get("error_kind") or "unspecified"] += 1
            for check in score.checks:
                if check.status is None:
                    continue
                categories = {
                    "incomplete_support": not check.support,
                    "observation_error": not check.observation_match,
                    "unnecessary_abstention": check.unnecessary_abstention,
                    "unwarranted_decision": check.unwarranted_decision,
                    "missed_violation_answered": check.missed_violation,
                    "unknown_citation": bool(check.unknown_refs),
                    "gap_reason_error": check.state_ok and not check.gaps_ok,
                }
                if categories["observation_error"]:
                    plan = next(p for p in reference.packets[case].assessment_plan
                                if p.check_id == check.check_id)
                    observation_mismatches[str(plan.metric)] += 1
                for category, present in categories.items():
                    if present and selected[category] < 2:
                        examples.append({"condition": name, "category": category,
                                         **identity, "check_id": check.check_id,
                                         **example(reference.packets[case],
                                                   reference.check(case, check.check_id),
                                                   record, check)})
                        selected[category] += 1
        if summarize(scores) != report["conditions"][name]["summary"]:
            raise ValueError(f"{name}: recomputed scores differ from the frozen report")
        seconds = sorted(s.seconds for s in scores if s.seconds is not None)
        missing = [s for s in scores if s.outcome != "ok"]
        answered = [c for s in scores for c in s.checks if c.status is not None]
        conditions[name] = {
            "items": identities, "failures_and_not_run": failures,
            "observed_output_tokens_lower_bound": observed_tokens,
            "output_tokens_missing_attempts": missing_attempts,
            "failed_attempts_by_kind": dict(error_kinds),
            "corrected_records_available": corrected,
            "observation_errors_by_metric": dict(observation_mismatches),
            "reference_violations": sum(
                c.reference_status == "violated" for s in scores for c in s.checks),
            "reference_nonviolations": sum(
                c.reference_status != "violated" for s in scores for c in s.checks),
            "missed_violations_answered": sum(c.missed_violation for c in answered),
            "missed_violations_execution_omission": sum(
                c.missed_violation for s in missing for c in s.checks),
            "missed_violations_other_missing_check": sum(
                c.missed_violation for s in scores if s.outcome == "ok"
                for c in s.checks if c.status is None),
            "seconds_mean": statistics.mean(seconds) if seconds else None,
            "seconds_p95_nearest_rank": seconds[math.ceil(.95 * len(seconds)) - 1]
            if seconds else None,
            "seconds_items_measured": len(seconds),
            "exact_rate_conditional_on_operational_success": (
                sum(s.exact for s in scores) / sum(s.outcome == "ok" for s in scores)),
        }
    return {"version": "mafin-main-review/1", "conditions": conditions, "examples": examples,
            "example_selection": "first two per condition/category by case ID then repetition",
            "status": "post-analysis descriptive diagnostics; no new hypothesis tests",
            "latency_policy": "sum linked executions, exclude interblock waits; nearest-rank P95"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--replay", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Use a new output path; existing reviews are preserved")
    root = Path.cwd()
    report = verified_reports(args.original, args.replay,
                              root / "data/results/main-0.2/completion.json")
    record_path = Path(report["operational_recovery"]["record_path"])
    if digest(record_path) != report["operational_recovery"]["record_sha256"]:
        raise ValueError("Archived recovery record changed")
    record = json.loads(record_path.read_text())
    adapter_path = Path(record["adapter_path"])
    if digest(adapter_path) != record["adapter_sha256"]:
        raise ValueError("Archived recovery adapter changed")
    spec = importlib.util.spec_from_file_location("audited_recovery", adapter_path)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    plan, source = load_main_plan(root), source_snapshot(root)["sha256"]
    with adapter.legacy_metadata_adapter(plan, source):
        reference, audit = load_final_reference(root)
        paths = [root / p for c in audit["conditions"].values() for p in c["result_files"]]
        items, _ = collect_conditions(paths)
        result = diagnostics(items, reference, report)
    result["provenance"] = {
        "original_report_sha256": digest(args.original),
        "replay_report_sha256": digest(args.replay),
        "completion_sha256": report["completion_audit_sha256"],
        "source_sha256": source, "review_script_sha256": digest(Path(__file__)),
        "final_labels_sha256": report["final_label_sha256"],
        "inference_started": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(f"Audited descriptive review saved: {args.output}")


if __name__ == "__main__":
    main()
