#!/bin/bash
# Learning rate and LR schedule search for training_scripts/train_kubric_frac.sh. Run from the repo root with bash
# (not sbatch); the checkpoint argument is optional and should match the one given to train_kubric_frac.sh:
#   bash models/DiTallTracker/training/hyperparameter_tuning/lr_search.sh [checkpoint]
# Submits lr_search_trials.sh (9 short fine-tunes, 3 peak LRs x 3 schedules), then lr_search_select.sh, which scores
# them on the held-out CoTracker3 Kubric videos once they all end and writes lr_search_best_<tag>.json here.
set -e
HERE=models/DiTallTracker/training/hyperparameter_tuning
INIT=${1:-checkpoints/ditalltracker/lora_8h/model-000005925.pth}
[ -f "$INIT" ] || { echo "no checkpoint $INIT"; exit 1; }
TRIALS=$(sbatch --parsable $HERE/lr_search_trials.sh "$INIT")
SELECT=$(sbatch --parsable --dependency=afterany:$TRIALS $HERE/lr_search_select.sh "$INIT")
echo "trials: job $TRIALS; selection: job $SELECT (starts once every trial has ended)"
