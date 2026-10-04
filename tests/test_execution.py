"""Execution accounting (M07): attempts, schedules, blocks, reruns and manifests.

LLM calls are mocked. A fake provider answers v2 packets with the deterministic
rules, so these tests exercise real scheduling, tracing and loading code, not
model quality.
"""

import dataclasses
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

import mafin.agents.base as agent_base
from mafin.analysis import ExperimentSpec, compute_metrics, load_experiment, load_tariffs
from mafin.baselines.runner import run_baseline
from mafin.benchmark.release import RELEASE_DIR, RELEASES
from mafin.diagnosis.adapters import diagnosis_graph_state
from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.prompts import PROMPT_VERSION
from mafin.diagnosis.rules import diagnose_deterministically
from mafin.tracing import build_manifest, compare_manifests
from mafin.tracing.manifest import BENIGN_FIELDS, COMPARABILITY_BREAKING_FIELDS, RunManifest
from mafin.tracing.provenance import source_snapshot, write_source_archive
from mafin.tracing.schedule import (
    build_schedule,
    exclude_cases,
    rerun_schedule,
    select_cases,
    select_portfolios,
)
from scripts import run_baselines
from tests.diagnosis_fixtures import v2_packets

PILOT = RELEASE_DIR / "workload-pilot.json"
USAGE = {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}


class RuleProvider:
    """Answers each v2 prompt with the deterministic diagnosis of its packet."""

    def __init__(self):
        self.calls = 0
        self.failures: dict[int, Exception] = {}
        self.invalid: set[int] = set()
        self.prompts: list[str] = []

    def invoke(self, messages):
        self.calls += 1
        prompt = messages[-1].content
        self.prompts.append(prompt)
        if self.calls in self.failures:
            raise self.failures[self.calls]
        if self.calls in self.invalid:
            return AIMessage(content="not json", usage_metadata=USAGE)
        view = json.loads(prompt.split("Frozen diagnosis packet:\n", 1)[1].split(
            "\n\nReturn one entry", 1
        )[0])
        packet = DiagnosisInput(
            case_id="prompt", assessment_policy_version="equity-constraint-rubric/0.3", **view
        )
        return AIMessage(content=diagnose_deterministically(packet).model_dump_json(),
                         usage_metadata=USAGE)


@pytest.fixture
def provider(monkeypatch):
    fake = RuleProvider()
    monkeypatch.setattr(agent_base, "make_chat", lambda model, temperature=0: fake)
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MODE", "manual")
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MAX_RETRIES", 2)
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_RETRY_BASE_SECONDS", 0.0)
    return fake


def test_parse_retry_is_one_run_with_two_recorded_attempts(tmp_path, provider):
    provider.invalid = {1}
    packet = v2_packets()["dev-004"]
    db = tmp_path / "trace.sqlite3"
    result = run_baseline("b1", diagnosis_graph_state(packet), case_id="dev-004",
                          trace_db_path=str(db), single_model="m", raise_errors=True)
    attempts = result["attempts"]
    assert [a["status"] for a in attempts] == ["retry_error", "ok"]
    assert [a["attempt_index"] for a in attempts] == [1, 2]
    assert len({a["invocation_id"] for a in attempts}) == 1
    assert attempts[0]["error_kind"] == "parsing"
    operational = result["operational"]
    assert (operational["attempts"], operational["failed_attempts"]) == (2, 1)
    assert operational["tokens"]["total_tokens"]["total"] == 240
    assert result["end_to_end_seconds"] >= operational["sdk_invoke_seconds_sum"]
    assert operational["postprocessing_seconds"] > 0
    with sqlite3.connect(db) as connection:
        rows = connection.execute(
            "SELECT attempt_index, status, telemetry_json FROM llm_calls ORDER BY attempt_index"
        ).fetchall()
    assert [(r[0], r[1]) for r in rows] == [(1, "retry_error"), (2, "ok")]
    assert json.loads(rows[0][2])["attempt_id"] == attempts[0]["attempt_id"]


def test_overload_ends_the_block_without_retrying(tmp_path, provider):
    provider.failures = {1: RuntimeError("status code: 429 temporarily overloaded")}
    packet = v2_packets()["dev-004"]
    result = run_baseline("b1", diagnosis_graph_state(packet), case_id="dev-004",
                          trace_db_path=None, single_model="m")
    assert result["status"] == "error" and result["block_overloaded"] is True
    assert [a["error_kind"] for a in result["attempts"]] == ["overload"]
    assert provider.calls == 1


