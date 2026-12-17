#!/bin/bash
#SBATCH --job-name=ditall_vr512
#SBATCH --partition=hays-lab
#SBATCH --account=hays-lab
#SBATCH --qos=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --constraint=a40
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=16:00:00
#SBATCH --output=models/DiTallTracker/logs/%x_%j.out
# 512 px: the 256x256 clips are upsampled bilinearly (cv2.INTER_LINEAR) to 512x512 inside
# tracking_benchmark/adapters/run_ditalltracker.py. Needs an Ampere-or-newer GPU: on a 24 GB Turing card
# (RTX 6000) CogVideoX attention at 512 px runs out of memory.
# Usage, from the repo root: sbatch models/DiTallTracker/scripts/eval_vr_folding_512.sbatch <key in configs/ditalltracker_models.json>
set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"
bash models/DiTallTracker/scripts/eval_vr_folding.sh "${1:?config key}" 512
