#!/bin/bash
#SBATCH --job-name=cvx_tinycog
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
# Stage B: distils Q/K into TinyCog (6 CogVideoX blocks + stem), starting from the stem stage. Submit from the repo root.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PWD/models/cogVideoXDistillation
CODE=models/cogVideoXDistillation/cogvideox_distill

python $CODE/distill.py --exp tinycog6 --student tinycog --init checkpoints/cogvideox_distill/tinycog_stem/student-0010000.pt --cache data/cogvideox_distill/kubric --w_gt 0.1 --w_latent 0.1 --max_steps 20000
