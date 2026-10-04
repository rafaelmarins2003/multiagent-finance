from __future__ import annotations

import copy
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from contextvars import copy_context
from typing import Any

from mafin.baselines.aggregate import aggregate_constraint_wise
from mafin.baselines.control import CONTROL_VERSION, diagnose_with_rules
from mafin.baselines.decomposition import (
    DECOMPOSITION_PROMPT_VERSION,
    ChallengerAgent,
    FamilyAnalystAgent,
    ModeratorAgent,
    analyst_report,
    families,
    moderator_deviations,
    restrict_packet,
)
from mafin.baselines.refine import (
    MAX_REFINE_ROUNDS,
    SelfFeedbackAgent,
    SelfRevisionAgent,
    refinement_report,
    round_record,
)
from mafin.baselines.review import REVIEW_PROMPT_VERSION
from mafin.baselines.single import (
    ConstraintDiagnosisAgent,
    SingleShotDiagnosisAgent,
    aggregate_self_consistency,
)
from mafin.config import (
    BASELINE_NAMES,
    DEFAULT_LLM,
    LLM_MAX_CONCURRENCY,
    MODERATOR_ROLE,
    SELF_CONSISTENCY_TEMPERATURE,
    SINGLE_ROLE,
    SPECIALIST_ROLES,
    TRACE_DB_PATH,
    BaselineName,
    get_baseline_route,
    get_baseline_spec,
    resolve_baseline_route,
)
from mafin.diagnosis import (
    OUTPUT_SCHEMA_VERSION,
    V1_INPUT_SCHEMA_VERSION,
    V1_OUTPUT_SCHEMA_VERSION,
    DiagnosisInput,
    ModelDiagnosis,
    input_digest,
)
from mafin.diagnosis.prompts import PRESENTATIONS, PROMPT_VERSION
from mafin.diagnosis.verification import diagnosis_artifact
from mafin.graph.build import build_graph
from mafin.tracing import SQLiteTraceStore, trace_run
from mafin.tracing.execution import (
    EXECUTION_VERSION,
    ExecutionLedger,
    current_execution,
    execution_node,
    execution_run,
)
from mafin.tracing.store import stable_hash

__all__ = [
    "BASELINE_NAMES",
    "V2_BASELINES",
    "BaselineName",
    "require_schema_support",
    "resolve_presentation",
    "run_baseline",
]

# Arms adapted to the v2 contract. B2 needs constraint-wise aggregation and the
# specialist arms need the v2 decomposition; both belong to M09 (after decision S1).
V2_BASELINES = ("r0", "b1", "b2", "x1", "b3h", "b3r", "b3n", "b3i", "b3s", "b4h", "b4r")


def resolve_presentation(packet: DiagnosisInput | None, presentation: str | None) -> str | None:
    """v2 packets need a presentation; one with notes must name it explicitly (OD-01)."""
    if packet is None:
        if presentation is not None:
            raise ValueError("presentations apply only to v2 diagnosis packets")
        return None
    if presentation is None:
        if packet.notes is not None:
            raise ValueError("this packet has notes; choose presentation structured or notes")
        return "structured"
    if presentation not in PRESENTATIONS:
        raise ValueError(f"unknown presentation {presentation!r}")
    if presentation == "notes" and packet.notes is None:
        raise ValueError("the notes presentation needs a packet with evidence notes")
    return presentation


def require_schema_support(baseline: str, input_schema_version: str) -> None:
    if input_schema_version != V1_INPUT_SCHEMA_VERSION and baseline not in V2_BASELINES:
        raise ValueError(
            f"Baseline {baseline!r} does not implement {input_schema_version}; "
            f"supported: {', '.join(V2_BASELINES)}. Running v1 prompts on a v2 packet "
            "would silently change the task."
        )
    if input_schema_version == V1_INPUT_SCHEMA_VERSION:
        spec = get_baseline_spec(baseline)
        if spec.topology == "rules" or spec.self_refine:
            raise ValueError(
                f"Baseline {baseline!r} exists only under the v2 contract; on a v1 input "
                "it would run a different arm than its name claims."
            )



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
        "total_llm_calls": metrics["llm_calls"],
        "calls_by_model": metrics["calls_by_model"],
        "debate_rounds_completed": 0,
        "debate_stopped_by": None,
        "cost_proxy_unit": "llm_call",
        "cost_proxy_value": metrics["llm_calls"],
    }


