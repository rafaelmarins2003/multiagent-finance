"""Size the main experiment from pilot evidence (M11).

It answers the four questions the [analysis plan](../docs/research/analysis-plan.md)
leaves to the pilot, and nothing else:

1. **How precise is the study?** Each arm's endpoint with a cluster bootstrap over
   portfolios, and the between-portfolio spread of the paired difference. From that
   spread it projects the half-width a run of `n` portfolios would have, and the `n`
   a declared margin would need. The projection is a planning figure: the pilot's own
   spread is uncertain, so a conservative variant uses the upper bound of a bootstrap
   interval for it and both are printed.
2. **How many repetitions?** How often repetitions of the same case disagree on the
   endpoint within an arm. Repetitions measure within-arm variability; they never
   count as additional independent portfolios.
3. **How much does the matrix cost?** Generated tokens, calls and wall clock actually
   spent per plan item, extrapolated to a candidate matrix at the OD-03 parallelism.
4. **Is the task discriminating?** The headroom left above the strong single agent.
   A near-ceiling baseline is a finding about the benchmark, not a reason to change
   the endpoint after seeing it; the decision rule lives in the frozen protocol.

It reads pilot or development blocks only. It never touches the final split, makes no
claim about an arm, and is not the M08 report: run `score_diagnoses.py` for that.

Usage:
    uv run python scripts/plan_main_experiment.py RESULTS... [--split pilot]
        [--contrast ARM ARM] [--portfolios 21 26 38] [--margins 0.05 0.10]
        [--main-portfolios 38] [--main-repetitions 3] [--parallel 3] [--json plan.json]
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

from mafin.analysis.blocks import collect, declared_variations
from mafin.analysis.scoring import (
    ScoringError,
    load_reference,
    paired_difference,
    precision_projection,
    rate_interval,
    repetition_stability,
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
    parser.add_argument("--split", choices=("development", "pilot"), default="pilot")
    parser.add_argument("--metric", choices=("exact", "exact_without_citations"), default="exact")
    parser.add_argument("--contrast", nargs=2, metavar="ARM", action="append", default=[],
                        help="Paired difference to size the study for; repeatable.")
    parser.add_argument("--declare", action="append", default=[], metavar="FIELD=REASON")
    parser.add_argument("--portfolios", nargs="+", type=int, default=[21, 26, 38],
                        help="Candidate portfolio counts for the projected half-width.")
    parser.add_argument("--margins", nargs="+", type=float, default=[0.05, 0.10],
                        help="Margins whose required portfolio count is reported.")
    parser.add_argument("--main-portfolios", type=int, default=38,
                        help="Portfolios of the candidate main matrix (final split: 38).")
    parser.add_argument("--main-repetitions", type=int, default=3)
    parser.add_argument("--parallel", type=int, default=3,
                        help="Concurrent blocks the wall-clock projection assumes (OD-03: 3).")
    parser.add_argument("--cases-per-portfolio", type=float, default=None,
                        help="Override the value measured in the pilot blocks.")
    parser.add_argument("--resamples", type=int, default=10_000)
    parser.add_argument("--bootstrap-seed", type=int, default=20260917)
    parser.add_argument("--json", type=Path)
    return parser.parse_args()


def fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def scale(value: float | None, factor: float) -> float | None:
    return None if value is None else value * factor


def cost_projection(
    summary: dict[str, Any], items_per_arm: int, parallel: int,
) -> dict[str, Any]:
    """Per-item medians extrapolated to a candidate matrix.

    Medians, not totals, because the pilot ran fewer items; an unknown median stays
    unknown rather than becoming zero. Wall clock assumes the plan items divide
    evenly over `parallel` concurrent blocks, which is an optimistic bound: it
    ignores provider queueing and the stop-and-resume of a usage limit (OD-03).
    """
    spent = summary["budget"]
    return {
        "items": items_per_arm,
        "output_tokens_median": spent["output_tokens_median"],
        "llm_calls_median": spent["llm_calls_median"],
        "seconds_median": spent["seconds_median"],
        "projected_output_tokens": scale(spent["output_tokens_median"], items_per_arm),
        "projected_llm_calls": scale(spent["llm_calls_median"], items_per_arm),
        "projected_hours": scale(spent["seconds_median"], items_per_arm / (parallel * 3600)),
    }


def main() -> None:
    args = parse_args()
    reference = load_reference(RELEASES[args.release].directory, args.split)
    items, manifests = collect(args.results, declared_variations(args.declare))

    scores: dict[str, list] = {}
    for arm, group in sorted(items.items()):
        arm_scores = []
        for planned, row in group.values():
            case_id = planned["case_id"]
            if case_id not in reference.cases:
                raise ScoringError(
                    f"{case_id} is not a {args.split} case of release {args.release}"
                )
            arm_scores.append(score_run(row, reference, case_id, arm,
                                        planned.get("repetition_index")))
        scores[arm] = arm_scores

    measured = [
        len({score.case_id for score in arm_scores})
        / len({score.portfolio_id for score in arm_scores})
        for arm_scores in scores.values()
    ]
    per_portfolio = args.cases_per_portfolio or statistics.median(measured)
    main_cases = round(args.main_portfolios * per_portfolio)
    items_per_arm = main_cases * args.main_repetitions

    report = {
        "release": args.release, "split": args.split, "metric": args.metric,
        "blocks": {arm: sorted(manifests[arm]) for arm in sorted(manifests)},
        "candidate_matrix": {
            "portfolios": args.main_portfolios, "cases_per_portfolio": per_portfolio,
            "cases": main_cases, "repetitions": args.main_repetitions,
            "plan_items_per_arm": items_per_arm, "parallel": args.parallel,
        },
        "arms": {}, "contrasts": [],
    }

    print(f"Pilot evidence: release {args.release}, {args.split} split, metric "
          f"{args.metric}.\n")
    print("Precision of each arm (cluster bootstrap over portfolios):")
    print("| arm | planned | completed | rate | 95% CI | half-width | headroom |")
    print("|" + "---|" * 7)
    for arm, arm_scores in scores.items():
        summary = summarize(arm_scores)
        interval = rate_interval(arm_scores, metric=args.metric, resamples=args.resamples,
                                 seed=args.bootstrap_seed)
        stability = repetition_stability(arm_scores, metric=args.metric)
        report["arms"][arm] = {
            "summary": summary, "interval": interval, "stability": stability,
            "cost": cost_projection(summary, items_per_arm, args.parallel),
        }
        print(f"| {arm} | {summary['planned_items']} | {summary['operational']['completed']} "
              f"| {fmt(interval['rate'])} | [{fmt(interval['ci_low'])}, "
              f"{fmt(interval['ci_high'])}] | {fmt(interval['half_width'])} "
              f"| {fmt(1 - interval['rate'])} |")
    print("Headroom is what an architecture could still win on this metric.")

    print("\nWithin-arm variability across repetitions:")
    print("| arm | cases with repetitions | repetitions | unstable cases "
          "| mean pairwise disagreement | output-token spread |")
    print("|" + "---|" * 6)
    for arm in scores:
        stability = report["arms"][arm]["stability"]
        print(f"| {arm} | {stability['cases_with_repetitions']} "
              f"| {stability['repetitions_per_case'] or '—'} | {stability['unstable_cases']} "
              f"| {fmt(stability['mean_pairwise_disagreement'])} "
              f"| {fmt(stability['output_tokens_spread'])} |")

    contrasts = args.contrast or ([list(scores)] if len(scores) == 2 else [])
    for left, right in contrasts:
        for arm in (left, right):
            if arm not in scores:
                raise ScoringError(f"{arm} is not an arm of these blocks: {sorted(scores)}")
        observed = paired_difference(scores[left], scores[right], metric=args.metric,
                                     resamples=args.resamples, seed=args.bootstrap_seed)
        projection = precision_projection(
            scores[left], scores[right], metric=args.metric,
            portfolio_counts=args.portfolios, margins=args.margins,
            resamples=args.resamples, seed=args.bootstrap_seed,
        )
        report["contrasts"].append({"observed": observed, "projection": projection})

    if report["contrasts"]:
        print("\nObserved paired differences in the pilot (too small to decide anything):")
        print("| left - right | cases | portfolios | difference | 95% CI "
              "| between-portfolio sd | sd upper bound |")
        print("|" + "---|" * 7)
        for contrast in report["contrasts"]:
            observed, projection = contrast["observed"], contrast["projection"]
            print(f"| {observed['left']} - {observed['right']} | {observed['cases']} "
                  f"| {observed['portfolios']} | {observed['difference']:+.3f} "
                  f"| [{observed['ci_low']:+.3f}, {observed['ci_high']:+.3f}] "
                  f"| {fmt(projection['between_portfolio_sd'])} "
                  f"| {fmt(projection['between_portfolio_sd_upper'])} |")

        print("\nProjected half-width of that difference (plain / conservative):")
        header = "| contrast | " + " | ".join(f"{count} portfolios" for count in args.portfolios)
        header += " | " + " | ".join(f"portfolios for ±{margin:.2f}" for margin in args.margins)
        header += " |"
        print(header)
        print("|" + "---|" * (header.count("|") - 1))
        for contrast in report["contrasts"]:
            projection = contrast["projection"]
            cells = [f"{projection['left']} - {projection['right']}"]
            cells += [f"{fmt(row['half_width'])} / {fmt(row['half_width_conservative'])}"
                      for row in projection["projection"]]
            cells += [f"{row['portfolios']} / {row['portfolios_conservative']}"
                      for row in projection["portfolios_for_margin"]]
            print("| " + " | ".join(cells) + " |")

    matrix = report["candidate_matrix"]
    print(f"\nCost of one arm over the candidate matrix ({matrix['portfolios']} portfolios x "
          f"{matrix['cases_per_portfolio']:.1f} cases x {matrix['repetitions']} repetitions "
          f"= {matrix['plan_items_per_arm']} plan items), from pilot medians:")
    print("| arm | tokens/item | calls/item | seconds/item | projected tokens "
          "| projected calls | projected hours |")
    print("|" + "---|" * 7)
    totals = {"projected_output_tokens": 0.0, "projected_hours": 0.0, "unknown": []}
    for arm in scores:
        cost = report["arms"][arm]["cost"]
        for key in ("projected_output_tokens", "projected_hours"):
            if cost[key] is None:
                totals["unknown"].append(arm)
            else:
                totals[key] += cost[key]
        print(f"| {arm} | {fmt(cost['output_tokens_median'], 0)} "
              f"| {fmt(cost['llm_calls_median'], 1)} | {fmt(cost['seconds_median'], 1)} "
              f"| {fmt(cost['projected_output_tokens'], 0)} "
              f"| {fmt(cost['projected_llm_calls'], 0)} "
              f"| {fmt(cost['projected_hours'], 1)} |")
    report["candidate_matrix"]["projected_output_tokens"] = totals["projected_output_tokens"]
    report["candidate_matrix"]["projected_hours"] = totals["projected_hours"]
    report["candidate_matrix"]["arms_with_unknown_cost"] = sorted(set(totals["unknown"]))
    print(f"| **all arms** | | | | {fmt(totals['projected_output_tokens'], 0)} | | "
          f"{fmt(totals['projected_hours'], 1)} |")
    print(f"Wall clock assumes {matrix['parallel']} concurrent blocks and no waiting: it is "
          "a lower bound, not a schedule.")

    print("\nThese are design figures. They size a run; they decide no hypothesis, and a "
          "projection is not evidence about any arm.")
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except ScoringError as error:
        raise SystemExit(f"PLANNING FAILED: {error}") from error
