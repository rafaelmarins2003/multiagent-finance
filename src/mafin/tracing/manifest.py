"""Manifesto de execução: tudo que pode mudar um número, gravado com o número.

Defeito D13: onze casos da execução enriquecida rodaram com concorrência 3 e
dez com 1, e as duas metades foram agregadas na mesma tabela de latência. O
envelope não estava errado — estava não registrado, o que é pior, porque nada
no artefato permitia notar.

Um campo obrigatório ausente é erro, não string vazia: um manifesto incompleto
que passa silenciosamente reintroduz exatamente o problema que ele existe para
impedir.
"""

from __future__ import annotations

import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from mafin.config import (
    DEBATE,
    DEFAULT_TEMPERATURE,
    LLM_MAX_CONCURRENCY,
    OLLAMA_HOST,
    OLLAMA_NUM_PREDICT,
    OLLAMA_REASONING,
    OLLAMA_TIMEOUT_SECONDS,
    STRUCTURED_OUTPUT_MAX_RETRIES,
    STRUCTURED_OUTPUT_MODE,
    STRUCTURED_OUTPUT_RETRY_BASE_SECONDS,
    STRUCTURED_OUTPUT_RETRY_MAX_SECONDS,
)
from mafin.tracing.store import stable_hash

# Campos cuja divergência impede agregar duas execuções na mesma estatística.
COMPARABILITY_BREAKING_FIELDS = (
    "llm_max_concurrency",
    "self_consistency_samples",
    "single_model",
    "debate_max_rounds",
    "debate_min_rounds",
    "debate_convergence_threshold",
    "structured_output_mode",
    "structured_output_max_retries",
    "ollama_num_predict",
    "temperature",
    "ollama_reasoning",
    "provider_host",
    "workload_hash",
    "git_commit",
)

# Divergem entre execuções por construção e não afetam comparabilidade.
BENIGN_FIELDS = (
    "manifest_id",
    "started_at",
    "finished_at",
    "repetition_index",
    "case_ids",
    "output_path",
    "trace_db",
)

REQUIRED_NON_NULL = (
    "git_commit",
    "provider_host",
    "llm_max_concurrency",
    "structured_output_mode",
    "structured_output_max_retries",
    "ollama_num_predict",
    "temperature",
    "debate_max_rounds",
    "debate_min_rounds",
    "input_path",
    "input_kind",
    "workload_hash",
    "baselines",
    "model_routes",
    "started_at",
)


class ManifestError(RuntimeError):
    """Manifesto incompleto ou inconsistente."""


def git_state() -> dict[str, Any]:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"], capture_output=True, text=True, check=True
            ).stdout.strip()
        )
        return {"git_commit": commit, "git_dirty": dirty}
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {"git_commit": None, "git_dirty": None}


def file_hash(path: str | Path | None) -> str | None:
    if path is None:
        return None
    target = Path(path)
    if not target.is_file():
        return None
    return stable_hash(target.read_text(encoding="utf-8"))


@dataclass
class RunManifest:
    """Configuração completa de uma invocação, compartilhada por seus runs."""

    manifest_id: str
    started_at: str
    input_path: str
    input_kind: str
    workload_hash: str | None
    baselines: list[str]
    model_routes: dict[str, Any]
    single_model: str
    self_consistency_samples: int
    case_ids: list[str]
    case_selection_seed: int | None
    repetition_index: int
    snapshot_as_of: str | None
    trace_db: str | None
    output_path: str | None
    git_commit: str | None = None
    git_dirty: bool | None = None
    provider_host: str = OLLAMA_HOST
    llm_max_concurrency: int = LLM_MAX_CONCURRENCY
    structured_output_mode: str = STRUCTURED_OUTPUT_MODE
    structured_output_max_retries: int = STRUCTURED_OUTPUT_MAX_RETRIES
    structured_output_retry_base_seconds: float = STRUCTURED_OUTPUT_RETRY_BASE_SECONDS
    structured_output_retry_max_seconds: float = STRUCTURED_OUTPUT_RETRY_MAX_SECONDS
    ollama_timeout_seconds: float = OLLAMA_TIMEOUT_SECONDS
    ollama_num_predict: int = OLLAMA_NUM_PREDICT
    ollama_reasoning: Any = OLLAMA_REASONING
    temperature: float = DEFAULT_TEMPERATURE
    debate_max_rounds: int = DEBATE.max_rounds
    debate_min_rounds: int = DEBATE.min_rounds
    debate_convergence_threshold: float = DEBATE.convergence_threshold
    finished_at: str | None = None
    notes: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def validate(self) -> None:
        missing = [
            name
            for name in REQUIRED_NON_NULL
            if getattr(self, name) is None or getattr(self, name) == ""
        ]
        if missing:
            raise ManifestError(
                "Manifesto incompleto: " + ", ".join(missing) + ". "
                "Um campo ausente reintroduz o defeito que o manifesto existe para impedir; "
                "preencha-o em vez de gravar vazio."
            )

    def comparability_signature(self) -> dict[str, Any]:
        data = self.as_dict()
        return {field_name: data[field_name] for field_name in COMPARABILITY_BREAKING_FIELDS}


def build_manifest(
    *,
    started_at: str,
    input_path: str,
    input_kind: str,
    baselines: list[str],
    model_routes: dict[str, Any],
    single_model: str,
    self_consistency_samples: int,
    case_ids: list[str],
    case_selection_seed: int | None,
    repetition_index: int,
    snapshot_as_of: str | None = None,
    trace_db: str | None = None,
    output_path: str | None = None,
    notes: dict[str, Any] | None = None,
) -> RunManifest:
    payload = {
        "started_at": started_at,
        "input_path": str(input_path),
        "input_kind": input_kind,
        "workload_hash": file_hash(input_path),
        "baselines": list(baselines),
        "model_routes": model_routes,
        "single_model": single_model,
        "self_consistency_samples": self_consistency_samples,
        "case_ids": list(case_ids),
        "case_selection_seed": case_selection_seed,
        "repetition_index": repetition_index,
        "snapshot_as_of": snapshot_as_of,
        "trace_db": trace_db,
        "output_path": output_path,
        "notes": notes or {},
        **git_state(),
    }
    manifest = RunManifest(manifest_id="", **payload)
    manifest.manifest_id = stable_hash(
        {key: value for key, value in manifest.as_dict().items() if key != "manifest_id"}
    )[:16]
    manifest.validate()
    return manifest


def compare_manifests(manifests: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Diferenças entre manifestos, separadas por efeito na comparabilidade."""
    breaking: dict[str, dict[str, Any]] = {}
    benign: dict[str, dict[str, Any]] = {}
    all_fields: set[str] = set()
    for manifest in manifests.values():
        all_fields.update(manifest)

    for field_name in sorted(all_fields):
        observed = {
            run_id: manifest.get(field_name) for run_id, manifest in manifests.items()
        }
        distinct = {stable_hash(value) for value in observed.values()}
        if len(distinct) <= 1:
            continue
        if field_name in COMPARABILITY_BREAKING_FIELDS:
            breaking[field_name] = observed
        elif field_name not in BENIGN_FIELDS:
            benign[field_name] = observed
        else:
            benign[field_name] = observed

    return {
        "comparable": not breaking,
        "comparability_breaking": breaking,
        "benign_differences": benign,
    }
