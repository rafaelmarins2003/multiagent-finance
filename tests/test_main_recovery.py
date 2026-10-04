"""Recovery compatibility is narrow, reversible and never alters inference."""

from pathlib import Path

import pytest

import mafin.analysis.conditions as conditions
from mafin.analysis.scoring import ScoringError
from mafin.research.main_audit import atomic_json, inspect_chain, read_json
from mafin.research.main_plan import digest
from scripts import recover_main as recovery
from tests.test_main_execution import harness as harness


@pytest.fixture
def stopped_chain(harness, monkeypatch):
    provider, run = harness
    provider.failures = {2: RuntimeError("status code: 429 usage limit")}
    first, payload, block = run()
    payload["run_manifest"]["debate_min_rounds"] = 1
    atomic_json(first, payload)
    provider.failures = {}
    second, resumed, _ = run("resume-1", first)
    resumed["run_manifest"]["debate_min_rounds"] = 2
    atomic_json(second, resumed)
    # The development-only harness tests trace/recovery behavior separately from
    # the production validator, whose real-CLI tests remain active in the suite.
    monkeypatch.setattr(recovery, "validate_main_manifest", lambda *a, **kw: None)
    return [first, second], block


def test_metadata_recovery_preserves_chain_spend_and_restores_strict_collector(
    stopped_chain, tmp_path,
):
    paths, block = stopped_chain
    hashes = [digest(p) for p in paths]
    original_collect = conditions.collect
    with pytest.raises(ScoringError, match="debate_min_rounds"):
        conditions.collect_conditions(paths)
    with recovery.legacy_metadata_adapter({}, recovery.FROZEN_SOURCE):
        chain = inspect_chain(tmp_path, block, {}, recovery.FROZEN_SOURCE)
        assert chain["counts"] == {"ok": 3}
        items, _ = conditions.collect_conditions(paths)
        histories = [row.get("_execution_history", [row])
                     for group in items.values() for _, row in group.values()]
        assert sum(len(history) for history in histories) == 4  # One failed attempt retained.
    assert conditions.collect is original_collect
    assert [digest(p) for p in paths] == hashes
    with pytest.raises(ScoringError, match="debate_min_rounds"):
        conditions.collect_conditions(paths)


@pytest.mark.parametrize("field,value", [
    ("debate_min_rounds", 3), ("debate_min_rounds", True),
    ("input_schema_versions", ["mafin-diagnosis-input/1"]),
    ("temperature", 0.9), ("debate_max_rounds", 99),
])
def test_recovery_does_not_allow_unreviewed_variations(stopped_chain, field, value):
    paths, _ = stopped_chain
    payload = read_json(paths[1])
    payload["run_manifest"][field] = value
    atomic_json(paths[1], payload)
    with recovery.legacy_metadata_adapter({}, recovery.FROZEN_SOURCE), pytest.raises(ScoringError):
        conditions.collect_conditions(paths)


def test_recovery_rejects_other_sources_and_restores_collector_after_error():
    original = conditions.collect
    with pytest.raises(ScoringError, match="audited frozen source"), \
            recovery.legacy_metadata_adapter({}, "unreviewed"):
        pass
    with pytest.raises(RuntimeError), recovery.legacy_metadata_adapter({}, recovery.FROZEN_SOURCE):
        raise RuntimeError("controller failed")
    assert conditions.collect is original


def test_recovery_record_refuses_changed_adapter_or_validation_evidence(tmp_path, monkeypatch):
    preflight, validation = tmp_path / "receipt.json", tmp_path / "tests.txt"
    preflight.write_text('{}')
    validation.write_text('passed')
    path = tmp_path / "recovery.json"
    atomic_json(path, {
        "status": "validated", "source_sha256": recovery.FROZEN_SOURCE,
        "declarations": recovery.DECLARATION,
        "adapter_sha256": digest(Path(recovery.__file__)),
        "preflight_sha256": digest(preflight),
        "validation": [{"path": str(validation), "sha256": digest(validation)}],
    })
    recovery.verify_adapter_record(path, preflight)
    validation.write_text('changed')
    with pytest.raises(ScoringError, match="validation evidence changed"):
        recovery.verify_adapter_record(path, preflight)
    monkeypatch.setattr(recovery, "__file__", str(validation))
    with pytest.raises(ScoringError, match="adapter and preflight"):
        recovery.verify_adapter_record(path, preflight)
