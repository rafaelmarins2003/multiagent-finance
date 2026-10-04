"""Reproduce the disclosed M06 authored error analysis, never used by runtime arms.

Fixtures mutate authored reference reports or quote an identified source, with
labels written against the stipulations. They are development probes, not an
independent sample of model errors or a human annotation study.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from mafin.diagnosis.adapters import from_reference_input
from mafin.diagnosis.outputs import ModelDiagnosis, build_record
from mafin.diagnosis.verification import (
    VERIFIER_VERSION,
    SourceClaim,
    verify_record,
    verify_source_claim,
)
from mafin.research.reference import InputSet, ReferenceSet

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "docs/research/verifier/fixtures.json"
REFERENCE = ROOT / "docs/research/reference"


def apply_changes(data: dict, changes: list[dict]) -> dict:
    data = json.loads(json.dumps(data))
    for change in changes:
        target = data
        for part in change["path"][:-1]:
            target = target[part]
        last = change["path"][-1]
        if change.get("op") == "remove":
            if isinstance(target, list):
                target.pop(last)
            else:
                del target[last]
        else:
            target[last] = change["value"]
    return data


def authored_output(reference) -> dict:
    return {
        "observations": [o.model_dump(mode="json") for o in reference.observations],
        "checks": [
            {
                "check_id": c.check_id, "status": c.status,
                "observation_ids": c.observation_ids, "evidence_refs": c.support_sets[0],
                "gaps": [g.model_dump(mode="json") for g in c.unresolved_requirements],
                "rationale": c.rationale,
            } for c in reference.checks
        ],
        "explanation": "Diagnóstico autoral sintético usado como ponto de partida do teste.",
    }


def run_audit(fixtures_path: Path = FIXTURES) -> dict:
    fixture_bytes = fixtures_path.read_bytes()
    data = json.loads(fixture_bytes)
    if data["format"] != "mafin-verifier-fixtures/1":
        raise ValueError("not an M06 verifier fixture package")
    inputs = InputSet.model_validate_json((REFERENCE / "inputs.json").read_text())
    labels = ReferenceSet.model_validate_json((REFERENCE / "labels.json").read_text())
    packets = {case.case_id: from_reference_input(case) for case in inputs.cases}
    refs = {case.case_id: case for case in labels.cases}
    ids = [f["fixture_id"] for f in data["fixtures"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate verifier fixture ID")
    results = []
    for fixture in data["fixtures"]:
        packet = packets[fixture["case_id"]]
        if fixture["kind"] == "diagnosis":
            output = ModelDiagnosis.model_validate(apply_changes(
                authored_output(refs[packet.case_id]), fixture["changes"],
            ))
            report = verify_record(packet, build_record(packet, output))
            findings = [f for f in report.findings if f.severity == "error"]
        elif fixture["kind"] == "source_claim":
            record = next(e for e in packet.evidence if e.evidence_id == fixture["source_id"])
            claim = {key: getattr(record, key) for key in SourceClaim.model_fields
                     if hasattr(record, key)}
            claim = SourceClaim(
                **claim, claim_id=fixture["fixture_id"], evidence_refs=[record.evidence_id],
            ).model_dump(mode="json")
            findings = verify_source_claim(
                packet, SourceClaim.model_validate(apply_changes(claim, fixture["changes"])),
            )
        else:
            raise ValueError(f"unknown fixture kind: {fixture['kind']}")
        results.append({
            "fixture_id": fixture["fixture_id"], "kind": fixture["kind"],
            "contract_error": fixture["contract_error"], "flagged": bool(findings),
            "known_prose_error": fixture["known_prose_error"],
            "finding_codes": sorted({f.code for f in findings}),
        })
    counts = Counter()
    for result in results:
        expected, flagged = result["contract_error"], result["flagged"]
        key = (
            "true_positive" if expected and flagged
            else "false_negative" if expected
            else "false_positive" if flagged
            else "true_negative"
        )
        counts[key] += 1
    return {
        "format": "mafin-verifier-audit/1", "verifier_version": VERIFIER_VERSION,
        "fixtures_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
        "reference_inputs_sha256": hashlib.sha256(
            (REFERENCE / "inputs.json").read_bytes()
        ).hexdigest(),
        "reference_labels_sha256": hashlib.sha256(
            (REFERENCE / "labels.json").read_bytes()
        ).hexdigest(),
        "label_basis": data["label_basis"],
        "fixtures": len(results),
        "kinds": dict(sorted(Counter(r["kind"] for r in results).items())),
        "contract_confusion": {key: counts[key] for key in (
            "true_positive", "false_positive", "true_negative", "false_negative",
        )},
        "known_prose_errors_unassessed": sum(r["known_prose_error"] for r in results),
        "known_prose_errors_not_flagged": sum(
            r["known_prose_error"] and not r["flagged"] for r in results
        ),
        "results": results,
    }
