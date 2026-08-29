"""Manifesto de execução e armazenamento de prompt (RAF-19, defeitos D13 e D19)."""

import sqlite3

import pytest

from mafin.tracing import ManifestError, build_manifest, compare_manifests
from mafin.tracing.store import SQLiteTraceStore, stable_hash


def make_manifest(**overrides):
    payload = {
        "started_at": "2026-08-12T00:00:00+00:00",
        "input_path": "pyproject.toml",
        "input_kind": "workload",
        "baselines": ["b3r", "b4r"],
        "model_routes": {"b3r": {"roles": {"technical": "m1"}}},
        "single_model": "m1",
        "self_consistency_samples": 5,
        "case_ids": ["case-1"],
        "case_selection_seed": 7,
        "repetition_index": 1,
    }
    payload.update(overrides)
    return build_manifest(**payload)


def test_manifest_records_the_full_execution_envelope():
    manifest = make_manifest().as_dict()

    for field in (
        "llm_max_concurrency",
        "structured_output_mode",
        "structured_output_max_retries",
        "structured_output_retry_base_seconds",
        "ollama_num_predict",
        "temperature",
        "ollama_reasoning",
        "provider_host",
        "debate_max_rounds",
        "debate_min_rounds",
        "debate_convergence_threshold",
        "workload_hash",
        "case_selection_seed",
        "repetition_index",
        "git_commit",
    ):
        assert field in manifest, field
    assert manifest["workload_hash"], "o hash do arquivo de entrada precisa existir"


def test_missing_required_field_is_an_error_not_an_empty_string():
    with pytest.raises(ManifestError, match="input_path"):
        make_manifest(input_path="")


def test_manifest_id_changes_when_any_envelope_field_changes():
    baseline = make_manifest()
    same = make_manifest()
    different = make_manifest(self_consistency_samples=3)

    assert baseline.manifest_id == same.manifest_id
    assert baseline.manifest_id != different.manifest_id


def test_comparison_separates_breaking_from_benign_differences():
    first = make_manifest().as_dict()
    second = make_manifest().as_dict()
    # Relativo ao valor observado: o default vem do ambiente e não pode ser
    # assumido pelo teste.
    second["llm_max_concurrency"] = first["llm_max_concurrency"] + 1
    second["started_at"] = "2026-08-12T01:00:00+00:00"

    report = compare_manifests({"a": first, "b": second})

    assert report["comparable"] is False
    assert "llm_max_concurrency" in report["comparability_breaking"]
    assert "started_at" in report["benign_differences"]
    assert "llm_max_concurrency" not in report["benign_differences"]


def test_identical_envelopes_are_comparable():
    manifest = make_manifest().as_dict()
    other = {**manifest, "finished_at": "2026-08-12T02:00:00+00:00"}

    assert compare_manifests({"a": manifest, "b": other})["comparable"] is True


def test_prompt_text_is_stored_and_hashes_to_the_recorded_hash(tmp_path):
    """D19: guardar o hash do prompt não é guardar o prompt."""
    store = SQLiteTraceStore(tmp_path / "trace.sqlite3")
    store.create_run(
        run_id="run-1",
        baseline="b3r",
        case_id="case-1",
        input_hash="abc",
        model_route={"roles": {}},
        manifest_id="manifest-1",
    )
    store.record_llm_call(
        run_id="run-1",
        baseline="b3r",
        case_id="case-1",
        agent_role="technical",
        model="m1",
        method="structured_json_manual",
        schema_name="TechnicalAnalysisOutput",
        status="ok",
        started_at="2026-08-12T00:00:00+00:00",
        latency_seconds=1.0,
        system_prompt="você é um analista técnico",
        prompt="Carteira: PETR4 40%",
        backoff_seconds=12.5,
    )

    with sqlite3.connect(tmp_path / "trace.sqlite3") as connection:
        connection.row_factory = sqlite3.Row
        row = dict(connection.execute("select * from llm_calls").fetchone())

    assert row["prompt"] == "Carteira: PETR4 40%"
    assert row["system_prompt"] == "você é um analista técnico"
    assert row["prompt_hash"] == stable_hash("Carteira: PETR4 40%")
    assert row["backoff_seconds"] == pytest.approx(12.5)


