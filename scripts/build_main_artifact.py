"""Build a local, immutable M13 release candidate; never upload or invoke models."""

from __future__ import annotations

import argparse
import gzip
import os
import shutil
import sqlite3
import tarfile
import zipfile
from pathlib import Path

from artifact_tools.integrity import ArtifactError, digest, json_bytes, read_json, safe_path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "data/results/main-0.2-preflight/source"
PAPER = (
    ROOT / "article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS"
)


def credential_values() -> list[bytes]:
    values = {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
    return [
        value.encode()
        for key, value in values.items()
        if key.endswith(("_API_KEY", "_TOKEN", "_PASSWORD", "_SECRET"))
        and value
        and len(value) >= 8
    ]


def scan_credentials(path: Path, secrets: list[bytes]) -> None:
    if not secrets:
        return
    overlap = max(map(len, secrets)) - 1
    previous = b""
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            window = previous + chunk
            if any(secret in window for secret in secrets):
                raise ArtifactError(f"Known credential found; refuse packaging {path.name}")
            previous = window[-overlap:] if overlap else b""


class Package:
    def __init__(self, destination: Path):
        self.root = destination
        self.entries = {}
        self.paths = {}
        self.secrets = credential_values()

    def add(self, source: Path, name: str, *, expected: str | None = None) -> None:
        if source.is_symlink() or not source.is_file():
            raise ArtifactError(f"Input must be a regular file: {source.name}")
        checksum = digest(source)
        if expected is not None and checksum != expected:
            raise ArtifactError(f"Source checksum differs: {source.name}")
        scan_credentials(source, self.secrets)
        target = safe_path(self.root, name)
        if name in self.entries:
            if self.entries[name]["sha256"] != checksum:
                raise ArtifactError(f"Conflicting package destination: {name}")
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if digest(target) != checksum:
            raise ArtifactError(f"Copied input checksum differs: {name}")
        self.entries[name] = {"sha256": checksum, "bytes": target.stat().st_size}

    def historical(self, original: str, name: str, *, expected: str | None = None) -> None:
        self.add(Path(original), name, expected=expected)
        if original in self.paths and self.paths[original] != name:
            raise ArtifactError("Historical path has conflicting destinations")
        self.paths[original] = name

    def text(self, name: str, content: str) -> None:
        target = safe_path(self.root, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x") as stream:
            stream.write(content)
        self.entries[name] = {"sha256": digest(target), "bytes": target.stat().st_size}


def build(destination: Path) -> dict:
    package = Package(destination)
    run = ROOT / "data/results/main-0.2"
    audit = read_json(run / "completion.json")
    status = read_json(run / "status.json")
    if status["status"] != "completed" or status["active"]:
        raise ArtifactError("Only a completed matrix can be packaged")
    receipt = read_json(Path(audit["preflight_path"]))
    package.historical(
        audit["preflight_path"],
        "study/data/results/main-0.2-preflight/validation-3/receipt.json",
        expected=audit["preflight_sha256"],
    )
    for entry in [receipt["source_archive"], *receipt["checks"], *receipt["manifests"].values()]:
        original = entry.get("path") or entry["log"]
        relative = Path(original).relative_to(ROOT).as_posix()
        package.historical(original, "study/" + relative, expected=entry["sha256"])
    with zipfile.ZipFile(receipt["source_archive"]["path"]) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            target = safe_path(destination, "study/" + entry.filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(entry))
            scan_credentials(target, package.secrets)
            package.entries["study/" + entry.filename] = {
                "sha256": digest(target),
                "bytes": target.stat().st_size,
            }
    for relative, checksum in audit["files"].items():
        package.add(ROOT / relative, "study/" + relative, expected=checksum)
        if relative.endswith(".sqlite3"):
            # SQLite WAL mode can keep committed rows outside the main database.
            # The original seal hashes only the main file, so preserve and hash
            # both live companion files in this portable inventory as well.
            for suffix in ("-wal", "-shm"):
                package.add(ROOT / (relative + suffix), "study/" + relative + suffix)
    results = [p for condition in audit["conditions"].values() for p in condition["result_files"]]
    for relative in results:
        path = ROOT / relative
        package.add(
            path.with_suffix(".seal.json"), "study/" + str(Path(relative).with_suffix(".seal.json"))
        )
        manifest = read_json(path)["run_manifest"]
        for key in ["trace_db", "selected_inputs_path", "output_path"]:
            suffix = {
                "trace_db": ".sqlite3",
                "selected_inputs_path": ".inputs.json",
                "output_path": ".json",
            }[key]
            name = "study/" + str(Path(relative).with_suffix(suffix))
            package.paths[manifest[key]] = name
        database = destination / package.paths[manifest["trace_db"]]
        with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as connection:
            count = connection.execute("SELECT count(*) FROM baseline_results").fetchone()[0]
        if count != len(read_json(path)["results"]):
            raise ArtifactError(f"Portable SQLite trace omits committed outcomes: {relative}")
    for name in ["completion.json", "status.json", "events.jsonl", "final-analysis.json"]:
        package.add(run / name, "study/data/results/main-0.2/" + name)
    recovery = read_json(run / "final-analysis.json")["operational_recovery"]
    record_path = Path(recovery["record_path"])
    record = read_json(record_path)
    relative_recovery = "study/data/results/main-0.2/recovery-2026-09-27/"
    package.historical(
        str(record_path), relative_recovery + "record.json", expected=recovery["record_sha256"]
    )
    package.historical(
        record["adapter_path"], relative_recovery + "adapter.py", expected=record["adapter_sha256"]
    )
    for entry in record["validation"]:
        package.historical(
            entry["path"], relative_recovery + Path(entry["path"]).name, expected=entry["sha256"]
        )
    for source_root, relative_root in [
        (ROOT / "data/public", "study/data/public"),
        (ROOT / "docs/research", "study/docs/research"),
        (FROZEN / "tests", "study/tests"),
        (FROZEN / "config", "study/config"),
    ]:
        for path in sorted(source_root.rglob("*")):
            if (
                path.is_file()
                and not path.is_symlink()
                and path.suffix in {".py", ".md", ".json", ".toml"}
            ):
                package.add(path, relative_root + "/" + path.relative_to(source_root).as_posix())
    for name in ["LICENSE", "LICENSE-DATA", "LICENSING.md"]:
        package.add(ROOT / name, name)
    package.add(ROOT / "docs/research/artifact-guide.md", "README.md")
    for name in ["review_main.py", "generate_main_assets.py"]:
        package.add(ROOT / "scripts" / name, "reproduction/" + name)
    for path in sorted((ROOT / "scripts/artifact_tools").glob("*.py")):
        package.add(path, "reproduction/artifact_tools/" + path.name)
    package.add(ROOT / "scripts/build_main_artifact.py", "reproduction/build_main_artifact.py")
    package.add(run / "review-2026-09-27/diagnostics.json", "expected/diagnostics.json")
    for path in sorted((PAPER / "generated").iterdir()):
        if path.is_file():
            package.add(path, "expected/generated/" + path.name)
    package.text(
        "reproduce.py",
        '"""Offline entry point for the packaged frozen study."""\n'
        "import sys\nfrom pathlib import Path\n"
        'sys.path.insert(0, str(Path(__file__).resolve().parent / "reproduction"))\n'
        "from artifact_tools.replay import main\n"
        'if __name__ == "__main__":\n    main()\n',
    )
    return {
        "version": "mafin-main-artifact/1",
        "release": destination.name,
        "publication_status": "local_release_candidate",
        "source_sha256": audit["source_sha256"],
        "planned_items": audit["planned_items"],
        "files": dict(sorted(package.entries.items())),
        "historical_paths": dict(sorted(package.paths.items())),
        "known_credential_scan": "passed; values not recorded",
        "omissions": [
            "credentials and .env",
            "virtual environments and caches",
            "third-party broker portfolios",
            "manuscript and LaTeX templates",
            "pilot/model-screen raw outputs",
            "provider model weights",
            "unsealed launcher stdout and workstation control files",
        ],
        "raw_results_modified": False,
        "sqlite_wal_companions_packaged": True,
        "inference_started": False,
    }


def archive(directory: Path, target: Path) -> None:
    with (
        target.open("xb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w|") as output,
    ):
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            info = output.gettarinfo(
                str(path), arcname=f"{directory.name}/{path.relative_to(directory)}"
            )
            info.uid = info.gid = info.mtime = 0
            info.uname = info.gname = ""
            info.mode = 0o644
            with path.open("rb") as stream:
                output.addfile(info, stream)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New package directory")
    parser.add_argument("--archive", type=Path, required=True, help="New .tar.gz path")
    args = parser.parse_args()
    destination = args.output.resolve()
    if destination.exists() or args.archive.exists():
        raise SystemExit("Use new paths; existing artifacts are preserved")
    destination.mkdir(parents=True)
    manifest = build(destination)
    (destination / "artifact.json").write_bytes(json_bytes(manifest))
    (destination / "artifact.json.sha256").write_text(digest(destination / "artifact.json") + "\n")
    print(
        f"Prepared {len(manifest['files'])} files; compressing the release candidate...", flush=True
    )
    archive(destination, args.archive)
    args.archive.with_suffix(args.archive.suffix + ".sha256").write_text(
        f"{digest(args.archive)}  {args.archive.name}\n"
    )
    print(f"Built {args.archive} ({args.archive.stat().st_size:,} bytes)", flush=True)


if __name__ == "__main__":
    main()
