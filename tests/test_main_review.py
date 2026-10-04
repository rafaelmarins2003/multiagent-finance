"""Report exports refuse a changed replay or mismatched completion provenance."""

import json

import pytest

from mafin.research.main_plan import digest
from scripts.review_main import verified_reports


def test_review_requires_unchanged_replay_and_completion(tmp_path):
    completion, original, replay = [tmp_path / name for name in
                                    ["completion.json", "original.json", "replay.json"]]
    completion.write_text('{"status": "closed"}\n')
    report = {"completion_audit_sha256": digest(completion), "primary": {"difference": .1}}
    original.write_text(json.dumps(report))
    replay.write_bytes(original.read_bytes())
    assert verified_reports(original, replay, completion) == report
    replay.write_text(original.read_text().replace('0.1', '0.2'))
    with pytest.raises(ValueError, match="byte for byte"):
        verified_reports(original, replay, completion)
    replay.write_bytes(original.read_bytes())
    completion.write_text('{"status": "changed"}\n')
    with pytest.raises(ValueError, match="different completion"):
        verified_reports(original, replay, completion)
