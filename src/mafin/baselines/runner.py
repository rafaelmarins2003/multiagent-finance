from __future__ import annotations

import copy
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from contextvars import copy_context
from typing import Any

from mafin.baselines.single import (
    SingleShotDiagnosisAgent,
    aggregate_self_consistency,
)
from mafin.config import (
    BASELINE_NAMES,
    DEFAULT_LLM,
    LLM_MAX_CONCURRENCY,
    TRACE_DB_PATH,
    BaselineName,
    get_baseline_route,
    get_baseline_spec,
    resolve_baseline_route,
)
from mafin.graph.build import build_graph
from mafin.tracing import SQLiteTraceStore, trace_run
from mafin.tracing.store import stable_hash

__all__ = ["BASELINE_NAMES", "BaselineName", "run_baseline"]


def _prepare_state(state: dict[str, Any]) -> dict[str, Any]:
    prepared = copy.deepcopy(state)
    prepared["analyses"] = []
    prepared["debate_rounds"] = []
    prepared["debate_status"] = {}
    prepared["diagnosis"] = None
    prepared.pop("execution_metrics", None)
    prepared.pop("execution_summary", None)
    prepared.pop("execution_variant", None)
    prepared.pop("model_route", None)
    return prepared


def _execution_summary_from_agent(agent: SingleShotDiagnosisAgent) -> dict[str, Any]:
    metrics = agent.consume_runtime_metrics()
    return {
        "total_node_latency_seconds": None,
        "total_llm_calls": metrics["llm_calls"],
        "calls_by_model": metrics["calls_by_model"],
        "debate_rounds_completed": 0,
        "debate_stopped_by": None,
        "cost_proxy_unit": "llm_call",
        "cost_proxy_value": metrics["llm_calls"],
    }


def _execution_summary_from_agent_metrics(
    *,
    elapsed_seconds: float,
    metrics: list[dict[str, Any]],
) -> dict[str, Any]:
    total_calls = sum(int(metric["llm_calls"]) for metric in metrics)
    calls_by_model: dict[str, int] = {}
    for metric in metrics:
        for model, calls in metric["calls_by_model"].items():
            calls_by_model[model] = calls_by_model.get(model, 0) + int(calls)

    return {
        "total_node_latency_seconds": round(elapsed_seconds, 6),
        "total_llm_calls": total_calls,
        "calls_by_model": calls_by_model,
        "debate_rounds_completed": 0,
        "debate_stopped_by": None,
        "cost_proxy_unit": "llm_call",
        "cost_proxy_value": total_calls,
        "max_concurrency": LLM_MAX_CONCURRENCY,
    }


def _run_single_llm(
    *,
    baseline: BaselineName,
    state: dict[str, Any],
    model: str,
    self_consistency_samples: int,
) -> dict[str, Any]:
    if not get_baseline_spec(baseline).self_consistency:
        agent = SingleShotDiagnosisAgent(model=model, structured_reasoning=False)
        started = time.perf_counter()
        output = agent.run_diagnosis(state)
        elapsed = time.perf_counter() - started
        summary = _execution_summary_from_agent(agent)
        summary["total_node_latency_seconds"] = round(elapsed, 6)
        return {
            "diagnosis": {
                "role": agent.role,
                "model": agent.model,
                "output": output.model_dump(),
            },
            "execution_summary": summary,
            "samples": [],
        }

    started = time.perf_counter()
    if LLM_MAX_CONCURRENCY <= 1 or self_consistency_samples <= 1:
        agent = SingleShotDiagnosisAgent(model=model, structured_reasoning=True, temperature=0.4)
        samples = [agent.run_diagnosis(state) for _ in range(self_consistency_samples)]
        metrics = [agent.consume_runtime_metrics()]
    else:
        max_workers = min(LLM_MAX_CONCURRENCY, self_consistency_samples)

        def run_sample(_index: int):
            sample_agent = SingleShotDiagnosisAgent(
                model=model,
                structured_reasoning=True,
                temperature=0.4,
            )
            sample = sample_agent.run_diagnosis(state)
            return sample, sample_agent.consume_runtime_metrics()

        futures = []
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            for index in range(self_consistency_samples):
                context = copy_context()
                futures.append(executor.submit(context.run, run_sample, index))
            sample_results = [future.result() for future in futures]

        samples = [sample for sample, _ in sample_results]
        metrics = [sample_metrics for _, sample_metrics in sample_results]

    output = aggregate_self_consistency(samples)
    elapsed = time.perf_counter() - started
    summary = _execution_summary_from_agent_metrics(
        elapsed_seconds=elapsed,
        metrics=metrics,
    )
    return {
        "diagnosis": {
            "role": "single_llm_self_consistency",
            "model": model,
            "output": output.model_dump(),
        },
        "execution_summary": summary,
        "samples": [sample.model_dump() for sample in samples],
    }