def _execution_summary_from_agent_metrics(metrics: list[dict[str, Any]]) -> dict[str, Any]:
    total_calls = sum(int(metric["llm_calls"]) for metric in metrics)
    calls_by_model: dict[str, int] = {}
    for metric in metrics:
        for model, calls in metric["calls_by_model"].items():
            calls_by_model[model] = calls_by_model.get(model, 0) + int(calls)

    return {
        "total_llm_calls": total_calls,
        "calls_by_model": calls_by_model,
        "debate_rounds_completed": 0,
        "debate_stopped_by": None,
        "cost_proxy_unit": "llm_call",
        "cost_proxy_value": total_calls,
        "max_concurrency": LLM_MAX_CONCURRENCY,
    }


def _invoke_agent(agent, *arguments, sample_index=None):
    agent.sample_index = sample_index
    with execution_node(agent.role):
        return agent.run_diagnosis(*arguments)


def _run_single_llm(
    *,
    baseline: BaselineName,
    state: dict[str, Any],
    model: str,
    self_consistency_samples: int,
) -> dict[str, Any]:
    if not get_baseline_spec(baseline).self_consistency:
        agent = SingleShotDiagnosisAgent(model=model, structured_reasoning=False)
        output = _invoke_agent(agent, state)
        summary = _execution_summary_from_agent(agent)
        return {
            "diagnosis": {
                "role": agent.role,
                "model": agent.model,
                "output": output.model_dump(),
            },
            "execution_summary": summary,
            "samples": [],
        }

    if LLM_MAX_CONCURRENCY <= 1 or self_consistency_samples <= 1:
        agent = SingleShotDiagnosisAgent(
            model=model, structured_reasoning=True, temperature=SELF_CONSISTENCY_TEMPERATURE
        )
        samples = [
            _invoke_agent(agent, state, sample_index=index)
            for index in range(self_consistency_samples)
        ]
        metrics = [agent.consume_runtime_metrics()]
    else:
        max_workers = min(LLM_MAX_CONCURRENCY, self_consistency_samples)

        def run_sample(_index: int):
            sample_agent = SingleShotDiagnosisAgent(
                model=model,
                structured_reasoning=True,
                temperature=SELF_CONSISTENCY_TEMPERATURE,
            )
            sample = _invoke_agent(sample_agent, state, sample_index=_index)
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
    summary = _execution_summary_from_agent_metrics(metrics)
    return {
        "diagnosis": {
            "role": "single_llm_self_consistency",
            "model": model,
            "output": output.model_dump(),
        },
        "execution_summary": summary,
        "samples": [sample.model_dump() for sample in samples],
    }


def v2_roles(spec, single_model: str, route: dict[str, str]) -> dict[str, str]:
    """Roles a v2 arm actually calls, with the model each one uses.

    The v1 role names (technical, sentiment, bull, bear...) do not run under this
    contract. Recording them would assert a model that was never called, which is the
    defect the per-arm route record exists to prevent.
    """
    if spec.topology == "rules":
        return {}
    if spec.self_refine:
        return {role: single_model for role in ("single_llm", "self_feedback", "self_revision")}
    if spec.topology != "specialists":
        return {SINGLE_ROLE: single_model}
    if spec.route_kind == "homogeneous":
        roles = {"family_analyst": single_model, MODERATOR_ROLE: single_model}
    else:
        # Families are per case, so the block records the table they draw from.
        roles = {f"family_analyst:{role}": route[role] for role in SPECIALIST_ROLES}
        roles[MODERATOR_ROLE] = route[MODERATOR_ROLE]
    if spec.enable_debate:
        roles["challenger"] = single_model if spec.route_kind == "homogeneous" else route["risk"]
    return roles


def _run_rule_control(*, packet: DiagnosisInput) -> dict[str, Any]:
    """The deterministic arm: no model call, so no attempt and no generated token."""
    started = time.perf_counter()
    with execution_node("rule_control"):
        output = diagnose_with_rules(packet)
    artifact = diagnosis_artifact(packet, output)
    ledger = current_execution()
    if ledger:
        ledger.postprocessing_seconds += time.perf_counter() - started
    return {
        "diagnosis": {
            "role": "rule_control",
            "model": None,
            "control_version": CONTROL_VERSION,
            **artifact,
        },
        "execution_summary": {
            "total_llm_calls": 0,
            "calls_by_model": {},
            "debate_rounds_completed": 0,
            "debate_stopped_by": None,
            "cost_proxy_unit": "llm_call",
            "cost_proxy_value": 0,
        },
        "samples": [],
    }


