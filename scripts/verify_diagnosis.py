"""Verify a saved v2 record against its exact input packet, without any LLM call."""

import argparse
import json
from pathlib import Path

from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.outputs import DiagnosisRecord
from mafin.diagnosis.verification import verify_record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, required=True, help="one DiagnosisInput JSON object")
    parser.add_argument(
        "--record", type=Path, required=True, help="one raw DiagnosisRecord JSON object",
    )
    parser.add_argument("--output", type=Path, required=True, help="separate verification artifact")
    parser.add_argument(
        "--replace-with-rules", action="store_true",
        help="also store an explicitly deterministic replacement; retain the original record",
    )
    args = parser.parse_args()
    if args.output.resolve() in {args.packet.resolve(), args.record.resolve()}:
        parser.error("output must differ from both inputs; raw evidence and records are preserved")
    packet = DiagnosisInput.model_validate_json(args.packet.read_text())
    raw = DiagnosisRecord.model_validate_json(args.record.read_text())
    report = verify_record(packet, raw, replace=args.replace_with_rules)
    artifact = {
        "format": "mafin-verified-artifact/1",
        "raw_record": raw.model_dump(mode="json"),
        "verification": report.model_dump(mode="json"),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n")
    print(f"Structured verification: {report.outcome}; prose: {report.prose_verification}")
    return {"passed": 0, "failed": 1, "unavailable": 2}[report.outcome]


if __name__ == "__main__":
    raise SystemExit(main())
