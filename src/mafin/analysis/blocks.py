"""Collect the plan items of one or more result blocks, by arm (M08, M11).

A block is one `run_baselines.py` results file. Scoring and planning both need the
same thing from it: every **planned** plan item with the run that answered it, or
`None` when none did, grouped by `baseline@presentation`.

Two rules keep a pooled read honest and are enforced here rather than in each script:

- Blocks of one arm must share an execution envelope. A difference in a
  comparability-breaking field aborts unless it is declared with a reason, because
  pooling it would mix the measured effect with the configuration.
- Only a rerun block (`--rerun-failed`, which links `rerun_source`) may supersede a
  plan item already read from another block. Two independent blocks over the same
  cases are conflicting copies, not a larger sample: keeping the latest would
  silently drop half the data.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mafin.analysis.dataset import arm_identity
from mafin.analysis.scoring import ScoringError
from mafin.tracing import compare_manifests

#: Per arm: plan item key -> (planned item, the run that answered it or None).
PlanItems = dict[str, dict[str, tuple[dict[str, Any], dict[str, Any] | None]]]


@dataclass
class _Run:
    planned: dict[str, Any]
    row: dict[str, Any] | None
    manifest: dict[str, Any]
    source_hash: str


def _resolve_chain(nodes: list[_Run]) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Use links, not input order or timestamps, and retain every execution's spend."""
    runs = {node.planned["run_id"]: node for node in nodes}
    if len(runs) != len(nodes):
        raise ScoringError("a run ID occurs in more than one supplied block")
    roots, children = [], {}
    for node in nodes:
        run_id = node.planned["run_id"]
        parent = node.planned.get("rerun_of")
        source = node.manifest.get("rerun_source")
        if parent is None:
            if source:
                raise ScoringError(f"rerun {run_id} declares a source but no parent run")
            roots.append(run_id)
            continue
        if parent not in runs:
            raise ScoringError(f"rerun {run_id}: parent is missing or belongs to another plan item")
        predecessor = runs[parent]
        if not source or source.get("sha256") != predecessor.source_hash:
            raise ScoringError(f"rerun {run_id}: source digest does not identify its parent block")
        if predecessor.row is not None and predecessor.row.get("status") == "ok":
            raise ScoringError(f"rerun {run_id}: a successful outcome cannot be replaced")
        if parent in children:
            raise ScoringError(f"run {parent} has more than one rerun; no branch may be selected")
        children[parent] = run_id
    if len(roots) > 1:
        raise ScoringError(
            "plan item was already read from an independent block without a rerun link"
        )
    if not roots:
        raise ScoringError("cyclic rerun links have no original run")
    chain, visited = [], set()
    current = roots[0]
    while current is not None:
        if current in visited:
            raise ScoringError("cyclic rerun links")
        visited.add(current)
        chain.append(runs[current])
        current = children.get(current)
    if len(chain) != len(nodes):
        raise ScoringError("runs outside the single declared rerun chain")
    final = chain[-1]
    if len(chain) == 1:
        return final.planned, final.row
    history = [node.row for node in chain if node.row is not None]
    if not history:
        return final.planned, None
    # This annotation is derived in memory; immutable result files are never rewritten.
    row = dict(final.row) if final.row is not None else {**final.planned, "status": "not_run"}
    row["_execution_history"] = history
    return final.planned, row


def result_files(paths: list[Path]) -> list[Path]:
    """Expand directories to the result files in them, skipping the input copies."""
    files = []
    for path in paths:
        if path.is_dir():
            files += [candidate for candidate in sorted(path.glob("*.json"))
                      if not candidate.name.endswith(".inputs.json")]
        else:
            files.append(path)
    return files


def declared_variations(declarations: list[str]) -> dict[str, str]:
    """`FIELD=REASON` declarations; a variation without a reason is refused."""
    variations = {}
    for declaration in declarations:
        field, _, reason = declaration.partition("=")
        if not reason.strip():
            raise ScoringError(f"--declare {declaration}: a declared variation needs a reason")
        variations[field.strip()] = reason.strip()
    return variations


def collect(
    paths: list[Path], variations: dict[str, str] | None = None,
) -> tuple[PlanItems, dict[str, dict[str, dict[str, Any]]]]:
    """Planned plan items by arm, with the manifests of the blocks behind them."""
    payloads = []
    for path in result_files(paths):
        content = path.read_bytes()
        payload = json.loads(content)
        if not isinstance(payload, dict) or "run_manifest" not in payload:
            raise ScoringError(f"{path}: not a run_baselines.py results file")
        payloads.append((path, payload, hashlib.sha256(content).hexdigest()))
    if not payloads:
        raise ScoringError("no results file was given")

    items: PlanItems = defaultdict(dict)
    groups: dict[tuple[str, str], list[_Run]] = defaultdict(list)
    manifests: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for path, payload, digest in payloads:
        manifest = payload["run_manifest"]
        rows = {row.get("plan_item_id") or row["run_id"]: row for row in payload["results"]}
        if len(rows) != len(payload["results"]):
            raise ScoringError(f"{path}: duplicate result rows for one plan item")
        planned_keys = set()
        for planned in manifest["execution_schedule"]:
            key = planned.get("plan_item_id") or planned["run_id"]
            if key in planned_keys:
                raise ScoringError(f"{path}: duplicate plan item in the execution schedule")
            planned_keys.add(key)
            row = rows.get(key)
            if row is not None:
                if "_execution_history" in row:
                    raise ScoringError(f"{path}: execution history must come from source blocks")
                for field in ("run_id", "case_id", "baseline", "repetition_index", "presentation"):
                    if field in row and row[field] != planned.get(field):
                        raise ScoringError(f"{path}: result {field} differs from its schedule")
                if row.get("rerun_of") != planned.get("rerun_of"):
                    raise ScoringError(f"{path}: result's rerun link differs from its schedule")
            arm = arm_identity(planned)
            groups[(arm, key)].append(_Run(planned, row, manifest, digest))
            # Basenames can repeat across stages; never let one hide another envelope.
            manifests[arm][str(path.resolve())] = manifest
        if set(rows) - planned_keys:
            raise ScoringError(f"{path}: results contain an unscheduled plan item")
    for (arm, key), nodes in groups.items():
        identity = {(node.planned["case_id"], node.planned["baseline"],
                     node.planned.get("repetition_index"), node.planned.get("presentation"))
                    for node in nodes}
        if len(identity) != 1:
            raise ScoringError(f"plan item {key} joins different cases, arms or repetitions")
        items[arm][key] = _resolve_chain(nodes)
    for arm, group in sorted(manifests.items()):
        report = compare_manifests(group, declared_variations=variations or {})
        breaking = sorted(report["comparability_breaking"])
        if breaking:
            raise ScoringError(
                f"{arm}: blocks differ in {', '.join(breaking)}. Read them separately or "
                "declare the variation with --declare FIELD=REASON."
            )
    return items, manifests
