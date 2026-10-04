"""Load experiment runs keyed by run and plan item, without losing repetitions.

Every result row is a run. A plan item is one (case, arm, repetition); its runs form
a chain linked by `rerun_of`, and the chain's last run is the item's outcome. A
planned repetition and a rerun of a failed run are therefore different events.
Failed attempts, reruns, planned-but-absent runs and missing measurements remain in
the accounting; nothing is overwritten or silently replaced.

Versioned manifests must be complete and compatible. A difference in a controlled
field aborts unless the experiment declares it as a reasoned variation, and actual
per-attempt generation settings must match the manifest. Only a declared
`pre_manifest` legacy exploration may pool incomplete or mismatched envelopes, and
its inferred replacements are recorded (M01-D05, D06, D09, D13).
"""

from __future__ import annotations

import json
import sqlite3
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mafin.diagnosis import V1_OUTPUT_SCHEMA_VERSION
from mafin.tracing.manifest import compare_manifests
from mafin.tracing.store import stable_hash

SETTING_KEYS = ("model", "temperature", "num_predict", "reasoning", "inference_seed",
                "timeout_seconds")
TOKEN_KEYS = ("input_tokens", "output_tokens", "total_tokens")


def arm_identity(row: dict[str, Any]) -> str:
    """Arm label of a run: the baseline, plus the v2 evidence presentation when recorded."""
    presentation = row.get("presentation")
    return f"{row['baseline']}@{presentation}" if presentation else row["baseline"]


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
    declared_variations: dict[str, str] = field(default_factory=dict)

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
    runs: dict[str, dict[str, Any]]
    plan_items: dict[tuple[str, str, int | None], dict[str, Any]]
    calls: list[dict[str, Any]]
    envelopes: dict[str, dict[str, Any]]
    result_files: list[Path]
    trace_files: list[Path]
    superseded_runs: list[dict[str, Any]]
    incomplete_cases: dict[str, list[str]]
    incomplete_samples: list[dict[str, Any]]
    envelope_differences: dict[str, list[Any]]
    manifest_report: dict[str, Any]
    deviations: list[dict[str, Any]]
    duplicate_artifacts: list[str]

    @property
    def case_ids(self) -> list[str]:
        return sorted({case for case, _, _ in self.plan_items})

    @property
    def complete_case_ids(self) -> list[str]:
        """Cases whose every repetition has a plan item in every compared arm."""
        return sorted(set(self.case_ids) - set(self.incomplete_cases))

    def items_for(self, arm: str) -> list[dict[str, Any]]:
        return [item for (_, item_arm, _), item in sorted(
            self.plan_items.items(), key=lambda pair: (pair[0][0], pair[0][1], pair[0][2] or 0)
        ) if item_arm == arm]

    def final_run(self, item: dict[str, Any]) -> dict[str, Any]:
        return self.runs[item["final_run_id"]]

    @property
    def diagnoses(self) -> dict[str, dict[str, dict[str, Any]]]:
        """Final run per case and arm; only defined without repeated repetitions."""
        grouped: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        for (case, arm, _), item in self.plan_items.items():
            if arm in grouped[case]:
                raise DatasetError("repeated repetitions require plan_items, not diagnoses")
            grouped[case][arm] = self.final_run(item)
        return {case: dict(arms) for case, arms in sorted(grouped.items())}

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
        declared_variations=dict(data.get("declared_variations", {})),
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


