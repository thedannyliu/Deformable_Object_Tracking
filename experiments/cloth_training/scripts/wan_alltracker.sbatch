#!/bin/bash
#SBATCH --job-name=wan-alltracker
#SBATCH --partition=ice-gpu
#SBATCH --gres=gpu:h100:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=40G
#SBATCH --time=02:00:00
#SBATCH --output=logs/wan-alltracker-%j.log
set -eu
cd /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
exec ../WM/.venv-wan/bin/python -u scripts/train_wan_alltracker.py "$@"
