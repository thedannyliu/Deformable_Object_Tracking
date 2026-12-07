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
# Trains DiTAllTracker as quick_dit does (CogVideoX-2B + DiTracker's released LoRA frozen; AllTracker and the 1x1 conv
# train) for 7.75 h on 2 GPUs, on 20%, 30%, ..., 90% of CoTracker3 Kubric: one array task per percentage. The last 10%
# of the videos is held out for validation. Starts from the released AllTracker weights unless given a checkpoint,
# and uses the LR and schedule lr_search.sh picked for that checkpoint, so run that first. Submit from the repo root:
#   sbatch models/DiTallTracker/training/training_scripts/train_kubric_frac.sh [AllTracker checkpoint]
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
CODE=models/DiTallTracker/ditalltracker
INIT=${1:-checkpoints/alltracker.pth}
TAG=$(echo "${INIT#checkpoints/}" | sed -e 's/\.pth$//' -e 's/model-0*//' -e 's#/#_#g')  # e.g. alltracker
PCT=$SLURM_ARRAY_TASK_ID

python $CODE/train_kubric_frac.py --exp kubric_frac/$TAG/pct$PCT --init_ckpt $INIT --data_pct $PCT --hours 7.75 \
    --hparams models/DiTallTracker/training/hyperparameter_tuning/lr_search_best_$TAG.json
