"""Independent arithmetic and reference cross-checks, with no models or network."""

from __future__ import annotations

import ast
import json
from fractions import Fraction
from pathlib import Path

import pytest
from pydantic import ValidationError

from mafin.diagnosis.adapters import workload_packets
from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.outputs import build_record
from mafin.diagnosis.rules import diagnose_deterministically
from mafin.diagnosis.verification import identity, same_bounds
from tests.diagnosis_fixtures import reference_output, references, v2_packets

ROOT = Path(__file__).resolve().parents[1]


def edited_packet(case_id, change):
    data = v2_packets()[case_id].model_dump(mode="json")
    change(data)
    return DiagnosisInput.model_validate(data)


def test_rules_agree_with_all_authored_development_components():
    refs = references()
    for case_id, packet in v2_packets().items():
        calculated = diagnose_deterministically(packet)
        expected = reference_output(refs[case_id])
        actual_obs = {o.observation_id: o for o in calculated.observations}
        expected_obs = {o.observation_id: o for o in expected.observations}
        for check, ref in zip(calculated.checks, expected.checks, strict=True):
            assert (check.check_id, check.status) == (ref.check_id, ref.status), case_id
            assert set(check.evidence_refs) == set(ref.evidence_refs), case_id
            assert {(g.reason, g.required_input) for g in check.gaps} == {
                (g.reason, g.required_input) for g in ref.gaps
            }, case_id
            assert len(check.observation_ids) == len(ref.observation_ids), case_id
            for aid, eid in zip(check.observation_ids, ref.observation_ids, strict=True):
                actual, authored = actual_obs[aid], expected_obs[eid]
                assert identity(actual) == identity(authored), case_id
                assert same_bounds(actual, authored), case_id
                assert set(actual.evidence_refs) == set(authored.evidence_refs), case_id
        record = build_record(packet, calculated)
        assert record.validity == "valid"
        assert record.summary.model_dump() == refs[case_id].summary.model_dump()


@pytest.mark.parametrize("split", ["development", "pilot", "final"])
def test_frozen_benchmark_labels_against_independent_engine(split):
    release = ROOT / "data/public/equity-constraint-benchmark/0.1"
    workload = json.loads((release / f"workload-{split}.json").read_text())
    labels = json.loads((release / f"labels-{split}.json").read_text())
    by_id = {case["case_id"]: case for case in labels["cases"]}
    for packet, _ in workload_packets(workload):
        result = diagnose_deterministically(packet)
        label = by_id[packet.case_id]
        quantities = {o.observation_id: o for o in result.observations}
        for check, expected in zip(result.checks, label["checks"], strict=True):
            assert check.check_id == expected["check_id"]
            assert check.status == expected["status"], packet.case_id
            assert set(check.evidence_refs) == set(expected["support_sets"][0]), packet.case_id
            assert {(g.reason, g.required_input) for g in check.gaps} == {
                (g["reason"], g["required_input"]) for g in expected["gaps"]
            }, packet.case_id
            expected_obs = expected["observation"]
            assert bool(check.observation_ids) == (expected_obs is not None)
            if expected_obs:
                actual = quantities[check.observation_ids[0]].model_dump()
                for field in ("entity", "metric", "unit", "scope", "window"):
                    assert actual[field] == expected_obs[field], (packet.case_id, field)
                for field in ("lower", "upper"):
                    assert Fraction(actual[field]) == Fraction(expected_obs[field]), packet.case_id
                assert set(actual["evidence_refs"]) == set(expected_obs["evidence_refs"])
        assert build_record(packet, result).summary.model_dump() == label["summary"]


