#!/bin/bash
#SBATCH --job-name=world-memory-tracker
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=results/world_memory/slurm-%j.log
set -euo pipefail
repo_root=${SLURM_SUBMIT_DIR:?Submit from repository root}
frozen_code=${1:?Frozen code directory required}
shift
export WORLD_MEMORY_ROOT="$repo_root"
export WANDB_MODE=disabled
export OMP_NUM_THREADS=4
export OPENBLAS_NUM_THREADS=4
cd "$frozen_code"
"$repo_root/.venv/bin/python" -m scripts.world_memory "$@"
