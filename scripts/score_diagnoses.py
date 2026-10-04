"""Score v2 diagnosis runs against the benchmark reference (M08).

Reports, per arm (`baseline@presentation`): the reference-exact endpoint and each of
its gates, the same endpoint without the citation gate (prespecified sensitivity),
check-level components with the 4x4 state confusion matrix, counterfactual
transitions and invariances, and operational failures. With two arms it also reports
the paired difference with a cluster bootstrap over portfolios.

Denominators are planned plan items: a failed or unexecuted run scores zero and is
also reported on its own. Runs of one arm must share an execution envelope; blocks
that differ in a comparability-breaking field are refused, because pooling them
would mix the measured effect with the configuration. Declare an intended variation
with `--declare FIELD=REASON` (for example a robustness model) to pool it knowingly.

The convention family ([model review](../docs/research/model-review.md)) is reported
separately and as a sensitivity analysis: those checks rest on a rubric convention an
arm may defensibly read otherwise.

Usage:
    uv run python scripts/score_diagnoses.py RESULTS... [--release 0.2]
        [--split development|pilot] [--contrast ARM ARM] [--json report.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from mafin.analysis.blocks import collect, declared_variations
from mafin.analysis.scoring import (
    GATES,
    ScoringError,
    convention_family,
    counterfactual_scores,
    drop_checks,
    load_reference,
    paired_difference,
    score_run,
    summarize,
)
from mafin.benchmark.release import RELEASES


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", nargs="+", type=Path,
                        help="run_baselines.py result files, or directories holding them")
    parser.add_argument("--release", choices=sorted(RELEASES), default="0.2")
    parser.add_argument("--split", choices=("development", "pilot"), default="development",
                        help="The final split is scored only by the frozen M11/M12 protocol.")
    parser.add_argument("--record", choices=("output", "corrected"), default="output",
                        help="Score the raw model record or the M06 corrected record.")
    parser.add_argument("--contrast", nargs=2, metavar="ARM", action="append", default=[],
                        help="Paired difference between two arms; repeatable.")
    parser.add_argument("--declare", action="append", default=[], metavar="FIELD=REASON",
                        help="Pool runs differing in FIELD, recording why.")
    parser.add_argument("--resamples", type=int, default=10_000)
    parser.add_argument("--bootstrap-seed", type=int, default=20260915)
    parser.add_argument("--json", type=Path, help="Also write the full report as JSON")
    return parser.parse_args()


def fmt_rate(value: float | None) -> str:
    return "—" if value is None else f"{value:.3f}"


def fmt(value: Any) -> str:
    if value is None:
        return "unknown"
    return f"{value:.0f}" if isinstance(value, float) else str(value)


def report_rows(summary: dict[str, Any]) -> list[str]:
    rates, counts = summary["rates"], summary["counts"]
    items = summary["planned_items"]
    operational = summary["operational"]
    return [
        f"| {summary['arm']} | {items} | {operational['completed']} | {operational['failed']} "
        f"| {operational['not_run']} | {counts['exact']}/{items} ({rates['exact']:.3f}) "
        f"| {counts['exact_without_citations']}/{items} "
        f"({rates['exact_without_citations']:.3f}) | "
        + " | ".join(f"{counts[f'gate_{gate}']}" for gate in GATES) + " |"
    ]


def main() -> None:
    args = parse_args()
    variations = declared_variations(args.declare)
    reference = load_reference(RELEASES[args.release].directory, args.split)
    items, manifests = collect(args.results, variations)
    family = convention_family(reference)["conflict_agreed_resolution"]
    ignored = {f"{member['case_id']}/{member['check_id']}" for member in family}

    scores, report = {}, {"release": args.release, "split": args.split, "record": args.record,
                          "arms": {}, "contrasts": [], "convention_family": family}
    for arm, group in sorted(items.items()):
        arm_scores = []
        for planned, row in group.values():
            case_id = planned["case_id"]
            if case_id not in reference.cases:
                raise SystemExit(
                    f"{case_id} is not a {args.split} case of release {args.release}"
                )
            arm_scores.append(score_run(row, reference, case_id, arm,
                                        planned.get("repetition_index"), record_key=args.record))
        scores[arm] = arm_scores
        report["arms"][arm] = {
            "blocks": sorted(manifests[arm]),
            "summary": summarize(arm_scores),
            "without_convention_family": summarize(drop_checks(arm_scores, ignored)),
            "counterfactuals": counterfactual_scores(arm_scores, reference),
        }

    contrasts = args.contrast or ([list(scores)] if len(scores) == 2 else [])
    for left, right in contrasts:
        for metric in ("exact", "exact_without_citations"):
            report["contrasts"].append(paired_difference(
                scores[left], scores[right], metric=metric,
                resamples=args.resamples, seed=args.bootstrap_seed,
            ))

    header = ("| arm | planned | completed | failed | not run | reference-exact | "
              "without citation gate | " + " | ".join(GATES) + " |")
    print(header)
    print("|" + "---|" * (header.count("|") - 1))
    for arm in sorted(report["arms"]):
        print("\n".join(report_rows(report["arms"][arm]["summary"])))

    print("\nCheck-level components (planned checks as denominator):")
    print("| arm | checks | state | state+gaps | support | observations | false violations "
          "| missed violations | unwarranted decisions | unnecessary abstentions |")
    print("|" + "---|" * 10)
    for arm in sorted(report["arms"]):
        summary = report["arms"][arm]["summary"]
        rates, errors = summary["check_rates"], summary["errors"]
        print(f"| {arm} | {summary['planned_checks']} | {rates['check_state']:.3f} "
              f"| {rates['check_gaps']:.3f} | {rates['check_support']:.3f} "
              f"| {rates['check_observations']:.3f} | {errors['false_violations']} "
              f"| {errors['missed_violations']} | {errors['unwarranted_decisions']} "
              f"| {errors['unnecessary_abstentions']} |")

    print("\nBudget spent (all executed items, including failures; unknown stays unknown):")
    print("| arm | items | LLM calls (median) | LLM calls (total) | output tokens (median) "
          "| output tokens (total) | length stops | failed attempts |")
    print("|" + "---|" * 8)
    for arm in sorted(report["arms"]):
        spent = report["arms"][arm]["summary"]["budget"]
        print(f"| {arm} | {spent['items_measured']} | {fmt(spent['llm_calls_median'])} "
              f"| {fmt(spent['llm_calls_total'])} | {fmt(spent['output_tokens_median'])} "
              f"| {fmt(spent['output_tokens_total'])} | {spent['length_stops']} "
              f"| {spent['failed_attempts']} |")

    print("\nCounterfactual transitions (arm's own answers, valid records only):")
    interventions = sorted({
        name for arm in report["arms"]
        for name in report["arms"][arm]["counterfactuals"]["by_intervention"]
    })
    print("| arm | pairs | expected changes | invariances held | "
          + " | ".join(interventions) + " |")
    print("|" + "---|" * (4 + len(interventions)))
    for arm in sorted(report["arms"]):
        counterfactual = report["arms"][arm]["counterfactuals"]
        cells = []
        for name in interventions:
            bucket = counterfactual["by_intervention"].get(name)
            if bucket is None:
                cells.append("—")
                continue
            held = f"{bucket['invariant_ok']}/{bucket['invariant']}" if bucket["invariant"] else "—"
            moved = f"{bucket['changed_ok']}/{bucket['changed']}" if bucket["changed"] else "—"
            cells.append(f"{moved} / {held}")
        print(f"| {arm} | {counterfactual['pairs']} | "
              f"{counterfactual['changed_as_expected']}/{counterfactual['changed_checks']} | "
              f"{counterfactual['invariance_held']}/{counterfactual['invariant_checks']} | "
              + " | ".join(cells) + " |")
    print("Per-intervention cells read: expected changes / invariances held.")

    print("\nVerifier as a detector (M06 outcome against the endpoint; no labels are read):")
    print("| arm | records judged | caught | missed | false alarms | detection rate "
          "| flag precision |")
    print("|" + "---|" * 7)
    for arm in sorted(report["arms"]):
        detector = report["arms"][arm]["summary"]["verifier"]
        print(f"| {arm} | {detector['records_judged']} | {detector['caught']} "
              f"| {detector['missed']} | {detector['false_alarm']} "
              f"| {fmt_rate(detector['detection_rate'])} "
              f"| {fmt_rate(detector['flag_precision'])} |")

    if report["contrasts"]:
        print("\nPaired differences (cluster bootstrap over portfolios):")
        print("| left - right | metric | cases | portfolios | difference | 95% CI |")
        print("|---|---|---|---|---|---|")
        for contrast in report["contrasts"]:
            print(f"| {contrast['left']} - {contrast['right']} | {contrast['metric']} "
                  f"| {contrast['cases']} | {contrast['portfolios']} "
                  f"| {contrast['difference']:+.3f} "
                  f"| [{contrast['ci_low']:+.3f}, {contrast['ci_high']:+.3f}] |")

    print(f"\nConvention family: {len(family)} checks in this split rest on the "
          "unresolved-conflict convention; the JSON report repeats every arm without them "
          "(`without_convention_family`).", file=sys.stderr)
    for arm in sorted(report["arms"]):
        operational = report["arms"][arm]["summary"]["operational"]
        if operational["failed"] or operational["not_run"]:
            print(f"{arm}: {operational['failed']} failed and {operational['not_run']} unexecuted "
                  "plan items score zero; they are not model abstention.", file=sys.stderr)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except ScoringError as error:
        raise SystemExit(f"SCORING FAILED: {error}") from error
