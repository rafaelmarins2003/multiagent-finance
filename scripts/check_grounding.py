"""Heuristically match diagnosis mentions against supplied frozen snapshots.

Runs offline when traces, results and snapshots are available; the legacy raw
inputs are absent from this checkout. Matching values does not verify their
entity, financial meaning or presence in the actual prompt. False positives
and false negatives are possible; this is not independent financial evaluation.

    uv run python scripts/check_grounding.py --experiment config/experiments/legacy_enriched.toml
    uv run python scripts/check_grounding.py --experiment ... --sample-ungrounded 25
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from mafin.analysis import DatasetError, load_experiment, load_experiment_spec
from mafin.analysis.grounding import (
    SnapshotIndex,
    Verdict,
    check_text,
    collect_strings,
    diagnosis_texts,
    summarize,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument(
        "--sample-ungrounded",
        type=int,
        default=0,
        help="Print this many flagged mentions for the manual false-positive audit.",
    )
    parser.add_argument("--seed", type=int, default=20260812)
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--allow-envelope-mismatch", action="store_true", default=True)
    parser.add_argument("--allow-missing-tokens", action="store_true", default=True)
    return parser.parse_args()


def load_snapshot_indexes(data: Any, root: Path) -> dict[str, SnapshotIndex]:
    """One index per case, from the snapshot each run recorded as its source."""
    indexes: dict[str, SnapshotIndex] = {}
    for case_id, arms in data.diagnoses.items():
        sources = {row.get("source") for row in arms.values() if row.get("source")}
        if len(sources) != 1:
            raise DatasetError(
                f"Caso {case_id} referencia {len(sources)} snapshots distintos: {sources}. "
                "A ancoragem exige que todos os braços tenham visto a mesma entrada."
            )
        path = root / str(sources.pop())
        if not path.exists():
            raise DatasetError(f"Snapshot ausente para {case_id}: {path}")
        indexes[case_id] = SnapshotIndex(json.loads(path.read_text(encoding="utf-8")))
    return indexes


def load_parsed_responses(
    trace_files: list[Path],
    run_ids: set[str],
) -> dict[str, list[dict[str, Any]]]:
    """Parsed output of every successful call, so grounding can be split per role."""
    by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in trace_files:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute(
                "select run_id, agent_role, parsed_response_json from llm_calls "
                "where status = 'ok' and parsed_response_json is not null"
            ).fetchall()
        finally:
            connection.close()
        for row in rows:
            if row["run_id"] not in run_ids:
                continue
            try:
                parsed = json.loads(row["parsed_response_json"])
            except json.JSONDecodeError:
                continue
            by_run[row["run_id"]].append({"agent_role": row["agent_role"], "parsed": parsed})
    return by_run


def main() -> None:
    args = parse_args()
    spec = load_experiment_spec(args.experiment)
    data = load_experiment(
        spec,
        root=args.root,
        allow_incomplete=args.allow_incomplete,
        allow_envelope_mismatch=args.allow_envelope_mismatch,
        allow_missing_tokens=args.allow_missing_tokens,
    )
    indexes = load_snapshot_indexes(data, args.root)
    run_ids = {row["run_id"] for arms in data.diagnoses.values() for row in arms.values()}
    parsed_by_run = load_parsed_responses(data.trace_files, run_ids)

    diagnosis_verdicts: dict[str, list[Verdict]] = defaultdict(list)
    role_verdicts: dict[str, dict[str, list[Verdict]]] = defaultdict(lambda: defaultdict(list))
    flagged: list[dict[str, Any]] = []

    for case_id, arms in data.diagnoses.items():
        index = indexes[case_id]
        for arm, row in arms.items():
            output = (row.get("diagnosis") or {}).get("output") or {}
            for text in diagnosis_texts(output):
                for verdict in check_text(text, index):
                    diagnosis_verdicts[arm].append(verdict)
                    if verdict.status == "ungrounded":
                        flagged.append(
                            {
                                "case_id": case_id,
                                "arm": arm,
                                "scope": "diagnosis",
                                "role": "moderator_or_single",
                                "kind": verdict.mention.kind,
                                "raw": verdict.mention.raw,
                                "context": verdict.mention.context,
                            }
                        )
            for call in parsed_by_run.get(row["run_id"], []):
                role = call["agent_role"]
                for text in collect_strings(call["parsed"]):
                    for verdict in check_text(text, index):
                        role_verdicts[arm][role].append(verdict)
                        if verdict.status == "ungrounded":
                            flagged.append(
                                {
                                    "case_id": case_id,
                                    "arm": arm,
                                    "scope": "role",
                                    "role": role,
                                    "kind": verdict.mention.kind,
                                    "raw": verdict.mention.raw,
                                    "context": verdict.mention.context,
                                }
                            )

    report = {
        "experiment": spec.name,
        "cases": len(data.case_ids),
        "method": {
            "index_scope": "snapshot completo; não restringe a comparação ao prompt efetivo. "
            "Traces atuais podem guardar texto, mas este verificador não o utiliza.",
            "direction_of_bias": "não estabelecida; pode produzir falsos positivos e negativos. "
            "Correspondência numérica não verifica entidade, unidade ou significado financeiro.",
        },
        "diagnosis": {
            arm: summarize(verdicts) for arm, verdicts in sorted(diagnosis_verdicts.items())
        },
        "by_role": {
            arm: {role: summarize(verdicts) for role, verdicts in sorted(roles.items())}
            for arm, roles in sorted(role_verdicts.items())
        },
    }

    output_path = args.output or Path("data/results") / f"{spec.name}_grounding.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"{spec.name}: {len(data.case_ids)} casos\n")
    print(f"{'braço':6} {'menções':>8} {'ancorad.':>9} {'derivad.':>9} {'infund.':>8} {'%':>7}")
    for arm, stats in report["diagnosis"].items():
        print(
            f"{arm:6} {stats['mentions']:8d} {stats['grounded']:9d} {stats['derived']:9d} "
            f"{stats['ungrounded']:8d} {stats['ungrounded_rate']:6.1f}%"
        )
    print("\npor papel (infundadas / menções):")
    for arm, roles in report["by_role"].items():
        cells = " ".join(
            f"{role}={stats['ungrounded']}/{stats['mentions']}" for role, stats in roles.items()
        )
        print(f"  {arm:5} {cells}")
    print(f"\nWrote {output_path}")

    if args.sample_ungrounded:
        random.Random(args.seed).shuffle(flagged)
        print(f"\n--- amostra para auditoria manual ({args.sample_ungrounded}) ---")
        for item in flagged[: args.sample_ungrounded]:
            print(
                f"[{item['arm']}/{item['role']}] {item['kind']} {item['raw']!r} :: "
                f"{item['context']}"
            )


if __name__ == "__main__":
    try:
        main()
    except DatasetError as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(3) from error
