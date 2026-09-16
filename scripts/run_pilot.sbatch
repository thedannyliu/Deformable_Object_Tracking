#!/bin/bash
#SBATCH --job-name=mu0-tracking-audit
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=00:30:00
#SBATCH --output=results/slurm-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
export OMP_NUM_THREADS=8
.venv/bin/python scripts/run_cotracker.py \
 --clip data/prepared/droid_REAL+4f8ca688+2023-07-25-12h-59m-10s \
 --queries configs/droid_fold_queries.json \
 --output "results/cotracker3_droid_fold_${SLURM_JOB_ID}"
.venv/bin/python scripts/run_robotap_pilot.py
