"""Reproduction pipeline: golden fixture and failure modes (RAF-20, M07).

Expected numbers are computed by hand in the test. If an accounting rule changes
without a deliberate fixture update, it breaks here rather than in manuscript review.
"""

import json
import sqlite3
from pathlib import Path

import pytest

from mafin.analysis import (
    DatasetError,
    EnvelopeMismatchError,
    IncompleteCaseError,
    MissingTokenDataError,
    UnknownMetricError,
    UnpricedModelError,
    compute_metrics,
    emit_all,
    load_experiment,
    load_experiment_spec,
    load_tariffs,
)
from mafin.analysis.metrics import get_metric
from mafin.analysis.report import _pdf_escape
from mafin.analysis.tariffs import TariffError
from mafin.diagnosis import V1_OUTPUT_SCHEMA_VERSION
from mafin.tracing import build_manifest
from mafin.tracing.schedule import plan_item_id
from mafin.tracing.store import SQLiteTraceStore

TARIFFS = """
version = "test-1"

[[models]]
model = "m1"
input_usd_per_mtok = 1.0
output_usd_per_mtok = 2.0
source_url = "https://example.invalid/m1"
source_kind = "model_owner"
accessed = "2026-08-11"

[[models]]
model = "m2"
input_usd_per_mtok = 0.5
output_usd_per_mtok = 1.0
source_url = "https://example.invalid/m2"
source_kind = "reseller"
accessed = "2026-08-11"

[scenarios.expensive_m2.overrides.m2]
input_usd_per_mtok = 10.0
output_usd_per_mtok = 20.0
"""

EXPERIMENT = """
name = "fixture"
title = "Fixture dourada"
arms = ["a", "b"]
results = ["results/*.json"]
traces = ["traces/*.sqlite3"]
"""

MODELS = {"a": "m1", "b": "m2"}
CALLS = {
    # (arm, case): [(input_tokens, output_tokens, status), ...]
    ("a", "c1"): [(1000, 500, "ok")],
    ("a", "c2"): [(None, None, "retry_error"), (1000, 500, "ok")],
    ("b", "c1"): [(2000, 1000, "ok"), (2000, 1000, "ok")],
    ("b", "c2"): [(2000, 1000, "ok"), (2000, 1000, "ok")],
}
DIAGNOSES = {
    ("a", "c1"): ("atencao", ["p1", "p2"], ["n1"], "uma justificativa com cinco palavras"),
    ("a", "c2"): ("inconclusiva", ["p1"], ["n1"], "faltam dados"),
    ("b", "c1"): ("estavel", ["p1"], ["n1"], "ok ok"),
    ("b", "c2"): ("risco_elevado", ["p1"], ["n1"], "ok ok"),
}
LATENCIES = {("a", "c1"): 10.0, ("a", "c2"): 20.0, ("b", "c1"): 30.0, ("b", "c2"): 40.0}


def manifest_for(case_ids, schedule, **overrides):
    routes = {arm: {"roles": {"single_llm": model}} for arm, model in MODELS.items()}
    manifest = build_manifest(
        started_at="2026-09-13T00:00:00+00:00", input_path="pyproject.toml",
        input_kind="workload", baselines=["a", "b"], model_routes=routes, single_model="m1",
        self_consistency_samples=5, case_ids=case_ids, case_selection_seed=None,
        repetition_index=1, execution_schedule=schedule,
    ).as_dict()
    manifest.update(overrides)
    manifest["block_status"] = "completed"
    return manifest


def attempt(manifest, arm, index, tokens, status, *, run_id):
    input_tokens, output_tokens, _ = tokens
    usage = {} if input_tokens is None else {
        "input_tokens": input_tokens, "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
    }
    return {
        "attempt_id": f"{run_id}-{index}", "invocation_id": f"{run_id}-call",
        "attempt_index": index, "agent_role": "single_llm", "model": MODELS[arm],
        "method": "structured_json_manual", "status": status, "latency_seconds": 1.0,
        "backoff_seconds": 0.0, "prompt": "prompt", "system_prompt": "system",
        "usage_metadata": usage,
        "effective_settings": manifest["role_settings"][arm]["single_llm"],
    }


