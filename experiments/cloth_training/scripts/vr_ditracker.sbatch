#!/bin/bash
#SBATCH -J dit-vr
#SBATCH -p ice-gpu
#SBATCH --gres=gpu:h100:1
#SBATCH -c 2
#SBATCH --mem=62G
#SBATCH -t 08:00:00
#SBATCH -o logs/dit-vr-%A-%a.log
set -eu
root="${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
cd "$root"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
exec "${CLOTH_PYTHON:-python3}" -u scripts/vr_ditracker.py "$@"
