#!/bin/bash
#SBATCH --job-name=cvx_eval
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=06:00:00
#SBATCH --output=models/cogVideoXDistillation/logs/%x_%j.out
# Usage, from the repo root: sbatch models/cogVideoXDistillation/scripts/eval.sbatch teacher <student.pt> ...
# The zero-shot matching probe, then DiTallTracker with each extractor and quick_dit's head, on clean + corrupted DAVIS.
set -e
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PWD/models/cogVideoXDistillation
CODE=models/cogVideoXDistillation/cogvideox_distill

python $CODE/probe_davis.py "$@"
python $CODE/eval_tracker.py --head checkpoints/ditalltracker/quick_dit "$@"
