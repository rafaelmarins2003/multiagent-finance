"""Run experimental baselines over frozen snapshots or workload cases.

Every invocation is one experimental block with a fixed configuration, recorded in a
versioned manifest with its full execution schedule before any run starts. Results
are written after every run. A provider overload ends the block and records the
deviation; failed or unexecuted runs are repeated with --rerun-failed, which links
each rerun to the original run instead of creating a new repetition.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from mafin.baselines import BASELINE_NAMES, run_baseline
from mafin.baselines.decomposition import DECOMPOSITION_PROMPT_VERSION
from mafin.baselines.refine import REFINE_PROMPT_VERSION
from mafin.baselines.review import REVIEW_PROMPT_VERSION
from mafin.baselines.runner import (
    BaselineName,
    require_schema_support,
    resolve_presentation,
    v2_roles,
)
from mafin.config import (
    DEFAULT_LLM,
    TRACE_DB_PATH,
    check_ablation_pair,
    get_baseline_route,
    get_baseline_spec,
    resolve_baseline_route,
)
from mafin.data.snapshot import PortfolioDataSnapshot
from mafin.diagnosis import (
    OUTPUT_SCHEMA_VERSION,
    V1_INPUT_SCHEMA_VERSION,
    V1_OUTPUT_SCHEMA_VERSION,
    DiagnosisInput,
)
from mafin.diagnosis.adapters import WORKLOAD_FORMAT, diagnosis_graph_state, workload_packets
from mafin.diagnosis.prompts import PRESENTATIONS, PROMPT_VERSION
from mafin.tracing import SQLiteTraceStore, build_manifest
from mafin.tracing.manifest import git_state
from mafin.tracing.provenance import write_source_archive
from mafin.tracing.schedule import (
    ORDERING_POLICIES,
    build_schedule,
    exclude_cases,
    rerun_schedule,
    select_cases,
    select_portfolios,
)

ABLATION_FACTORS = ("debate", "route", "self_consistency")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--snapshot", type=Path)
    input_group.add_argument("--workload", type=Path)
    parser.add_argument(
        "--baselines",
        nargs="+",
        choices=BASELINE_NAMES,
        default=list(BASELINE_NAMES),
    )
    parser.add_argument("--case-id", default=None, help="Run only this case id.")
    parser.add_argument("--offset-cases", type=int, default=0)
    parser.add_argument("--limit-cases", type=int, default=None)
    parser.add_argument("--single-model", default=DEFAULT_LLM)
    parser.add_argument("--self-consistency-samples", type=int, default=5)
    parser.add_argument(
        "--check-ablation",
        nargs=3,
        action="append",
        metavar=("FIRST", "SECOND", "FACTOR"),
        default=[],
        help=(
            "Verify that two baselines differ only in FACTOR "
            f"({'|'.join(ABLATION_FACTORS)}) before running. Aborts if they do not."
        ),
    )
    parser.add_argument(
        "--exclude-case-ids",
        nargs="+",
        default=None,
        metavar="CASE_ID",
        help="Remove these cases before sampling (for example cases already inspected).",
    )
    parser.add_argument(
        "--sample-cases",
        type=int,
        default=None,
        help="Run a seeded random sample of this many selected cases.",
    )
    parser.add_argument(
        "--sample-portfolios",
        type=int,
        default=None,
        help=(
            "Run a seeded random sample of this many whole portfolios, with every case "
            "they have. Needs --case-index and is the sampling the analysis assumes, "
            "because the portfolio is its grouping unit."
        ),
    )
    parser.add_argument(
        "--case-selection-seed",
        "--seed",
        dest="case_selection_seed",
        type=int,
        default=None,
        help="Seed for --sample-cases; rejected without it because it would have no effect.",
    )
    parser.add_argument(
        "--repetition",
        type=int,
        default=1,
        help="Index of the first planned repetition in this block.",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        default=1,
        help="Number of planned repetitions of every case and arm in this block.",
    )
    parser.add_argument("--ordering", choices=ORDERING_POLICIES, default="fixed")
    parser.add_argument(
        "--presentation",
        choices=PRESENTATIONS,
        default=None,
        help="Evidence presentation for v2 packets; required when packets carry notes.",
    )
    parser.add_argument(
        "--ordering-seed",
        type=int,
        default=None,
        help="Required for, and only accepted with, --ordering randomized.",
    )
    parser.add_argument(
        "--rerun-failed",
        type=Path,
        default=None,
        help="Results file whose failed or unexecuted runs are rerun, linked by rerun_of.",
    )
    parser.add_argument(
        "--case-index",
        type=Path,
        default=None,
        help="Benchmark index.json whose case identities are attached outside the prompt.",
    )
    parser.add_argument(
        "--require-clean-tree",
        action="store_true",
        help="Abort when the working tree is dirty (use for frozen final runs).",
    )
    parser.add_argument("--trace-db", type=Path, default=Path(TRACE_DB_PATH))
    parser.add_argument("--no-trace", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--allow-final-split",
        action="store_true",
        help="Permit a workload marked as the final evaluation split (frozen protocol only).",
    )
    return parser.parse_args()


def default_output_path() -> Path:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return Path("data/results") / f"baselines_{timestamp}.json"


def _empty_graph_state(portfolio: list[dict[str, Any]], profile: dict[str, Any]) -> dict[str, Any]:
    return {
        "portfolio": portfolio,
        "profile": profile,
        "market_data": {},
        "fundamental_data": {},
        "sentiment_data": {},
        "macro_data": {},
        "analyses": [],
        "debate_rounds": [],
        "debate_status": {},
        "diagnosis": None,
    }


def _case_from_snapshot(snapshot_path: Path, case_id: str | None) -> list[dict[str, Any]]:
    snapshot = PortfolioDataSnapshot.model_validate_json(
        snapshot_path.read_text(encoding="utf-8")
    )
    return [
        {
            "case_id": case_id or snapshot.snapshot_id,
            "source": str(snapshot_path),
            "input_kind": "snapshot",
            "as_of": snapshot.as_of_date,
            "state": snapshot.to_graph_state(),
        }
    ]


def _cases_from_workload(
    workload_path: Path,
    *,
    case_id: str | None,
    offset_cases: int = 0,
    limit_cases: int | None,
    allow_final_split: bool = False,
) -> list[dict[str, Any]]:
    workload = json.loads(workload_path.read_text(encoding="utf-8"))
    if workload.get("split") == "final" and not allow_final_split:
        raise ValueError(
            f"{workload_path} is the final evaluation split. Use --allow-final-split only "
            "for the frozen M11/M12 protocol; development and pilot work must not run it."
        )
    if workload.get("format") == WORKLOAD_FORMAT:
        raw_cases = [
            {"case_id": packet.case_id, "state": diagnosis_graph_state(packet), "metadata": meta}
            for packet, meta in workload_packets(workload)
        ]
    else:
        raw_cases = workload.get("cases") or [
            {
                "case_id": portfolio["id"],
                "portfolio": portfolio["portfolio"],
                "profile": portfolio["profile"],
                "metadata": {
                    key: value
                    for key, value in portfolio.items()
                    if key not in {"portfolio", "profile"}
                },
            }
            for portfolio in workload.get("portfolios", [])
        ]
    filtered_cases = []
    for case in raw_cases:
        if case_id and case.get("case_id") != case_id:
            continue
        filtered_cases.append(
            {
                "case_id": case["case_id"],
                "source": str(workload_path),
                "input_kind": "workload",
                "state": case.get("state")
                or _empty_graph_state(case["portfolio"], case["profile"]),
                "metadata": case.get("metadata", {}),
            }
        )
    if offset_cases < 0:
        raise ValueError("--offset-cases must be >= 0.")
    cases = filtered_cases[offset_cases:]
    if limit_cases is not None:
        cases = cases[:limit_cases]
    return cases


def load_cases(args: argparse.Namespace) -> list[dict[str, Any]]:
    if args.snapshot:
        cases = _case_from_snapshot(args.snapshot, args.case_id)
    else:
        cases = _cases_from_workload(
            args.workload,
            case_id=args.case_id,
            offset_cases=args.offset_cases,
            limit_cases=args.limit_cases,
            allow_final_split=args.allow_final_split,
        )

    if not cases:
        raise ValueError("No cases matched the provided input/filter.")
    return cases


def workload_generation_seed(path: Path | None) -> int | None:
    """Seed recorded by the workload generator or by an adjacent benchmark manifest."""
    if path is None:
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload.get("seed"), int):
        return payload["seed"]
    sibling = path.parent / "manifest.json"
    if payload.get("release") and sibling.is_file():
        seed = json.loads(sibling.read_text(encoding="utf-8")).get("seed")
        return seed if isinstance(seed, int) else None
    return None


def case_identities(path: Path | None) -> tuple[dict[str, dict[str, Any]], dict | None]:
    """Benchmark case identities, recorded with results and never given to agents."""
    if path is None:
        return {}, None
    content = path.read_bytes()
    index = json.loads(content)
    identities = {
        case["case_id"]: {key: case.get(key) for key in (
            "portfolio_id", "split", "intervention", "base_case_id",
        )}
        for case in index.get("cases", [])
    }
    return identities, {"path": str(path), "sha256": hashlib.sha256(content).hexdigest()}


def snapshot_as_of(cases: list[dict[str, Any]]) -> str | None:
    """Data de referência dos dados externos, quando a entrada é um snapshot."""
    dates = {case.get("as_of") for case in cases if case.get("as_of")}
    if len(dates) == 1:
        return str(dates.pop())
    return None


def resolved_routes(
    baselines: list[BaselineName],
    *,
    single_model: str,
    v2_contract: bool = False,
) -> dict[str, dict[str, Any]]:
    """Resolved configuration per arm; under the v2 contract, the roles it calls.

    The v1 personas do not run on v2 packets, so a v2 block never records them: a
    role in this map is a model that was actually called.
    """
    routes = {}
    for baseline in baselines:
        route = resolve_baseline_route(baseline, single_model=single_model)
        if v2_contract:
            role_models = get_baseline_route(baseline, single_model=single_model).as_dict()
            route = {**route, "roles": v2_roles(
                get_baseline_spec(baseline), single_model, role_models,
            )}
        routes[baseline] = route
    return routes


def format_routes(routes: dict[str, dict[str, Any]]) -> str:
    lines = []
    for baseline, route in routes.items():
        spec = get_baseline_spec(baseline)
        lines.append(
            f"{baseline}: topology={route['topology']} debate={route['debate']} "
            f"self_consistency={route['self_consistency']} route={route['route_kind']} "
            f"-- {spec.description}"
        )
        lines.extend(f"    {role:<12} {model}" for role, model in route["roles"].items())
    return "\n".join(lines)


def verify_ablation_pairs(
    pairs: list[list[str]],
    *,
    single_model: str,
) -> list[str]:
    """Return one message per violated pair; empty means every pair is clean."""
    failures = []
    for first, second, factor in pairs:
        if factor not in ABLATION_FACTORS:
            failures.append(
                f"{first} vs {second}: unknown ablation factor {factor!r} "
                f"(expected one of {', '.join(ABLATION_FACTORS)})"
            )
            continue
        violations = check_ablation_pair(first, second, factor, single_model=single_model)  # type: ignore[arg-type]
        if violations:
            joined = "; ".join(violations)
            failures.append(f"{first} vs {second} is not a clean {factor} ablation: {joined}")
    return failures


def schema_versions(
    cases: list[dict[str, Any]], presentation: str | None = None,
    baselines: list[str] | None = None,
) -> dict:
    """Schema, policy, prompt and notes versions of the selected cases and arms.

    Also validates the block's presentation against every case. A decomposition arm
    adds its own prompt version, so a change in the analyst or moderator wording
    breaks comparability like any other prompt change.
    """
    inputs, outputs, policies, prompts, notes = set(), set(), set(), set(), set()
    for case in cases:
        data = case["state"].get("diagnosis_input")
        packet = DiagnosisInput.model_validate(data) if data is not None else None
        resolve_presentation(packet, presentation)
        if packet is None:
            inputs.add(V1_INPUT_SCHEMA_VERSION)
            outputs.add(V1_OUTPUT_SCHEMA_VERSION)
            continue
        inputs.add(packet.schema_version)
        outputs.add(OUTPUT_SCHEMA_VERSION)
        policies.add(packet.assessment_policy_version)
        prompts.add(PROMPT_VERSION)
        for name in baselines or []:
            spec = get_baseline_spec(name)
            if spec.topology == "specialists":
                prompts.add(DECOMPOSITION_PROMPT_VERSION)
            if spec.self_refine:
                prompts.add(REFINE_PROMPT_VERSION)
            if spec.self_refine or spec.enable_debate:
                prompts.add(REVIEW_PROMPT_VERSION)
        if packet.notes is not None:
            notes.add(packet.notes.version)
    return {
        "input_schema_versions": sorted(inputs),
        "diagnosis_schema_versions": sorted(outputs),
        "assessment_policy_versions": sorted(policies),
        "diagnosis_prompt_versions": sorted(prompts),
        "notes_versions": sorted(notes),
    }


def unsupported_schema_pairs(
    baselines: list[BaselineName], input_versions: list[str]
) -> list[str]:
    failures = []
    for baseline in baselines:
        for version in input_versions:
            try:
                require_schema_support(baseline, version)
            except ValueError as exc:
                failures.append(str(exc))
    return failures


def summarize_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    status_by_baseline: dict[str, Counter] = defaultdict(Counter)
    classification_by_baseline: dict[str, Counter] = defaultdict(Counter)
    alignment_by_baseline: dict[str, Counter] = defaultdict(Counter)
    total_calls_by_baseline: Counter = Counter()

    for result in results:
        baseline = result["baseline"]
        status_by_baseline[baseline][result["status"]] += 1
        diagnosis = result.get("diagnosis") or {}
        output = diagnosis.get("output") or {}
        if result.get("diagnosis_schema_version") == OUTPUT_SCHEMA_VERSION and output:
            derived = output.get("summary") or {}
            alignment_by_baseline[baseline][derived.get("alignment", "invalid_output")] += 1
        classification = output.get("classification")
        if classification:
            classification_by_baseline[baseline][classification] += 1
        summary = result.get("execution_summary") or {}
        total_calls_by_baseline[baseline] += int(summary.get("total_llm_calls") or 0)

    return {
        "total_results": len(results),
        "status_by_baseline": {
            baseline: dict(counts) for baseline, counts in status_by_baseline.items()
        },
        "classification_by_baseline": {
            baseline: dict(counts)
            for baseline, counts in classification_by_baseline.items()
        },
        "alignment_by_baseline": {
            baseline: dict(counts) for baseline, counts in alignment_by_baseline.items()
        },
        "total_llm_calls_by_baseline": dict(total_calls_by_baseline),
    }


def block_presentation(cases: list[dict[str, Any]], requested: str | None) -> str | None:
    packet = cases[0]["state"].get("diagnosis_input") if cases else None
    return resolve_presentation(
        DiagnosisInput.model_validate(packet) if packet is not None else None, requested
    )


def build_plan(
    args: argparse.Namespace,
    cases: list[dict[str, Any]],
    baselines: list[str],
    presentation: str | None,
):
    """Execution schedule, plus the rerun source when repeating failed runs."""
    if args.rerun_failed is None:
        repetitions = list(range(args.repetition, args.repetition + args.repetitions))
        schedule = build_schedule(
            [case["case_id"] for case in cases], baselines, repetitions,
            policy=args.ordering, seed=args.ordering_seed, presentation=presentation,
        )
        return schedule, repetitions, None
    content = args.rerun_failed.read_bytes()
    previous = json.loads(content)
    workload_hash = previous["run_manifest"].get("workload_hash")
    if previous["run_manifest"].get("presentation") != presentation:
        raise ValueError("reruns must use the presentation of the original block")
    schedule = [item for item in rerun_schedule(previous) if item["baseline"] in baselines]
    known = {case["case_id"] for case in cases}
    missing = sorted({item["case_id"] for item in schedule} - known)
    if missing:
        raise ValueError(f"reruns need the original inputs; cases not selected: {missing}")
    source = {
        "path": str(args.rerun_failed), "sha256": hashlib.sha256(content).hexdigest(),
        "manifest_id": previous["run_manifest"].get("manifest_id"),
        "workload_hash": workload_hash,
    }
    return schedule, sorted({item["repetition_index"] for item in schedule}), source


def write_payload(path: Path, manifest, results: list[dict[str, Any]]) -> None:
    payload = {
        "created_at": datetime.now(UTC).isoformat(),
        "run_manifest": manifest.as_dict(),
        "summary": summarize_results(results),
        "results": results,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def main() -> None:
    args = parse_args()
    baselines = [cast(BaselineName, baseline) for baseline in args.baselines]
    output_path = args.output or default_output_path()
    identities, identity_source = case_identities(args.case_index)
    try:
        if args.sample_cases is not None and args.sample_portfolios is not None:
            raise ValueError("choose --sample-cases or --sample-portfolios, not both")
        if args.sample_portfolios is not None and args.case_index is None:
            raise ValueError("--sample-portfolios needs --case-index to group cases")
        selected = exclude_cases(load_cases(args), args.exclude_case_ids)
        if args.sample_portfolios is not None:
            cases = select_portfolios(
                selected,
                {case_id: identity["portfolio_id"] for case_id, identity in identities.items()
                 if identity.get("portfolio_id")},
                args.sample_portfolios, args.case_selection_seed,
            )
        else:
            cases = select_cases(selected, args.sample_cases, args.case_selection_seed)
        versions = schema_versions(cases, args.presentation, baselines)
        presentation = block_presentation(cases, args.presentation)
        schedule, repetitions, rerun_source = build_plan(args, cases, baselines, presentation)
    except ValueError as exc:
        print(f"PLAN CHECK FAILED: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    trace_db_path = None if args.no_trace else str(args.trace_db)
    routes = resolved_routes(
        baselines, single_model=args.single_model,
        v2_contract=versions["input_schema_versions"] != [V1_INPUT_SCHEMA_VERSION],
    )
    git = git_state()
    if args.require_clean_tree and git["git_dirty"] is not False:
        print("PLAN CHECK FAILED: the working tree is dirty or unknown.", file=sys.stderr)
        raise SystemExit(2)
    archive = output_path.with_suffix(".source.zip") if git["git_dirty"] else None

    manifest = build_manifest(
        started_at=datetime.now(UTC).isoformat(),
        input_path=str(args.snapshot or args.workload),
        input_kind="snapshot" if args.snapshot else "workload",
        baselines=list(baselines),
        model_routes=routes,
        single_model=args.single_model,
        self_consistency_samples=args.self_consistency_samples,
        case_ids=[case["case_id"] for case in cases],
        case_selection_seed=args.case_selection_seed,
        repetition_index=repetitions[0] if repetitions else args.repetition,
        repetitions=repetitions,
        snapshot_as_of=snapshot_as_of(cases),
        trace_db=trace_db_path,
        output_path=str(output_path),
        **versions,
        ordering_policy=args.ordering,
        ordering_seed=args.ordering_seed,
        workload_generation_seed=workload_generation_seed(args.workload),
        execution_schedule=schedule,
        source_archive=str(archive) if archive else None,
        selected_inputs_path=str(output_path.with_suffix(".inputs.json")),
        case_metadata_source=identity_source,
        rerun_source=rerun_source,
        presentation=presentation,
        notes={
            "case_id_filter": args.case_id,
            "offset_cases": args.offset_cases,
            "limit_cases": args.limit_cases,
            "excluded_case_ids": sorted(args.exclude_case_ids or []),
            "sample_cases": args.sample_cases,
            "sample_portfolios": args.sample_portfolios,
            "allow_final_split": args.allow_final_split,
            "checked_ablations": args.check_ablation,
        },
    )
    plan = manifest.as_dict()

    route_stream = sys.stderr if args.dry_run else sys.stdout
    print("Resolved model routes:", file=route_stream)
    print(format_routes(routes), file=route_stream)

    failures = verify_ablation_pairs(args.check_ablation, single_model=args.single_model)
    failures += unsupported_schema_pairs(baselines, versions["input_schema_versions"])
    if rerun_source and rerun_source["workload_hash"] != manifest.workload_hash:
        failures.append("reruns must use the workload file of the original block")
    if failures:
        for failure in failures:
            print(f"PLAN CHECK FAILED: {failure}", file=sys.stderr)
        raise SystemExit(2)

    if args.dry_run:
        print(json.dumps({"dry_run": True, "plan": plan}, ensure_ascii=False, indent=2))
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if archive:
        write_source_archive(archive, manifest.source_snapshot)
    Path(manifest.selected_inputs_path).write_text(json.dumps(
        [{key: case.get(key) for key in ("case_id", "input_kind", "source", "state", "metadata")}
         for case in cases],
        ensure_ascii=False, indent=2, default=str,
    ) + "\n", encoding="utf-8")
    store = SQLiteTraceStore(trace_db_path) if trace_db_path else None
    if store:
        store.record_manifest(manifest.as_dict())

    by_case = {case["case_id"]: case for case in cases}
    results: list[dict[str, Any]] = []
    manifest.block_status = "running"
    # A durable schedule must exist even if the first case is interrupted.
    write_payload(output_path, manifest, results)
    try:
        for position, item in enumerate(schedule):
            stop_file = os.environ.get("MAFIN_BLOCK_STOP_FILE")
            if stop_file and Path(stop_file).exists():
                manifest.block_status = "stopped_supervisor"
                manifest.deviations.append({
                    "type": "supervisor_stop", "recorded_at": datetime.now(UTC).isoformat(),
                    "unexecuted_run_ids": [later["run_id"] for later in schedule[position:]],
                    "action": "stop between cases; preserve all completed work",
                })
                break
            case = by_case[item["case_id"]]
            print(f"Running {item['baseline']} on {item['case_id']} "
                  f"(repetition {item['repetition_index']})...")
            result = run_baseline(
                item["baseline"],
                case["state"],
                case_id=item["case_id"],
                run_id=item["run_id"],
                trace_db_path=trace_db_path,
                single_model=args.single_model,
                self_consistency_samples=args.self_consistency_samples,
                manifest_id=manifest.manifest_id,
                repetition_index=item["repetition_index"],
                plan_item_id=item["plan_item_id"],
                rerun_of=item["rerun_of"],
                case_metadata={**case.get("metadata", {}), **identities.get(item["case_id"], {})},
                presentation=item.get("presentation"),
            )
            result["input_kind"] = case["input_kind"]
            result["source"] = case["source"]
            results.append(result)
            print(f"{item['case_id']} / {item['baseline']}: {result['status']}")
            if result.get("block_overloaded"):
                manifest.block_status = "stopped_overload"
                manifest.deviations.append({
                    "type": "provider_overload",
                    "run_id": item["run_id"],
                    "recorded_at": datetime.now(UTC).isoformat(),
                    "unexecuted_run_ids": [later["run_id"] for later in schedule[position + 1:]],
                    "action": "block ended; rerun under a new manifest with --rerun-failed",
                })
                break
            write_payload(output_path, manifest, results)
        else:
            manifest.block_status = "completed"
    except KeyboardInterrupt:
        manifest.block_status = "interrupted"
        manifest.deviations.append({
            "type": "interrupted", "recorded_at": datetime.now(UTC).isoformat(),
        })
        raise
    finally:
        manifest.finished_at = datetime.now(UTC).isoformat()
        write_payload(output_path, manifest, results)
        if store:
            store.record_manifest(manifest.as_dict())
        print(f"Wrote results to {output_path} (block {manifest.block_status})")
    if manifest.block_status == "stopped_overload":
        raise SystemExit(3)


if __name__ == "__main__":
    main()
