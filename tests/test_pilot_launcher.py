"""Exercise the shell launcher without making provider calls."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def launcher(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(ROOT / "scripts/run_pilot.sh", scripts / "run_pilot.sh")
    binary = tmp_path / "bin"
    binary.mkdir()
    stub = binary / "uv"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "print(json.dumps({'args': sys.argv[1:], 'settings': {\n"
        "    key: os.environ.get(key) for key in (\n"
        "        'LLM_MAX_CONCURRENCY', 'OLLAMA_REASONING',\n"
        "        'OLLAMA_NUM_PREDICT', 'OLLAMA_TIMEOUT_SECONDS')}}))\n"
        "sys.exit(int(os.environ.get('STUB_EXIT_CODE', '0')))\n"
    )
    stub.chmod(0o755)
    env = {
        **os.environ, "PATH": f"{binary}:{os.environ['PATH']}",
        "PILOT_PARALLEL": "3", "PILOT_DRY_RUN": "0",
        # Deliberately conflicting ambient settings must not change the plan.
        "LLM_MAX_CONCURRENCY": "3", "OLLAMA_REASONING": "false",
        "OLLAMA_NUM_PREDICT": "1024", "OLLAMA_TIMEOUT_SECONDS": "10",
    }
    return tmp_path, env


def run_launcher(root, env):
    return subprocess.run(
        ["bash", str(root / "scripts/run_pilot.sh"), "precision"],
        env=env, capture_output=True, text=True, timeout=30,
    )


def test_planning_and_live_blocks_share_settings_and_respect_total_call_cap(launcher):
    root, env = launcher
    assert run_launcher(root, {**env, "PILOT_DRY_RUN": "1"}).returncode == 0
    assert run_launcher(root, env).returncode == 0
    stage = root / "data/results/pilot-0.2/stage-precision"
    plans = [json.loads(path.read_text()) for path in (stage / "plans").glob("*.json")]
    live = [json.loads(path.read_text()) for path in stage.glob("*.log")]
    assert len(plans) == len(live) == 3
    for call in plans + live:
        assert call["settings"] == {
            "LLM_MAX_CONCURRENCY": "1", "OLLAMA_REASONING": "true",
            "OLLAMA_NUM_PREDICT": "16384", "OLLAMA_TIMEOUT_SECONDS": "600",
        }
        assert "--allow-final-split" not in call["args"]
        assert "data/public/equity-constraint-benchmark/0.2/workload-pilot.json" in call["args"]


@pytest.mark.parametrize("parallel", ["0", "-1", "4", "invalid"])
def test_invalid_parallelism_cannot_launch_blocks(launcher, parallel):
    root, env = launcher
    process = run_launcher(root, {**env, "PILOT_PARALLEL": parallel})
    assert process.returncode == 2
    assert "PILOT_PARALLEL" in process.stderr
    assert not (root / "data").exists()


@pytest.mark.parametrize("code", ["1", "3"])
def test_failed_or_stopped_blocks_do_not_report_success(launcher, code):
    root, env = launcher
    assert run_launcher(root, {**env, "STUB_EXIT_CODE": code}).returncode != 0


def test_baseline_dry_run_stdout_is_a_json_plan(tmp_path):
    process = subprocess.run(
        [sys.executable, "scripts/run_baselines.py", "--workload",
         "data/public/equity-constraint-benchmark/0.2/workload-pilot.json",
         "--baselines", "r0", "--presentation", "notes", "--limit-cases", "1",
         "--dry-run", "--output",
         str(tmp_path / "results.json")],
        cwd=ROOT, capture_output=True, text=True, check=True, timeout=30,
    )
    payload = json.loads(process.stdout)
    assert payload["dry_run"] is True
    assert len(payload["plan"]["execution_schedule"]) == 1
    assert "Resolved model routes:" in process.stderr
    assert not (tmp_path / "results.json").exists()