def _run_self_consistency_v2(
    *, packet: DiagnosisInput, model: str, presentation: str, samples: int,
) -> dict[str, Any]:
    """Self-consistency as a pure sample-count variation of the single agent.

    Prompt, temperature, presentation and permitted evidence are those of `b1`; only
    the number of samples and the constraint-wise aggregation differ. The v1 pair
    changed prompt and temperature as well, which confounded the comparison.
    """
    if LLM_MAX_CONCURRENCY <= 1 or samples <= 1:
        agent = ConstraintDiagnosisAgent(model=model)
        answers = [
            _invoke_agent(agent, packet, presentation, sample_index=index)
            for index in range(samples)
        ]
        metrics = [agent.consume_runtime_metrics()]
    else:
        def run_sample(index: int):
            sample_agent = ConstraintDiagnosisAgent(model=model)
            answer = _invoke_agent(sample_agent, packet, presentation, sample_index=index)
            return answer, sample_agent.consume_runtime_metrics()

        with ThreadPoolExecutor(max_workers=min(LLM_MAX_CONCURRENCY, samples)) as executor:
            futures = [
                executor.submit(copy_context().run, run_sample, index)
                for index in range(samples)
            ]
            results = [future.result() for future in futures]
        answers = [answer for answer, _ in results]
        metrics = [sample_metrics for _, sample_metrics in results]

    started = time.perf_counter()
    aggregate, votes = aggregate_constraint_wise(
        packet, answers, labels=[f"sample-{index + 1}" for index in range(len(answers))],
    )
    artifact = diagnosis_artifact(packet, aggregate)
    ledger = current_execution()
    if ledger:
        ledger.postprocessing_seconds += time.perf_counter() - started
    return {
        "diagnosis": {
            "role": "single_llm_self_consistency",
            "model": model,
            "aggregation": votes,
            **artifact,
        },
        "execution_summary": _execution_summary_from_agent_metrics(metrics),
        "samples": [answer.model_dump(mode="json") for answer in answers],
    }


def _run_family(
    *, packet: DiagnosisInput, presentation: str, family: str, check_ids: list[str],
    model: str, debate: bool, ablation: str = "", samples: int = 1,
) -> tuple[ModelDiagnosis, dict[str, Any], dict[str, Any]]:
    """One family's answer, optionally after a challenge and a revision.

    `isolated_evidence` restricts what this analyst sees; `samples` above one draws
    independent answers and aggregates them per check, the extra-inference control
    for debate (M10). The two never combine: an intervention is one factor.
    """
    view = restrict_packet(packet, family, check_ids) if ablation == "isolated_evidence" else packet
    analyst = FamilyAnalystAgent(family, model=model)
    if samples > 1:
        drawn = [
            _invoke_agent(analyst, view, presentation, check_ids, sample_index=index)
            for index in range(samples)
        ]
        answer, votes = aggregate_constraint_wise(
            view, drawn, labels=[f"sample-{index + 1}" for index in range(samples)],
        )
    else:
        answer = _invoke_agent(analyst, view, presentation, check_ids)
        votes = None
    report = analyst_report(packet, family, check_ids, answer)
    if votes is not None:
        report["aggregation"] = votes
    if ablation == "isolated_evidence":
        report["evidence_seen"] = [record.evidence_id for record in view.evidence]
    if debate:
        challenger = ChallengerAgent(model=model)
        challenge = _invoke_agent(challenger, packet, presentation, check_ids, answer)
        report["concerns"] = [concern.model_dump() for concern in challenge.concerns]
        if challenge.concerns:
            revised = analyst.revise(packet, presentation, check_ids, answer, challenge)
            report["revised"] = analyst_report(packet, family, check_ids, revised)
            answer = revised
        metrics = {
            "llm_calls": 0, "calls_by_model": {},
            **_merge_metrics(analyst.consume_runtime_metrics(),
                             challenger.consume_runtime_metrics()),
        }
    else:
        metrics = analyst.consume_runtime_metrics()
    return answer, report, metrics


def _merge_metrics(*metrics: dict[str, Any]) -> dict[str, Any]:
    calls_by_model: dict[str, int] = {}
    for metric in metrics:
        for model, calls in metric["calls_by_model"].items():
            calls_by_model[model] = calls_by_model.get(model, 0) + int(calls)
    return {
        "llm_calls": sum(int(metric["llm_calls"]) for metric in metrics),
        "calls_by_model": calls_by_model,
    }


