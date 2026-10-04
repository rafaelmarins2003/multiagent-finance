#!/usr/bin/env bash
# Pilot of the bounded study on benchmark 0.2 pilot cases (docs/research/pilot-plan.md, M11).
#
# Usage: scripts/run_pilot.sh precision|arms|repeats|robustness|structured
#
#   precision    r0, b1 and b3h on all 21 pilot portfolios (84 cases), 1 repetition.
#                Estimates the between-portfolio spread of the primary contrast, which
#                projects precision at the fixed 38 final portfolios.
#   arms         b2, x1, b3n, b3i, b3s and b4h on 8 sampled portfolios (32 cases).
#                Exercises every arm end to end and measures what each one spends.
#   repeats      b1 and b3h on the same 8 portfolios, repetitions 2 and 3. Measures
#                within-arm variability, which fixes the number of repetitions.
#   robustness   b1 and b3h on the 8 portfolios under the robustness model.
#   structured   b1 and b3h on the 8 portfolios under the structured presentation.
#
# One block per arm, so a stopped arm resumes on its own and the blocks run in
# parallel. A block that stopped (usage limit, overload, Ctrl+C) is resumed with
# --rerun-failed into NAME.rerunN.json: run the same command again after the reset.
# Completed blocks are skipped, so re-running a stage is safe.
#
# Environment (optional):
#   PILOT_MODEL=deepseek-v4.1-flash        primary model (model review, OD-03)
#   PILOT_ROBUSTNESS_MODEL=glm-5.3-flash   second model of the robustness stage
#   PILOT_PORTFOLIOS=8                     portfolios of the sampled stages
#   PILOT_SAMPLES=5                        samples of b2; b3s always runs at 3, where
#                                          its call count equals b4h's (matrix H3)
#   PILOT_SEED=20260917                    portfolio-selection seed
#   PILOT_PARALLEL=3                       concurrent blocks, at most 3 (OD-03)
#   PILOT_DRY_RUN=1                        print each block's plan and run nothing
#
# Never runs the final split: no stage passes --allow-final-split.
set -euo pipefail
cd "$(dirname "$0")/.."

stage=${1:-}
model=${PILOT_MODEL:-deepseek-v4.1-flash}
presentation=notes
samples=${PILOT_SAMPLES:-5}
repetition=1 repetitions=1
portfolios=${PILOT_PORTFOLIOS:-8}
case $stage in
  precision)  arms="r0 b1 b3h"; portfolios=all ;;
  arms)       arms="b2 x1 b3n b3i b3s b4h" ;;
  repeats)    arms="b1 b3h"; repetition=2 repetitions=2 ;;
  robustness) arms="b1 b3h"; model=${PILOT_ROBUSTNESS_MODEL:-glm-5.3-flash} ;;
  structured) arms="b1 b3h"; presentation=structured ;;
  *) echo "usage: scripts/run_pilot.sh precision|arms|repeats|robustness|structured" >&2
     exit 2 ;;
esac

parallel=${PILOT_PARALLEL:-3}
[[ "$parallel" =~ ^[1-3]$ ]] || {
  echo "PILOT_PARALLEL must be 1, 2 or 3 (OD-03)" >&2; exit 2;
}

# The provider cap is shared across processes. Parallelize blocks only: allowing
# each block its own three calls would multiply the cap to nine. Dry-run manifests
# must record exactly the same inference settings as the live blocks.
export LLM_MAX_CONCURRENCY=1
export OLLAMA_REASONING=true OLLAMA_NUM_PREDICT=16384 OLLAMA_TIMEOUT_SECONDS=600

export PILOT_STAGE=$stage PILOT_MODEL_TAG=$model PILOT_PRESENTATION=$presentation
export PILOT_SAMPLES=$samples PILOT_DEBATE_EQUAL_SAMPLES=3 PILOT_REPETITION=$repetition PILOT_REPETITIONS=$repetitions
export PILOT_PORTFOLIO_COUNT=$portfolios PILOT_SELECTION_SEED=${PILOT_SEED:-20260917}
export PILOT_WORKLOAD=data/public/equity-constraint-benchmark/0.2/workload-pilot.json
export PILOT_INDEX=data/public/equity-constraint-benchmark/0.2/index.json
export PILOT_DIR=data/results/pilot-0.2/stage-$stage
mkdir -p "$PILOT_DIR"

run_block() {
  local arm=$1
  # Only b2 and b3s draw samples. b3s spends the debate's inference without the
  # interaction, so its count is fixed by b4h's challenge round, not by the
  # self-consistency sweep. The other arms record 1, which is what they run.
  local samples=1
  case $arm in
    b2) samples=$PILOT_SAMPLES ;;
    b3s) samples=$PILOT_DEBATE_EQUAL_SAMPLES ;;
  esac
  local name="$PILOT_DIR/$arm.$PILOT_PRESENTATION.${PILOT_MODEL_TAG//[:\/]/_}"
  local latest="" index=0 status
  if [ -e "$name.json" ]; then
    latest="$name.json"
    while [ -e "$name.rerun$((index + 1)).json" ]; do
      index=$((index + 1)); latest="$name.rerun$index.json"
    done
  fi
  local args=(--workload "$PILOT_WORKLOAD" --case-index "$PILOT_INDEX"
    --baselines "$arm" --single-model "$PILOT_MODEL_TAG"
    --presentation "$PILOT_PRESENTATION" --self-consistency-samples "$samples"
    --repetition "$PILOT_REPETITION" --repetitions "$PILOT_REPETITIONS"
    --trace-db "$name.sqlite3")
  if [ "$PILOT_PORTFOLIO_COUNT" != all ]; then
    args+=(--sample-portfolios "$PILOT_PORTFOLIO_COUNT"
           --case-selection-seed "$PILOT_SELECTION_SEED")
  fi
  local output="$name.json"
  if [ -n "$latest" ]; then
    status=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["run_manifest"]["block_status"])' "$latest")
    if [ "$status" = completed ]; then
      echo "skip   $arm (completed: $latest)"; return 0
    fi
    output="$name.rerun$((index + 1)).json"
    args+=(--rerun-failed "$latest")
  fi
  if [ "${PILOT_DRY_RUN:-}" = 1 ]; then
    # Plans go to a subdirectory: the scorer reads every *.json of the stage directory,
    # and a plan is not a result.
    mkdir -p "$PILOT_DIR/plans"
    echo "plan   $arm -> $PILOT_DIR/plans/$arm.json (nothing runs)"
    uv run python scripts/run_baselines.py "${args[@]}" --output "$output" --dry-run \
      > "$PILOT_DIR/plans/$arm.json"
    return 0
  fi
  echo "start  $arm -> $output"
  local code=0
  uv run python scripts/run_baselines.py "${args[@]}" --output "$output" \
    > "${output%.json}.log" 2>&1 || code=$?
  case $code in
    0) echo "done   $arm" ;;
    3) echo "STOPPED (limit/overload) $arm; run the same command later to resume" ;;
    *) echo "FAILED (exit $code) $arm; see ${output%.json}.log" ;;
  esac
  return "$code"
}
export -f run_block

printf '%s\n' $arms | xargs -P "$parallel" -L 1 bash -c 'run_block "$0"'