def test_orderings_are_deterministic_and_seeds_have_effect():
    fixed = build_schedule(["c1", "c2"], ["b1", "b2"], [1, 2])
    assert [(i["repetition_index"], i["case_id"], i["baseline"]) for i in fixed][:4] == [
        (1, "c1", "b1"), (1, "c1", "b2"), (1, "c2", "b1"), (1, "c2", "b2"),
    ]
    balanced = build_schedule(["c1", "c2"], ["b1", "b2"], [1], policy="counterbalanced")
    assert [i["baseline"] for i in balanced] == ["b1", "b2", "b2", "b1"]

    def order(seed):
        schedule = build_schedule(["c1", "c2", "c3"], ["b1", "b2"], [1, 2],
                                  policy="randomized", seed=seed)
        return [(i["case_id"], i["baseline"], i["repetition_index"]) for i in schedule]

    assert order(5) == order(5) and order(5) != order(6)
    with pytest.raises(ValueError, match="ordering seed"):
        build_schedule(["c1"], ["b1"], [1], policy="fixed", seed=5)
    with pytest.raises(ValueError, match="ordering seed"):
        build_schedule(["c1"], ["b1"], [1], policy="randomized")
    assert len({i["plan_item_id"] for i in fixed}) == len(fixed)


def test_case_selection_seed_requires_and_changes_a_sample():
    cases = list(range(20))
    assert select_cases(cases, 5, 1) == select_cases(cases, 5, 1) != select_cases(cases, 5, 2)
    with pytest.raises(ValueError, match="no effect"):
        select_cases(cases, None, 1)
    with pytest.raises(ValueError, match="requires"):
        select_cases(cases, 5, None)


def test_sampling_portfolios_keeps_every_case_of_the_chosen_ones(tmp_path, monkeypatch):
    cases = [{"case_id": f"c{index}"} for index in range(12)]
    portfolios = {f"c{index}": f"p{index // 2}" for index in range(12)}
    chosen = select_portfolios(cases, portfolios, 2, 11)
    assert len(chosen) == 4  # two portfolios, both cases of each
    assert len({portfolios[case["case_id"]] for case in chosen}) == 2
    assert chosen == select_portfolios(cases, portfolios, 2, 11)
    assert len({tuple(case["case_id"] for case in select_portfolios(cases, portfolios, 2, seed))
                for seed in range(6)}) > 1
    with pytest.raises(ValueError, match="requires"):
        select_portfolios(cases, portfolios, 2, None)
    with pytest.raises(ValueError, match="cannot sample 9 of 6"):
        select_portfolios(cases, portfolios, 9, 11)
    with pytest.raises(ValueError, match="does not cover"):
        select_portfolios(cases, {"c0": "p0"}, 1, 11)

    # In the runner the portfolios come from the benchmark index, and every
    # counterfactual variant of a portfolio stays in the block, which the analysis
    # assumes when it resamples portfolios.
    dirty_git(monkeypatch)
    directory = RELEASES["0.2"].directory
    output = tmp_path / "block.json"
    run_script(monkeypatch, "--workload", directory / "workload-pilot.json",
               "--case-index", directory / "index.json", "--baselines", "r0",
               "--presentation", "notes", "--single-model", "m", "--no-trace",
               "--sample-portfolios", 3, "--case-selection-seed", 20260917,
               "--output", output)
    manifest = json.loads(output.read_text())["run_manifest"]
    index = {case["case_id"]: case["portfolio_id"]
             for case in json.loads((directory / "index.json").read_text())["cases"]}
    selected = set(manifest["case_ids"])
    families = {index[case_id] for case_id in selected}
    assert len(families) == 3
    assert {case_id for case_id, portfolio in index.items() if portfolio in families} == selected
    assert manifest["notes"]["sample_portfolios"] == 3


def test_excluded_cases_leave_the_pool_before_sampling(tmp_path, provider, monkeypatch):
    cases = [{"case_id": f"c{i}"} for i in range(6)]
    assert exclude_cases(cases, None) is cases
    assert [c["case_id"] for c in exclude_cases(cases, ["c4", "c1"])] == ["c0", "c2", "c3", "c5"]
    with pytest.raises(ValueError, match="not in the selected input"):
        exclude_cases(cases, ["c9"])

    dirty_git(monkeypatch)
    workload = RELEASES["0.2"].directory / "workload-development.json"
    common = ["--workload", workload, "--baselines", "b1", "--presentation", "structured",
              "--single-model", "m", "--no-trace", "--sample-cases", 4,
              "--case-selection-seed", 20260914]
    first = tmp_path / "first.json"
    run_script(monkeypatch, *common, "--output", first)
    seen = json.loads(first.read_text())["run_manifest"]["case_ids"]
    second = tmp_path / "second.json"
    run_script(monkeypatch, *common, "--exclude-case-ids", *seen, "--output", second)
    manifest = json.loads(second.read_text())["run_manifest"]
    assert len(manifest["case_ids"]) == 4 and not set(manifest["case_ids"]) & set(seen)
    assert manifest["notes"]["excluded_case_ids"] == sorted(seen)


