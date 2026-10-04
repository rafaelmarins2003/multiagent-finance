"""Run the offline M06 authored verifier error analysis."""

import argparse
import json
from pathlib import Path

from mafin.research.verifier_audit import run_audit


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write the full report to this file")
    args = parser.parse_args()
    report = run_audit()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "results"}, indent=2))
    counts = report["contract_confusion"]
    return int(bool(counts["false_positive"] or counts["false_negative"]))


if __name__ == "__main__":
    raise SystemExit(main())
