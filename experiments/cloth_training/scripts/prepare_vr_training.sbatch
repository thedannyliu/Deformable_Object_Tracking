#!/bin/bash
#SBATCH --job-name=vr-train-data
#SBATCH --partition=coc-cpu,ice-cpu
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=03:00:00
#SBATCH --output=logs/vr-train-data-%A-%a.log
set -eu
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
audit="${CLOTH_BENCHMARK_ROOT:-$(realpath ../..)}"
export PYTHONPATH="$audit/results/public_gt_deps:$audit/results/relocalization_deps"
exec "${CLOTH_CPU_PYTHON:-python3}" -u scripts/prepare_vr_training.py "$@"
