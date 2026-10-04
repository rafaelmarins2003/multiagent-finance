"""Run-local, thread-safe attempt/node accounting, including failed work.

The same ledger is propagated through copied contexts in B2 and LangGraph. It
exists even without SQLite. Durations summed across concurrent work are explicitly
not wall time; provider-internal queue time is unknown.
"""

from __future__ import annotations

import threading
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

EXECUTION_VERSION = "mafin-execution/2"


class BlockOverloadError(RuntimeError):
    """The fixed-concurrency block must end; it cannot silently change configuration."""


@dataclass
class ExecutionLedger:
    max_concurrency: int
    attempts: list[dict[str, Any]] = field(default_factory=list)
    nodes: list[dict[str, Any]] = field(default_factory=list)
    overloaded: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)
    gate: threading.BoundedSemaphore = field(init=False)
    postprocessing_seconds: float = 0.0

    def __post_init__(self):
        if self.max_concurrency < 1:
            raise ValueError("concurrency must be positive")
        self.gate = threading.BoundedSemaphore(self.max_concurrency)

    def add_attempt(self, attempt: dict[str, Any]) -> None:
        with self.lock:
            self.attempts.append(attempt)
            if attempt.get("error_kind") == "overload":
                self.overloaded.set()

    def summary(self, elapsed: float) -> dict[str, Any]:
        attempts = list(self.attempts)
        usages = [a.get("usage_metadata") or {} for a in attempts]
        tokens = {}
        for key in ("input_tokens", "output_tokens", "total_tokens"):
            values = [u.get(key) for u in usages]
            known = [value for value in values if isinstance(value, int) and value >= 0]
            tokens[key] = {
                "observed": sum(known), "missing_attempts": len(values) - len(known),
                "total": sum(known) if len(known) == len(values) else None,
            }
        def total(key):
            values = [a.get(key) for a in attempts]
            return sum(values) if all(v is not None for v in values) else None
        return {
            "schema_version": EXECUTION_VERSION,
            "end_to_end_seconds": elapsed,
            "sdk_invoke_seconds_sum": total("sdk_invoke_seconds"),
            "admission_queue_seconds_sum": total("admission_queue_seconds"),
            "parse_seconds_sum": total("parse_seconds"),
            "backoff_seconds_sum": total("backoff_seconds"),
            "retry_sdk_seconds_sum": sum(
                a["sdk_invoke_seconds"] for a in attempts if a["attempt_index"] > 1
            ),
            "node_seconds_sum": sum(n["elapsed_seconds"] for n in self.nodes),
            "postprocessing_seconds": self.postprocessing_seconds,
            "provider_queue_seconds": None,
            "scheduler_queue_seconds": None,
            "attempts": len(attempts),
            "failed_attempts": sum(a["status"] != "ok" for a in attempts),
            "invocations": len({a["invocation_id"] for a in attempts}),
            "max_concurrency": self.max_concurrency,
            "tokens": tokens,
            "billed_cost_usd": None,
            "billing_status": "not_exposed",
        }


_LEDGER: ContextVar[ExecutionLedger | None] = ContextVar("mafin_execution", default=None)
_NODE: ContextVar[str | None] = ContextVar("mafin_node_id", default=None)


def current_execution() -> ExecutionLedger | None:
    return _LEDGER.get()


def current_node_id() -> str | None:
    return _NODE.get()


@contextmanager
def execution_run(ledger: ExecutionLedger):
    token = _LEDGER.set(ledger)
    try:
        yield ledger
    finally:
        _LEDGER.reset(token)


@contextmanager
def execution_node(name: str):
    node_id = uuid.uuid4().hex
    token = _NODE.set(node_id)
    start, status, error = time.perf_counter(), "ok", None
    try:
        yield node_id
    except BaseException as exc:
        status, error = "error", f"{type(exc).__name__}: {exc}"
        raise
    finally:
        elapsed = time.perf_counter() - start
        ledger = current_execution()
        if ledger:
            with ledger.lock:
                ledger.nodes.append({
                    "node_id": node_id, "node": name, "elapsed_seconds": elapsed,
                    "status": status, "error": error,
                })
        _NODE.reset(token)


@contextmanager
def admission():
    ledger = current_execution()
    started = time.perf_counter()
    if ledger:
        ledger.gate.acquire()
    try:
        if ledger and ledger.overloaded.is_set():
            raise BlockOverloadError("provider overload ended this experimental block")
        yield time.perf_counter() - started
    finally:
        if ledger:
            ledger.gate.release()
