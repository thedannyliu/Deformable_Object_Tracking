#!/usr/bin/env bash
#SBATCH --job-name=material-oracle
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=results/material-oracle-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
export OMP_NUM_THREADS=8
.venv/bin/python scripts/run_event_oracle.py --campaign "${1:?campaign.json required}" --execute --score