def row(manifest, arm, case, *, run_id, repetition=1, status="ok", rerun_of=None, calls=None):
    classification, positive, negative, justification = DIAGNOSES[(arm, case)]
    return {
        "run_id": run_id, "baseline": arm, "case_id": case, "status": status,
        "repetition_index": repetition, "rerun_of": rerun_of,
        "plan_item_id": plan_item_id(case, arm, repetition),
        "diagnosis_schema_version": V1_OUTPUT_SCHEMA_VERSION,
        "diagnosis": {"output": {
            "classification": classification, "positive_factors": positive,
            "negative_factors": negative, "justification": justification,
        }} if status == "ok" else None,
        "end_to_end_seconds": LATENCIES[(arm, case)],
        "attempts": [
            attempt(manifest, arm, index, tokens, tokens[2], run_id=run_id)
            for index, tokens in enumerate(calls or CALLS[(arm, case)], start=1)
        ],
    }


def build_fixture(root: Path, *, overrides: dict | None = None, experiment: str = EXPERIMENT):
    (root / "results").mkdir(parents=True, exist_ok=True)
    for case in ("c1", "c2"):
        schedule = [
            {"run_id": f"{case}_{arm}", "plan_item_id": plan_item_id(case, arm, 1),
             "case_id": case, "baseline": arm, "repetition_index": 1, "rerun_of": None}
            for arm in ("a", "b")
        ]
        manifest = manifest_for([case], schedule, **(overrides or {}).get(case, {}))
        payload = {
            "run_manifest": manifest,
            "results": [row(manifest, arm, case, run_id=f"{case}_{arm}") for arm in ("a", "b")],
        }
        (root / "results" / f"{case}.json").write_text(json.dumps(payload), encoding="utf-8")
    (root / "tariffs.toml").write_text(TARIFFS, encoding="utf-8")
    (root / "experiment.toml").write_text(experiment, encoding="utf-8")
    return root / "experiment.toml"


@pytest.fixture
def fixture_root(tmp_path):
    build_fixture(tmp_path)
    return tmp_path


def load_fixture(root: Path, **kwargs):
    return load_experiment(load_experiment_spec(root / "experiment.toml"), root=root, **kwargs)


def rewrite(root: Path, case: str, change):
    path = root / "results" / f"{case}.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    change(payload)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_golden_metrics_are_computed_exactly(fixture_root):
    data = load_fixture(fixture_root)
    metrics = compute_metrics(data, load_tariffs(fixture_root / "tariffs.toml"))

    arm_a = metrics["by_arm"]["a"]
    assert (arm_a["planned_items"], arm_a["completed_items"], arm_a["reruns"]) == (2, 2, 0)
    assert (arm_a["calls_total"], arm_a["calls_ok"], arm_a["failed_attempts"]) == (3, 2, 1)
    assert arm_a["failed_attempts_unmeasured_cost"] == 1
    # One attempt has no tokens: totals are unknown; the observed part is a lower bound.
    assert arm_a["tokens_total"] is None and arm_a["cost_usd_total"] is None
    assert arm_a["tokens_observed_total"] == 3000
    assert arm_a["cost_usd_observed_lower_bound"] == pytest.approx(0.004)
    assert arm_a["conclusive_rate"] == pytest.approx(50.0)
    assert arm_a["factors_avg"] == pytest.approx(2.5)
    assert arm_a["latency_mean_seconds"] == pytest.approx(15.0)
    assert arm_a["latency_p95_seconds"] == pytest.approx(19.5)

    arm_b = metrics["by_arm"]["b"]
    # 4 attempts x (2000 * 0.50 + 1000 * 1.00) / 1e6 = 0.002 each, over 2 planned items.
    assert arm_b["cost_usd_total"] == pytest.approx(0.008)
    assert arm_b["cost_usd_per_planned_item"] == pytest.approx(0.004)
    assert arm_b["tokens_per_planned_item"] == pytest.approx(6000)
    assert arm_b["conclusive_rate"] == pytest.approx(100.0)
    assert metrics["classifications"]["b"]["risco_elevado"] == 1
    assert metrics["classifications"]["a"]["inconclusiva"] == 1
    assert data.manifest_report["configuration_complete"] is True


def test_failed_attempts_are_counted_but_not_priced_as_zero(fixture_root):
    tariffs = load_tariffs(fixture_root / "tariffs.toml")
    metrics = compute_metrics(load_fixture(fixture_root), tariffs)
    arm_a = metrics["by_arm"]["a"]
    assert arm_a["failed_attempts"] == arm_a["failed_attempts_unmeasured_cost"] == 1
    assert arm_a["cost_usd_per_planned_item"] is None


def test_unpriced_model_aborts_instead_of_dropping_tokens(tmp_path):
    build_fixture(tmp_path)
    tariffs_path = tmp_path / "partial.toml"
    tariffs_path.write_text(TARIFFS.split("[[models]]\nmodel = \"m2\"")[0], encoding="utf-8")
    with pytest.raises(UnpricedModelError, match="m2"):
        compute_metrics(load_fixture(tmp_path), load_tariffs(tariffs_path))


