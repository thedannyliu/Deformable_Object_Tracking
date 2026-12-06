#!/bin/bash
#SBATCH --job-name=cvx_cache_kubric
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
# Caches the teacher's Q/K and VAE latents for the 24-frame Kubric clips (5,737 clips, ~55 GB), in 4 shards.
# Resubmitting skips finished clips. Submit from the repo root.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PWD/models/cogVideoXDistillation
CODE=models/cogVideoXDistillation/cogvideox_distill

python $CODE/cache_teacher.py --source kubric --out data/cogvideox_distill/kubric --shard $SLURM_ARRAY_TASK_ID --num_shards 4
