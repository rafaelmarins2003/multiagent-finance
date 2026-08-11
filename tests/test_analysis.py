"""Pipeline de reprodução: fixture dourada e modos de falha (RAF-20).

Os números esperados são calculados à mão no próprio teste. Se uma regra de
contabilidade mudar sem que a fixture seja atualizada de propósito, isto quebra
aqui, e não na revisão do artigo.
"""

import json
import sqlite3
from pathlib import Path

import pytest

from mafin.analysis import (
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

CALLS = {
    # (arm, case): [(model, input_tokens, output_tokens, status), ...]
    ("a", "c1"): [("m1", 1000, 500, "ok")],
    ("a", "c2"): [("m1", 1000, 500, "ok"), ("m1", None, None, "retry_error")],
    ("b", "c1"): [("m2", 2000, 1000, "ok"), ("m2", 2000, 1000, "ok")],
    ("b", "c2"): [("m2", 2000, 1000, "ok"), ("m2", 2000, 1000, "ok")],
}
DIAGNOSES = {
    ("a", "c1"): ("atencao", ["p1", "p2"], ["n1"], "uma justificativa com cinco palavras"),
    ("a", "c2"): ("inconclusiva", ["p1"], ["n1"], "faltam dados"),
    ("b", "c1"): ("estavel", ["p1"], ["n1"], "ok ok"),
    ("b", "c2"): ("risco_elevado", ["p1"], ["n1"], "ok ok"),
}
LATENCIES = {("a", "c1"): 10.0, ("a", "c2"): 20.0, ("b", "c1"): 30.0, ("b", "c2"): 40.0}


def build_fixture(root: Path, *, envelope_overrides: dict | None = None) -> Path:
    (root / "results").mkdir(parents=True, exist_ok=True)
    (root / "traces").mkdir(parents=True, exist_ok=True)
    overrides = envelope_overrides or {}

    for case in ("c1", "c2"):
        rows = []
        db_path = root / "traces" / f"{case}.sqlite3"
        store = SQLiteTraceStore(db_path)
        for arm in ("a", "b"):
            run_id = f"{case}_{arm}"
            classification, positive, negative, justification = DIAGNOSES[(arm, case)]
            store.create_run(
                run_id=run_id,
                baseline=arm,
                case_id=case,
                input_hash="hash",
                model_route={"baseline": arm, "roles": {}},
            )
            for model, input_tokens, output_tokens, status in CALLS[(arm, case)]:
                usage = (
                    {
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens,
                        "total_tokens": (input_tokens or 0) + (output_tokens or 0),
                    }
                    if input_tokens is not None
                    else {}
                )
                store.record_llm_call(
                    run_id=run_id,
                    baseline=arm,
                    case_id=case,
                    agent_role="single_llm",
                    model=model,
                    method="structured_json_manual",
                    schema_name="PortfolioDiagnosisOutput",
                    status=status,
                    started_at="2026-08-11T00:00:00+00:00",
                    latency_seconds=1.0,
                    system_prompt="system",
                    prompt="prompt",
                    usage_metadata=usage,
                )
            rows.append(
                {
                    "run_id": run_id,
                    "baseline": arm,
                    "case_id": case,
                    "status": "ok",
                    "diagnosis": {
                        "output": {
                            "classification": classification,
                            "positive_factors": positive,
                            "negative_factors": negative,
                            "justification": justification,
                        }
                    },
                    "execution_summary": {
                        "total_node_latency_seconds": LATENCIES[(arm, case)]
                    },
                }
            )
        payload = {
            "plan": {
                "llm_max_concurrency": overrides.get(case, {}).get("llm_max_concurrency", 1),
                "self_consistency_samples": 5,
                "single_model": "m1",
            },
            "results": rows,
        }
        (root / "results" / f"{case}.json").write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )

    (root / "tariffs.toml").write_text(TARIFFS, encoding="utf-8")
    experiment_path = root / "experiment.toml"
    experiment_path.write_text(EXPERIMENT, encoding="utf-8")
    return experiment_path


@pytest.fixture
def fixture_root(tmp_path):
    build_fixture(tmp_path)
    return tmp_path


def load_fixture(root: Path, **kwargs):
    spec = load_experiment_spec(root / "experiment.toml")
    return load_experiment(spec, root=root, **kwargs)


