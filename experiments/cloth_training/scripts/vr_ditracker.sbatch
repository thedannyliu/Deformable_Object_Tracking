#!/bin/bash
#SBATCH -J dit-vr
#SBATCH -p ice-gpu
#SBATCH --gres=gpu:h100:1
#SBATCH -c 2
#SBATCH --mem=62G
#SBATCH -t 08:00:00
#SBATCH -o logs/dit-vr-%A-%a.log
set -eu
root=/storage/ice1/2/9/eliu354/Projects/Deformable-Tracking
cd "$root"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
exec ../WM/.venv-wan/bin/python -u scripts/vr_ditracker.py "$@"
