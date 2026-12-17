#!/bin/bash
#SBATCH --job-name=cog-confidence
#SBATCH --partition=coc-gpu,ice-gpu,ice-bw-gpu
#SBATCH --constraint=gpu-a40|gpu-a100|gpu-l40s|gpu-h100|gpu-h200|gpu-rtxpro-blackwell
#SBATCH --gres=gpu:1
#SBATCH --mem=56G
#SBATCH --cpus-per-task=2
#SBATCH --time=03:00:00
#SBATCH --output=logs/cog-confidence-%A-%a.log
#SBATCH --array=0-2
set -euo pipefail
cd /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
arms=(cog_alltracker_five cog_alltracker_seed43 cog_alltracker_five_seed43)
arm=${arms[${SLURM_ARRAY_TASK_ID}]}
py=../WM/.venv-wan/bin/python
"$py" -u scripts/vr_adaptation.py "$arm" train
if [[ $arm == cog_alltracker_seed43 ]]; then
    "$py" -u scripts/vr_adaptation.py "$arm" before
fi
"$py" -u scripts/vr_adaptation.py "$arm" after
