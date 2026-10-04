"""Verification integrity, error probes and preservation of raw versus corrected outputs."""

import json
from pathlib import Path

import pytest

from mafin.analysis.grounding import SnapshotIndex
from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.outputs import DiagnosisRecord, build_record
from mafin.diagnosis.verification import (
    VerificationReport,
    record_digest,
    verify_record,
)
from mafin.research.verifier_audit import FIXTURES, run_audit
from scripts.verify_diagnosis import main as verify_main
from tests.diagnosis_fixtures import reference_output, references, v2_packets


def original(case="dev-004"):
    packet = v2_packets()[case]
    return packet, build_record(packet, reference_output(references()[case]))


def test_authored_error_analysis_has_no_scoped_errors_but_misses_prose():
    report = run_audit()
    assert report["contract_confusion"] == {
        "true_positive": 38, "false_positive": 0, "true_negative": 20, "false_negative": 0,
    }
    assert report["known_prose_errors_unassessed"] == 3
    assert report["known_prose_errors_not_flagged"] == 3
    # The tracked report is reproducible and cannot drift away from its fixtures.
    assert report == json.loads((FIXTURES.parent / "results.json").read_text())


def test_raw_errors_are_preserved_and_replacement_is_explicit():
    packet, raw = original()
    raw.output.checks[0].status = "met"  # deliberately wrong; summary still has B's breach
    raw = build_record(packet, raw.output)
    before, packet_before = raw.model_dump_json(), packet.model_dump_json()
    report = verify_record(packet, raw)
    assert report.outcome == "failed"
    assert report.corrected_record is None and report.correction_policy == "none"
    assert report.raw_record_sha256 == record_digest(raw)
    replaced = verify_record(packet, raw, replace=True)
    assert replaced.outcome == "failed"  # replacement cannot change the raw verdict
    assert replaced.corrected_record.output.checks[0].status == "violated"
    assert replaced.correction_policy == "replace_with_deterministic_record"
    assert raw.model_dump_json() == before and packet.model_dump_json() == packet_before
    assert replaced.corrected_record.output.explanation != raw.output.explanation
    assert VerificationReport.model_validate_json(replaced.model_dump_json()) == replaced


def test_saved_summary_tampering_is_detected_without_rewriting_it():
    packet, raw = original()
    raw.summary.alignment = "no_violations_found"
    report = verify_record(packet, raw)
    assert report.outcome == "failed"
    assert "record_metadata_mismatch" in {f.code for f in report.findings}
    assert raw.summary.alignment == "no_violations_found"


@pytest.mark.parametrize("field", ["input_sha256", "case_id", "assessment_policy_version"])
def test_unrelated_record_cannot_be_verified_or_corrected(field):
    packet, raw = original()
    setattr(raw, field, "f" * 64 if field == "input_sha256" else "unrelated")
    report = verify_record(packet, raw, replace=True)
    assert report.outcome == "unavailable"
    assert report.deterministic_record is None and report.corrected_record is None
    assert report.findings[0].code == "record_packet_mismatch"


def test_unknown_policy_cannot_receive_a_silent_rule_version_fallback():
    packet, raw = original()
    data = packet.model_dump()
    data["assessment_policy_version"] = "future-rules/9"
    packet = DiagnosisInput.model_validate(data)
    report = verify_record(packet, build_record(packet, raw.output))
    assert report.outcome == "unavailable"
    assert report.findings[-1].code == "unsupported_verification"


def test_structural_errors_are_verifier_findings_not_financial_abstention():
    packet, raw = original()
    raw.output.checks.pop(0)
    raw = build_record(packet, raw.output)
    report = verify_record(packet, raw)
    assert raw.validity == "invalid" and raw.summary is None
    assert report.outcome == "failed"
    assert "missing_check" in {f.code for f in report.findings}
    assert report.deterministic_record.summary.alignment == "violations_found"


def test_extra_known_citations_are_visible_but_do_not_redefine_the_pass_gate():
    packet, raw = original("dev-001")
    raw.output.checks[0].evidence_refs.append("w-B")
    raw = build_record(packet, raw.output)
    report = verify_record(packet, raw)
    assert report.outcome == "passed"
    assert [(f.code, f.severity) for f in report.findings] == [("extra_check_citation", "info")]


@pytest.mark.parametrize("replace", [False, True])
def test_offline_cli_retains_raw_record_and_does_not_hide_failed_verification(
    tmp_path, monkeypatch, replace,
):
    packet, raw = original()
    raw.output.checks[0].status = "met"
    raw = build_record(packet, raw.output)
    input_path, record_path, output_path = [tmp_path / f"{name}.json" for name in (
        "input", "record", "verification",
    )]
    input_path.write_text(packet.model_dump_json())
    record_path.write_text(raw.model_dump_json())
    argv = [
        "verify_diagnosis", "--packet", str(input_path), "--record", str(record_path),
        "--output", str(output_path),
    ]
    if replace:
        argv.append("--replace-with-rules")
    monkeypatch.setattr("sys.argv", argv)
    assert verify_main() == 1
    saved = json.loads(output_path.read_text())
    assert DiagnosisRecord.model_validate(saved["raw_record"]) == raw
    assert (saved["verification"]["corrected_record"] is not None) == replace
    assert record_path.read_text() == raw.model_dump_json()


def test_cli_refuses_to_overwrite_the_raw_record(tmp_path, monkeypatch):
    path = str(tmp_path / "raw.json")
    monkeypatch.setattr("sys.argv", [
        "verify_diagnosis", "--packet", path, "--record", path, "--output", path,
    ])
    with pytest.raises(SystemExit) as exc:
        verify_main()
    assert exc.value.code == 2
    assert not Path(path).exists()


@pytest.mark.parametrize("snapshot_wrapper", [False, True])
def test_legacy_global_numeric_matcher_refuses_v2(snapshot_wrapper):
    packet, _ = original()
    data = packet.model_dump(mode="json")
    if snapshot_wrapper:
        data = {"diagnosis_input": data}
    with pytest.raises(ValueError, match="v2 evidence requires"):
        SnapshotIndex(data)
