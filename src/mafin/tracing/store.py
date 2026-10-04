from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def stable_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def stable_hash(value: Any) -> str:
    payload = value if isinstance(value, str) else stable_json(value)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _json_or_none(value: Any) -> str | None:
    if value is None:
        return None
    return stable_json(value)



# Colunas acrescentadas depois que bancos já existiam. `ensure_schema` as aplica
# por migração para que traces antigos continuem legíveis.
_ADDED_COLUMNS = {
    "experiment_runs": (("manifest_id", "TEXT"),),
    "llm_calls": (
        ("system_prompt", "TEXT"),
        ("prompt", "TEXT"),
        ("prompt_truncated", "INTEGER"),
        ("backoff_seconds", "REAL"),
        ("attempt_id", "TEXT"),
        ("invocation_id", "TEXT"),
        ("attempt_index", "INTEGER"),
        ("telemetry_json", "TEXT"),
    ),
}


class SQLiteTraceStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)

    def ensure_schema(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path, timeout=30) as conn:
            conn.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS run_manifests (
                    manifest_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    manifest_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS experiment_runs (
                    run_id TEXT PRIMARY KEY,
                    baseline TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    input_hash TEXT,
                    model_route_json TEXT,
                    metadata_json TEXT
                );

                CREATE TABLE IF NOT EXISTS llm_calls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    baseline TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    agent_role TEXT NOT NULL,
                    model TEXT NOT NULL,
                    method TEXT NOT NULL,
                    schema_name TEXT,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    latency_seconds REAL NOT NULL,
                    prompt_hash TEXT NOT NULL,
                    prompt_chars INTEGER NOT NULL,
                    system_prompt_hash TEXT NOT NULL,
                    system_prompt_chars INTEGER NOT NULL,
                    response_chars INTEGER,
                    raw_response_json TEXT,
                    parsed_response_json TEXT,
                    error TEXT,
                    input_tokens INTEGER,
                    output_tokens INTEGER,
                    total_tokens INTEGER,
                    response_metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES experiment_runs(run_id)
                );

                CREATE TABLE IF NOT EXISTS baseline_results (
                    run_id TEXT NOT NULL,
                    baseline TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    elapsed_seconds REAL NOT NULL,
                    diagnosis_json TEXT,
                    execution_summary_json TEXT,
                    result_json TEXT,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (run_id, baseline, case_id),
                    FOREIGN KEY(run_id) REFERENCES experiment_runs(run_id)
                );

                CREATE INDEX IF NOT EXISTS idx_llm_calls_run_id ON llm_calls(run_id);
                CREATE INDEX IF NOT EXISTS idx_llm_calls_baseline ON llm_calls(baseline);
                CREATE INDEX IF NOT EXISTS idx_results_baseline ON baseline_results(baseline);
                """
            )
            self._migrate(conn)
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_attempt_id ON llm_calls(attempt_id) "
                "WHERE attempt_id IS NOT NULL"
            )

    @staticmethod
    def _migrate(conn: sqlite3.Connection) -> None:
        for table, columns in _ADDED_COLUMNS.items():
            existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            for name, column_type in columns:
                if name not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {column_type}")

    def record_manifest(self, manifest: dict[str, Any]) -> None:
        """Grava o manifesto da invocação uma vez, compartilhado por seus runs."""
        self.ensure_schema()
        with sqlite3.connect(self.db_path, timeout=30) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO run_manifests (manifest_id, created_at, manifest_json) "
                "VALUES (?, ?, ?)",
                (manifest["manifest_id"], utc_now_iso(), stable_json(manifest)),
            )

    def fetch_call_inputs(self, run_id: str, call_id: int) -> dict[str, Any]:
        """Reconstrói o que o modelo recebeu, sem passar pelo código que montou.

        Este é o teste real de auditabilidade: se o prompt não puder ser lido do
        trace, reexecutar uma chamada exige o snapshot mais a versão exata do
        código, que é o acoplamento que o trace deveria eliminar (D19).
        """
        with sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM llm_calls WHERE run_id = ? AND id = ?", (run_id, call_id)
            ).fetchone()
        if row is None:
            raise KeyError(f"Chamada {call_id} não encontrada em {run_id}.")
        record = dict(row)
        if record.get("prompt") is None:
            raise KeyError(
                f"Chamada {call_id} de {run_id} é anterior ao armazenamento de prompt (D19): "
                "só o hash foi gravado, e o texto não é recuperável."
            )
        return record

    def create_run(
        self,
        *,
        run_id: str,
        baseline: str,
        case_id: str,
        input_hash: str | None,
        model_route: dict[str, Any] | None,
        metadata: dict[str, Any] | None = None,
        manifest_id: str | None = None,
    ) -> None:
        self.ensure_schema()
        with sqlite3.connect(self.db_path, timeout=30) as conn:
            conn.execute(
                """
                INSERT INTO experiment_runs (
                    run_id, baseline, case_id, created_at, input_hash,
                    model_route_json, metadata_json, manifest_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    baseline,
                    case_id,
                    utc_now_iso(),
                    input_hash,
                    _json_or_none(model_route),
                    _json_or_none(metadata),
                    manifest_id,
                ),
            )

    def record_llm_call(
        self,
        *,
        run_id: str,
        baseline: str,
        case_id: str,
        agent_role: str,
        model: str,
        method: str,
        schema_name: str | None,
        status: str,
        started_at: str,
        latency_seconds: float,
        system_prompt: str,
        prompt: str,
        raw_response: Any = None,
        parsed_response: Any = None,
        error: str | None = None,
        usage_metadata: dict[str, Any] | None = None,
        response_metadata: dict[str, Any] | None = None,
        backoff_seconds: float = 0.0,
        attempt_id: str | None = None,
        invocation_id: str | None = None,
        attempt_index: int | None = None,
        telemetry: dict[str, Any] | None = None,
    ) -> None:
        usage_metadata = usage_metadata or {}
        raw_response_json = _json_or_none(raw_response)
        response_chars = len(raw_response_json or "")
        # The full prompt is stored; `prompt_truncated` stays for older databases,
        # whose prompts were capped at 200,000 characters.
        stored_prompt = prompt
        truncated = False
        with sqlite3.connect(self.db_path, timeout=30) as conn:
            conn.execute(
                """
                INSERT INTO llm_calls (
                    run_id, baseline, case_id, agent_role, model, method,
                    schema_name, status, started_at, latency_seconds,
                    prompt_hash, prompt_chars, system_prompt_hash,
                    system_prompt_chars, response_chars, raw_response_json,
                    parsed_response_json, error, input_tokens, output_tokens,
                    total_tokens, response_metadata_json, created_at,
                    system_prompt, prompt, prompt_truncated, backoff_seconds,
                    attempt_id, invocation_id, attempt_index, telemetry_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    baseline,
                    case_id,
                    agent_role,
                    model,
                    method,
                    schema_name,
                    status,
                    started_at,
                    latency_seconds,
                    stable_hash(prompt),
                    len(prompt),
                    stable_hash(system_prompt),
                    len(system_prompt),
                    response_chars,
                    raw_response_json,
                    _json_or_none(parsed_response),
                    error,
                    usage_metadata.get("input_tokens"),
                    usage_metadata.get("output_tokens"),
                    usage_metadata.get("total_tokens"),
                    _json_or_none(response_metadata),
                    utc_now_iso(),
                    system_prompt,
                    stored_prompt,
                    int(truncated),
                    round(float(backoff_seconds), 6),
                    attempt_id, invocation_id, attempt_index, _json_or_none(telemetry),
                ),
            )

    def record_baseline_result(
        self,
        *,
        run_id: str,
        baseline: str,
        case_id: str,
        status: str,
        elapsed_seconds: float,
        diagnosis: dict[str, Any] | None,
        execution_summary: dict[str, Any] | None,
        result: dict[str, Any] | None,
        error: str | None = None,
    ) -> None:
        with sqlite3.connect(self.db_path, timeout=30) as conn:
            conn.execute(
                """
                INSERT INTO baseline_results (
                    run_id, baseline, case_id, status, elapsed_seconds,
                    diagnosis_json, execution_summary_json, result_json, error, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    baseline,
                    case_id,
                    status,
                    elapsed_seconds,
                    _json_or_none(diagnosis),
                    _json_or_none(execution_summary),
                    _json_or_none(result),
                    error,
                    utc_now_iso(),
                ),
            )
