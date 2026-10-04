"""v2 diagnosis input validation, research adapter and legacy migration, offline."""

import json
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from mafin.data.workload import generate_workload
from mafin.diagnosis.adapters import migrate_v1_case
from mafin.diagnosis.inputs import DiagnosisInput, input_digest
from mafin.research import reference
from tests.diagnosis_fixtures import research_package, v2_packets

CORPUS = Path(__file__).resolve().parents[1] / "examples/portfolios/portfolios.json"


@pytest.fixture(scope="module")
def packets():
    return v2_packets()


def test_every_research_packet_converts_without_changing_task_fields(packets):
    inputs, _ = research_package()
    for case in inputs.cases:
        packet = packets[case.case_id]
        assert packet.diagnosis_date == case.diagnosis_date
        assert packet.scope.model_dump() == case.scope.model_dump()
        assert [i.model_dump() for i in packet.assessment_plan] == [
            i.model_dump() for i in case.assessment_plan
        ]
        assert [e.model_dump() for e in packet.evidence] == [e.model_dump() for e in case.evidence]
        assert packet.profile.risk_tolerance == case.profile_label
        assert packet.origin.sha256 == reference.input_digest(case)
        assert packet.assessment_policy_version == reference.RUBRIC_VERSION


def test_digest_survives_serialization_and_tracks_evidence(packets):
    packet = packets["dev-012"]
    reloaded = DiagnosisInput.model_validate_json(packet.model_dump_json())
    assert input_digest(reloaded) == input_digest(packet)
    changed = packet.model_dump(mode="json")
    next(e for e in changed["evidence"] if e["metric"] == "news_note")["value"] = "Outra nota."
    assert input_digest(DiagnosisInput.model_validate(changed)) != input_digest(packet)


def record(data, evidence_id):
    return next(e for e in data["evidence"] if e["evidence_id"] == evidence_id)


def check(data, check_id):
    return next(c for c in data["assessment_plan"] if c["check_id"] == check_id)


def add_record(data, **fields):
    template = next(e for e in data["evidence"] if e["metric"] == "position_weight")
    data["evidence"].append({**template, **fields})


REJECTIONS = [
    ("dev-004", lambda d: add_record(d, evidence_id="w-A2"), "duplicate position_weight"),
    ("dev-004", lambda d: record(d, "w-C").update(value="0.20"), "sum exactly to 1"),
    ("dev-004", lambda d: record(d, "w-C").update(value="1.5"), "outside the range"),
    ("dev-005", lambda d: d.update(evidence=[e for e in d["evidence"]
                                             if e["metric"] != "position_weight"]),
     "at least one position_weight"),
    ("dev-023", lambda d: d["scope"].update(complete_for_declared_scope=True),
     "only an unknown scope may be incomplete"),
    ("dev-004", lambda d: d["scope"].update(complete_for_declared_scope=False),
     "only an unknown scope may be incomplete"),
    ("dev-004", lambda d: d["scope"].update(kind="unknown", complete_for_declared_scope=False),
     "supports only direct-contribution"),
    ("dev-023", lambda d: add_record(d, evidence_id="share", entity="sleeve",
                                     metric="equity_fraction_of_total", value="0.10",
                                     scope="investable_financial_assets"),
     "cannot also declare a total equity share"),
    ("dev-005", lambda d: record(d, "share").update(value="0.50"), "total equity share of 1"),
    ("dev-005", lambda d: d.update(evidence=[e for e in d["evidence"]
                                             if e["evidence_id"] != "share"]),
     "total equity share of 1"),
    ("dev-004", lambda d: record(d, "policy-position").update(available_date="2026-09-11"),
     "available only after the cutoff"),
    ("dev-004", lambda d: check(d, "position-A").update(policy_ref=None),
     "missing policy is defined only for funding"),
    ("dev-024", lambda d: check(d, "funding-O").update(policy_ref=None),
     "inactive obligation without policy"),
    ("dev-016", lambda d: d.update(evidence=[e for e in d["evidence"]
                                             if e["evidence_id"] != "active"]),
     "exactly one obligation status"),
    ("dev-015", lambda d: record(d, "funding").update(value="sleeve"),
     "funding assignment must be one of"),
    ("dev-015", lambda d: check(d, "funding-O").update(operator="le"), "incompatible with"),
    ("dev-001", lambda d: record(d, "vol").update(unit="percent"),
     "requires unit annualized_fraction"),
    ("dev-004", lambda d: check(d, "position-A").update(unit="percent"), "requires unit fraction"),
    ("dev-001", lambda d: check(d, "volatility").update(required_window=None),
     "required_window is needed"),
    ("dev-001", lambda d: record(d, "vol").update(window="2025-09-10"), "window must be"),
    ("dev-012", lambda d: record(d, "news").update(metric="rumor"),
     "not an admissible evidence metric"),
    ("dev-013", lambda d: add_record(d, evidence_id="stated-sector", entity="sector-X",
                                     metric="sector_weight", value="0.45"),
     "not an admissible evidence metric"),
    ("dev-013", lambda d: record(d, "sector-X").update(entity="Z9"),
     "sector mapping for unweighted"),
    ("dev-004", lambda d: record(d, "w-C").update(evidence_id="@w-C"), "reserved evidence_id"),
    ("dev-004", lambda d: d.update(expected_checks={"position-A": "violated"}), "Extra inputs"),
]


@pytest.mark.parametrize(("case_id", "mutate", "message"), REJECTIONS)
def test_undefined_or_inconsistent_shapes_are_rejected(packets, case_id, mutate, message):
    data = packets[case_id].model_dump(mode="json")
    mutate(data)
    with pytest.raises(ValidationError, match=message):
        DiagnosisInput.model_validate(data)


def test_legacy_corpus_migrates_without_inventing_scope_share_or_policy():
    corpus = json.loads(CORPUS.read_text())["portfolios"]
    for item in corpus:
        packet = migrate_v1_case(
            item["portfolio"], item["profile"], case_id=item["id"],
            diagnosis_date=date.fromisoformat(item["source"]["fetched_on"]),
            weights_date=date.fromisoformat(item["as_of"]), source_ref=item["source"]["url"],
        )
        assert packet.scope.kind == "unknown" and not packet.scope.complete_for_declared_scope
        assert packet.assessment_plan == []
        assert packet.records("equity_fraction_of_total") == []
        assert packet.profile.horizon_label == item["profile"]["horizon"]
        assert [e.value for e in packet.records("position_weight")] == [
            str(holding["weight"]) for holding in item["portfolio"]
        ]
    assert len(corpus) == 43


def test_generated_workload_migrates_with_explicit_dates():
    workload = generate_workload(portfolios=6, seed=11)
    for case in workload["cases"]:
        packet = migrate_v1_case(
            case["portfolio"], case["profile"], case_id=case["case_id"],
            diagnosis_date=date(2026, 9, 13), weights_date=date(2026, 9, 13),
            source_ref="generate_workload(seed=11)",
        )
        assert {e.source_kind for e in packet.evidence} == {"legacy_declaration"}
