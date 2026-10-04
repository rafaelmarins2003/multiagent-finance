"""Reconstructable, credential-free source snapshots for dirty development runs."""

from __future__ import annotations

import hashlib
import importlib.metadata
import platform
import zipfile
from pathlib import Path

from mafin.tracing.store import stable_hash

ROOT = Path(__file__).resolve().parents[3]


def source_files(root: Path = ROOT) -> dict[str, bytes]:
    # Deliberate allowlist: no .env, caches, traces or private/local datasets.
    paths = [*root.glob("src/**/*.py"), *root.glob("scripts/*.py"), *root.glob("scripts/*.sh")]
    paths += [root / name for name in ("pyproject.toml", "uv.lock")]
    return {
        str(path.relative_to(root)): path.read_bytes() for path in sorted(paths)
        if path.is_file() and not path.is_symlink()
    }


def source_snapshot(root: Path = ROOT) -> dict:
    files = source_files(root)
    hashes = {name: hashlib.sha256(content).hexdigest() for name, content in files.items()}
    return {
        "sha256": stable_hash(hashes), "files": hashes,
        "scope": "Python source, experimental shell scripts, pyproject.toml and uv.lock",
    }


def write_source_archive(path: Path, expected: dict, root: Path = ROOT) -> None:
    files = source_files(root)
    hashes = {name: hashlib.sha256(content).hexdigest() for name, content in files.items()}
    if hashes != expected["files"]:
        raise ValueError("source changed after the execution plan was built")
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            archive.writestr(info, content)


def runtime_versions() -> dict:
    names = ("mafin", "langchain-core", "langchain-ollama", "langgraph", "ollama", "pydantic")
    packages = {}
    for name in names:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    return {"python": platform.python_version(), "system": platform.system(), "packages": packages}
