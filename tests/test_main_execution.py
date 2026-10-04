"""Main execution failure paths use development packets and scripted providers only."""

import subprocess
import sys
from types import SimpleNamespace

import pytest

import mafin.agents.base as agent_base
import mafin.research.main_audit as audit
import mafin.research.main_execution as execution
import mafin.research.main_results as final
from mafin.analysis.conditions import condition_identity
from mafin.analysis.scoring import ScoringError
from mafin.benchmark.release import RELEASES
from scripts import run_baselines
from tests.test_execution import RuleProvider


@pytest.fixture
def harness(tmp_path, monkeypatch):
    provider = RuleProvider()
    monkeypatch.setattr(agent_base, "make_chat", lambda model, temperature=0: provider)
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MODE", "manual")
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MAX_RETRIES", 2)
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_RETRY_BASE_SECONDS", 0)
    # The production manifest validator has separate real-CLI tests. These small
    # execution fixtures deliberately use development cases and a dirty checkout.
    monkeypatch.setattr(audit, "validate_main_manifest", lambda *a, **kw: None)

    def run(name="original", parent=None):
        output = tmp_path / "condition" / f"{name}.json"
        args = ["run_baselines.py", "--workload",
                str(RELEASES["0.2"].directory / "workload-development.json"),
                "--baselines", "b1", "--single-model", "test-model", "--presentation",
                "structured", "--self-consistency-samples", "1", "--limit-cases", "3",
                "--output", str(output), "--trace-db", str(output.with_suffix(".sqlite3"))]
        if parent:
            args += ["--rerun-failed", str(parent)]
        monkeypatch.setattr(sys, "argv", args)
        try:
            run_baselines.main()
        except SystemExit as exc:
            assert exc.code == 3
        payload = audit.read_json(output)
        block = {"id": condition_identity(payload["run_manifest"]), "planned_items": 3,
                 "output_path": "condition/original.json"}
        return output, payload, block

    return provider, run


def test_initial_checkpoint_and_graceful_stop_preserve_the_inflight_case(
    harness, tmp_path, monkeypatch,
):
    provider, run = harness
    invoke = provider.invoke
    stop = tmp_path / "STOP"
    monkeypatch.setenv("MAFIN_BLOCK_STOP_FILE", str(stop))

    def stopping_invoke(messages):
        checkpoint = audit.read_json(tmp_path / "condition/original.json")
        assert len(checkpoint["run_manifest"]["execution_schedule"]) == 3
        assert checkpoint["results"] == []
        response = invoke(messages)
        stop.touch()
        return response

    monkeypatch.setattr(provider, "invoke", stopping_invoke)
    path, payload, block = run()
    assert payload["run_manifest"]["block_status"] == "stopped_supervisor"
    assert len(payload["results"]) == provider.calls == 1
    assert audit.trace_audit(tmp_path, path, payload)["attempts"] == 1
    chain = audit.inspect_chain(tmp_path, block, {}, "source")
    assert not chain["closed"] and chain["counts"] == {"ok": 1, "not_run": 2}


def test_stopped_block_resumes_only_unanswered_items_and_preserves_all_spend(harness, tmp_path):
    provider, run = harness
    provider.failures = {2: RuntimeError("status code: 429 usage limit")}
    first, payload, block = run()
    assert execution.provider_delay(payload) == execution.USAGE_WAIT_SECONDS
    assert audit.trace_audit(tmp_path, first, payload)["attempts"] == 2
    with pytest.raises(ScoringError, match="not closed"):
        audit.audit_matrix(tmp_path, {"blocks": [block], "planned_items": 3}, "source")
    provider.failures = {}
    second, resumed, _ = run("resume-1", first)
    assert len(resumed["results"]) == 2
    chain = audit.inspect_chain(tmp_path, block, {}, "source")
    assert chain["closed"] and chain["counts"] == {"ok": 3} and chain["resumes"] == 1
    for path, value in ((first, payload), (second, resumed)):
        audit.atomic_json(path.with_suffix(".seal.json"), {
            "audit": audit.trace_audit(tmp_path, path, value),
        })
    result = audit.audit_matrix(tmp_path, {"blocks": [block], "planned_items": 3}, "source")
    assert result["conditions"][block["id"]]["attempts"] == 4
    assert result["conditions"][block["id"]]["failed_attempts"] == 1
    # A changed file cannot be hidden behind the completed matrix.
    first.with_suffix(".inputs.json").write_text("[]")
    with pytest.raises(ScoringError, match="selected input"):
        audit.audit_matrix(tmp_path, {"blocks": [block], "planned_items": 3}, "source")


