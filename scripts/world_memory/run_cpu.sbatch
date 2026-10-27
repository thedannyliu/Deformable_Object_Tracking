#!/bin/bash
#SBATCH --job-name=world-memory-cpu
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-cpu
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=results/world_memory/slurm-%j.log
set -euo pipefail
export CUDA_VISIBLE_DEVICES=""
exec /bin/bash "${SLURM_SUBMIT_DIR}/scripts/world_memory/run.sbatch" "$@"