def load_experiment(
    spec: ExperimentSpec,
    *,
    root: Path = Path("."),
    allow_incomplete: bool = False,
    allow_envelope_mismatch: bool = False,
    allow_missing_tokens: bool = False,
    operational_only: bool = False,
) -> ExperimentData:
    result_files = _expand(spec.results, root)
    if not result_files:
        raise DatasetError(f"Nenhum arquivo de resultados encontrado para {spec.name}.")
    runs, envelopes, duplicates = _load_runs(spec, result_files, operational_only)

    report = compare_manifests(
        _unique_manifests(envelopes), declared_variations=spec.declared_variations
    )
    differences = {
        key: list({stable_hash(v): v for v in values.values()}.values())
        for key, values in report["comparability_breaking"].items()
    }
    if not report["configuration_complete"] and not spec.pre_manifest:
        raise EnvelopeMismatchError(
            "incomplete execution manifests; only a declared pre_manifest legacy exploration "
            f"may use them: {report['missing_comparability_fields']}"
        )
    if differences and not spec.pre_manifest:
        raise EnvelopeMismatchError(
            f"incompatible execution envelopes in {', '.join(sorted(differences))}: "
            f"{differences}. Declare an intended variation with its reason; a blanket override "
            "is reserved for pre_manifest legacy data."
        )
    if differences and not (allow_envelope_mismatch or spec.allow_envelope_mismatch):
        raise EnvelopeMismatchError(
            f"Execuções de {spec.name} têm envelopes incompatíveis em "
            f"{', '.join(sorted(differences))}: {differences}. Agregar arms executados sob "
            "envelopes diferentes mistura o efeito medido com o da configuração de execução."
        )

    plan_items, superseded = _plan_items(spec, runs)
    incomplete_samples = _incomplete_samples(spec, plan_items)
    incomplete: dict[str, set[str]] = {}
    for sample in incomplete_samples:
        incomplete.setdefault(sample["case_id"], set()).update(sample["missing_arms"])
    incomplete_cases = {case: sorted(arms) for case, arms in sorted(incomplete.items())}
    if incomplete_cases and not (allow_incomplete or spec.allow_incomplete_cases):
        listed = "; ".join(f"{case}: falta {', '.join(a)}" for case, a in incomplete_cases.items())
        raise IncompleteCaseError(
            f"Casos ausentes em algum braço de {spec.name}: {listed}. Excluir em silêncio é "
            "exclusão seletiva; use --allow-incomplete para registrar a exclusão."
        )

    trace_files = _expand(spec.traces, root)
    calls = _load_calls(trace_files, runs, spec)
    _check_effective_settings(calls, runs, envelopes)
    missing_tokens = [
        call for call in calls
        if call["status"] == "ok" and any(call.get(key) is None for key in TOKEN_KEYS)
    ]
    if missing_tokens and not allow_missing_tokens:
        sample = missing_tokens[0]
        raise MissingTokenDataError(
            f"{len(missing_tokens)} chamada(s) com status ok sem contagem completa de tokens "
            f"(ex.: run {sample['run_id']}, papel {sample['agent_role']}); o total é "
            "desconhecido. Use --allow-missing-tokens para prosseguir com totais parciais."
        )
    return ExperimentData(
        spec=spec, runs=runs, plan_items=plan_items, calls=calls, envelopes=envelopes,
        result_files=result_files, trace_files=trace_files, superseded_runs=superseded,
        incomplete_cases=incomplete_cases, incomplete_samples=incomplete_samples,
        envelope_differences=differences, manifest_report=report,
        deviations=_deviations(envelopes), duplicate_artifacts=duplicates,
    )


def _load_runs(spec: ExperimentSpec, result_files: list[Path], operational_only: bool):
    runs: dict[str, dict[str, Any]] = {}
    envelopes: dict[str, dict[str, Any]] = {}
    duplicates: list[str] = []
    for path in result_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        manifest = payload.get("run_manifest") or payload.get("plan") or {}
        rows = list(payload.get("results", []))
        present = {row["run_id"] for row in rows}
        for planned in manifest.get("execution_schedule", []):
            if planned["run_id"] not in present:
                rows.append({
                    **planned, "status": "not_run", "diagnosis": None,
                    "not_run_reason": manifest.get("block_status", "absent from artifact"),
                })
        for original in rows:
            if arm_identity(original) not in spec.arms:
                continue
            row = dict(original)
            row["arm"] = arm_identity(original)
            schema = row.get("diagnosis_schema_version", V1_OUTPUT_SCHEMA_VERSION)
            if not operational_only and row["status"] != "not_run" and schema != (
                V1_OUTPUT_SCHEMA_VERSION
            ):
                raise DatasetError(
                    f"{path}: run {row['run_id']} has {schema}. The v1 metrics read "
                    "classifications; scoring v2 records belongs to M08. Use "
                    "operational_only for execution accounting."
                )
            row["case_id"] = spec.normalize_case_id(row["case_id"])
            row.setdefault("repetition_index", manifest.get("repetition_index"))
            row.setdefault("rerun_of", None)
            row.setdefault("case_metadata", {})
            row["result_file"] = str(path)
            run_id = row["run_id"]
            if run_id in runs:
                if stable_hash(_without_file(runs[run_id])) != stable_hash(_without_file(row)):
                    raise DatasetError(f"conflicting results for run_id {run_id}; never overwrite")
                duplicates.append(run_id)
                continue
            runs[run_id] = row
            envelopes[run_id] = manifest
    if not runs:
        raise DatasetError("no results or planned runs for the selected arms")
    return runs, envelopes, duplicates