def test_reruns_keep_the_plan_item_and_point_to_the_failed_run():
    schedule = build_schedule(["c1", "c2"], ["b1"], [1])
    payload = {
        "run_manifest": {"execution_schedule": schedule},
        "results": [{"run_id": schedule[0]["run_id"], "status": "error"},
                    {"run_id": schedule[1]["run_id"], "status": "ok"}],
    }
    reruns = rerun_schedule(payload)
    assert [(r["plan_item_id"], r["rerun_of"]) for r in reruns] == [
        (schedule[0]["plan_item_id"], schedule[0]["run_id"])
    ]
    assert reruns[0]["run_id"] != schedule[0]["run_id"]


def test_every_manifest_field_is_classified_and_arms_compare_separately():
    fields = {field.name for field in dataclasses.fields(RunManifest)}
    assert fields <= set(COMPARABILITY_BREAKING_FIELDS) | set(BENIGN_FIELDS)
    common = dict(started_at="t", input_path="pyproject.toml", input_kind="workload",
                  single_model="m", self_consistency_samples=1, case_ids=["c"],
                  case_selection_seed=None, repetition_index=1)
    b1 = build_manifest(**common, baselines=["b1"],
                        model_routes={"b1": {"roles": {"single_llm": "m"}}}).as_dict()
    b3 = build_manifest(**common, baselines=["b3h"],
                        model_routes={"b3h": {"roles": {"technical": "m"}}}).as_dict()
    assert compare_manifests({"b1": b1, "b3": b3})["comparable"] is True
    other = build_manifest(**common, baselines=["b1"],
                           model_routes={"b1": {"roles": {"single_llm": "x"}}}).as_dict()
    report = compare_manifests({"b1": b1, "other": other})
    assert "model_routes.b1" in report["comparability_breaking"]


def test_source_archive_reproduces_the_snapshot_or_refuses(tmp_path):
    root = tmp_path / "repo"
    (root / "src" / "pkg").mkdir(parents=True)
    (root / "src" / "pkg" / "a.py").write_text("x = 1\n")
    (root / "pyproject.toml").write_text("[project]\n")
    (root / ".env").write_text("SECRET=1\n")
    snapshot = source_snapshot(root)
    write_source_archive(tmp_path / "source.zip", snapshot, root)
    with zipfile.ZipFile(tmp_path / "source.zip") as archive:
        assert sorted(archive.namelist()) == ["pyproject.toml", "src/pkg/a.py"]
    (root / "src" / "pkg" / "a.py").write_text("x = 2\n")
    with pytest.raises(ValueError, match="source changed"):
        write_source_archive(tmp_path / "again.zip", snapshot, root)


def run_script(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["run_baselines.py", *map(str, args)])
    run_baselines.main()


def dirty_git(monkeypatch):
    state = {"git_commit": "abc", "git_dirty": True}
    monkeypatch.setattr(run_baselines, "git_state", lambda: state)
    monkeypatch.setattr("mafin.tracing.manifest.git_state", lambda: state)


def spec_for(*results, traces=()):
    return ExperimentSpec(name="integration", title="integration", arms=["b1@structured"],
                          results=[str(p) for p in results], traces=[str(p) for p in traces])


