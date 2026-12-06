#!/bin/bash
#SBATCH --job-name=cvx_profile
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:v100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=models/cogVideoXDistillation/logs/%x_%j.out
# Usage: sbatch models/cogVideoXDistillation/scripts/profile.sbatch [student.pt ...]. Runs on a 16 GB V100.
# Peak memory and time of the teacher and the given students: features, the full tracker, and a training step.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PWD/models/cogVideoXDistillation
CODE=models/cogVideoXDistillation/cogvideox_distill

python $CODE/profile_memory.py --extract teacher "$@" --track teacher "$@" --train tinycog fastqk