def _run_decomposition_v2(
    *, baseline: BaselineName, packet: DiagnosisInput, presentation: str, single_model: str,
    samples: int = 1,
) -> dict[str, Any]:
    """Analysts per constraint family, then a moderator that assembles the record."""
    spec = get_baseline_spec(baseline)
    route = get_baseline_route(baseline, single_model=single_model).as_dict()
    assignments = families(packet)
    if spec.ablation == "merged_roles":
        # The role is removed, the information is not: one analyst, the same packet.
        assignments = {"all_checks": [item.check_id for item in packet.assessment_plan]}
    analyst_samples = samples if spec.self_consistency else 1
    # A homogeneous arm runs one model everywhere; a routed arm gives each family the
    # model of one declared role, in a fixed order, so the mapping is reproducible.
    role_order = list(SPECIALIST_ROLES)
    models = {
        family: (single_model if spec.route_kind == "homogeneous"
                 else route[role_order[index % len(role_order)]])
        for index, family in enumerate(assignments)
    }

    def run_one(family: str):
        return _run_family(
            packet=packet, presentation=presentation, family=family,
            check_ids=assignments[family], model=models[family], debate=spec.enable_debate,
            ablation=spec.ablation, samples=analyst_samples,
        )

    if LLM_MAX_CONCURRENCY <= 1 or len(assignments) <= 1:
        outcomes = [run_one(family) for family in assignments]
    else:
        with ThreadPoolExecutor(max_workers=min(LLM_MAX_CONCURRENCY, len(assignments))) as pool:
            futures = [
                pool.submit(copy_context().run, run_one, family) for family in assignments
            ]
            outcomes = [future.result() for future in futures]
    reports = {family: outcome[0] for family, outcome in zip(assignments, outcomes, strict=True)}
    handoff = {family: outcome[1] for family, outcome in zip(assignments, outcomes, strict=True)}

    moderator = ModeratorAgent(model=route[MODERATOR_ROLE] if spec.route_kind == "heterogeneous"
                               else single_model)
    final = _invoke_agent(moderator, packet, presentation, reports)
    started = time.perf_counter()
    artifact = diagnosis_artifact(packet, final)
    ledger = current_execution()
    if ledger:
        ledger.postprocessing_seconds += time.perf_counter() - started
    metrics = [outcome[2] for outcome in outcomes] + [moderator.consume_runtime_metrics()]
    return {
        "diagnosis": {
            "role": moderator.role,
            "model": moderator.model,
            "decomposition": {
                "prompt_version": DECOMPOSITION_PROMPT_VERSION,
                **({"review_prompt_version": REVIEW_PROMPT_VERSION} if spec.enable_debate else {}),
                "families": {family: assignments[family] for family in assignments},
                "models": models,
                "debate": spec.enable_debate,
                "ablation": spec.ablation or None,
                "analyst_samples": analyst_samples,
                "analysts": handoff,
                "moderator_deviations": moderator_deviations(reports, final),
            },
            **artifact,
        },
        "execution_summary": _execution_summary_from_agent_metrics(metrics),
        "samples": [],
    }


def _run_self_refine_v2(
    *, packet: DiagnosisInput, model: str, presentation: str,
) -> dict[str, Any]:
    """Generate, self-feedback and revise with one model (L09), up to the declared rounds."""
    author = ConstraintDiagnosisAgent(model=model)
    reviewer = SelfFeedbackAgent(model=model)
    reviser = SelfRevisionAgent(model=model)
    answer = _invoke_agent(author, packet, presentation)
    initial = answer
    rounds, stopped_by = [], "round_limit"
    for index in range(1, MAX_REFINE_ROUNDS + 1):
        feedback = _invoke_agent(reviewer, packet, presentation, answer)
        if not feedback.concerns:
            rounds.append(round_record(index, feedback, answer, None))
            stopped_by = "no_concerns"
            break
        revised = _invoke_agent(reviser, packet, presentation, answer, feedback)
        rounds.append(round_record(index, feedback, answer, revised))
        answer = revised

    started = time.perf_counter()
    artifact = diagnosis_artifact(packet, answer)
    ledger = current_execution()
    if ledger:
        ledger.postprocessing_seconds += time.perf_counter() - started
    metrics = [agent.consume_runtime_metrics() for agent in (author, reviewer, reviser)]
    return {
        "diagnosis": {
            "role": "self_refine",
            "model": model,
            "refinement": refinement_report(rounds, stopped_by),
            "initial_output": initial.model_dump(mode="json"),
            **artifact,
        },
        "execution_summary": _execution_summary_from_agent_metrics(metrics),
        "samples": [],
    }