def test_small_integration_block_produces_a_complete_inspectable_manifest(
    tmp_path, provider, monkeypatch
):
    dirty_git(monkeypatch)
    output, db = tmp_path / "block.json", tmp_path / "block.sqlite3"
    run_script(monkeypatch, "--workload", PILOT, "--baselines", "b1", "--limit-cases", 2,
               "--repetitions", 2, "--ordering", "counterbalanced", "--single-model", "m",
               "--case-index", RELEASE_DIR / "index.json", "--trace-db", db, "--output", output)

    payload = json.loads(output.read_text())
    manifest = payload["run_manifest"]
    assert manifest["block_status"] == "completed" and manifest["repetitions"] == [1, 2]
    assert len(manifest["execution_schedule"]) == 4
    assert manifest["workload_generation_seed"] == 20260913
    assert Path(manifest["source_archive"]).is_file()
    assert Path(manifest["selected_inputs_path"]).is_file()
    identity = payload["results"][0]["case_metadata"]
    assert identity["split"] == "pilot" and identity["portfolio_id"].startswith("p-")
    assert all(identity["portfolio_id"] not in prompt for prompt in provider.prompts)

    data = load_experiment(spec_for(output, traces=[db]), root=Path("/"), operational_only=True)
    assert data.manifest_report["configuration_complete"] is True
    assert len(data.plan_items) == 4 and {i["status"] for i in data.plan_items.values()} == {"ok"}
    tariffs_path = tmp_path / "tariffs.toml"
    tariffs_path.write_text(
        'version = "t"\n[[models]]\nmodel = "m"\ninput_usd_per_mtok = 1.0\n'
        'output_usd_per_mtok = 2.0\nsource_url = "https://example.invalid"\n'
        'source_kind = "model_owner"\naccessed = "2026-09-13"\n'
    )
    arm = compute_metrics(data, load_tariffs(tariffs_path))["by_arm"]["b1@structured"]
    assert (arm["planned_items"], arm["completed_items"], arm["calls_total"]) == (4, 4, 4)
    assert arm["tokens_per_planned_item"] == 120
    assert arm["cost_usd_total"] == pytest.approx(4 * (100 * 1.0 + 20 * 2.0) / 1e6)
    assert arm["latency_unmeasured"] == 0 and arm["latency_mean_seconds"] > 0


def test_overload_stops_the_block_and_reruns_link_back(tmp_path, provider, monkeypatch):
    dirty_git(monkeypatch)
    first, db = tmp_path / "first.json", tmp_path / "trace.sqlite3"
    provider.failures = {2: RuntimeError("status code: 503 overloaded")}
    with pytest.raises(SystemExit) as stopped:
        run_script(monkeypatch, "--workload", PILOT, "--baselines", "b1", "--limit-cases", 3,
                   "--single-model", "m", "--trace-db", db, "--output", first)
    assert stopped.value.code == 3
    manifest = json.loads(first.read_text())["run_manifest"]
    assert manifest["block_status"] == "stopped_overload"
    assert len(manifest["deviations"][0]["unexecuted_run_ids"]) == 1

    stopped_data = load_experiment(spec_for(first, traces=[db]), root=Path("/"),
                                   operational_only=True)
    statuses = sorted(item["status"] for item in stopped_data.plan_items.values())
    assert statuses == ["error", "not_run", "ok"] and stopped_data.deviations

    provider.failures = {}
    second = tmp_path / "second.json"
    run_script(monkeypatch, "--workload", PILOT, "--baselines", "b1", "--limit-cases", 3,
               "--single-model", "m", "--trace-db", db, "--output", second,
               "--rerun-failed", first)
    data = load_experiment(spec_for(first, second, traces=[db]), root=Path("/"),
                           operational_only=True)
    assert sorted(item["reruns"] for item in data.plan_items.values()) == [0, 1, 1]
    assert {item["status"] for item in data.plan_items.values()} == {"ok"}
    assert data.manifest_report["comparable"] is True


GRAPH_REPLIES = {
    "PortfolioDiagnosisOutput": {"classification": "atencao", "justification": "x",
                                 "confidence": 0.5, "profile_alignment": "x"},
    "RiskAnalysisOutput": {"overall_risk": "low", "concentration_summary": "x",
                           "profile_alignment": "x"},
    "MacroAnalysisOutput": {"summary": "x"},
    "TechnicalAnalysisOutput": {"per_ticker": [], "overall": "x"},
    "SentimentAnalysisOutput": {"per_ticker": [], "overall": "x"},
    "FundamentalAnalysisOutput": {"per_ticker": [], "overall": "x"},
}


class GraphProvider:
    def invoke(self, messages):
        prompt = messages[-1].content
        title = next(name for name in GRAPH_REPLIES if f'"title": "{name}"' in prompt)
        return AIMessage(content=json.dumps(GRAPH_REPLIES[title]), usage_metadata=USAGE)


