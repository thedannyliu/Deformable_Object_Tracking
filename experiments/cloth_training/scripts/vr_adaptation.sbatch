#!/bin/bash
#SBATCH --job-name=vr-adapt
#SBATCH --partition=coc-gpu,ice-gpu,ice-bw-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=gpu-a100|gpu-l40s|gpu-rtxpro-blackwell|gpu-h200|gpu-h100
#SBATCH --cpus-per-task=2
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=logs/adapt-%x-%j.log
set -euo pipefail
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
py="${CLOTH_PYTHON:-python3}"
for arm in "$@"; do
    "$py" -u scripts/vr_adaptation.py "$arm" train
done
for arm in "$@"; do
    "$py" -u scripts/vr_adaptation.py "$arm" after
    if [[ $arm == dit_fresh ]]; then "$py" -u scripts/vr_adaptation.py "$arm" before; fi
done
