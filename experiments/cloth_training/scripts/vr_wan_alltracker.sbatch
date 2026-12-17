#!/bin/bash
#SBATCH --job-name=wan-vr
#SBATCH --partition=ice-bw-gpu
#SBATCH --gres=gpu:rtx_pro_6000_blackwell:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=35G
#SBATCH --time=01:00:00
#SBATCH --time-min=00:08:00
#SBATCH --output=logs/wan-vr-%A-%a.log
set -eu
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mode=frozen
if (( ${SLURM_ARRAY_TASK_ID:-0} % 2 )); then mode=lora; fi
exec "${CLOTH_PYTHON:-python3}" -u scripts/vr_wan_alltracker.py --first "$mode"