def test_parallel_graph_attempts_and_nodes_reach_the_run_ledger(monkeypatch):
    monkeypatch.setattr(agent_base, "make_chat", lambda model, temperature=0: GraphProvider())
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MODE", "manual")
    monkeypatch.setattr("mafin.baselines.runner.LLM_MAX_CONCURRENCY", 3)
    monkeypatch.setattr("mafin.graph.build.LLM_MAX_CONCURRENCY", 3)
    state = {
        "portfolio": [{"ticker": "PETR4", "weight": 1.0, "sector": "Energia"}],
        "profile": {"risk_tolerance": "moderate", "horizon": "long", "objective": "x"},
    }
    result = run_baseline("b3h", state, case_id="graph", trace_db_path=None, raise_errors=True)
    roles = sorted(a["agent_role"] for a in result["attempts"])
    # Without news the sentiment node answers without an LLM call; its node still runs.
    assert roles == ["fundamental", "macro", "moderator", "risk", "technical"]
    assert all(a["node_id"] for a in result["attempts"])
    assert {n["node"] for n in result["node_measurements"]} >= {*roles, "sentiment"}
    assert result["operational"]["max_concurrency"] == 3
    assert result["execution_summary"]["node_seconds_sum"] >= 0
    assert "total_node_latency_seconds" not in result["execution_summary"]


def test_blocks_on_packets_with_notes_must_declare_their_presentation(
    tmp_path, provider, monkeypatch
):
    dirty_git(monkeypatch)
    workload = RELEASES["0.2"].directory / "workload-development.json"
    common = ["--workload", workload, "--baselines", "b1", "--limit-cases", 1,
              "--single-model", "m", "--no-trace"]
    with pytest.raises(SystemExit) as refused:
        run_script(monkeypatch, *common, "--output", tmp_path / "missing.json")
    assert refused.value.code == 2 and provider.calls == 0

    output = tmp_path / "structured.json"
    run_script(monkeypatch, *common, "--presentation", "structured", "--output", output)
    payload = json.loads(output.read_text())
    manifest = payload["run_manifest"]
    assert manifest["presentation"] == "structured"
    assert manifest["notes_versions"] == ["mafin-evidence-notes/1"]
    assert manifest["diagnosis_prompt_versions"] == [PROMPT_VERSION]
    assert manifest["execution_schedule"][0]["presentation"] == "structured"
    assert payload["results"][0]["presentation"] == "structured"

    with pytest.raises(SystemExit) as mixed:
        run_script(monkeypatch, *common, "--presentation", "notes", "--rerun-failed", output,
                   "--output", tmp_path / "rerun.json")
    assert mixed.value.code == 2


def test_model_screen_summary_scores_failures_as_zero(tmp_path, provider, monkeypatch):
    from scripts import summarize_model_screen as screen

    dirty_git(monkeypatch)
    workload = RELEASES["0.2"].directory / "workload-development.json"
    output = tmp_path / "screen.json"
    provider.failures = {3: RuntimeError("status code: 503 overloaded")}
    with pytest.raises(SystemExit):
        run_script(monkeypatch, "--workload", workload, "--baselines", "b1", "--limit-cases", 4,
                   "--presentation", "structured", "--single-model", "m", "--no-trace",
                   "--output", output)
    [row] = screen.summarize([output], screen.load_labels("0.2"))
    assert (row["model"], row["presentation"], row["planned_items"]) == ("m", "structured", 4)
    assert row["length_stops"] == 0
    assert (row["errors"], row["not_run"]) == (1, 1)
    assert row["valid"] == row["m06_passed"] == row["exact_cite"] == 0.5
    assert 0 < row["check_status"] < 1 and row["check_status"] == row["check_support"]

    provider.failures = {}
    rerun = tmp_path / "screen.rerun1.json"
    run_script(monkeypatch, "--workload", workload, "--baselines", "b1", "--limit-cases", 4,
               "--presentation", "structured", "--single-model", "m", "--no-trace",
               "--rerun-failed", output, "--output", rerun)
    [merged] = screen.summarize([tmp_path], screen.load_labels("0.2"))
    assert (merged["planned_items"], merged["errors"], merged["not_run"]) == (4, 0, 0)
    assert merged["exact_cite"] == merged["check_status"] == 1.0 and len(merged["blocks"]) == 2


@pytest.mark.parametrize("version, temperature", [("mafin-diagnosis-input/1", 0.4),
                                                 ("mafin-diagnosis-input/2", 0.2)])
def test_sample_manifest_temperature_distinguishes_legacy_and_v2(version, temperature):
    manifest = build_manifest(
        started_at="t", input_path="pyproject.toml", input_kind="workload",
        baselines=["b2"], single_model="m", self_consistency_samples=3, case_ids=["c"],
        case_selection_seed=None, repetition_index=1, input_schema_versions=[version],
        model_routes={"b2": {"self_consistency": True, "roles": {"single_llm": "m"}}},
    ).as_dict()
    assert manifest["role_settings"]["b2"]["single_llm"]["temperature"] == temperature