def test_golden_metrics_are_computed_exactly(fixture_root):
    data = load_fixture(fixture_root)
    metrics = compute_metrics(data, load_tariffs(fixture_root / "tariffs.toml"))

    arm_a = metrics["by_arm"]["a"]
    # 2 casos x (1000 * 1.00 + 500 * 2.00) / 1e6 = 0.002 por caso.
    assert arm_a["cost_usd_per_case"] == pytest.approx(0.002)
    assert arm_a["cost_usd_total"] == pytest.approx(0.004)
    assert arm_a["tokens_per_case"] == pytest.approx(1500)
    assert arm_a["calls_total"] == 3
    assert arm_a["calls_ok"] == 2
    assert arm_a["failed_attempts"] == 1
    assert arm_a["failed_attempts_unmeasured_cost"] == 1
    assert arm_a["conclusive_rate"] == pytest.approx(50.0)
    assert arm_a["factors_avg"] == pytest.approx(2.5)
    assert arm_a["latency_mean_seconds"] == pytest.approx(15.0)
    assert arm_a["latency_p95_seconds"] == pytest.approx(19.5)

    arm_b = metrics["by_arm"]["b"]
    # 4 chamadas x (2000 * 0.50 + 1000 * 1.00) / 1e6 = 0.002 cada.
    assert arm_b["cost_usd_per_case"] == pytest.approx(0.004)
    assert arm_b["tokens_per_case"] == pytest.approx(6000)
    assert arm_b["conclusive_rate"] == pytest.approx(100.0)
    assert metrics["classifications"]["b"]["risco_elevado"] == 1
    assert metrics["classifications"]["a"]["inconclusiva"] == 1


def test_failed_attempts_are_counted_but_not_priced_as_zero(fixture_root):
    """Custo desconhecido é reportado como desconhecido, não como zero."""
    data = load_fixture(fixture_root)
    metrics = compute_metrics(data, load_tariffs(fixture_root / "tariffs.toml"))

    arm_a = metrics["by_arm"]["a"]
    assert arm_a["failed_attempts"] == arm_a["failed_attempts_unmeasured_cost"] == 1
    assert arm_a["calls_total"] > arm_a["calls_ok"]


def test_unpriced_model_aborts_instead_of_dropping_tokens(tmp_path):
    """Defeito D4: um modelo sem tarifa não pode sumir da conta de custo."""
    build_fixture(tmp_path)
    tariffs_path = tmp_path / "partial.toml"
    tariffs_path.write_text(TARIFFS.split("[[models]]\nmodel = \"m2\"")[0], encoding="utf-8")
    data = load_fixture(tmp_path)

    with pytest.raises(UnpricedModelError, match="m2"):
        compute_metrics(data, load_tariffs(tariffs_path))


def test_missing_case_in_one_arm_aborts_and_can_be_excluded_on_the_record(tmp_path):
    build_fixture(tmp_path)
    path = tmp_path / "results" / "c2.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["results"] = [row for row in payload["results"] if row["baseline"] != "b"]
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(IncompleteCaseError, match="c2"):
        load_fixture(tmp_path)

    data = load_fixture(tmp_path, allow_incomplete=True)
    assert data.case_ids == ["c1"]
    assert data.incomplete_cases == {"c2": ["b"]}


def test_incompatible_envelopes_abort_before_being_pooled(tmp_path):
    build_fixture(tmp_path, envelope_overrides={"c2": {"llm_max_concurrency": 3}})

    with pytest.raises(EnvelopeMismatchError, match="llm_max_concurrency"):
        load_fixture(tmp_path)

    data = load_fixture(tmp_path, allow_envelope_mismatch=True)
    assert data.envelope_differences == {"llm_max_concurrency": [1, 3]}


def test_successful_call_without_tokens_aborts(tmp_path):
    build_fixture(tmp_path)
    db_path = tmp_path / "traces" / "c1.sqlite3"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "update llm_calls set input_tokens=null, output_tokens=null, total_tokens=null "
            "where run_id='c1_a'"
        )

    with pytest.raises(MissingTokenDataError):
        load_fixture(tmp_path)

    assert load_fixture(tmp_path, allow_missing_tokens=True).case_ids == ["c1", "c2"]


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
    data = load_fixture(fixture_root)
    metrics = compute_metrics(data, load_tariffs(fixture_root / "tariffs.toml"))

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
        data,
        metrics,
        tariffs,
        tables_dir=output / "tables",
        figures_dir=output / "figures",
        metrics_path=output / "metrics.json",
    )

    assert all(path.exists() for path in emission.artifacts)
    assert emission.provenance["cases"] == 2
    assert emission.provenance["tariffs"]["version"] == "test-1"

    table = (output / "tables" / "comparacao.tex").read_text(encoding="utf-8")
    assert r"\label{tab:comparacao}" in table
    assert "gerado por" in table
    assert "revendedor" in table

    figure_pdf = (output / "figures" / "cost_per_case.pdf").read_bytes()
    axis_label = _pdf_escape(get_metric("cost_usd_per_case").axis_label)
    assert axis_label.encode("latin-1") in figure_pdf

    csv_text = (output / "tables" / "operacional.csv").read_text(encoding="utf-8")
    assert csv_text.startswith("# gerado por")
