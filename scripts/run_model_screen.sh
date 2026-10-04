#!/usr/bin/env bash
# Model screen on benchmark 0.2 development cases (docs/research/model-review.md).
#
# Usage: scripts/run_model_screen.sh a|b|b2 MODEL [MODEL ...]
#   a: Stage A, 3 cases (seed 20260914); b: Stage B, 24 cases (seed 20260915).
#   b2: repeated Stage B (amendment 4), 24 cases (seed 20260916) drawn after excluding
#       the cases of samples a and b, which were inspected to revise the prompt.
#   MODEL: Ollama Cloud tags, passed to --single-model (.env model variables are not used).
#
# Environment (optional):
#   SCREEN_REASONING="false true"  reasoning settings to run for every model
#   SCREEN_PRESENTATION=notes      notes or structured
#   SCREEN_PARALLEL=3              concurrent blocks, at most 3 (OD-03)
#
# One block per (model, reasoning). Blocks already completed are skipped. A block that
# stopped (usage limit, overload, Ctrl+C) is resumed with --rerun-failed into
# NAME.rerunN.json, so running the same command again after a limit reset continues.
set -euo pipefail
cd "$(dirname "$0")/.."

stage=${1:-}
case $stage in
  a) sample=3 seed=20260914 ;;
  b) sample=24 seed=20260915 ;;
  b2) sample=24 seed=20260916 ;;
  *) echo "usage: scripts/run_model_screen.sh a|b|b2 MODEL [MODEL ...]" >&2; exit 2 ;;
esac
shift
[ $# -gt 0 ] || { echo "give at least one model tag" >&2; exit 2; }
parallel=${SCREEN_PARALLEL:-3}
[ "$parallel" -le 3 ] || { echo "SCREEN_PARALLEL must be at most 3 (OD-03)" >&2; exit 2; }

workload=data/public/equity-constraint-benchmark/0.2/workload-development.json
excluded=""
if [ "$stage" = b2 ]; then
  excluded=$(uv run python - "$workload" <<'PY'
import json, sys
from mafin.tracing.schedule import select_cases
ids = [case["case_id"] for case in json.load(open(sys.argv[1]))["cases"]]
seen = {*select_cases(ids, 3, 20260914), *select_cases(ids, 24, 20260915)}
print(" ".join(sorted(seen)))
PY
)
fi
export SCREEN_STAGE=$stage SCREEN_SAMPLE=$sample SCREEN_SEED=$seed
export SCREEN_WORKLOAD=$workload SCREEN_EXCLUDED=$excluded
export SCREEN_PRESENTATION=${SCREEN_PRESENTATION:-notes}
export SCREEN_DIR=data/results/model-screen-0.2/stage-$stage
mkdir -p "$SCREEN_DIR"

run_block() {
  local model=$1 reasoning=$2
  local name="$SCREEN_DIR/${model//[:\/]/_}.$SCREEN_PRESENTATION.reasoning-$reasoning"
  local latest="" index=0 status
  if [ -e "$name.json" ]; then
    latest="$name.json"
    while [ -e "$name.rerun$((index + 1)).json" ]; do
      index=$((index + 1)); latest="$name.rerun$index.json"
    done
  fi
  local args=(--workload "$SCREEN_WORKLOAD"
    --case-index data/public/equity-constraint-benchmark/0.2/index.json
    --baselines b1 --single-model "$model" --presentation "$SCREEN_PRESENTATION"
    --sample-cases "$SCREEN_SAMPLE" --case-selection-seed "$SCREEN_SEED"
    --trace-db "$name.sqlite3")
  # shellcheck disable=SC2206  # case IDs contain no spaces or globs
  [ -z "$SCREEN_EXCLUDED" ] || args+=(--exclude-case-ids $SCREEN_EXCLUDED)
  local output="$name.json"
  if [ -n "$latest" ]; then
    status=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["run_manifest"]["block_status"])' "$latest")
    if [ "$status" = completed ]; then
      echo "skip   $model reasoning=$reasoning (completed: $latest)"; return 0
    fi
    output="$name.rerun$((index + 1)).json"
    args+=(--rerun-failed "$latest")
  fi
  echo "start  $model reasoning=$reasoning -> $output"
  local code=0
  OLLAMA_REASONING=$reasoning OLLAMA_NUM_PREDICT=16384 OLLAMA_TIMEOUT_SECONDS=600 \
    uv run python scripts/run_baselines.py "${args[@]}" --output "$output" \
    > "${output%.json}.log" 2>&1 || code=$?
  case $code in
    0) echo "done   $model reasoning=$reasoning" ;;
    3) echo "STOPPED (limit/overload) $model reasoning=$reasoning; run the same command later" ;;
    *) echo "FAILED (exit $code) $model reasoning=$reasoning; see ${output%.json}.log" ;;
  esac
}
export -f run_block

for reasoning in ${SCREEN_REASONING:-false true}; do
  for model in "$@"; do
    printf '%s %s\n' "$model" "$reasoning"
  done
done | xargs -P "$parallel" -L 1 bash -c 'run_block "$0" "$1"'
