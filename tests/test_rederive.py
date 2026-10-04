"""Rule re-derivation of synthetic reference labels, without model calls or network."""

from decimal import Decimal
from pathlib import Path

import pytest

from mafin.research.rederive import UnsupportedShape, rederive_case, validate_rederivation
from mafin.research.reference import InputSet, ReferenceSet

DATA = Path(__file__).resolve().parents[1] / "docs/research/reference"


@pytest.fixture
def reference_package():
    return (
        InputSet.model_validate_json((DATA / "inputs.json").read_text()),
        ReferenceSet.model_validate_json((DATA / "labels.json").read_text()),
    )


def case(inputs, case_id):
    return next(item for item in inputs.cases if item.case_id == case_id)


def reference(references, case_id):
    return next(item for item in references.cases if item.case_id == case_id)


def evidence(packet, evidence_id):
    return next(item for item in packet.evidence if item.evidence_id == evidence_id)


def test_every_authored_check_follows_the_written_rules(reference_package):
    assert validate_rederivation(*reference_package) == 54


@pytest.mark.parametrize("corrupt", [
    lambda refs: setattr(reference(refs, "dev-004").checks[2], "status", "violated"),
    lambda refs: setattr(
        reference(refs, "dev-027").checks[0].unresolved_requirements[0], "reason", "stale_input"
    ),
    lambda refs: setattr(reference(refs, "dev-013").observations[0], "lower", "0.20"),
    lambda refs: reference(refs, "dev-021").checks[0].support_sets[0].remove("share"),
    lambda refs: reference(refs, "dev-016").checks[0].unresolved_requirements.clear(),
], ids=["status", "gap-reason", "sector-bound", "missing-support", "missing-gap"])
def test_corrupted_labels_disagree_with_rules(reference_package, corrupt):
    inputs, references = reference_package
    corrupt(references)
    with pytest.raises(ValueError, match="re-derivation disagreements"):
        validate_rederivation(inputs, references)


def test_rules_follow_packet_changes_not_stored_labels(reference_package):
    inputs, _ = reference_package
    packet = case(inputs, "dev-014")
    evidence(packet, "w-X").value, evidence(packet, "w-U").value = "0.35", "0.65"
    derived = rederive_case(packet)["sector-X"]
    assert (derived.status, derived.bounds) == ("violated", (Decimal("0.35"), Decimal("1.00")))

    packet = case(inputs, "dev-009")
    evidence(packet, "vol").observation_date = packet.diagnosis_date
    assert rederive_case(packet)["volatility"].status == "met"

    packet = case(inputs, "dev-021")
    evidence(packet, "share").value = "0.20"
    assert rederive_case(packet)["total-contribution"].status == "violated"


def test_assignment_to_other_resources_meets_the_funding_rule(reference_package):
    inputs, _ = reference_package
    packet = case(inputs, "dev-015")
    evidence(packet, "funding").value = "other_resources"
    derived = rederive_case(packet)["funding-O"]
    assert (derived.status, derived.gaps) == ("met", frozenset())
    assert "funding" in derived.support


def test_boundary_equality_meets_an_inclusive_cap(reference_package):
    inputs, _ = reference_package
    derived = rederive_case(case(inputs, "dev-010"))["position-A"]
    assert derived.status == "met" and derived.bounds == (Decimal("0.40"), Decimal("0.40"))


def test_shapes_without_a_documented_convention_raise(reference_package):
    inputs, _ = reference_package
    packet = case(inputs, "dev-015")
    evidence(packet, "funding").value = "unassigned"
    with pytest.raises(UnsupportedShape, match="funding assignment"):
        rederive_case(packet)

    packet = case(inputs, "dev-004")
    packet.scope.complete_for_declared_scope = False
    with pytest.raises(UnsupportedShape, match="incomplete known scope"):
        rederive_case(packet)

    packet = case(inputs, "dev-021")
    evidence(packet, "share").scope = "reported_slice"
    with pytest.raises(UnsupportedShape, match="outside scope"):
        rederive_case(packet)
