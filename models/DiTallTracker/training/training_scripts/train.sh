#!/bin/bash
#SBATCH --job-name=ditall_2gpu
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:2
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=08:00:00
#SBATCH --output=models/DiTallTracker/logs/%x_%j.out
# Full 50k-step run: one GPU trains on 24-frame clips, the other on 56-frame clips. Submit from the repo root.
# It needs about 8 jobs; resubmitting resumes from the last checkpoint.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
CODE=models/DiTallTracker/ditalltracker

python $CODE/train_ditalltracker.py --exp full_2gpu