def test_three_resumes_close_as_failed_without_dropping_never_executed_items(harness, tmp_path):
    provider, run = harness
    parent = None
    for number in range(4):
        provider.failures[provider.calls + 1] = RuntimeError("status code: 503 overload")
        parent, _, block = run("original" if number == 0 else f"resume-{number}", parent)
        chain = audit.inspect_chain(tmp_path, block, {}, "source")
        assert chain["closed"] is (number == 3)
    assert chain["resumes"] == 3 and chain["exhausted"]
    assert chain["counts"] == {"error": 1, "not_run": 2}


def test_completed_case_failures_are_retained_without_resuming_the_condition(harness, tmp_path):
    provider, run = harness
    provider.invalid = {1, 2}
    path, payload, block = run()
    assert payload["run_manifest"]["block_status"] == "completed"
    chain = audit.inspect_chain(tmp_path, block, {}, "source")
    assert chain["closed"] and chain["counts"] == {"error": 1, "ok": 2}
    assert audit.trace_audit(tmp_path, path, payload)["failed_attempts"] == 2


def test_orphan_trace_attempt_or_outcome_prevents_accounting_closure(harness, tmp_path):
    _, run = harness
    path, payload, _ = run()
    payload["results"].pop()
    with pytest.raises(ScoringError, match="omitted"):
        audit.trace_audit(tmp_path, path, payload)


def test_a_crashed_running_manifest_cannot_be_silently_resumed(harness, tmp_path):
    _, run = harness
    path, payload, block = run()
    payload["run_manifest"]["block_status"] = "running"
    audit.atomic_json(path, payload)
    with pytest.raises(ScoringError, match="active or crashed"):
        audit.inspect_chain(tmp_path, block, {}, "source")


def test_fixed_queues_launch_at_most_one_condition_per_worker(tmp_path, monkeypatch):
    supervisor = execution.Supervisor.__new__(execution.Supervisor)
    supervisor.root, supervisor.sha = tmp_path, "source"
    supervisor.plan = {"fixed_worker_queues": [["a", "b"], ["c"], ["d", "e"]]}
    supervisor.blocks = {key: {"id": key} for key in "abcde"}
    supervisor.active, supervisor.closed = {}, {}
    supervisor.event = lambda *a, **kw: None
    completed, starts = set(), []

    def inspect(root, block, plan, sha):
        return {"closed": block["id"] in completed, "paths": [], "counts": {"ok": 1},
                "resumes": 0, "exhausted": False}

    def launch(worker, block, chain):
        starts.append((worker, block["id"]))
        supervisor.active[worker] = {"block": block}

    monkeypatch.setattr(execution, "inspect_chain", inspect)
    supervisor.launch = launch
    supervisor.fill_queues()
    supervisor.fill_queues()
    assert starts == [(0, "a"), (1, "c"), (2, "d")]
    completed.add("a")
    del supervisor.active[0]
    supervisor.fill_queues()
    assert starts[-1] == (0, "b") and len(supervisor.active) == 3


def test_inherited_lock_prevents_a_second_supervisor_after_parent_exit(tmp_path):
    path = tmp_path / "lock"
    parent = execution.acquire_lock(path)
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.5)"],
                             pass_fds=(parent.fileno(),))
    parent.close()
    try:
        with pytest.raises(ScoringError, match="active supervisor or worker"):
            execution.acquire_lock(path)
    finally:
        child.wait(timeout=5)
    execution.acquire_lock(path).close()


def test_cooldown_stops_admission_until_deadline_and_workers_drain(tmp_path, monkeypatch):
    supervisor = execution.Supervisor.__new__(execution.Supervisor)
    supervisor.directory = tmp_path
    supervisor.stop_file, supervisor.worker_stop = tmp_path / "STOP", tmp_path / "workers.stop"
    supervisor.active = {0: {}}
    supervisor.closed, supervisor.blocks = {}, {"a": {}}
    supervisor.cooldown_until = 10
    supervisor.requested_stop, supervisor.failure = False, None
    clock, admitted = [0], []
    supervisor.poll_workers = lambda: supervisor.active.clear()
    supervisor.write_status = lambda status: None

    def fill():
        admitted.append(clock[0])
        supervisor.stop()

    supervisor.fill_queues = fill
    monkeypatch.setattr(execution.time, "time", lambda: clock[0])
    monkeypatch.setattr(execution.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0]+5))
    monkeypatch.setattr(execution.signal, "signal", lambda *args: None)
    supervisor.run()
    assert admitted == [10]


