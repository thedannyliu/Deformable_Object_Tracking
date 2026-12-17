#!/bin/bash
#SBATCH --job-name=dit-vr8
#SBATCH --partition=coc-gpu,ice-gpu,ice-bw-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=gpu-a100|gpu-l40s|gpu-rtxpro-blackwell|gpu-h200|gpu-h100
#SBATCH --cpus-per-task=2
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=logs/dit-vr8-%j.log
set -euo pipefail
cd /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
exec ../WM/.venv-wan/bin/python -u scripts/dit_vr_continuation.py "$@"
