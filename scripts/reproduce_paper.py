"""Generate declared experiment artifacts from supplied results and traces.

Legacy raw inputs are absent from this checkout. Manuscript tables and figures
are not all wired to these outputs. Checks cover the implemented fields and
accounting rules, not complete experimental validity (see the M01 inventory).
Selected input and configuration failures have explicit exit codes:

    1  dataset files are absent or invalid
    2  a model in the traces has no declared tariff
    3  a case is missing from one of the compared arms
    4  runs with incompatible execution envelopes would be pooled
    5  an artifact asked for a metric that is not in the metric dictionary
    6  a successful call recorded no token count

Usage:

    uv run python scripts/reproduce_paper.py --experiment config/experiments/legacy_enriched.toml
    uv run python scripts/reproduce_paper.py --experiment ... --sensitivity
    uv run python scripts/reproduce_paper.py --experiment ... --compare-legacy <metrics.json>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from mafin.analysis import (
    DatasetError,
    EnvelopeMismatchError,
    IncompleteCaseError,
    MissingTokenDataError,
    UnknownMetricError,
    UnpricedModelError,
    compute_metrics,
    cost_ordering,
    emit_all,
    load_experiment,
    load_experiment_spec,
    load_tariffs,
    scenario_names,
)
from mafin.analysis.tariffs import DEFAULT_TARIFF_PATH, TariffError

EXIT_CODES = {
    UnpricedModelError: 2,
    IncompleteCaseError: 3,
    EnvelopeMismatchError: 4,
    UnknownMetricError: 5,
    MissingTokenDataError: 6,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--tariffs", type=Path, default=DEFAULT_TARIFF_PATH)
    parser.add_argument("--scenario", default="default")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--tables-dir", type=Path, default=None)
    parser.add_argument("--figures-dir", type=Path, default=None)
    parser.add_argument("--metrics-out", type=Path, default=None)
    parser.add_argument(
        "--sensitivity",
        action="store_true",
        help="Recompute cost under every tariff scenario and report ordering changes.",
    )
    parser.add_argument(
        "--compare-legacy",
        type=Path,
        default=None,
        help="Metrics JSON produced by the retired script, to report the correction.",
    )
    parser.add_argument(
        "--allow-incomplete",
        action="store_true",
        help="Exclude cases missing from an arm, recording them in the provenance.",
    )
    parser.add_argument("--allow-envelope-mismatch", action="store_true")
    parser.add_argument("--allow-missing-tokens", action="store_true")
    return parser.parse_args()


def run_sensitivity(
    args: argparse.Namespace,
    data: Any,
    baseline_metrics: dict[str, Any],
) -> dict[str, Any]:
    """Cost conclusions that flip under a plausible alternative tariff are tariff-dependent."""
    reference_order = cost_ordering(baseline_metrics)
    scenarios: dict[str, Any] = {}
    for scenario in scenario_names(args.tariffs):
        table = load_tariffs(args.tariffs, scenario=scenario)
        metrics = compute_metrics(data, table)
        order = cost_ordering(metrics)
        scenarios[scenario] = {
            "cost_usd_per_planned_item": {
                arm: metrics["by_arm"][arm]["cost_usd_per_planned_item"]
                for arm in metrics["arms"]
            },
            "cheapest_to_most_expensive": order,
            "ordering_changes_vs_default": order != reference_order,
        }
    return {"reference_order": reference_order, "scenarios": scenarios}


def compare_legacy(path: Path, metrics: dict[str, Any]) -> dict[str, Any]:
    """Difference report against the published numbers, so the correction is explicit."""
    legacy = json.loads(path.read_text(encoding="utf-8"))
    fields = {
        # Legacy runs had one plan item per case, so per case equals per planned item.
        "cost_usd_per_planned_item": "official_priced_cost_per_case_usd",
        "tokens_per_planned_item": "tokens_per_case",
        "calls_total": "total_calls",
        "failed_attempts": "call_errors",
    }
    rows = {}
    for arm in metrics["arms"]:
        if arm not in legacy:
            continue
        rows[arm] = {
            new_key: {
                "legacy": legacy[arm].get(legacy_key),
                "current": metrics["by_arm"][arm][new_key],
            }
            for new_key, legacy_key in fields.items()
        }
        unpriced = legacy[arm].get("unpriced_tokens")
        if unpriced:
            rows[arm]["unpriced_tokens_in_legacy"] = unpriced
    return {
        "legacy_file": str(path),
        "note": (
            "O script anterior precificava apenas parte dos modelos e apenas as chamadas "
            "bem-sucedidas; as diferenças abaixo são a correção dos defeitos D3, D4 e D14, "
            "não uma mudança de execução."
        ),
        "by_arm": rows,
    }


def main() -> None:
    args = parse_args()
    spec = load_experiment_spec(args.experiment)
    tables_dir = args.tables_dir or Path("article/my_template/tables") / spec.name
    figures_dir = args.figures_dir or Path("article/my_template/figures") / spec.name
    metrics_path = args.metrics_out or Path("data/results") / f"{spec.name}_metrics.json"

    data = load_experiment(
        spec,
        root=args.root,
        allow_incomplete=args.allow_incomplete,
        allow_envelope_mismatch=args.allow_envelope_mismatch,
        allow_missing_tokens=args.allow_missing_tokens,
    )
    tariffs = load_tariffs(args.tariffs, scenario=args.scenario)
    metrics = compute_metrics(data, tariffs)

    if args.sensitivity:
        metrics["tariff_sensitivity"] = run_sensitivity(args, data, metrics)
    if args.compare_legacy:
        metrics["legacy_comparison"] = compare_legacy(args.compare_legacy, metrics)

    emission = emit_all(
        data,
        metrics,
        tariffs,
        tables_dir=tables_dir,
        figures_dir=figures_dir,
        metrics_path=metrics_path,
    )

    print(f"Experiment: {spec.name} ({len(data.case_ids)} cases, arms: {', '.join(spec.arms)})")
    for artifact in emission.artifacts:
        print(f"  wrote {artifact}")
    if data.superseded_runs:
        print(f"  inferred legacy replacements: {len(data.superseded_runs)} (in provenance)")
    if data.deviations:
        print(f"  WARNING execution blocks with deviations: {data.deviations}")
    if data.incomplete_cases:
        print(f"  excluded incomplete cases: {sorted(data.incomplete_cases)}")
    if data.envelope_differences:
        print(
            "  WARNING pooled runs with different envelopes in "
            f"{', '.join(sorted(data.envelope_differences))}; "
            "the declared reason is stamped on every artifact."
        )
    if args.sensitivity:
        changed = [
            scenario
            for scenario, result in metrics["tariff_sensitivity"]["scenarios"].items()
            if result["ordering_changes_vs_default"]
        ]
        print(
            "  tariff sensitivity: cost ordering changes under "
            + (", ".join(changed) if changed else "no scenario")
        )


if __name__ == "__main__":
    try:
        main()
    except (DatasetError, TariffError, UnknownMetricError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(EXIT_CODES.get(type(error), 1)) from error