def _run_graph_baseline(
    *,
    baseline: BaselineName,
    state: dict[str, Any],
) -> dict[str, Any]:
    spec = get_baseline_spec(baseline)
    graph = build_graph(
        routes=get_baseline_route(baseline),
        enable_debate=spec.enable_debate,
        variant=baseline,
    )
    return graph.invoke(state, config={"max_concurrency": LLM_MAX_CONCURRENCY})


def run_baseline(
    baseline: BaselineName,
    state: dict[str, Any],
    *,
    case_id: str,
    run_id: str | None = None,
    trace_db_path: str | None = TRACE_DB_PATH,
    single_model: str = DEFAULT_LLM,
    self_consistency_samples: int = 5,
    manifest_id: str | None = None,
    raise_errors: bool = False,
) -> dict[str, Any]:
    spec = get_baseline_spec(baseline)

    prepared_state = _prepare_state(state)
    resolved_run_id = run_id or f"{case_id}_{baseline}_{uuid.uuid4().hex[:10]}"
    model_route = resolve_baseline_route(baseline, single_model=single_model)
    store = SQLiteTraceStore(trace_db_path) if trace_db_path else None
    if store:
        store.create_run(
            run_id=resolved_run_id,
            baseline=baseline,
            case_id=case_id,
            input_hash=stable_hash(prepared_state),
            model_route=model_route,
            metadata={"self_consistency_samples": self_consistency_samples},
            manifest_id=manifest_id,
        )

    started = time.perf_counter()
    status = "ok"
    error = None
    result: dict[str, Any] | None = None
    trace_context = (
        trace_run(
            run_id=resolved_run_id,
            baseline=baseline,
            case_id=case_id,
            db_path=trace_db_path,
            metadata={"model_route": model_route, "manifest_id": manifest_id},
        )
        if store
        else nullcontext()
    )
    try:
        with trace_context:
            if spec.topology == "single":
                result = _run_single_llm(
                    baseline=baseline,
                    state=prepared_state,
                    model=single_model,
                    self_consistency_samples=(
                        self_consistency_samples if spec.self_consistency else 1
                    ),
                )
            else:
                result = _run_graph_baseline(baseline=baseline, state=prepared_state)
    except Exception as exc:
        status = "error"
        error = f"{type(exc).__name__}: {exc}"
        if raise_errors:
            raise

    elapsed = time.perf_counter() - started
    if result is None:
        result = {}

    result.update(
        {
            "run_id": resolved_run_id,
            "baseline": baseline,
            "case_id": case_id,
            "status": status,
            "error": error,
            "model_route": model_route,
            "manifest_id": manifest_id,
            "execution_variant": result.get("execution_variant", baseline),
        }
    )

    if store:
        store.record_baseline_result(
            run_id=resolved_run_id,
            baseline=baseline,
            case_id=case_id,
            status=status,
            elapsed_seconds=round(elapsed, 6),
            diagnosis=result.get("diagnosis"),
            execution_summary=result.get("execution_summary"),
            result=result,
            error=error,
        )

    return result