def _without_file(row: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in row.items() if key != "result_file"}


def _plan_items(spec: ExperimentSpec, runs: dict[str, dict[str, Any]]):
    groups: dict[tuple, list[str]] = defaultdict(list)
    for run_id, row in runs.items():
        groups[(row["case_id"], row["arm"], row["repetition_index"])].append(run_id)
    items, superseded = {}, []
    for key, run_ids in sorted(groups.items(), key=lambda pair: str(pair[0])):
        chain, inferred = _chain(spec, key, run_ids, runs)
        if inferred:
            final = chain[-1]
            superseded.extend({
                "case_id": key[0], "arm": key[1], "repetition_index": key[2],
                "kept_run_id": final, "dropped_run_id": dropped,
                "dropped_status": runs[dropped]["status"],
                "basis": "pre_manifest runs without rerun_of; successful run kept",
            } for dropped in chain[:-1])
        items[key] = {
            "case_id": key[0], "arm": key[1], "repetition_index": key[2],
            "run_ids": chain, "final_run_id": chain[-1],
            "status": runs[chain[-1]]["status"], "reruns": len(chain) - 1,
            "inferred_chain": inferred,
        }
    return items, superseded


def _chain(spec, key, run_ids, runs) -> tuple[list[str], bool]:
    members = set(run_ids)
    for run_id in run_ids:
        parent = runs[run_id].get("rerun_of")
        if parent is not None and parent not in members:
            raise DatasetError(
                f"rerun {run_id} points to {parent}, which is absent or has another "
                "case, arm or repetition; its accounting would be lost"
            )
    roots = [run_id for run_id in run_ids if runs[run_id].get("rerun_of") is None]
    children: dict[str, list[str]] = defaultdict(list)
    for run_id in run_ids:
        if runs[run_id].get("rerun_of") is not None:
            children[runs[run_id]["rerun_of"]].append(run_id)
    if any(len(kids) > 1 for kids in children.values()):
        raise DatasetError(f"{key}: a run has more than one rerun")
    if len(roots) > 1:
        if not spec.pre_manifest or children:
            raise DatasetError(
                f"{key}: independent runs {sorted(roots)} share a case, arm and repetition "
                "without rerun_of; choosing one would be an unrecorded replacement"
            )
        ordered = sorted(roots, key=lambda run_id: runs[run_id]["status"] == "ok")
        return ordered, True
    if not roots:
        raise DatasetError(f"{key}: cyclic rerun references")
    chain = [roots[0]]
    while children.get(chain[-1]):
        chain.append(children[chain[-1]][0])
    if len(chain) != len(run_ids):
        raise DatasetError(f"{key}: runs outside a single rerun chain")
    return chain, False


def _incomplete_samples(spec: ExperimentSpec, plan_items: dict) -> list[dict[str, Any]]:
    arms_by_sample: dict[tuple, set[str]] = defaultdict(set)
    for case, arm, repetition in plan_items:
        arms_by_sample[(case, repetition)].add(arm)
    return [
        {"case_id": case, "repetition_index": repetition,
         "missing_arms": sorted(set(spec.arms) - arms)}
        for (case, repetition), arms in sorted(arms_by_sample.items(), key=str)
        if set(spec.arms) - arms
    ]