def test_call_inputs_can_be_replayed_from_the_trace(tmp_path):
    store = SQLiteTraceStore(tmp_path / "trace.sqlite3")
    store.create_run(
        run_id="run-1",
        baseline="b3r",
        case_id="case-1",
        input_hash="abc",
        model_route={"roles": {}},
    )
    store.record_llm_call(
        run_id="run-1",
        baseline="b3r",
        case_id="case-1",
        agent_role="moderator",
        model="m1",
        method="structured_json_manual",
        schema_name="PortfolioDiagnosisOutput",
        status="ok",
        started_at="2026-08-12T00:00:00+00:00",
        latency_seconds=1.0,
        system_prompt="sistema",
        prompt="usuário",
    )

    replayed = store.fetch_call_inputs("run-1", 1)

    assert replayed["prompt"] == "usuário"
    assert replayed["system_prompt"] == "sistema"
    assert replayed["model"] == "m1"
    with pytest.raises(KeyError):
        store.fetch_call_inputs("run-1", 99)


def test_pre_d19_calls_report_that_the_prompt_is_unrecoverable(tmp_path):
    store = SQLiteTraceStore(tmp_path / "trace.sqlite3")
    store.create_run(
        run_id="run-1",
        baseline="b3r",
        case_id="case-1",
        input_hash="abc",
        model_route={"roles": {}},
    )
    store.record_llm_call(
        run_id="run-1",
        baseline="b3r",
        case_id="case-1",
        agent_role="moderator",
        model="m1",
        method="structured_json_manual",
        schema_name="PortfolioDiagnosisOutput",
        status="ok",
        started_at="2026-08-12T00:00:00+00:00",
        latency_seconds=1.0,
        system_prompt="sistema",
        prompt="usuário",
    )
    with sqlite3.connect(tmp_path / "trace.sqlite3") as connection:
        connection.execute("update llm_calls set prompt = null")

    with pytest.raises(KeyError, match="D19"):
        store.fetch_call_inputs("run-1", 1)


def test_schema_migration_adds_columns_to_an_existing_database(tmp_path):
    """Traces antigos continuam legíveis; as colunas novas entram por migração."""
    path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE experiment_runs (
                run_id TEXT PRIMARY KEY, baseline TEXT NOT NULL, case_id TEXT NOT NULL,
                created_at TEXT NOT NULL, input_hash TEXT, model_route_json TEXT,
                metadata_json TEXT
            );
            CREATE TABLE llm_calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
                baseline TEXT NOT NULL, case_id TEXT NOT NULL, agent_role TEXT NOT NULL,
                model TEXT NOT NULL, method TEXT NOT NULL, schema_name TEXT,
                status TEXT NOT NULL, started_at TEXT NOT NULL, latency_seconds REAL NOT NULL,
                prompt_hash TEXT NOT NULL, prompt_chars INTEGER NOT NULL,
                system_prompt_hash TEXT NOT NULL, system_prompt_chars INTEGER NOT NULL,
                response_chars INTEGER, raw_response_json TEXT, parsed_response_json TEXT,
                error TEXT, input_tokens INTEGER, output_tokens INTEGER, total_tokens INTEGER,
                response_metadata_json TEXT, created_at TEXT NOT NULL
            );
            INSERT INTO llm_calls (
                run_id, baseline, case_id, agent_role, model, method, status, started_at,
                latency_seconds, prompt_hash, prompt_chars, system_prompt_hash,
                system_prompt_chars, created_at
            ) VALUES ('old', 'b3', 'c1', 'technical', 'm1', 'manual', 'ok', 'then', 1.0,
                      'h', 10, 'h', 10, 'then');
            """
        )

    SQLiteTraceStore(path).ensure_schema()

    with sqlite3.connect(path) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(llm_calls)")}
        rows = connection.execute("select count(*) from llm_calls").fetchone()[0]
        tables = {
            row[0]
            for row in connection.execute("select name from sqlite_master where type='table'")
        }

    assert {"prompt", "system_prompt", "backoff_seconds", "prompt_truncated"} <= columns
    assert "manifest_id" in {
        row[1]
        for row in sqlite3.connect(path).execute("PRAGMA table_info(experiment_runs)")
    }
    assert "run_manifests" in tables
    assert rows == 1, "a migração não pode perder linhas existentes"


def test_manifest_is_persisted_in_the_trace(tmp_path):
    store = SQLiteTraceStore(tmp_path / "trace.sqlite3")
    manifest = make_manifest().as_dict()
    store.record_manifest(manifest)

    with sqlite3.connect(tmp_path / "trace.sqlite3") as connection:
        stored = connection.execute("select manifest_id from run_manifests").fetchone()

    assert stored[0] == manifest["manifest_id"]
