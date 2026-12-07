#!/bin/bash
#SBATCH --job-name=ditall_kubric_frac
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:2
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=08:00:00
#SBATCH --array=20-90:10
#SBATCH --output=models/DiTallTracker/logs/%x_%A_%a.out
# Fine-tunes a DiTAllTracker checkpoint as train_lora_8h.sh trained it (24-frame clips, 2 GPUs, 7.75 h), on 20%, 30%,
# ..., 90% of CoTracker3 Kubric: one array task per percentage. The last 10% of the videos is held out for validation.
# Uses the LR and schedule that hyperparameter_tuning/lr_search.sh picked for the same checkpoint, so run that first.
# Submit from the repo root; the checkpoint argument is optional:
#   sbatch models/DiTallTracker/training/training_scripts/train_kubric_frac.sh [checkpoint]
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
CODE=models/DiTallTracker/ditalltracker
INIT=${1:-checkpoints/ditalltracker/lora_8h/model-000005925.pth}
TAG=$(basename "$(dirname "$INIT")")_$(basename "$INIT" .pth | sed 's/^model-0*//')  # e.g. lora_8h_5925
PCT=$SLURM_ARRAY_TASK_ID

python $CODE/train_kubric_frac.py --exp kubric_frac/$TAG/pct$PCT --init_ckpt $INIT --data_pct $PCT --hours 7.75 \
    --hparams models/DiTallTracker/training/hyperparameter_tuning/lr_search_best_$TAG.json
