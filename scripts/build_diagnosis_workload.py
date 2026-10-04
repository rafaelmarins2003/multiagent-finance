"""Build a v2 diagnosis workload from M03 research input packets only.

The input file must validate as `mafin-reference-inputs/1`, so labels, the case
index or calibration files are rejected rather than converted. Write outputs under
`data/`, which is not committed.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from mafin.diagnosis.adapters import build_workload, from_reference_input
from mafin.research.reference import InputSet

DEFAULT_INPUTS = Path(__file__).resolve().parents[1] / "docs/research/reference/inputs.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-inputs", type=Path, default=DEFAULT_INPUTS)
    parser.add_argument("--case-id", action="append", default=[], help="Repeatable filter.")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    inputs = InputSet.model_validate_json(args.reference_inputs.read_text(encoding="utf-8"))
    cases = [case for case in inputs.cases if not args.case_id or case.case_id in args.case_id]
    missing = set(args.case_id) - {case.case_id for case in cases}
    if missing or not cases:
        raise SystemExit(f"No matching input packets for: {sorted(missing) or 'all'}")
    workload = build_workload(
        [from_reference_input(case) for case in cases], source=str(args.reference_inputs)
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(workload, ensure_ascii=False, indent=2) + "\n")
    print(f"Wrote {len(cases)} v2 diagnosis inputs to {args.output}")


if __name__ == "__main__":
    main()