def test_missing_case_in_one_arm_aborts_and_can_be_excluded_on_the_record(tmp_path):
    build_fixture(tmp_path)

    def drop_b(payload):
        payload["results"] = [r for r in payload["results"] if r["baseline"] != "b"]
        payload["run_manifest"]["execution_schedule"] = [
            item for item in payload["run_manifest"]["execution_schedule"]
            if item["baseline"] != "b"
        ]

    rewrite(tmp_path, "c2", drop_b)
    with pytest.raises(IncompleteCaseError, match="c2"):
        load_fixture(tmp_path)
    data = load_fixture(tmp_path, allow_incomplete=True)
    assert data.complete_case_ids == ["c1"]
    assert data.incomplete_cases == {"c2": ["b"]}


def test_planned_but_absent_runs_stay_in_the_accounting(fixture_root):
    rewrite(fixture_root, "c2", lambda p: p.update(
        results=[r for r in p["results"] if r["baseline"] != "b"]
    ))
    data = load_fixture(fixture_root)
    item = data.plan_items[("c2", "b", 1)]
    assert item["status"] == "not_run"
    metrics = compute_metrics(data, load_tariffs(fixture_root / "tariffs.toml"))
    assert (metrics["by_arm"]["b"]["planned_items"], metrics["by_arm"]["b"]["not_run_items"]) == (
        2, 1
    )


def test_repetitions_are_retained_and_reruns_linked(fixture_root):
    def add_runs(payload):
        manifest = payload["run_manifest"]
        failed = row(manifest, "a", "c1", run_id="c1_a_r2", repetition=2, status="error",
                     calls=[(None, None, "error")])
        rerun = row(manifest, "a", "c1", run_id="c1_a_r2_rerun", repetition=2,
                    rerun_of="c1_a_r2")
        second_b = row(manifest, "b", "c1", run_id="c1_b_r2", repetition=2)
        payload["results"].extend([failed, rerun, second_b])

    rewrite(fixture_root, "c1", add_runs)
    data = load_fixture(fixture_root)
    item = data.plan_items[("c1", "a", 2)]
    assert item["run_ids"] == ["c1_a_r2", "c1_a_r2_rerun"] and item["reruns"] == 1
    assert item["status"] == "ok" and data.plan_items[("c1", "a", 1)]["reruns"] == 0
    metrics = compute_metrics(data, load_tariffs(fixture_root / "tariffs.toml"))
    arm_a = metrics["by_arm"]["a"]
    assert (arm_a["planned_items"], arm_a["reruns"], arm_a["runs_executed"]) == (3, 1, 4)
    assert arm_a["failed_attempts"] == 2  # the failed run's attempt is still counted
    with pytest.raises(DatasetError, match="repeated repetitions"):
        _ = data.diagnoses


def test_unlinked_duplicate_runs_are_never_resolved_silently(fixture_root):
    def duplicate(payload):
        extra = dict(payload["results"][0], run_id="c1_a_again")
        extra["attempts"] = [dict(a, attempt_id="again-" + a["attempt_id"])
                             for a in extra["attempts"]]
        payload["results"].append(extra)

    rewrite(fixture_root, "c1", duplicate)
    with pytest.raises(DatasetError, match="without rerun_of"):
        load_fixture(fixture_root)


def test_conflicting_copies_of_a_run_are_rejected(fixture_root):
    source = json.loads((fixture_root / "results" / "c1.json").read_text())
    source["results"][0]["status"] = "error"
    (fixture_root / "results" / "c1_copy.json").write_text(json.dumps(source))
    with pytest.raises(DatasetError, match="never overwrite"):
        load_fixture(fixture_root)


def test_undeclared_configuration_changes_abort(tmp_path):
    concurrency = {"c2": {"llm_max_concurrency": 7}}
    build_fixture(tmp_path, overrides=concurrency)
    with pytest.raises(EnvelopeMismatchError, match="llm_max_concurrency"):
        load_fixture(tmp_path)
    with pytest.raises(EnvelopeMismatchError, match="llm_max_concurrency"):
        load_fixture(tmp_path, allow_envelope_mismatch=True)  # no blanket override

    declared = EXPERIMENT + '\n[declared_variations]\nllm_max_concurrency = "concurrency study"\n'
    build_fixture(tmp_path, overrides=concurrency, experiment=declared)
    data = load_fixture(tmp_path)
    assert "llm_max_concurrency" in data.manifest_report["declared_variations"]


