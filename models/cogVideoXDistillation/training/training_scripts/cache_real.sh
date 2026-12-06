#!/bin/bash
#SBATCH --job-name=cvx_cache_real
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --array=0-3
#SBATCH --output=models/cogVideoXDistillation/logs/%x_%A_%a.out
# Caches the teacher on unlabelled real videos (one 24-frame clip per video) placed in data/real_videos.
# Which videos go there is still open (see the plan). Submit from the repo root.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PWD/models/cogVideoXDistillation
CODE=models/cogVideoXDistillation/cogvideox_distill

python $CODE/cache_teacher.py --source videos --videos data/real_videos --out data/cogvideox_distill/real --shard $SLURM_ARRAY_TASK_ID --num_shards 4
