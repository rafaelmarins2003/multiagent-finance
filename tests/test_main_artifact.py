"""Portable release input integrity must fail closed on corruption and host paths."""

import json

import pytest

from scripts.artifact_tools.integrity import ArtifactError, Inventory, digest, safe_path


def test_inventory_rejects_changed_bytes_and_missing_historical_mapping(tmp_path):
    payload = tmp_path / "study" / "evidence.json"
    payload.parent.mkdir()
    payload.write_text('{"value":1}\n')
    manifest = {
        "version": "mafin-main-artifact/1",
        "files": {
            "study/evidence.json": {
                "sha256": digest(payload),
                "bytes": payload.stat().st_size,
            }
        },
        "historical_paths": {"/recorded/workstation/evidence.json": "study/evidence.json"},
    }
    (tmp_path / "artifact.json").write_text(json.dumps(manifest))
    inventory = Inventory(tmp_path)
    inventory.verify()
    assert inventory.historical("/recorded/workstation/evidence.json") == payload
    with pytest.raises(ArtifactError, match="no explicit mapping"):
        inventory.historical(str(payload))
    payload.write_text('{"value":2}\n')
    with pytest.raises(ArtifactError, match="checksum differs"):
        inventory.verify()


def test_artifact_path_is_confined_and_symlink_free(tmp_path):
    outside = tmp_path.parent / "elsewhere"
    (tmp_path / "link").symlink_to(outside, target_is_directory=True)
    for name in ["../elsewhere/file", "/tmp/file", "study/../../file", "link/file"]:
        with pytest.raises(ArtifactError):
            safe_path(tmp_path, name)