def test_route_change_for_the_same_arm_is_breaking(tmp_path):
    build_fixture(tmp_path)

    def other_model(payload):
        manifest = payload["run_manifest"]
        manifest["model_routes"]["a"]["roles"]["single_llm"] = "m9"

    rewrite(tmp_path, "c2", other_model)
    with pytest.raises(EnvelopeMismatchError, match="model_routes.a"):
        load_fixture(tmp_path)


def test_actual_attempt_settings_must_match_the_manifest(fixture_root):
    def hotter(payload):
        payload["results"][0]["attempts"][0]["effective_settings"] = {
            **payload["results"][0]["attempts"][0]["effective_settings"], "temperature": 0.9,
        }

    rewrite(fixture_root, "c1", hotter)
    with pytest.raises(EnvelopeMismatchError, match="temperature"):
        load_fixture(fixture_root)


def test_inline_attempts_and_sqlite_copies_must_agree(fixture_root):
    payload = json.loads((fixture_root / "results" / "c1.json").read_text())
    run = payload["results"][0]
    (fixture_root / "traces").mkdir()
    store = SQLiteTraceStore(fixture_root / "traces" / "c1.sqlite3")
    store.create_run(run_id=run["run_id"], baseline="a", case_id="c1", input_hash="h",
                     model_route={})
    changed = {**run["attempts"][0], "usage_metadata": {
        "input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
    }}
    store.record_llm_call(
        run_id=run["run_id"], baseline="a", case_id="c1", agent_role="single_llm",
        model="m1", method="structured_json_manual", schema_name=None, status="ok",
        started_at="2026-09-13T00:00:00+00:00", latency_seconds=1.0, system_prompt="system",
        prompt="prompt", usage_metadata=changed["usage_metadata"],
        attempt_id=changed["attempt_id"], invocation_id="x", attempt_index=1, telemetry=changed,
    )
    with pytest.raises(DatasetError, match="conflicting copies"):
        load_fixture(fixture_root)


def test_successful_call_without_tokens_aborts(fixture_root):
    rewrite(fixture_root, "c1", lambda p: p["results"][0]["attempts"][0].update(
        usage_metadata={}
    ))
    with pytest.raises(MissingTokenDataError):
        load_fixture(fixture_root)
    assert load_fixture(fixture_root, allow_missing_tokens=True).case_ids == ["c1", "c2"]


LEGACY = """
name = "legacy"
title = "Legacy"
arms = ["a", "b"]
results = ["results/*.json"]
traces = ["traces/*.sqlite3"]
pre_manifest = true
allow_envelope_mismatch = true
envelope_mismatch_reason = "concurrency changed during the historical run"
"""


def build_legacy(root: Path, *, concurrency=None, duplicate=False):
    """Pre-manifest artifacts: a plan without configuration and calls only in SQLite."""
    (root / "results").mkdir(parents=True, exist_ok=True)
    (root / "traces").mkdir(parents=True, exist_ok=True)
    for case in ("c1", "c2"):
        store = SQLiteTraceStore(root / "traces" / f"{case}.sqlite3")
        rows = []
        runs = [(arm, f"{case}_{arm}", "ok") for arm in ("a", "b")]
        if duplicate and case == "c1":
            runs.insert(0, ("a", "c1_a_failed", "error"))
        for arm, run_id, status in runs:
            store.create_run(run_id=run_id, baseline=arm, case_id=case, input_hash="h",
                             model_route={})
            store.record_llm_call(
                run_id=run_id, baseline=arm, case_id=case, agent_role="single_llm",
                model=MODELS[arm], method="structured_json_manual", schema_name=None,
                status=status, started_at="2026-05-12T00:00:00+00:00", latency_seconds=1.0,
                system_prompt="system", prompt="prompt",
                usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            )
            store.record_baseline_result(
                run_id=run_id, baseline=arm, case_id=case, status=status, elapsed_seconds=12.0,
                diagnosis=None, execution_summary={}, result={},
            )
            classification, positive, negative, text = DIAGNOSES[(arm, case)]
            rows.append({"run_id": run_id, "baseline": arm, "case_id": case, "status": status,
                         "diagnosis": {"output": {"classification": classification,
                                                  "positive_factors": positive,
                                                  "negative_factors": negative,
                                                  "justification": text}}})
        plan = {"llm_max_concurrency": (concurrency or {}).get(case, 1)}
        (root / "results" / f"{case}.json").write_text(json.dumps({"plan": plan, "results": rows}))
    (root / "tariffs.toml").write_text(TARIFFS, encoding="utf-8")
    (root / "experiment.toml").write_text(LEGACY, encoding="utf-8")


