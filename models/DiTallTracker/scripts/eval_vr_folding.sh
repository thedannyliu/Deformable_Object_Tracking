#!/bin/bash
# DiTallTracker on the VR-Folding benchmark (the 96 held-out garments x 2 appearances that the published
# systems and Danny's team runs were scored on). Called by eval_vr_folding_512.sbatch / _256.sbatch;
# also runs directly on a machine with a GPU:
#   bash models/DiTallTracker/scripts/eval_vr_folding.sh <config key> <512|256>
# <config key> is an entry of configs/ditalltracker_models.json (copy configs/ditalltracker_models.example.json).
# Needs data/vr_fair_20261028/{prepared,quality}; protocol and setup:
# docs/experiments/2026-12-17-vr-fair100-ditalltracker/README.md. Resumable: rerun to continue.
set -eo pipefail
NAME="${1:?usage: eval_vr_folding.sh <key in configs/ditalltracker_models.json> <512|256>}"
SETTING="${2:?usage: eval_vr_folding.sh <key> <512|256>}"
ROOT="${VR_ROOT:-results/vr_fair100_rebuild}"
if [ ! -f tracking_benchmark/campaigns/vr_fair_worker.py ]; then
    echo "Run from the repository root." >&2
    exit 1
fi
if [ -z "$CONDA_DEFAULT_ENV" ] || [ "$CONDA_DEFAULT_ENV" = base ]; then
    source "$(conda info --base)/etc/profile.d/conda.sh"
    conda activate "${ENV_NAME:-ditalltracker}"
fi
MODEL="${NAME}_${SETTING}"
# Queue the 192 evaluation clips, after checking their rgb/gt/query hashes against the reference.
python -m tracking_benchmark.campaigns.vr_fair_rebuild --enqueue-only --split evaluation --models "$MODEL" --root "$ROOT"
# One subprocess per clip (adapters/run_ditalltracker.py); predictions in $ROOT/runs/$MODEL/.
python -m tracking_benchmark.campaigns.vr_fair_worker --root "$ROOT" --model "$MODEL" \
    --budget-seconds "${BUDGET_SECONDS:-55000}"
# Tables against the team runs and published systems: $ROOT/extra_report/RESULTS.md.
python -m tracking_benchmark.campaigns.vr_fair_score_extra --root "$ROOT"
