"""Carregamento e verificação do conjunto de execuções de um experimento.

Três defeitos do pipeline anterior são tratados aqui, e nenhum deles pode
degradar para aviso:

* D13 — execuções com envelopes diferentes (concorrência 3 e 1) foram agregadas
  na mesma tabela. Aqui, envelopes incompatíveis abortam a agregação a menos que
  o arquivo do experimento declare a exceção, e a declaração viaja para dentro
  de todo artefato emitido.
* Casos ausentes em algum braço eram descartados em silêncio, o que é uma
  exclusão seletiva não registrada. Aqui, abortam ou são reportados.
* A lista de arquivos de entrada estava embutida no script. Aqui, é declarada em
  arquivo versionado por experimento.
"""

from __future__ import annotations

import json
import sqlite3
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mafin.tracing.manifest import COMPARABILITY_BREAKING_FIELDS

# Uma lista só, definida junto do manifesto, serve tanto para execuções novas
# quanto para o `plan` legado: os nomes de campo coincidem de propósito.
COMPARABILITY_FIELDS = COMPARABILITY_BREAKING_FIELDS


class DatasetError(RuntimeError):
    """Erro de definição ou de integridade do conjunto de execuções."""


class IncompleteCaseError(DatasetError):
    """Um caso não está presente em todos os braços comparados."""


class EnvelopeMismatchError(DatasetError):
    """Execuções com envelopes incompatíveis seriam agregadas na mesma métrica."""


class MissingTokenDataError(DatasetError):
    """Uma chamada bem-sucedida não registrou tokens e o custo seria subestimado."""


@dataclass(frozen=True)
class ExperimentSpec:
    name: str
    title: str
    results: list[str]
    traces: list[str]
    arms: list[str]
    arm_labels: dict[str, str] = field(default_factory=dict)
    strip_case_prefixes: list[str] = field(default_factory=list)
    strip_case_suffixes: list[str] = field(default_factory=list)
    allow_envelope_mismatch: bool = False
    envelope_mismatch_reason: str = ""
    allow_incomplete_cases: bool = False
    pre_manifest: bool = False
    notes: str = ""

    def label(self, arm: str) -> str:
        return self.arm_labels.get(arm, arm.upper())

    def normalize_case_id(self, case_id: str) -> str:
        normalized = case_id
        for prefix in self.strip_case_prefixes:
            normalized = normalized.removeprefix(prefix)
        for suffix in self.strip_case_suffixes:
            normalized = normalized.removesuffix(suffix)
        return normalized


@dataclass
class ExperimentData:
    spec: ExperimentSpec
    diagnoses: dict[str, dict[str, dict[str, Any]]]
    calls: list[dict[str, Any]]
    envelopes: dict[str, dict[str, Any]]
    result_files: list[Path]
    trace_files: list[Path]
    superseded_runs: list[dict[str, str]]
    incomplete_cases: dict[str, list[str]]
    envelope_differences: dict[str, list[Any]]

    @property
    def case_ids(self) -> list[str]:
        return sorted(self.diagnoses)

    def models(self) -> set[str]:
        return {call["model"] for call in self.calls}

    def calls_for(self, arm: str) -> list[dict[str, Any]]:
        return [call for call in self.calls if call["arm"] == arm]


def load_experiment_spec(path: str | Path) -> ExperimentSpec:
    path = Path(path)
    if not path.exists():
        raise DatasetError(f"Definição de experimento não encontrada: {path}")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    for required in ("name", "results", "traces", "arms"):
        if required not in data:
            raise DatasetError(f"Campo obrigatório ausente em {path}: {required}")
    if data.get("allow_envelope_mismatch") and not data.get("envelope_mismatch_reason"):
        raise DatasetError(
            f"{path}: allow_envelope_mismatch exige envelope_mismatch_reason declarado."
        )
    return ExperimentSpec(
        name=data["name"],
        title=data.get("title", data["name"]),
        results=list(data["results"]),
        traces=list(data["traces"]),
        arms=list(data["arms"]),
        arm_labels=dict(data.get("arm_labels", {})),
        strip_case_prefixes=list(data.get("strip_case_prefixes", [])),
        strip_case_suffixes=list(data.get("strip_case_suffixes", [])),
        allow_envelope_mismatch=bool(data.get("allow_envelope_mismatch", False)),
        envelope_mismatch_reason=data.get("envelope_mismatch_reason", ""),
        allow_incomplete_cases=bool(data.get("allow_incomplete_cases", False)),
        pre_manifest=bool(data.get("pre_manifest", False)),
        notes=data.get("notes", ""),
    )


def _expand(patterns: list[str], root: Path) -> list[Path]:
    paths: list[Path] = []
    for pattern in patterns:
        matches = sorted(root.glob(pattern)) if any(ch in pattern for ch in "*?[") else [
            root / pattern
        ]
        for match in matches:
            if match.exists() and match not in paths:
                paths.append(match)
    return paths


