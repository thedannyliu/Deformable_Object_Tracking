#!/bin/bash
#SBATCH --job-name=ditall_eval
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=models/DiTallTracker/logs/%x_%j.out
# Usage, from the repo root: sbatch models/DiTallTracker/scripts/eval.sbatch <checkpoint or run folder> ...
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
CODE=models/DiTallTracker/ditalltracker

python $CODE/eval_ditalltracker.py "$@"
