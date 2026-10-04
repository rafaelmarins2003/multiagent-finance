"""Integrity regressions for research references, without model calls or network."""

from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from mafin.research.reference import (
    AnnotationSet,
    CaseIndex,
    InputSet,
    ReferenceSet,
    ReviewerDecision,
    input_digest,
    validate_annotations,
    validate_case_index,
    validate_reference_set,
)

DATA = Path(__file__).resolve().parents[1] / "docs/research/reference"


@pytest.fixture
def reference_package():
    return (
        InputSet.model_validate_json((DATA / "inputs.json").read_text()),
        ReferenceSet.model_validate_json((DATA / "labels.json").read_text()),
    )


def test_development_package_is_consistent(reference_package):
    inputs, references = reference_package
    validate_reference_set(inputs, references)
    validate_case_index(
        CaseIndex.model_validate_json((DATA / "case-index.json").read_text()), references
    )
    annotations = AnnotationSet.model_validate_json((DATA / "annotations.json").read_text())
    validate_annotations(inputs, annotations)
    assert len(inputs.cases) == 28
    assert annotations.annotations == []  # No human work is implied by authored labels.


def test_input_format_rejects_answer_fields(reference_package):
    inputs, _ = reference_package
    value = inputs.model_dump(mode="json")
    value["cases"][0]["expected_checks"] = {"position-A": "met"}
    with pytest.raises(ValidationError, match="Extra inputs"):
        InputSet.model_validate(value)


def test_editing_input_invalidates_reference_identity(reference_package):
    inputs, references = reference_package
    inputs.cases[0].evidence[1].value = "0.90"
    with pytest.raises(ValueError, match="digest mismatch"):
        validate_reference_set(inputs, references)


def test_missing_planned_check_cannot_improve_completeness(reference_package):
    inputs, references = reference_package
    references.cases[3].checks.pop()
    with pytest.raises(ValueError, match="plan/check IDs differ"):
        validate_reference_set(inputs, references)


def test_unavailable_source_cannot_be_cited(reference_package):
    inputs, references = reference_package
    references.cases[0].checks[0].support_sets = [["nonexistent"]]
    with pytest.raises(ValueError, match="unknown reference"):
        validate_reference_set(inputs, references)


def test_summary_cannot_hide_known_violation(reference_package):
    inputs, references = reference_package
    references.cases[3].summary.alignment = "undetermined"
    with pytest.raises(ValueError, match="summary does not follow"):
        validate_reference_set(inputs, references)


def test_duplicate_cases_are_rejected(reference_package):
    inputs, _ = reference_package
    value = inputs.model_dump(mode="json")
    value["cases"].append(value["cases"][0])
    with pytest.raises(ValueError, match="duplicate case_id"):
        InputSet.model_validate(value)


def test_financial_unknown_is_not_annotator_uncertainty():
    decision = ReviewerDecision(
        check_id="volatility", label="undetermined", confidence="certain",
        support_sets=[["policy-vol"]], reason="Required evidence is absent.",
    )
    assert decision.label == "undetermined"
    value = decision.model_dump()
    value["confidence"] = "cannot_judge"
    with pytest.raises(ValueError, match="null label"):
        ReviewerDecision.model_validate(value)
    value["label"] = None
    assert ReviewerDecision.model_validate(value).label is None


def annotation_for(packet, reference, annotator_id):
    return dict(
        annotation_id=annotator_id, annotator_id=annotator_id, case_id=packet.case_id,
        recorded_at="2026-09-13T12:00:00Z",
        input_sha256=input_digest(packet), rubric_version="equity-constraint-rubric/0.3",
        phase="independent", supersedes=[], realism="cannot_judge", realism_notes="Test only",
        rubric_issues=[], decisions=[dict(
            check_id=check.check_id, label=check.status, confidence="certain",
            support_sets=check.support_sets, reason="Test-only review record",
        ) for check in reference.checks],
    )


def test_adjudication_cannot_impersonate_two_independent_reviews(reference_package):
    inputs, references = reference_package
    first = annotation_for(inputs.cases[0], references.cases[0], "test-reviewer-1")
    final = deepcopy(first)
    final.update(annotation_id="test-adjudication", phase="adjudication", supersedes=[
        "test-reviewer-1"
    ])
    batch = AnnotationSet(format="mafin-human-annotations/1", annotations=[first, final])
    with pytest.raises(ValueError, match="two independent reviewers"):
        validate_annotations(inputs, batch)
    second = annotation_for(inputs.cases[0], references.cases[0], "test-reviewer-2")
    final["supersedes"].append("test-reviewer-2")
    batch = AnnotationSet(format="mafin-human-annotations/1", annotations=[first, second, final])
    validate_annotations(inputs, batch)


def test_declared_counterfactual_invariance_must_hold(reference_package):
    _, references = reference_package
    index = CaseIndex.model_validate_json((DATA / "case-index.json").read_text())
    references.cases[19].checks[0].status = "met"
    with pytest.raises(ValueError, match="invariance is broken"):
        validate_case_index(index, references)


def test_authored_numbers_against_independent_decimal_calculations(reference_package):
    inputs, references = reference_package
    # Hand-authored labels are stored separately; these checks recompute from facts,
    # not from the label writer or a model's output. They are not domain review.
    packets = {case.case_id: case for case in inputs.cases}
    gold = {case.case_id: case for case in references.cases}
    for case_id in ["dev-004", "dev-010"]:
        packet = packets[case_id]
        facts = {e.entity: Decimal(e.value) for e in packet.evidence
                 if e.metric == "position_weight"}
        judgments = {c.check_id: c.status for c in gold[case_id].checks}
        assert sum(facts.values()) == Decimal(1)
        for item in packet.assessment_plan:
            if item.metric == "position_weight":
                assert judgments[item.check_id] == (
                    "violated" if facts[item.entity] > Decimal(item.limit) else "met"
                )
    for case_id in ["dev-021", "dev-022"]:
        facts = {e.evidence_id: e.value for e in packets[case_id].evidence}
        contribution = Decimal(facts["w-A"]) * Decimal(facts["share"])
        assert contribution == Decimal(gold[case_id].observations[0].lower)
    for case_id in ["dev-013", "dev-014"]:
        facts = {e.evidence_id: e.value for e in packets[case_id].evidence}
        low = Decimal(facts["w-X"])
        high = low + Decimal(facts["w-U"])
        assert high == Decimal(gold[case_id].observations[0].upper) == 1
        assert gold[case_id].checks[0].status == (
            "violated" if low > Decimal("0.30") else "undetermined"
        )
