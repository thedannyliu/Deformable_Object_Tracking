#!/bin/bash
#SBATCH --job-name=ditall_24f
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=16:00:00
#SBATCH --output=models/DiTallTracker/logs/%x_%j.out
# Full 50k-step run on 24-frame clips only, with 1 GPU. Submit from the repo root.
# It needs about 4 jobs; resubmitting resumes from the last checkpoint.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
CODE=models/DiTallTracker/ditalltracker

python $CODE/train_ditalltracker.py --exp full_24f_1gpu
