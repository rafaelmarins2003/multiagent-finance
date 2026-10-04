"""Score final outcomes after immutable completion, never while execution is active."""

import argparse
import json
from pathlib import Path

from mafin.research.main_execution import acquire_lock
from mafin.research.main_results import final_report

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New report file")
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Use a new output path; existing reports are preserved.")
    with acquire_lock(ROOT / "data/results/main-0.2/supervisor.lock"):
        report = final_report(ROOT)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print(f"Wrote final report: {args.output}")


if __name__ == "__main__":
    main()
