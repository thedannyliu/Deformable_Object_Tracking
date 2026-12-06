#!/bin/bash
#SBATCH --job-name=cvx_tinycog_stem
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=models/cogVideoXDistillation/logs/%x_%j.out
# Stage A: trains TinyCog's CNN stem to reproduce the teacher's VAE latents. Submit from the repo root.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PWD/models/cogVideoXDistillation
CODE=models/cogVideoXDistillation/cogvideox_distill

python $CODE/distill.py --exp tinycog_stem --student tinycog --stage stem --cache data/cogvideox_distill/kubric --batch 4 --lr 1e-3 --max_steps 10000
