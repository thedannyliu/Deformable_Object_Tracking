#!/bin/bash
#SBATCH --job-name=ditall_quick
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=05:00:00
#SBATCH --output=models/DiTallTracker/logs/%x_%j.out
# Do the Q/K features help? Fine-tunes AllTracker with and without them for 2,000 steps, then compares both on DAVIS.
# Submit from the repo root.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
CODE=models/DiTallTracker/ditalltracker

python $CODE/train_ditalltracker.py --exp quick_control --dit none --max_steps 2000
python $CODE/train_ditalltracker.py --exp quick_dit --dit released --max_steps 2000
python $CODE/eval_ditalltracker.py checkpoints/alltracker.pth checkpoints/ditalltracker/quick_control checkpoints/ditalltracker/quick_dit
