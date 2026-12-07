#!/bin/bash
#SBATCH --job-name=ditall_lr_search
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:2
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=02:00:00
#SBATCH --array=0-8
#SBATCH --output=models/DiTallTracker/logs/%x_%A_%a.out
# One trial of the LR search per array task: train_kubric_frac.py on 50% of CoTracker3 Kubric for 1.75 h on 2 GPUs
# (a fifth of a full run's time; each schedule is compressed into the trial). Submitted by lr_search.sh.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker
CODE=models/DiTallTracker/ditalltracker
INIT=${1:-checkpoints/alltracker.pth}
TAG=$(echo "${INIT#checkpoints/}" | sed -e 's/\.pth$//' -e 's/model-0*//' -e 's#/#_#g')  # e.g. alltracker
LRS=(3e-5 1e-4 3e-4)  # peak LR of the new 1x1 conv (quick_dit used 1e-4); AllTracker's layers get a tenth
SCHEDULES=(onecycle linear constant)
LR=${LRS[SLURM_ARRAY_TASK_ID / 3]}
SCHEDULE=${SCHEDULES[SLURM_ARRAY_TASK_ID % 3]}

python $CODE/train_kubric_frac.py --exp lr_search/$TAG/lr${LR}_$SCHEDULE --init_ckpt $INIT --data_pct 50 --hours 1.75 \
    --lr $LR --schedule $SCHEDULE