def _unique_manifests(envelopes: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    unique: dict[str, dict[str, Any]] = {}
    for run_id, manifest in envelopes.items():
        name = manifest.get("manifest_id") or f"legacy:{stable_hash(manifest)[:12]}"
        unique.setdefault(name, manifest)
        if stable_hash(unique[name]) != stable_hash(manifest):
            raise DatasetError(f"manifest {name} differs between result files (run {run_id})")
    return unique


def _deviations(envelopes: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    found = []
    for manifest in _unique_manifests(envelopes).values():
        status = manifest.get("block_status")
        if status not in (None, "completed") or manifest.get("deviations"):
            found.append({
                "manifest_id": manifest.get("manifest_id"), "block_status": status,
                "deviations": manifest.get("deviations", []),
            })
    return found


def _normalize_call(record: dict[str, Any], run: dict[str, Any]) -> dict[str, Any]:
    usage = record.get("usage_metadata") or {}
    return {
        **record, "arm": run["arm"], "case_id": run["case_id"],
        "repetition_index": run.get("repetition_index"),
        **{key: record.get(key, usage.get(key)) for key in TOKEN_KEYS},
    }


def _load_calls(trace_files: list[Path], runs: dict, spec: ExperimentSpec) -> list[dict]:
    calls: dict[Any, dict[str, Any]] = {}
    compared = ("run_id", "model", "status", *TOKEN_KEYS, "latency_seconds", "prompt",
                "system_prompt")

    def add(record: dict[str, Any], key: Any) -> None:
        normalized = _normalize_call(record, runs[record["run_id"]])
        if key in calls:
            # Inline and SQLite telemetry must describe exactly the same attempt.
            if any(calls[key].get(k) != normalized.get(k) for k in compared):
                raise DatasetError(f"conflicting copies of attempt {key}")
        else:
            calls[key] = normalized

    for run in runs.values():
        for record in run.get("attempts", []):
            add({**record, "run_id": run["run_id"]}, record["attempt_id"])
    if not trace_files and any("attempts" not in run and run["status"] != "not_run"
                               for run in runs.values()):
        raise DatasetError(f"Nenhum arquivo de trace encontrado para {spec.name}.")
    for path in trace_files:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute("SELECT * FROM llm_calls").fetchall()
            has_results = connection.execute(
                "SELECT name FROM sqlite_master WHERE name = 'baseline_results'"
            ).fetchone()
            results = (
                connection.execute("SELECT run_id, elapsed_seconds FROM baseline_results")
                .fetchall() if has_results else []
            )
        finally:
            connection.close()
        for result in results:
            # Legacy end-to-end time may be recoverable here; never a node-duration sum.
            if result["run_id"] in runs:
                runs[result["run_id"]].setdefault("end_to_end_seconds", result["elapsed_seconds"])
        for row in rows:
            record = dict(row)
            if record["run_id"] not in runs:
                continue
            if record.get("telemetry_json"):
                record = {**json.loads(record["telemetry_json"]), "run_id": record["run_id"]}
            add(record, record.get("attempt_id") or (str(path), record["id"]))
    covered = {call["run_id"] for call in calls.values()}
    missing = [
        run_id for run_id, row in runs.items()
        if row["status"] != "not_run" and run_id not in covered and "attempts" not in row
    ]
    if missing:
        raise DatasetError(
            f"{len(missing)} execução(ões) sem contabilidade de tentativas nos traces "
            f"fornecidos (ex.: {sorted(missing)[0]})."
        )
    return list(calls.values())


def _check_effective_settings(calls: list[dict], runs: dict, envelopes: dict) -> None:
    """Actual per-attempt settings must be those the manifest declared for the role."""
    for call in calls:
        actual = call.get("effective_settings")
        manifest = envelopes.get(call["run_id"], {})
        if actual is None or "role_settings" not in manifest:
            continue
        arm = runs[call["run_id"]]["baseline"]
        expected = manifest["role_settings"].get(arm, {}).get(call["agent_role"])
        if expected is None:
            raise EnvelopeMismatchError(
                f"attempt {call.get('attempt_id')} ran role {call['agent_role']!r}, which the "
                f"manifest does not declare for {arm}"
            )
        differing = {
            key: (expected.get(key), actual.get(key)) for key in SETTING_KEYS
            if expected.get(key) != actual.get(key)
        }
        if differing:
            raise EnvelopeMismatchError(
                f"attempt {call.get('attempt_id')} ({arm}/{call['agent_role']}) used settings "
                f"different from the manifest: {differing}"
            )
