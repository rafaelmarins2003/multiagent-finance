"""Checksummed artifact inventory and explicit, confined historical path mapping."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath


class ArtifactError(ValueError):
    """The artifact is incomplete, altered, or attempts to use an external path."""


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def safe_path(root: Path, name: str) -> Path:
    relative = PurePosixPath(name)
    if (
        not name
        or relative.is_absolute()
        or ".." in relative.parts
        or "\\" in name
        or str(relative) != name
    ):
        raise ArtifactError(f"Noncanonical artifact path: {name}")
    path = root / name
    if any(part.is_symlink() for part in [path, *path.parents] if part != root.parent):
        raise ArtifactError(f"Symlink is not a packaged input: {name}")
    if not path.resolve().is_relative_to(root.resolve()):
        raise ArtifactError(f"Artifact path escapes its root: {name}")
    return path


class Inventory:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.manifest = read_json(self.root / "artifact.json")
        if self.manifest.get("version") != "mafin-main-artifact/1":
            raise ArtifactError("Unknown artifact version")
        self.files = self.manifest["files"]
        self.paths = self.manifest["historical_paths"]

    def file(self, name: str) -> Path:
        if name not in self.files:
            raise ArtifactError(f"Input is not in the inventory: {name}")
        path = safe_path(self.root, name)
        if not path.is_file():
            raise ArtifactError(f"Missing packaged input: {name}")
        return path

    def historical(self, value: str) -> Path:
        # Never try a recorded host path, even if it happens to exist here.
        if value not in self.paths:
            raise ArtifactError(f"Historical path has no explicit mapping: {value}")
        return self.file(self.paths[value])

    def verify(self) -> None:
        for name, entry in self.files.items():
            path = self.file(name)
            if path.stat().st_size != entry["bytes"] or digest(path) != entry["sha256"]:
                raise ArtifactError(f"Packaged input checksum differs: {name}")
        for name in self.paths.values():
            self.file(name)


def same_bytes(actual: bytes, expected: Path, description: str) -> None:
    if actual != expected.read_bytes():
        raise ArtifactError(f"Reproduced {description} differs from the archived result")


def json_bytes(value: dict) -> bytes:
    return (json.dumps(value, indent=2) + "\n").encode()