def test_legacy_data_needs_pre_manifest_and_records_inferred_replacements(tmp_path):
    build_legacy(tmp_path, concurrency={"c2": 3}, duplicate=True)
    data = load_fixture(tmp_path)
    assert data.envelope_differences == {"llm_max_concurrency": [1, 3]}
    assert data.superseded_runs[0]["dropped_run_id"] == "c1_a_failed"
    assert data.plan_items[("c1", "a", None)]["final_run_id"] == "c1_a"
    # Legacy end-to-end time comes from baseline_results, never from node sums.
    assert data.runs["c1_a"]["end_to_end_seconds"] == 12.0

    (tmp_path / "experiment.toml").write_text(LEGACY.replace("pre_manifest = true", ""))
    with pytest.raises(EnvelopeMismatchError, match="incomplete execution manifests"):
        load_fixture(tmp_path)


def test_reseller_tariff_is_declared_in_the_caption(fixture_root):
    tariffs = load_tariffs(fixture_root / "tariffs.toml")
    note = tariffs.caption_note({"m1", "m2"})

    assert "m2" in note
    assert "revendedor" in note
    assert "m1" not in note.split("revendedor")[1]


def test_tariff_scenario_overrides_only_the_declared_model(fixture_root):
    default = load_tariffs(fixture_root / "tariffs.toml")
    scenario = load_tariffs(fixture_root / "tariffs.toml", scenario="expensive_m2")

    assert scenario.entries["m2"].input_usd_per_mtok == 10.0
    assert scenario.entries["m1"] == default.entries["m1"]
    with pytest.raises(TariffError, match="Cenário desconhecido"):
        load_tariffs(fixture_root / "tariffs.toml", scenario="inexistente")


def test_unknown_metric_is_rejected():
    with pytest.raises(UnknownMetricError):
        get_metric("acuracia_por_consenso")


def test_consensus_proxy_is_absent_and_documented_as_withdrawn(fixture_root):
    tariffs = load_tariffs(fixture_root / "tariffs.toml")
    metrics = compute_metrics(load_fixture(fixture_root), tariffs)

    serialized = json.dumps(metrics, ensure_ascii=False)
    assert "consensus_accuracy_proxy" in metrics["withdrawn_metrics"]
    assert "consensus_hits" not in serialized
    assert all("accuracy" not in key for arm in metrics["by_arm"].values() for key in arm)


def test_emitted_artifacts_carry_provenance_and_generated_axis_labels(fixture_root, tmp_path):
    data = load_fixture(fixture_root)
    tariffs = load_tariffs(fixture_root / "tariffs.toml")
    metrics = compute_metrics(data, tariffs)
    output = tmp_path / "out"

    emission = emit_all(
        data, metrics, tariffs, tables_dir=output / "tables", figures_dir=output / "figures",
        metrics_path=output / "metrics.json",
    )

    assert all(path.exists() for path in emission.artifacts)
    assert emission.provenance["cases"] == 2
    assert emission.provenance["tariffs"]["version"] == "test-1"
    assert len(emission.provenance["plan_items"]) == 4

    table = (output / "tables" / "comparacao.tex").read_text(encoding="utf-8")
    assert r"\label{tab:comparacao}" in table
    assert "gerado por" in table
    assert "revendedor" in table
    assert "--" in table  # arm a's unknown cost is not printed as zero

    figure_pdf = (output / "figures" / "cost_per_case.pdf").read_bytes()
    axis_label = _pdf_escape(get_metric("cost_usd_per_planned_item").axis_label)
    assert axis_label.encode("latin-1") in figure_pdf
    assert "desconhecido" in (output / "figures" / "cost_per_case.tex").read_text()

    csv_text = (output / "tables" / "operacional.csv").read_text(encoding="utf-8")
    assert csv_text.startswith("# gerado por")


def test_sqlite_rows_are_not_used_when_absent(fixture_root):
    """Inline attempts suffice; a trace pattern that matches nothing is not an error."""
    assert not (fixture_root / "traces").exists()
    assert load_fixture(fixture_root).calls


def test_legacy_sqlite_calls_are_read_when_results_have_no_attempts(tmp_path):
    build_legacy(tmp_path)
    data = load_fixture(tmp_path)
    assert len(data.calls) == 4 and {call["status"] for call in data.calls} == {"ok"}
    with sqlite3.connect(tmp_path / "traces" / "c1.sqlite3") as connection:
        connection.execute("DELETE FROM llm_calls WHERE run_id = 'c1_a'")
    with pytest.raises(DatasetError, match="sem contabilidade"):
        load_fixture(tmp_path)
