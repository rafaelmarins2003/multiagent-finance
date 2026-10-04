"""Three fixed worker queues, graceful case-boundary stops and bounded resumes."""

from __future__ import annotations

import fcntl
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from mafin.analysis.scoring import ScoringError
from mafin.research.main_audit import (
    atomic_json,
    audit_matrix,
    inspect_chain,
    read_json,
    trace_audit,
    verify_receipt,
)
from mafin.research.main_plan import (
    block_arguments,
    block_environment,
    digest,
    validate_main_manifest,
)
from mafin.tracing.manifest import git_state
from mafin.tracing.provenance import source_snapshot

OVERLOAD_WAIT_SECONDS = 600
USAGE_WAIT_SECONDS = 3600


def now() -> str:
    return datetime.now(UTC).isoformat()


def acquire_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        handle.close()
        raise ScoringError("the matrix already has an active supervisor or worker") from exc
    return handle


def provider_delay(payload: dict) -> int:
    if payload["run_manifest"]["block_status"] != "stopped_overload":
        return 0
    errors = " ".join(str(a.get("error", "")) for row in payload["results"]
                      for a in row.get("attempts", []) if a.get("error_kind") == "overload")
    return (USAGE_WAIT_SECONDS if any(word in errors.lower()
                                     for word in ("usage", "quota", "weekly", "daily", "limit",
                                                  "status code: 402"))
            else OVERLOAD_WAIT_SECONDS)


def operational_progress(database: Path) -> dict:
    """Read only operational columns; never diagnoses or reference labels."""
    if not database.exists():
        return {"outcomes": 0, "attempts": 0}
    try:
        with sqlite3.connect(f"file:{database}?mode=ro", uri=True, timeout=1) as conn:
            counts = dict(conn.execute(
                "SELECT status, count(*) FROM baseline_results GROUP BY status"
            ).fetchall())
            attempts, known, missing = conn.execute(
                "SELECT count(*), coalesce(sum(output_tokens),0), "
                "sum(CASE WHEN output_tokens IS NULL THEN 1 ELSE 0 END) FROM llm_calls"
            ).fetchone()
        return {"outcomes": sum(counts.values()), "counts": counts, "attempts": attempts,
                "observed_output_tokens": known, "attempts_without_output_usage": missing or 0}
    except sqlite3.OperationalError:
        return {"status": "trace_initializing_or_busy"}