def test_final_loader_cannot_read_labels_during_execution(tmp_path, monkeypatch):
    directory = tmp_path / "data/results/main-0.2"
    audit.atomic_json(directory / "status.json", {"status": "running"})
    # No label files exist: the operational guard must fail first.
    with pytest.raises(ScoringError, match="completed operational"):
        final.load_final_reference(tmp_path)


def test_final_loader_checks_label_hash_after_closure_using_development_fixture(
    tmp_path, monkeypatch,
):
    monkeypatch.setattr(final, "verify_completion", lambda root: {"status": "closed"})
    source = RELEASES["0.2"].directory
    target = tmp_path / "data/public/equity-constraint-benchmark/0.2"
    labels = audit.read_json(source / "labels-development.json")
    labels["split"] = "final"
    audit.atomic_json(target / "labels-final.json", labels)
    audit.atomic_json(target / "workload-final.json",
                      audit.read_json(source / "workload-development.json"))
    audit.atomic_json(target / "index.json", audit.read_json(source / "index.json"))
    with pytest.raises(ScoringError, match="labels differ"):
        final.load_final_reference(tmp_path)
    monkeypatch.setattr(final, "FINAL_LABEL_SHA256", final.digest(target / "labels-final.json"))
    reference, _ = final.load_final_reference(tmp_path)
    assert reference.split == "final" and len(reference.cases) == 103
    assert len(reference.portfolios) == 103 and reference.counterfactual_pairs


def test_provider_exit_cooldown_is_global_and_does_not_kill_inflight_workers(
    tmp_path, monkeypatch,
):
    supervisor = execution.Supervisor.__new__(execution.Supervisor)
    supervisor.root, supervisor.plan, supervisor.sha = tmp_path, {}, "source"
    supervisor.worker_stop, supervisor.cooldown_until = tmp_path / "workers.stop", 0
    survivor = SimpleNamespace(poll=lambda: None)
    supervisor.active = {0: {"process": SimpleNamespace(poll=lambda: 3),
                             "block": {"id": "a"}, "path": tmp_path / "a.json"},
                         1: {"process": survivor}}
    supervisor.event = lambda *a, **kw: None
    supervisor.seal = lambda *a: None
    monkeypatch.setattr(execution, "inspect_chain", lambda *a: {
        "paths": [tmp_path / "a.json"], "payloads": [{
            "run_manifest": {"block_status": "stopped_overload"}, "results": []}],
    })
    monkeypatch.setattr(execution.time, "time", lambda: 100)
    supervisor.poll_workers()
    assert supervisor.worker_stop.exists() and supervisor.cooldown_until == 700
    assert list(supervisor.active) == [1]


def test_final_completion_gate_rechecks_sealed_evidence(harness, tmp_path, monkeypatch):
    _, run = harness
    path, payload, block = run()
    plan = {"blocks": [block], "planned_items": 3}
    sha = "test-source"
    audit.atomic_json(path.with_suffix(".seal.json"), {
        "audit": audit.trace_audit(tmp_path, path, payload),
    })
    directory = tmp_path / "data/results/main-0.2"
    directory.mkdir(parents=True)
    (directory / "events.jsonl").write_text('{"event":"closed"}\n')
    receipt = tmp_path / "receipt.json"
    receipt.write_text('{}')
    record = audit.audit_matrix(tmp_path, plan, sha)
    record.update({"preflight_path": str(receipt), "preflight_sha256": final.digest(receipt),
                   "events_sha256": final.digest(directory / "events.jsonl")})
    audit.atomic_json(directory / "completion.json", record)
    audit.atomic_json(directory / "status.json", {
        "status": "completed", "active": {}, "source_sha256": sha,
        "preflight_sha256": final.digest(receipt),
    })
    monkeypatch.setattr(final, "load_main_plan", lambda root: plan)
    monkeypatch.setattr(final, "source_snapshot", lambda root: {"sha256": sha})
    monkeypatch.setattr(final, "verify_receipt", lambda *a: None)
    assert final.verify_completion(tmp_path) == record
    # Whitespace does not change semantics, but changing a sealed artifact must fail.
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ScoringError, match="changed since sealing"):
        final.verify_completion(tmp_path)


@pytest.mark.parametrize("message", ["status code: 402 payment required", "usage limit reached",
                                     "status code: 403 quota exhausted"])
def test_provider_usage_limits_stop_without_consuming_parse_retries(harness, message):
    provider, run = harness
    provider.failures = {1: RuntimeError(message)}
    _, payload, _ = run()
    assert provider.calls == 1 and payload["run_manifest"]["block_status"] == "stopped_overload"
    assert execution.provider_delay(payload) == execution.USAGE_WAIT_SECONDS