def test_runtime_calculations_do_not_import_research_or_benchmark_code():
    for path in (ROOT / "src/mafin/diagnosis").glob("*.py"):
        if path.name == "adapters.py":
            continue  # input conversion only, not a calculation or reference answer
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            modules = (
                [node.module or ""] if isinstance(node, ast.ImportFrom)
                else [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
            )
            assert not any(m.startswith(("mafin.research", "mafin.benchmark")) for m in modules)


@pytest.mark.parametrize(("operator", "limit", "status"), [
    ("le", "0.04", "met"), ("le", "0.039999999999999999999999999999", "violated"),
    ("ge", "0.04", "met"), ("ge", "0.040000000000000000000000000001", "violated"),
    ("eq", "0.04", "met"), ("eq", "0.040000000000000000000000000001", "violated"),
])
def test_contribution_boundaries_do_not_round(operator, limit, status):
    packet = edited_packet("dev-021", lambda d: d["assessment_plan"][0].update(
        operator=operator, limit=limit,
    ))
    result = diagnose_deterministically(packet)
    assert result.observations[0].lower == result.observations[0].upper == "0.04"
    assert result.checks[0].status == status


def test_multiplication_retains_digits_beyond_decimal_default_precision():
    def change(data):
        for record in data["evidence"]:
            if record["metric"] == "position_weight" and record["entity"] == "A3":
                record["value"] = "0.40000000000000000000000000001"
            if record["metric"] == "position_weight" and record["entity"] == "B3":
                record["value"] = "0.34999999999999999999999999999"
        data["assessment_plan"][0]["limit"] = "0.04"
    result = diagnose_deterministically(edited_packet("dev-021", change))
    assert result.observations[0].lower == "0.040000000000000000000000000001"
    assert result.checks[0].status == "violated"


def test_allocation_total_cannot_round_away_an_excess_weight():
    def change(data):
        next(e for e in data["evidence"] if e["metric"] == "position_weight")["value"] = (
            "0.40000000000000000000000000001"
        )
    with pytest.raises(ValidationError, match="sum exactly to 1"):
        edited_packet("dev-021", change)


@pytest.mark.parametrize(("operator", "limit", "status"), [
    ("le", "0.3", "undetermined"), ("le", "0.1", "violated"), ("le", "1", "met"),
    ("ge", "0.2", "met"), ("ge", "0.3", "undetermined"), ("ge", "1.1", "violated"),
    ("eq", "0.1", "violated"), ("eq", "0.2", "undetermined"),
])
def test_partial_sector_bounds_support_only_logical_decisions(operator, limit, status):
    packet = edited_packet("dev-014", lambda d: d["assessment_plan"][0].update(
        operator=operator, limit=limit,
    ))
    result = diagnose_deterministically(packet)
    assert (result.observations[0].lower, result.observations[0].upper) == ("0.2", "1")
    assert result.checks[0].status == status
    assert bool(result.checks[0].gaps) == (status == "undetermined")


def test_stale_sector_weights_do_not_establish_a_current_lower_bound():
    def change(data):
        for record in data["evidence"]:
            if record["metric"] == "position_weight":
                record["observation_date"] = "2026-08-01"
    result = diagnose_deterministically(edited_packet("dev-013", change))
    assert result.observations == []
    assert result.checks[0].status == "undetermined"
    assert {g.reason for g in result.checks[0].gaps} == {"stale_input"}


def test_future_sector_mapping_is_unknown_rather_than_a_known_exposure():
    def change(data):
        for record in data["evidence"]:
            if record["metric"] == "sector":
                record["available_date"] = "2026-09-11"
    result = diagnose_deterministically(edited_packet("dev-013", change))
    assert (result.observations[0].lower, result.observations[0].upper) == ("0", "1")
    assert result.checks[0].status == "undetermined"
    assert {g.reason for g in result.checks[0].gaps} == {"future_evidence", "incomplete_mapping"}


def test_unavailable_obligation_status_cannot_mean_not_applicable():
    def change(data):
        for record in data["evidence"]:
            if record["metric"] == "obligation_active":
                record["available_date"] = "2026-09-11"
    result = diagnose_deterministically(edited_packet("dev-024", change))
    assert result.checks[0].status == "undetermined"
    assert {g.reason for g in result.checks[0].gaps} == {"future_evidence"}


def test_conflicting_statistic_is_not_averaged_and_stale_outlier_is_excluded():
    def change(data):
        source = next(
            e for e in data["evidence"] if e["metric"] == "annualized_portfolio_volatility"
        )
        data["evidence"].append({**source, "evidence_id": "conflicting", "value": "0.8"})
    packet = edited_packet("dev-001", change)
    assert diagnose_deterministically(packet).checks[-1].status == "undetermined"
    data = packet.model_dump(mode="json")
    data["evidence"][-1]["observation_date"] = "2026-08-01"
    data["evidence"][-1]["window"] = "2025-08-02/2026-07-31"
    result = diagnose_deterministically(DiagnosisInput.model_validate(data))
    assert result.checks[-1].status == "met"
    assert "conflicting" not in result.checks[-1].evidence_refs


def test_per_asset_volatility_is_not_used_as_portfolio_volatility():
    result = diagnose_deterministically(v2_packets()["dev-026"])
    assert result.observations == []
    assert {g.reason for g in result.checks[0].gaps} == {"unsupported_calculation"}


def test_measurement_cannot_have_observed_an_unfinished_future_window():
    def change(data):
        record = next(
            e for e in data["evidence"] if e["metric"] == "annualized_portfolio_volatility"
        )
        record["window"] = "2025-09-10/2026-10-10"
    with pytest.raises(ValidationError, match="window ends after observation_date"):
        edited_packet("dev-001", change)


@pytest.mark.parametrize("metric", ["issuer_weight", "return_series", "covariance_matrix"])
def test_unsupported_issuer_and_volatility_inputs_are_refused(metric):
    def change(data):
        data["evidence"][1]["metric"] = metric
    with pytest.raises(ValidationError, match="not an admissible evidence metric"):
        edited_packet("dev-021", change)
