"""Reading blocks and sizing the main experiment from a pilot (M11).

The blocks here are produced by the deterministic control on real pilot cases, so the
figures are hand-checkable: the rule arm is reference-exact, an arm with one wrong
case is not, and the projection scales the spread those two produce.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from mafin.analysis.blocks import collect, declared_variations
from mafin.analysis.scoring import ScoringError, load_reference, score_run, summarize
from mafin.benchmark.release import RELEASES
from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.outputs import build_record
from mafin.diagnosis.rules import diagnose_deterministically
from mafin.tracing.schedule import build_schedule

DIRECTORY = RELEASES["0.2"].directory
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def pilot_cases():
    """Every case of four pilot portfolios, with its packet."""
    index = json.loads((DIRECTORY / "index.json").read_text())
    portfolios = [case["portfolio_id"] for case in index["cases"] if case["split"] == "pilot"]
    chosen = list(dict.fromkeys(portfolios))[:4]
    wanted = {case["case_id"] for case in index["cases"]
              if case["split"] == "pilot" and case["portfolio_id"] in chosen}
    workload = json.loads((DIRECTORY / "workload-pilot.json").read_text())
    return [(case["case_id"], DiagnosisInput.model_validate(case["diagnosis_input"]))
            for case in workload["cases"] if case["case_id"] in wanted]


def block(path, cases, arm, *, wrong=(), repetitions=(1,), rerun_source=None, reasoning=False,
          failed=False):
    """A results file whose runs answer with the rules, or with one broken check."""
    schedule = build_schedule([case_id for case_id, _ in cases], [arm], list(repetitions),
                              presentation="notes")
    if rerun_source:
        content = Path(rerun_source["path"]).read_bytes()
        previous = json.loads(content)["run_manifest"]["execution_schedule"]
        parents = {item["plan_item_id"]: item for item in previous}
        rerun_source = {**rerun_source, "sha256": hashlib.sha256(content).hexdigest()}
        for item in schedule:
            item["rerun_of"] = parents[item["plan_item_id"]]["run_id"]
    packets = dict(cases)
    results = []
    for item in schedule:
        answer = diagnose_deterministically(packets[item["case_id"]])
        if item["case_id"] in wrong:
            answer.checks[0].status = (
                "violated" if answer.checks[0].status != "violated" else "met"
            )
        record = build_record(packets[item["case_id"]], answer)
        results.append({
            "case_id": item["case_id"], "run_id": item["run_id"],
            "plan_item_id": item["plan_item_id"], "baseline": arm,
            "status": "error" if failed else "ok", "rerun_of": item["rerun_of"],
            "presentation": "notes", "end_to_end_seconds": 2.0,
            "execution_summary": {"total_llm_calls": 1},
            "operational": {"attempts": 1, "failed_attempts": int(failed),
                            "tokens": {"output_tokens": {"total": 100}}},
            "diagnosis": {"output": json.loads(record.model_dump_json())},
        })
    payload = {
        "run_manifest": {
            "manifest_id": f"{arm}-{path.stem}",
            "started_at": f"2026-09-17T0{len(results) % 9}:00:00",
            "execution_schedule": schedule, "baselines": [arm], "presentation": "notes",
            "ollama_reasoning": reasoning, "rerun_source": rerun_source,
        },
        "results": results,
    }
    path.write_text(json.dumps(payload, default=str), encoding="utf-8")
    return path


def test_two_blocks_of_one_arm_are_conflicting_copies_unless_one_is_a_rerun(tmp_path, pilot_cases):
    first = block(tmp_path / "first.json", pilot_cases, "b1", failed=True)
    second = block(tmp_path / "second.json", pilot_cases, "b1")
    with pytest.raises(ScoringError, match="already read"):
        collect([first, second])

    # A linked rerun of the same plan items is the one block allowed to supersede them.
    repeat = block(tmp_path / "rerun.json", pilot_cases, "b1",
                   rerun_source={"path": str(first)})
    items, manifests = collect([first, repeat])
    assert len(items["b1@notes"]) == len(pilot_cases)
    assert sorted(Path(name).name for name in manifests["b1@notes"]) == ["first.json", "rerun.json"]

    # Different repetitions of the same cases are different plan items, not copies.
    more = block(tmp_path / "more.json", pilot_cases, "b1", repetitions=(2, 3))
    items, _ = collect([first, more])
    assert len(items["b1@notes"]) == len(pilot_cases) * 3


def test_a_changed_execution_envelope_is_refused_until_it_is_declared(tmp_path, pilot_cases):
    base = block(tmp_path / "base.json", pilot_cases, "b1")
    other = block(tmp_path / "other.json", pilot_cases, "b1", repetitions=(2,), reasoning=True)
    with pytest.raises(ScoringError, match="ollama_reasoning"):
        collect([base, other])
    items, _ = collect([base, other], {"ollama_reasoning": "pilot compared both settings"})
    assert len(items["b1@notes"]) == len(pilot_cases) * 2
    with pytest.raises(ScoringError, match="needs a reason"):
        declared_variations(["ollama_reasoning="])


def test_linked_reruns_keep_all_spend_but_only_the_last_quality_outcome(tmp_path, pilot_cases):
    cases = pilot_cases[:1]
    first = block(tmp_path / "first.json", cases, "b1", failed=True)
    second = block(tmp_path / "second.json", cases, "b1", failed=True,
                   rerun_source={"path": str(first)})
    third = block(tmp_path / "third.json", cases, "b1", rerun_source={"path": str(second)})
    items, _ = collect([third, first, second])
    reference = load_reference(DIRECTORY, "pilot")
    planned, row = next(iter(items["b1@notes"].values()))
    score = score_run(row, reference, planned["case_id"], "b1@notes", 1)
    assert score.exact and score.outcome == "ok"
    assert (score.output_tokens, score.llm_calls, score.seconds, score.failed_attempts) == (
        300, 3, 6.0, 2,
    )
    assert summarize([score])["planned_items"] == 1
    # Reading does not rewrite the immutable run artifacts.
    assert json.loads(third.read_text())["results"][0]["operational"]["tokens"][
        "output_tokens"]["total"] == 100


def test_an_unexecuted_rerun_preserves_prior_expenditure_and_failure(tmp_path, pilot_cases):
    cases = pilot_cases[:1]
    first = block(tmp_path / "first.json", cases, "b1", failed=True)
    retry = block(tmp_path / "retry.json", cases, "b1", rerun_source={"path": str(first)})
    data = json.loads(retry.read_text())
    data["results"] = []
    retry.write_text(json.dumps(data))
    items, _ = collect([first, retry])
    planned, row = next(iter(items["b1@notes"].values()))
    score = score_run(row, load_reference(DIRECTORY, "pilot"), planned["case_id"], "b1@notes", 1)
    assert not score.exact and score.outcome == "error"
    assert (score.output_tokens, score.llm_calls, score.seconds) == (100, 1, 2.0)
    assert summarize([score])["budget"]["output_tokens_total"] == 100


def test_unknown_usage_in_a_predecessor_does_not_become_a_known_rerun_total(tmp_path, pilot_cases):
    first = block(tmp_path / "first.json", pilot_cases[:1], "b1", failed=True)
    data = json.loads(first.read_text())
    data["results"][0]["operational"]["tokens"]["output_tokens"]["total"] = None
    first.write_text(json.dumps(data))
    retry = block(tmp_path / "retry.json", pilot_cases[:1], "b1", rerun_source={"path": str(first)})
    items, _ = collect([first, retry])
    planned, row = next(iter(items["b1@notes"].values()))
    score = score_run(row, load_reference(DIRECTORY, "pilot"), planned["case_id"], "b1@notes", 1)
    assert score.exact and score.output_tokens is None
    assert summarize([score])["budget"]["output_tokens_unknown_items"] == 1


def test_an_unexecuted_original_can_resume_without_inventing_a_cost(tmp_path, pilot_cases):
    first = block(tmp_path / "first.json", pilot_cases[:1], "b1")
    data = json.loads(first.read_text())
    data["results"] = []
    first.write_text(json.dumps(data))
    retry = block(tmp_path / "retry.json", pilot_cases[:1], "b1", rerun_source={"path": str(first)})
    items, _ = collect([retry, first])
    planned, row = next(iter(items["b1@notes"].values()))
    score = score_run(row, load_reference(DIRECTORY, "pilot"), planned["case_id"], "b1@notes", 1)
    assert score.exact and (score.output_tokens, score.llm_calls, score.seconds) == (100, 1, 2.0)


@pytest.mark.parametrize("mutation", ["missing_parent", "wrong_digest", "wrong_link", "branch"])
def test_rerun_declarations_cannot_hide_unlinked_or_missing_history(
    tmp_path, pilot_cases, mutation,
):
    first = block(tmp_path / "first.json", pilot_cases[:1], "b1", failed=True)
    retry = block(tmp_path / "retry.json", pilot_cases[:1], "b1",
                  rerun_source={"path": str(first)})
    paths = [first, retry]
    data = json.loads(retry.read_text())
    if mutation == "missing_parent":
        paths = [retry]
    elif mutation == "wrong_digest":
        data["run_manifest"]["rerun_source"]["sha256"] = "0" * 64
    elif mutation == "wrong_link":
        data["run_manifest"]["execution_schedule"][0]["rerun_of"] = "another-run"
        data["results"][0]["rerun_of"] = "another-run"
    else:
        sibling = block(tmp_path / "sibling.json", pilot_cases[:1], "b1",
                        rerun_source={"path": str(first)})
        paths.append(sibling)
    retry.write_text(json.dumps(data))
    with pytest.raises(ScoringError):
        collect(paths)


def test_a_successful_case_cannot_be_replaced_with_a_rerun(tmp_path, pilot_cases):
    first = block(tmp_path / "first.json", pilot_cases[:1], "b1")
    retry = block(tmp_path / "retry.json", pilot_cases[:1], "b1", rerun_source={"path": str(first)})
    with pytest.raises(ScoringError, match="successful"):
        collect([first, retry])


def test_equal_filenames_in_different_folders_do_not_hide_an_envelope_change(tmp_path, pilot_cases):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    first = block(tmp_path / "a/result.json", pilot_cases[:1], "b1")
    second = block(tmp_path / "b/result.json", pilot_cases[:1], "b1",
                   repetitions=(2,), reasoning=True)
    with pytest.raises(ScoringError, match="ollama_reasoning"):
        collect([first, second])


def test_the_planner_reports_precision_variability_and_cost(tmp_path, pilot_cases):
    exact = block(tmp_path / "rules.json", pilot_cases, "b3h")
    # One portfolio answered wrongly, and only in one of three repetitions of its case.
    broken = tmp_path / "single.json"
    block(broken, pilot_cases, "b1", wrong={pilot_cases[0][0]}, repetitions=(1,))
    unstable = block(tmp_path / "single-more.json", pilot_cases, "b1", repetitions=(2, 3))
    report = tmp_path / "plan.json"
    process = subprocess.run(
        [sys.executable, "scripts/plan_main_experiment.py", str(exact), str(broken),
         str(unstable), "--split", "pilot", "--contrast", "b3h@notes", "b1@notes",
         "--portfolios", "4", "16", "--margins", "0.1", "--main-portfolios", "38",
         "--main-repetitions", "3", "--resamples", "300", "--json", str(report)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert "Precision of each arm" in process.stdout
    plan = json.loads(report.read_text())

    assert plan["arms"]["b3h@notes"]["interval"]["rate"] == 1.0
    assert plan["arms"]["b1@notes"]["interval"]["rate"] < 1.0
    stability = plan["arms"]["b1@notes"]["stability"]
    assert stability["cases_with_repetitions"] == len(pilot_cases)
    assert stability["unstable_cases"] == 1  # only the case answered wrongly once

    projection = plan["contrasts"][0]["projection"]
    widths = {row["portfolios"]: row["half_width"] for row in projection["projection"]}
    assert widths[16] == pytest.approx(widths[4] / 2)
    assert projection["portfolios_for_margin"][0]["margin"] == 0.1

    # 38 portfolios x 4 cases x 3 repetitions, at the measured 100 tokens per item.
    matrix = plan["candidate_matrix"]
    assert matrix["cases"] == 152 and matrix["plan_items_per_arm"] == 456
    assert plan["arms"]["b3h@notes"]["cost"]["projected_output_tokens"] == 45_600
    assert plan["arms"]["b3h@notes"]["cost"]["projected_hours"] == pytest.approx(456 * 2 / 10800)


def test_the_planner_refuses_a_case_outside_the_split(tmp_path, pilot_cases):
    results = block(tmp_path / "rules.json", pilot_cases, "b1")
    process = subprocess.run(
        [sys.executable, "scripts/plan_main_experiment.py", str(results),
         "--split", "development", "--resamples", "50"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert process.returncode != 0
    assert "is not a development case" in process.stderr
