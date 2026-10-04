"""Execute the privately frozen final matrix after a passing clean-source preflight."""

import argparse
import json
import os
from pathlib import Path

import mafin
from mafin.research.main_execution import Supervisor, acquire_lock
from mafin.research.main_plan import load_main_plan
from mafin.research.main_results import final_report

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--report", type=Path,
                        help="Optionally write a new quality report after verified completion")
    args = parser.parse_args()
    if Path.cwd().resolve() != ROOT or not Path(mafin.__file__).resolve().is_relative_to(ROOT):
        raise SystemExit("Run inside the isolated checkout with its src on PYTHONPATH.")
    if not os.environ.get("OLLAMA_API_KEY"):
        raise SystemExit("Export OLLAMA_API_KEY in the process environment, outside artifacts.")
    plan = load_main_plan(ROOT)
    if args.report and args.report.exists():
        raise SystemExit("The requested report path already exists.")
    with acquire_lock(ROOT / "data/results/main-0.2/supervisor.lock") as lock:
        supervisor = Supervisor(ROOT, plan, args.preflight.resolve(), lock)
        supervisor.run()
        if supervisor.failure:
            raise SystemExit("Execution stopped for review; see operational status.json.")
        if args.report and (supervisor.directory / "completion.json").exists():
            report = final_report(ROOT)
            args.report.parent.mkdir(parents=True, exist_ok=True)
            with args.report.open("x") as stream:
                json.dump(report, stream, indent=2)
                stream.write("\n")
            print(f"Final analysis completed: {args.report}", flush=True)


if __name__ == "__main__":
    main()
