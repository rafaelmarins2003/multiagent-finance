"""Offline v2 round trip through workload loading, B1, tracing and results.

LLM calls are mocked: authored reference answers stand in for model output, so
these tests establish software behavior, not diagnostic quality.
"""

import json
import sqlite3

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

import mafin.agents.base as agent_base
import mafin.baselines.runner as runner
from mafin.analysis.dataset import DatasetError, ExperimentSpec, load_experiment
from mafin.baselines.runner import run_baseline
from mafin.data.snapshot import PortfolioDataSnapshot
from mafin.diagnosis import (
    OUTPUT_SCHEMA_VERSION,
    V1_OUTPUT_SCHEMA_VERSION,
    DiagnosisRecord,
    input_digest,
)
from mafin.diagnosis.adapters import build_workload, diagnosis_graph_state
from mafin.diagnosis.verification import VerificationReport, record_digest
from mafin.graph.build import build_graph
from mafin.tracing import build_manifest, compare_manifests
from scripts.run_baselines import _cases_from_workload, schema_versions, summarize_results
from tests.diagnosis_fixtures import reference_output, references, v2_packets


class FakeChat:
    def __init__(self):
        self.reply = None
        self.prompts = []

    def invoke(self, messages):
        self.prompts.append(messages[-1].content)
        if isinstance(self.reply, Exception):
            raise self.reply
        return AIMessage(content=self.reply)


@pytest.fixture
def fake_chat(monkeypatch):
    chat = FakeChat()
    monkeypatch.setattr(agent_base, "make_chat", lambda model, temperature=0: chat)
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MODE", "manual")
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MAX_RETRIES", 1)
    return chat


@pytest.fixture(scope="module")
def package():
    return v2_packets(), references()


def query(db, sql):
    with sqlite3.connect(db) as conn:
        return conn.execute(sql).fetchall()


def test_reference_packets_round_trip_through_b1(tmp_path, fake_chat, package):
    packets, refs = package
    workload_path = tmp_path / "workload.json"
    workload_path.write_text(json.dumps(build_workload(list(packets.values()), source="test")))
    cases = _cases_from_workload(workload_path, case_id=None, limit_cases=None)
    db = tmp_path / "trace.sqlite3"
    assert len(cases) == 28

    for case in cases:
        packet, ref = packets[case["case_id"]], refs[case["case_id"]]
        fake_chat.reply = reference_output(ref).model_dump_json()
        result = run_baseline(
            "b1", case["state"], case_id=case["case_id"], trace_db_path=str(db),
            single_model="fake-model", raise_errors=True,
        )
        record = DiagnosisRecord.model_validate(
            json.loads(json.dumps(result["diagnosis"]["output"]))
        )
        assert result["status"] == "ok"
        assert result["diagnosis_schema_version"] == OUTPUT_SCHEMA_VERSION
        assert result["input_sha256"] == record.input_sha256 == input_digest(packet)
        assert record.origin == packet.origin
        assert record.assessment_policy_version == packet.assessment_policy_version
        assert record.summary.model_dump() == ref.summary.model_dump()
        verification = VerificationReport.model_validate(result["diagnosis"]["verification"])
        assert verification.outcome == "passed"
        assert verification.raw_record_sha256 == record_digest(record)
        assert verification.corrected_record is None
        assert [c.check_id for c in record.output.checks] == [
            i.check_id for i in packet.assessment_plan
        ]

        prompt = fake_chat.prompts[-1]
        for item in packet.assessment_plan:
            assert f'"{item.check_id}"' in prompt
        for evidence in packet.evidence:
            assert f'"{evidence.evidence_id}"' in prompt
        assert packet.case_id not in prompt and packet.origin.sha256 not in prompt
        assert all(check.rationale not in prompt for check in ref.checks)

    rows = query(db, "SELECT metadata_json FROM experiment_runs")
    metadata = [json.loads(row[0]) for row in rows]
    assert {m["input_sha256"] for m in metadata} == {input_digest(p) for p in packets.values()}
    assert {m["diagnosis_schema_version"] for m in metadata} == {OUTPUT_SCHEMA_VERSION}
    assert {row[0] for row in query(db, "SELECT schema_name FROM llm_calls")} == {"ModelDiagnosis"}
    stored = query(db, "SELECT diagnosis_json FROM baseline_results WHERE case_id = 'dev-004'")
    assert json.loads(stored[0][0])["output"]["summary"]["alignment"] == "violations_found"
    assert json.loads(stored[0][0])["verification"]["outcome"] == "passed"


def test_operational_failure_is_not_a_financial_undetermined(tmp_path, fake_chat, package):
    packets, _ = package
    fake_chat.reply = RuntimeError("provider unavailable")
    result = run_baseline(
        "b1", diagnosis_graph_state(packets["dev-003"]), case_id="dev-003",
        trace_db_path=str(tmp_path / "t.sqlite3"), single_model="fake-model",
    )
    assert result["status"] == "error" and result.get("diagnosis") is None
    summary = summarize_results([result])
    assert summary["status_by_baseline"]["b1"] == {"error": 1}
    assert summary["alignment_by_baseline"] == {}


def test_invalid_output_is_recorded_without_summary(tmp_path, fake_chat, package):
    packets, refs = package
    output = reference_output(refs["dev-004"]).model_dump()
    output["checks"].pop(0)
    fake_chat.reply = json.dumps(output)
    result = run_baseline(
        "b1", diagnosis_graph_state(packets["dev-004"]), case_id="dev-004",
        trace_db_path=None, single_model="fake-model", raise_errors=True,
    )
    record = result["diagnosis"]["output"]
    assert result["status"] == "ok" and record["validity"] == "invalid"
    assert record["summary"] is None
    assert result["diagnosis"]["verification"]["outcome"] == "failed"
    assert summarize_results([result])["alignment_by_baseline"]["b1"] == {"invalid_output": 1}