def _envelope_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Campos de envelope conhecidos, a partir do manifesto ou do plano legado."""
    manifest = payload.get("run_manifest") or payload.get("plan") or {}
    return {key: manifest.get(key) for key in COMPARABILITY_FIELDS if key in manifest}


def load_experiment(
    spec: ExperimentSpec,
    *,
    root: Path = Path("."),
    allow_incomplete: bool = False,
    allow_envelope_mismatch: bool = False,
    allow_missing_tokens: bool = False,
) -> ExperimentData:
    result_files = _expand(spec.results, root)
    if not result_files:
        raise DatasetError(f"Nenhum arquivo de resultados encontrado para {spec.name}.")

    diagnoses: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    envelopes: dict[str, dict[str, Any]] = {}
    superseded: list[dict[str, str]] = []
    run_arm: dict[str, str] = {}

    for path in result_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        envelope = _envelope_from_payload(payload)
        for row in payload.get("results", []):
            arm = row["baseline"]
            if arm not in spec.arms:
                continue
            case_id = spec.normalize_case_id(row["case_id"])
            existing = diagnoses[case_id].get(arm)
            if existing is not None:
                loser, winner = (
                    (existing, row) if row.get("status") == "ok" else (row, existing)
                )
                superseded.append(
                    {
                        "case_id": case_id,
                        "arm": arm,
                        "kept_run_id": winner["run_id"],
                        "dropped_run_id": loser["run_id"],
                        "dropped_status": str(loser.get("status")),
                    }
                )
                if winner is existing:
                    continue
            diagnoses[case_id][arm] = row
            run_arm[row["run_id"]] = arm
            envelopes[row["run_id"]] = envelope

    incomplete = {
        case_id: sorted(set(spec.arms) - set(arms))
        for case_id, arms in diagnoses.items()
        if set(spec.arms) - set(arms)
    }
    if incomplete and not (allow_incomplete or spec.allow_incomplete_cases):
        listed = "; ".join(f"{case}: falta {', '.join(arms)}" for case, arms in incomplete.items())
        raise IncompleteCaseError(
            f"Casos ausentes em algum braço de {spec.name}: {listed}. "
            "Descartar casos incompletos em silêncio é exclusão seletiva; "
            "use --allow-incomplete para excluí-los de forma registrada."
        )
    for case_id in incomplete:
        diagnoses.pop(case_id)

    kept_run_ids = {row["run_id"] for arms in diagnoses.values() for row in arms.values()}
    envelope_differences = _envelope_differences(
        {run_id: envelope for run_id, envelope in envelopes.items() if run_id in kept_run_ids}
    )
    if envelope_differences and not (allow_envelope_mismatch or spec.allow_envelope_mismatch):
        raise EnvelopeMismatchError(
            f"Execuções de {spec.name} têm envelopes incompatíveis em "
            f"{', '.join(sorted(envelope_differences))}: {envelope_differences}. "
            "Agregar arms executados sob envelopes diferentes mistura o efeito medido "
            "com o efeito da configuração de execução."
        )

    trace_files = _expand(spec.traces, root)
    calls = _load_calls(trace_files, kept_run_ids, run_arm, spec)
    missing_tokens = [
        call for call in calls if call["status"] == "ok" and call["total_tokens"] is None
    ]
    if missing_tokens and not allow_missing_tokens:
        sample = missing_tokens[0]
        raise MissingTokenDataError(
            f"{len(missing_tokens)} chamada(s) com status ok sem contagem de tokens "
            f"(ex.: run {sample['run_id']}, papel {sample['agent_role']}). "
            "Tratá-las como zero subestima o custo; use --allow-missing-tokens para "
            "prosseguir com a contagem reportada nos artefatos."
        )

    return ExperimentData(
        spec=spec,
        diagnoses={case: dict(arms) for case, arms in sorted(diagnoses.items())},
        calls=calls,
        envelopes=envelopes,
        result_files=result_files,
        trace_files=trace_files,
        superseded_runs=superseded,
        incomplete_cases=incomplete,
        envelope_differences=envelope_differences,
    )


def _envelope_differences(envelopes: dict[str, dict[str, Any]]) -> dict[str, list[Any]]:
    observed: dict[str, set[Any]] = defaultdict(set)
    for envelope in envelopes.values():
        for key, value in envelope.items():
            observed[key].add(json.dumps(value, sort_keys=True, default=str))
    return {
        key: sorted(json.loads(value) for value in values)
        for key, values in observed.items()
        if len(values) > 1
    }


def _load_calls(
    trace_files: list[Path],
    run_ids: set[str],
    run_arm: dict[str, str],
    spec: ExperimentSpec,
) -> list[dict[str, Any]]:
    if not trace_files:
        raise DatasetError(f"Nenhum arquivo de trace encontrado para {spec.name}.")
    calls: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for path in trace_files:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute(
                "select id, run_id, baseline, case_id, agent_role, model, status, "
                "latency_seconds, input_tokens, output_tokens, total_tokens "
                "from llm_calls"
            ).fetchall()
        finally:
            connection.close()
        for row in rows:
            key = (str(path), row["id"])
            if row["run_id"] not in run_ids or key in seen:
                continue
            seen.add(key)
            calls.append(
                {
                    "run_id": row["run_id"],
                    "arm": run_arm[row["run_id"]],
                    "case_id": spec.normalize_case_id(row["case_id"]),
                    "agent_role": row["agent_role"],
                    "model": row["model"],
                    "status": row["status"],
                    "latency_seconds": row["latency_seconds"],
                    "input_tokens": row["input_tokens"],
                    "output_tokens": row["output_tokens"],
                    "total_tokens": row["total_tokens"],
                }
            )
    missing_runs = run_ids - {call["run_id"] for call in calls}
    if missing_runs:
        raise DatasetError(
            f"{len(missing_runs)} execução(ões) sem chamadas nos traces fornecidos "
            f"(ex.: {sorted(missing_runs)[0]}). Os traces declarados não cobrem os resultados."
        )
    return calls