def _run_single_v2(*, packet: DiagnosisInput, model: str, presentation: str) -> dict[str, Any]:
    agent = ConstraintDiagnosisAgent(model=model)
    output = _invoke_agent(agent, packet, presentation)
    summary = _execution_summary_from_agent(agent)
    verification_started = time.perf_counter()
    artifact = diagnosis_artifact(packet, output)
    ledger = current_execution()
    if ledger:
        ledger.postprocessing_seconds += time.perf_counter() - verification_started
    return {
        "diagnosis": {
            "role": agent.role,
            "model": agent.model,
            **artifact,
        },
        "execution_summary": summary,
        "samples": [],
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
    repetition_index: int = 1,
    plan_item_id: str | None = None,
    rerun_of: str | None = None,
    case_metadata: dict[str, Any] | None = None,
    presentation: str | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    if repetition_index < 1 or self_consistency_samples < 1:
        raise ValueError("repetition_index and self_consistency_samples must be positive")
    spec = get_baseline_spec(baseline)

    prepared_state = _prepare_state(state)
    packet = (
        DiagnosisInput.model_validate(prepared_state["diagnosis_input"])
        if prepared_state.get("diagnosis_input") is not None
        else None
    )
    presentation = resolve_presentation(packet, presentation)
    schema_metadata = (
        {
            "input_schema_version": packet.schema_version,
            "diagnosis_schema_version": OUTPUT_SCHEMA_VERSION,
            "assessment_policy_version": packet.assessment_policy_version,
            "input_sha256": input_digest(packet),
            "presentation": presentation,
            "diagnosis_prompt_version": PROMPT_VERSION,
            "notes_version": packet.notes.version if packet.notes else None,
        }
        if packet
        else {
            "input_schema_version": V1_INPUT_SCHEMA_VERSION,
            "diagnosis_schema_version": V1_OUTPUT_SCHEMA_VERSION,
        }
    )
    require_schema_support(baseline, schema_metadata["input_schema_version"])
    if packet is not None and packet.case_id != case_id:
        raise ValueError("run case_id must match the v2 packet")
    resolved_run_id = run_id or f"{case_id}_{baseline}_{uuid.uuid4().hex[:10]}"
    if resolved_run_id == rerun_of:
        raise ValueError("a rerun needs a new run_id")
    identity = {
        "execution_schema_version": EXECUTION_VERSION,
        "repetition_index": repetition_index, "plan_item_id": plan_item_id,
        "rerun_of": rerun_of, "case_metadata": case_metadata or {},
    }
    model_route = resolve_baseline_route(baseline, single_model=single_model)
    if packet is not None:
        model_route = {**model_route, "roles": v2_roles(
            spec, single_model, get_baseline_route(baseline, single_model=single_model).as_dict(),
        )}
    store = SQLiteTraceStore(trace_db_path) if trace_db_path else None
    if store:
        store.create_run(
            run_id=resolved_run_id,
            baseline=baseline,
            case_id=case_id,
            input_hash=stable_hash(prepared_state),
            model_route=model_route,
            metadata={"self_consistency_samples": self_consistency_samples,
                      **schema_metadata, **identity},
            manifest_id=manifest_id,
        )

    ledger = ExecutionLedger(LLM_MAX_CONCURRENCY)
    status = "ok"
    error = None
    caught = None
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
        with execution_run(ledger), trace_context:
            if packet is not None and spec.topology == "rules":
                result = _run_rule_control(packet=packet)
            elif packet is not None and spec.self_consistency and spec.topology == "single":
                result = _run_self_consistency_v2(
                    packet=packet, model=single_model, presentation=presentation,
                    samples=self_consistency_samples,
                )
            elif packet is not None and spec.self_refine:
                result = _run_self_refine_v2(
                    packet=packet, model=single_model, presentation=presentation,
                )
            elif packet is not None and spec.topology == "specialists":
                result = _run_decomposition_v2(
                    baseline=baseline, packet=packet, presentation=presentation,
                    single_model=single_model, samples=self_consistency_samples,
                )
            elif packet is not None:
                result = _run_single_v2(
                    packet=packet, model=single_model, presentation=presentation
                )
            elif spec.topology == "single":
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
    except (Exception, KeyboardInterrupt) as exc:
        status = "error"
        error = f"{type(exc).__name__}: {exc}"
        caught = exc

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
            "end_to_end_seconds": elapsed,
            "operational": ledger.summary(elapsed),
            "attempts": list(ledger.attempts),
            "node_measurements": list(ledger.nodes),
            "block_overloaded": ledger.overloaded.is_set(),
            **identity,
            **schema_metadata,
        }
    )
    # End-to-end time and the node-duration sum are different measures (M01-D07);
    # failed runs keep every measured attempt and completed node.
    summary = result.setdefault("execution_summary", {})
    summary.update({
        "total_llm_calls": len(ledger.attempts),
        "end_to_end_seconds": elapsed,
        "node_seconds_sum": result["operational"]["node_seconds_sum"],
    })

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

    if caught is not None and (raise_errors or isinstance(caught, KeyboardInterrupt)):
        raise caught
    return result