def test_wrong_but_valid_answer_survives_verification_and_sqlite(tmp_path, fake_chat, package):
    packets, refs = package
    output = reference_output(refs["dev-021"])
    output.checks[0].status = "violated"
    fake_chat.reply = output.model_dump_json()
    db = tmp_path / "t.sqlite3"
    result = run_baseline(
        "b1", diagnosis_graph_state(packets["dev-021"]), case_id="dev-021",
        trace_db_path=str(db), single_model="fake-model", raise_errors=True,
    )
    diagnosis = result["diagnosis"]
    assert diagnosis["output"]["validity"] == "valid"
    assert diagnosis["output"]["output"] == output.model_dump(mode="json")
    assert diagnosis["output"]["summary"]["alignment"] == "violations_found"
    assert diagnosis["verification"]["outcome"] == "failed"
    calculated = diagnosis["verification"]["deterministic_record"]
    assert calculated["summary"]["alignment"] == "no_violations_found"
    saved = json.loads(query(db, "SELECT diagnosis_json FROM baseline_results")[0][0])
    assert saved == diagnosis


def test_a_v1_only_arm_refuses_a_v2_packet_before_running(tmp_path, package, monkeypatch):
    """Every arm of M09 implements the v2 contract; a v1-only name must still refuse."""
    packets, _ = package
    monkeypatch.setattr(runner, "V2_BASELINES", ("r0", "b1"))
    db = tmp_path / "t.sqlite3"
    with pytest.raises(ValueError, match="does not implement mafin-diagnosis-input/2"):
        run_baseline("b4r", diagnosis_graph_state(packets["dev-001"]), case_id="dev-001",
                     trace_db_path=str(db))
    assert not db.exists()


def test_direct_graph_execution_refuses_a_v2_packet(package):
    packets, _ = package
    graph = build_graph(enable_debate=False, parallel_specialists=False)
    with pytest.raises(ValueError, match="specialist graph does not implement"):
        graph.invoke(diagnosis_graph_state(packets["dev-001"]))


def test_invalid_packet_is_rejected_before_any_run(tmp_path, package):
    packets, _ = package
    state = diagnosis_graph_state(packets["dev-004"])
    state["diagnosis_input"]["evidence"][1]["value"] = "0.90"
    db = tmp_path / "t.sqlite3"
    with pytest.raises(ValidationError, match="sum exactly to 1"):
        run_baseline("b1", state, case_id="dev-004", trace_db_path=str(db))
    assert not db.exists()


def test_v1_results_keep_the_v1_contract(fake_chat):
    fake_chat.reply = json.dumps({
        "classification": "atencao", "justification": "texto", "confidence": 0.5,
        "profile_alignment": "parcial",
    })
    state = {
        "portfolio": [{"ticker": "PETR4", "weight": 1.0, "sector": "Energia"}],
        "profile": {"risk_tolerance": "moderate", "horizon": "long", "objective": "x"},
    }
    result = run_baseline("b1", state, case_id="v1", trace_db_path=None, raise_errors=True)
    assert result["diagnosis_schema_version"] == V1_OUTPUT_SCHEMA_VERSION
    assert result["diagnosis"]["output"]["classification"] == "atencao"


def test_snapshot_carries_the_packet_into_graph_state(package):
    packets, _ = package
    snapshot = PortfolioDataSnapshot(
        snapshot_id="s", created_at="2026-09-13T00:00:00+00:00", as_of_date="2026-09-10",
        portfolio=[], profile={}, diagnosis_input=packets["dev-021"],
    )
    reloaded = PortfolioDataSnapshot.model_validate_json(snapshot.model_dump_json())
    assert reloaded.to_graph_state()["diagnosis_input"] == packets["dev-021"].model_dump(
        mode="json"
    )
    legacy = PortfolioDataSnapshot(
        snapshot_id="s", created_at="x", as_of_date="2026-09-10", portfolio=[], profile={}
    )
    assert "diagnosis_input" not in legacy.to_graph_state()


def test_manifest_separates_v1_and_v2_runs(package):
    packets, _ = package
    cases = [{"state": diagnosis_graph_state(packets["dev-001"])}]
    versions = schema_versions(cases)
    common = dict(
        started_at="2026-09-13T00:00:00+00:00", input_path="pyproject.toml",
        input_kind="workload", baselines=["b1"], model_routes={}, single_model="m",
        self_consistency_samples=1, case_ids=["dev-001"], case_selection_seed=None,
        repetition_index=1,
    )
    v2 = build_manifest(**common, **versions).as_dict()
    v1 = build_manifest(**common, diagnosis_schema_versions=[V1_OUTPUT_SCHEMA_VERSION]).as_dict()
    assert v2["assessment_policy_versions"] == ["equity-constraint-rubric/0.3"]
    comparison = compare_manifests({"v1": v1, "v2": v2})
    assert not comparison["comparable"]
    assert "diagnosis_schema_versions" in comparison["comparability_breaking"]


def test_v1_analysis_loader_refuses_v2_results(tmp_path):
    results = tmp_path / "results.json"
    results.write_text(json.dumps({"results": [{
        "baseline": "b1", "case_id": "dev-001", "run_id": "r1", "status": "ok",
        "diagnosis_schema_version": OUTPUT_SCHEMA_VERSION,
    }]}))
    spec = ExperimentSpec(
        name="v2", title="v2", results=[str(results)], traces=[], arms=["b1"]
    )
    with pytest.raises(DatasetError, match="belongs to M08"):
        load_experiment(spec, root=tmp_path)
