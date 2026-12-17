#!/bin/bash
#SBATCH --job-name=vr-train-data
#SBATCH --partition=coc-cpu,ice-cpu
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=03:00:00
#SBATCH --output=logs/vr-train-data-%A-%a.log
set -eu
cd /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
audit=$(realpath ../mu_zero_tracking_audit)
export PYTHONPATH="$audit/results/public_gt_deps:$audit/results/relocalization_deps"
exec "$audit/.venv/bin/python" -u scripts/prepare_vr_training.py "$@"
