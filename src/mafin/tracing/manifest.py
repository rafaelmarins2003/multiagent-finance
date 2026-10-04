"""Versioned experiment plans, provenance and explicit comparability checks.

Unknown or missing configuration is not evidence of equivalence. Deliberately varied
fields need a recorded reason; changing a route is never silently benign. See
docs/research/execution-measurement.md for the field classification.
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
    SELF_CONSISTENCY_TEMPERATURE,
    STRUCTURED_OUTPUT_MAX_RETRIES,
    STRUCTURED_OUTPUT_MODE,
    STRUCTURED_OUTPUT_RETRY_BASE_SECONDS,
    STRUCTURED_OUTPUT_RETRY_MAX_SECONDS,
    normalize_ollama_model,
)
from mafin.diagnosis.inputs import INPUT_SCHEMA_VERSION
from mafin.diagnosis.rules import RULE_ENGINE_VERSION
from mafin.diagnosis.verification import VERIFIER_VERSION
from mafin.tracing.execution import EXECUTION_VERSION
from mafin.tracing.provenance import runtime_versions, source_snapshot
from mafin.tracing.store import stable_hash

# Fields whose difference prevents pooling runs into one statistic. Every field of
# a versioned manifest must be classified here or below; an unlisted difference is
# treated as breaking.
COMPARABILITY_BREAKING_FIELDS = (
    "llm_max_concurrency", "self_consistency_samples", "debate_max_rounds",
    "debate_min_rounds", "debate_convergence_threshold", "structured_output_mode",
    "structured_output_max_retries", "structured_output_retry_base_seconds",
    "structured_output_retry_max_seconds", "ollama_timeout_seconds", "ollama_num_predict",
    "temperature", "ollama_reasoning", "provider_host", "workload_hash",
    "diagnosis_schema_versions", "input_schema_versions", "assessment_policy_versions",
    "model_routes", "role_settings", "source_snapshot", "runtime_versions",
    "verifier_version", "rule_engine_version", "execution_schema_version",
    "manifest_schema_version", "retry_policy", "tool_policy", "execution_mode",
    "ordering_policy", "inference_seed_policy", "workload_generation_seed",
    "diagnosis_prompt_versions", "notes_versions",
)

# Compared per arm: an invocation running other arms is not a difference.
PER_ARM_FIELDS = ("model_routes", "role_settings")

# Expected to differ between invocations of one experiment, or informational only.
# The source snapshot, not the commit, identifies the executed code.
BENIGN_FIELDS = (
    "manifest_id", "started_at", "finished_at", "repetition_index", "repetitions",
    "case_ids", "output_path", "trace_db", "source_archive", "selected_inputs_path",
    "execution_schedule", "ordering_seed", "case_selection_seed", "block_status",
    "deviations", "baselines", "input_path", "input_kind", "snapshot_as_of", "notes",
    "git_commit", "git_dirty", "single_model", "case_metadata_source", "rerun_source",
    # Part of every v2 arm identity (for example b1@notes), so it cannot mix silently.
    "presentation",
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
    """Configuração registrada de uma invocação, compartilhada por seus runs."""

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
    input_schema_versions: list[str] = field(default_factory=list)
    diagnosis_schema_versions: list[str] = field(default_factory=list)
    assessment_policy_versions: list[str] = field(default_factory=list)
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
    manifest_schema_version: str = "mafin-run-manifest/2"
    execution_schema_version: str = EXECUTION_VERSION
    verifier_version: str = VERIFIER_VERSION
    rule_engine_version: str = RULE_ENGINE_VERSION
    source_snapshot: dict = field(default_factory=source_snapshot)
    runtime_versions: dict = field(default_factory=runtime_versions)
    role_settings: dict = field(default_factory=dict)
    retry_policy: dict = field(default_factory=lambda: {
        "max_attempts_includes_first": True, "native_fallback_uses_same_allowance": True,
        "backoff": "capped_exponential_no_jitter", "on_overload": "stop_block",
    })
    tool_policy: dict = field(default_factory=lambda: {
        "v1": "frozen_snapshot_views", "v2": "complete_packet_posthoc_verification_only",
        "live_acquisition": False,
    })
    execution_mode: str = "live"
    ordering_policy: str = "fixed"
    ordering_seed: int | None = None
    workload_generation_seed: int | None = None
    inference_seed_policy: str = "not_requested; hosted model determinism not claimed"
    execution_schedule: list[dict] = field(default_factory=list)
    repetitions: list[int] = field(default_factory=list)
    source_archive: str | None = None
    selected_inputs_path: str | None = None
    case_metadata_source: dict | None = None
    rerun_source: dict | None = None
    presentation: str | None = None
    diagnosis_prompt_versions: list[str] = field(default_factory=list)
    notes_versions: list[str] = field(default_factory=list)
    block_status: str = "planned"
    deviations: list[dict] = field(default_factory=list)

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
    input_schema_versions: list[str] | None = None,
    diagnosis_schema_versions: list[str] | None = None,
    assessment_policy_versions: list[str] | None = None,
    ordering_policy: str = "fixed",
    ordering_seed: int | None = None,
    workload_generation_seed: int | None = None,
    execution_schedule: list[dict] | None = None,
    source_archive: str | None = None,
    selected_inputs_path: str | None = None,
    execution_mode: str = "live",
    repetitions: list[int] | None = None,
    case_metadata_source: dict | None = None,
    rerun_source: dict | None = None,
    presentation: str | None = None,
    diagnosis_prompt_versions: list[str] | None = None,
    notes_versions: list[str] | None = None,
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
        "input_schema_versions": sorted(input_schema_versions or []),
        "diagnosis_schema_versions": sorted(diagnosis_schema_versions or []),
        "assessment_policy_versions": sorted(assessment_policy_versions or []),
        "notes": notes or {},
        "role_settings": {
            arm: {role: {
                "model": normalize_ollama_model(model),
                # Only legacy self-consistency changes temperature. V2 samples use
                # the identical task and temperature as B1 (including family samples).
                "temperature": SELF_CONSISTENCY_TEMPERATURE
                if route.get("self_consistency") and input_schema_versions != [INPUT_SCHEMA_VERSION]
                else DEFAULT_TEMPERATURE,
                "num_predict": OLLAMA_NUM_PREDICT, "reasoning": OLLAMA_REASONING,
                "inference_seed": None, "timeout_seconds": OLLAMA_TIMEOUT_SECONDS,
            } for role, model in route.get("roles", {}).items()}
            for arm, route in model_routes.items()
        },
        "ordering_policy": ordering_policy, "ordering_seed": ordering_seed,
        "workload_generation_seed": workload_generation_seed,
        "execution_schedule": execution_schedule or [], "source_archive": source_archive,
        "selected_inputs_path": selected_inputs_path, "execution_mode": execution_mode,
        "repetitions": list(repetitions or [repetition_index]),
        "case_metadata_source": case_metadata_source, "rerun_source": rerun_source,
        "presentation": presentation,
        "diagnosis_prompt_versions": sorted(diagnosis_prompt_versions or []),
        "notes_versions": sorted(notes_versions or []),
        **git_state(),
    }
    manifest = RunManifest(manifest_id="", **payload)
    manifest.manifest_id = stable_hash(
        {key: value for key, value in manifest.as_dict().items() if key != "manifest_id"}
    )[:16]
    manifest.validate()
    return manifest


def compare_manifests(
    manifests: dict[str, dict[str, Any]], *, declared_variations: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Strict comparison of versioned plans; legacy incompleteness stays visible.

    Declared variations annotate an intended intervention, not proof that it isolates
    a causal factor. Every declaration needs a rationale carried into the analysis.
    """
    declarations = declared_variations or {}
    if any(not reason.strip() for reason in declarations.values()):
        raise ManifestError("declared variations need a nonempty rationale")
    breaking, benign, deliberate = {}, {}, {}
    all_fields = set(COMPARABILITY_BREAKING_FIELDS)
    for manifest in manifests.values():
        all_fields.update(manifest)
    missing = {
        name: [key for key in COMPARABILITY_BREAKING_FIELDS if key not in manifest]
        for name, manifest in manifests.items()
    }
    def classify(key: str, observed: dict[str, Any]) -> None:
        if len({stable_hash(value) for value in observed.values()}) <= 1:
            return
        field_name = key.split(".", 1)[0]
        if field_name in declarations:
            deliberate[key] = {"reason": declarations[field_name], "values": observed}
        elif field_name in BENIGN_FIELDS:
            benign[key] = observed
        else:
            breaking[key] = observed

    for key in sorted(all_fields):
        if key in PER_ARM_FIELDS:
            arms = sorted({arm for m in manifests.values() for arm in (m.get(key) or {})})
            for arm in arms:
                classify(f"{key}.{arm}", {
                    name: m[key][arm] for name, m in manifests.items()
                    if isinstance(m.get(key), dict) and arm in m[key]
                })
            continue
        classify(key, {name: m.get(key, {"missing": True}) for name, m in manifests.items()})
    complete = not any(missing.values())
    return {
        "comparable": not breaking and complete,
        "comparability_breaking": breaking, "benign_differences": benign,
        "declared_variations": deliberate, "missing_comparability_fields": missing,
        "configuration_complete": complete,
    }
