#!/bin/bash
#SBATCH --job-name=ditall_lora_8h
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
# Trains a new LoRA on 24-frame clips on both GPUs. The LR schedule is sized to end within 7.75 h,
# which leaves time for setup and the final checkpoint. Submit from the repo root.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
CODE=models/DiTallTracker/ditalltracker

python $CODE/train_timed.py --exp lora_8h --dit lora --hours 7.75
