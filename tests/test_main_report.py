"""Exercise the full reporting path on development records, with no final labels."""

import copy

import pytest

from mafin.analysis.inference import condition_name, secondary_contrasts
from mafin.analysis.main import matrix_report
from mafin.analysis.scoring import ScoringError, load_reference
from mafin.benchmark.release import RELEASES
from mafin.diagnosis.rules import diagnose_deterministically
from mafin.diagnosis.verification import diagnosis_artifact


def fixture_matrix():
    reference = load_reference(RELEASES["0.2"].directory, "development")
    wanted = list(reference.cases)[:2]
    reference.cases = {key: reference.cases[key] for key in wanted}
    reference.counterfactual_pairs = []
    conditions = {c for _, a, b, _ in secondary_contrasts() for c in (a, b)}
    items = {}
    for condition in conditions:
        group = {}
        for case in wanted:
            packet = reference.packets[case]
            for repetition in (1, 2, 3):
                planned = {"case_id": case, "repetition_index": repetition}
                row = {"case_id": case, "status": "ok",
                       "diagnosis": diagnosis_artifact(packet, diagnose_deterministically(packet)),
                       "execution_summary": {"total_llm_calls": 0},
                       "operational": {"tokens": {"output_tokens": {"total": 0}}},
                       "end_to_end_seconds": 0}
                group[f"{case}.{repetition}"] = (planned, row)
        items[condition] = group
    return items, reference


def test_full_matrix_report_keeps_failures_and_shared_budget_point():
    items, reference = fixture_matrix()
    first_key = next(iter(items[condition_name("b1")]))
    planned, row = items[condition_name("b1")][first_key]
    failed = copy.deepcopy(row)
    failed["status"] = "error"
    failed["diagnosis"] = None
    failed["operational"]["tokens"]["output_tokens"]["total"] = 100
    items[condition_name("b1")][first_key] = (planned, failed)
    report = matrix_report(items, reference)
    assert report["split"] == "development"
    assert len(report["conditions"]) == 11 and len(report["secondary_family"]["tests"]) == 12
    assert report["primary"]["difference"] == pytest.approx(1 / 6)
    summary = report["conditions"][condition_name("b1")]["summary"]
    assert summary["planned_items"] == 6 and summary["operational"]["failed"] == 1
    assert summary["budget"]["output_tokens_total"] == 100
    assert report["budget_curve"][0]["reuses_b1"] is True
    assert report["budget_curve"][0]["summary"] == summary
    assert report["financial_suitability_validated"] is False


def test_an_incomplete_matrix_cannot_produce_a_partial_secondary_family():
    items, reference = fixture_matrix()
    del items[condition_name("b2", 3)]
    with pytest.raises(ScoringError, match="11 frozen conditions"):
        matrix_report(items, reference)
