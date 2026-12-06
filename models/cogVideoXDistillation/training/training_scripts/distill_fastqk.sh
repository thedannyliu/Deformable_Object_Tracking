#!/bin/bash
#SBATCH --job-name=cvx_fastqk
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=16:00:00
#SBATCH --output=models/cogVideoXDistillation/logs/%x_%j.out
# Distils Q/K into FastQK (AllTracker ConvNeXt + 4-block space-time transformer). Submit from the repo root.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PWD/models/cogVideoXDistillation
CODE=models/cogVideoXDistillation/cogvideox_distill

python $CODE/distill.py --exp fastqk4 --student fastqk --cache data/cogvideox_distill/kubric --w_gt 0.1 --max_steps 20000
