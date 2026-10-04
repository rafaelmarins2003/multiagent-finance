"""v2 output validation and code-derived summaries, without model calls."""

import pytest

from mafin.diagnosis.outputs import build_record, derive_summary
from tests.diagnosis_fixtures import reference_output, references, v2_packets


@pytest.fixture(scope="module")
def package():
    return v2_packets(), references()


def test_derived_summary_matches_every_reference_summary(package):
    packets, refs = package
    for case_id, packet in packets.items():
        record = build_record(packet, reference_output(refs[case_id]))
        assert record.validity == "valid", case_id
        assert record.findings == [], case_id
        assert record.summary.model_dump() == refs[case_id].summary.model_dump(), case_id


def test_empty_or_inapplicable_plans_are_not_a_vacuous_pass(package):
    packets, refs = package
    for case_id in ("dev-008", "dev-024"):
        summary = build_record(packets[case_id], reference_output(refs[case_id])).summary
        assert (summary.alignment, summary.coverage) == ("undetermined", "none")
    assert derive_summary(["met", "violated", "undetermined"]).coverage == "partial"


def corrupt(output, change):
    data = output.model_dump()
    change(data)
    return type(output).model_validate(data)


STRUCTURAL = [
    (lambda d: d["checks"].pop(), "missing_check"),
    (lambda d: d["checks"].append(dict(d["checks"][0])), "duplicate_check"),
    (lambda d: d["checks"][0].update(check_id="position-Z"), "unknown_check"),
    (lambda d: d["checks"][3].update(gaps=[]), "gap_status_mismatch"),
    (lambda d: d["checks"][0].update(gaps=[{
        "reason": "missing_input", "required_input": "x", "resolution": "y"
    }]), "gap_status_mismatch"),
    (lambda d: d["observations"][0].update(lower="40%"), "invalid_bounds"),
    (lambda d: d["observations"][0].update(lower="0.50"), "invalid_bounds"),
    (lambda d: d["checks"][0].update(observation_ids=["nowhere"]), "unknown_observation_link"),
]


@pytest.mark.parametrize(("change", "code"), STRUCTURAL)
def test_structural_defects_invalidate_output_and_suppress_summary(package, change, code):
    packets, refs = package
    output = corrupt(reference_output(refs["dev-004"]), change)
    record = build_record(packets["dev-004"], output)
    assert record.validity == "invalid" and record.summary is None
    assert code in {finding.code for finding in record.findings}
    assert record.output == output  # raw output is kept for inspection


def test_omitting_a_known_breach_cannot_produce_a_pass(package):
    packets, refs = package
    output = corrupt(
        reference_output(refs["dev-011"]),
        lambda d: d.update(checks=[c for c in d["checks"] if c["status"] != "violated"]),
    )
    record = build_record(packets["dev-011"], output)
    assert record.summary is None and record.validity == "invalid"


def test_invented_citation_is_kept_as_a_content_finding(package):
    packets, refs = package
    output = corrupt(
        reference_output(refs["dev-004"]),
        lambda d: d["checks"][0]["evidence_refs"].append("broker-report"),
    )
    record = build_record(packets["dev-004"], output)
    assert record.validity == "valid" and record.summary.alignment == "violations_found"
    assert [(f.code, f.subject) for f in record.findings] == [
        ("unknown_evidence_ref", "position-A")
    ]