class Supervisor:
    def __init__(self, root: Path, plan: dict, receipt_path: Path, lock):
        self.root, self.plan, self.receipt_path, self.lock = root, plan, receipt_path, lock
        self.directory = root / "data/results/main-0.2"
        self.receipt = verify_receipt(receipt_path, plan, source_snapshot(root)["sha256"])
        self.sha = self.receipt["source_snapshot"]["sha256"]
        self.blocks = {block["id"]: block for block in plan["blocks"]}
        self.active, self.closed, self.sealed = {}, {}, set()
        self.stop_file = self.directory / "STOP"
        self.worker_stop = self.directory / "workers.stop"
        self.requested_stop = False
        self.failure = None
        self.directory.mkdir(parents=True, exist_ok=True)
        status = self.directory / "status.json"
        previous = read_json(status) if status.exists() else {}
        if previous and previous.get("preflight_sha256") != digest(receipt_path):
            raise ScoringError("existing execution uses another preflight receipt")
        if previous.get("status") == "completed" or (self.directory / "completion.json").exists():
            raise ScoringError("the final matrix is already closed; do not relaunch it")
        self.started_at = previous.get("started_at", now())
        self.cooldown_until = previous.get("cooldown_until_epoch", 0)
        self.event("supervisor_started", pid=os.getpid())

    def event(self, kind: str, **fields) -> None:
        with (self.directory / "events.jsonl").open("a") as stream:
            stream.write(json.dumps({"recorded_at": now(), "event": kind, **fields}) + "\n")

    def check_source(self) -> None:
        if (source_snapshot(self.root)["sha256"] != self.sha
                or git_state() != {"git_commit": self.receipt["git_commit"], "git_dirty": False}):
            raise ScoringError("source/commit changed after preflight")

    def launch(self, worker: int, block: dict, chain: dict) -> None:
        self.check_source()
        path, parent = chain["next_path"], chain["parent"]
        if any(path.with_suffix(suffix).exists() for suffix in
               (".json", ".sqlite3", ".inputs.json", ".log", ".plan.json")):
            raise ScoringError("refusing to overwrite an existing execution artifact")
        path.parent.mkdir(parents=True, exist_ok=True)
        arguments = block_arguments(block, self.plan, dry_run=False)
        for option, value in (("--output", path), ("--trace-db", path.with_suffix(".sqlite3"))):
            arguments[arguments.index(option) + 1] = str(value)
        if parent:
            arguments.extend(["--rerun-failed", str(parent)])
        env = block_environment(block, self.plan, {
            **os.environ, "PYTHONPATH": str(self.root / "src"), "PYTHON_DOTENV_DISABLED": "1",
            "MAFIN_BLOCK_STOP_FILE": str(self.worker_stop), "PYTHONUNBUFFERED": "1",
        })
        dry = subprocess.run([sys.executable, *arguments, "--dry-run"], cwd=self.root,
                             env=env, capture_output=True, text=True, timeout=60, check=True)
        data = json.loads(dry.stdout)
        original = chain["payloads"][0]["run_manifest"] if parent else None
        validate_main_manifest(data["plan"], self.plan, source_sha256=self.sha, original=original)
        path.with_suffix(".plan.json").write_text(dry.stdout)
        # Workers inherit the lock: a crashed supervisor cannot overlap orphan workers.
        with path.with_suffix(".log").open("x") as log:
            process = subprocess.Popen([sys.executable, *arguments], cwd=self.root, env=env,
                                       stdout=log, stderr=subprocess.STDOUT,
                                       pass_fds=(self.lock.fileno(),))
        self.active[worker] = {"process": process, "block": block, "path": path}
        self.event("block_started", worker=worker, condition=block["id"], pid=process.pid,
                   output=str(path), parent=str(parent) if parent else None)

    def seal(self, path: Path, payload: dict) -> None:
        seal_path = path.with_suffix(".seal.json")
        if path in self.sealed:
            return
        audited = trace_audit(self.root, path, payload)
        if seal_path.exists():
            if read_json(seal_path)["audit"] != audited:
                raise ScoringError("a sealed execution artifact changed")
        else:
            atomic_json(seal_path, {"recorded_at": now(), "audit": audited})
        self.sealed.add(path)

    def poll_workers(self) -> None:
        for worker, active in list(self.active.items()):
            code = active["process"].poll()
            if code is None:
                continue
            del self.active[worker]
            block, path = active["block"], active["path"]
            self.event("block_exited", worker=worker, condition=block["id"], exit_code=code)
            chain = inspect_chain(self.root, block, self.plan, self.sha)
            for candidate, payload in zip(chain["paths"], chain["payloads"], strict=True):
                self.seal(candidate, payload)
            if code not in {0, 3}:
                raise ScoringError(f"worker exited unexpectedly ({code}); inspect {path}")
            delay = provider_delay(chain["payloads"][-1])
            if delay:
                self.cooldown_until = max(self.cooldown_until, time.time() + delay)
                self.worker_stop.touch()
                self.event("provider_cooldown", seconds=delay,
                           until_epoch=self.cooldown_until, condition=block["id"])

    def fill_queues(self) -> None:
        for worker, queue in enumerate(self.plan["fixed_worker_queues"]):
            if worker in self.active:
                continue
            for identity in queue:
                if identity in self.closed:
                    continue
                block = self.blocks[identity]
                chain = inspect_chain(self.root, block, self.plan, self.sha)
                for path, payload in zip(chain["paths"], chain.get("payloads", []), strict=True):
                    self.seal(path, payload)
                if chain["closed"]:
                    self.closed[identity] = {"counts": chain["counts"],
                                             "resumes": chain["resumes"],
                                             "exhausted": chain["exhausted"]}
                    self.event("condition_closed", condition=identity, **self.closed[identity])
                    continue
                self.launch(worker, block, chain)
                break

    def write_status(self, status: str) -> None:
        atomic_json(self.directory / "status.json", {
            "version": "mafin-main-supervisor/1", "status": status, "updated_at": now(),
            "started_at": self.started_at, "pid": os.getpid(),
            "preflight_path": str(self.receipt_path), "preflight_sha256": digest(self.receipt_path),
            "source_sha256": self.sha, "planned_items": self.plan["planned_items"],
            "cooldown_until_epoch": self.cooldown_until,
            "closed_conditions": self.closed,
            "active": {str(worker): {"pid": entry["process"].pid,
                                     "condition": entry["block"]["id"],
                                     "output": str(entry["path"]),
                                     "progress": operational_progress(
                                         entry["path"].with_suffix(".sqlite3"))}
                       for worker, entry in self.active.items()},
            "error": self.failure, "final_quality_inspected": False,
        })

    def stop(self, *_args) -> None:
        self.requested_stop = True
        self.worker_stop.touch()

    def run(self) -> None:
        signal.signal(signal.SIGTERM, self.stop)
        signal.signal(signal.SIGINT, self.stop)
        while True:
            try:
                self.poll_workers()
                if self.stop_file.exists():
                    self.stop()
                stopping = self.requested_stop or self.failure is not None
                cooling = time.time() < self.cooldown_until
                if stopping or cooling:
                    self.worker_stop.touch()
                elif not self.active or not self.worker_stop.exists():
                    self.worker_stop.unlink(missing_ok=True)
                    self.fill_queues()
                if stopping and not self.active:
                    self.write_status("needs_review" if self.failure else "stopped")
                    return
                if len(self.closed) == len(self.blocks) and not self.active:
                    self.check_source()
                    audit = audit_matrix(self.root, self.plan, self.sha)
                    audit.update({"closed_at": now(), "started_at": self.started_at,
                                  "preflight_path": str(self.receipt_path),
                                  "preflight_sha256": digest(self.receipt_path),
                                  "events_sha256": digest(self.directory / "events.jsonl")})
                    atomic_json(self.directory / "completion.json", audit)
                    self.write_status("completed")
                    return
                self.write_status("stopping" if stopping else "provider_cooldown"
                                  if cooling else "running")
            except Exception as error:
                self.failure = f"{type(error).__name__}: {error}"
                self.stop()
                self.event("supervisor_error", error=self.failure)
                self.write_status("needs_review")
                if not self.active:
                    return
            time.sleep(5)
