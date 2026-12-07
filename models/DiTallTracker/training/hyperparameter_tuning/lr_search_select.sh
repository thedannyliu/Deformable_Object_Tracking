#!/bin/bash
#SBATCH --job-name=ditall_lr_select
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=models/DiTallTracker/logs/%x_%j.out
# Scores the LR-search trials and their starting checkpoint on the held-out CoTracker3 Kubric videos, and writes the
# best trial's lr and schedule to lr_search_best_<tag>.json. Submitted by lr_search.sh after the trials end.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
HERE=models/DiTallTracker/training/hyperparameter_tuning
INIT=${1:-checkpoints/ditalltracker/lora_8h/model-000005925.pth}
TAG=$(basename "$(dirname "$INIT")")_$(basename "$INIT" .pth | sed 's/^model-0*//')  # e.g. lora_8h_5925

python $HERE/lr_search_select.py checkpoints/ditalltracker/lr_search/$TAG --out $HERE/lr_search_best_$TAG.json
