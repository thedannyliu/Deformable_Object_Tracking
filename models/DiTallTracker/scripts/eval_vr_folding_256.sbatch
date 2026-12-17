#!/bin/bash
#SBATCH --job-name=ditall_vr256
#SBATCH --partition=hays-lab
#SBATCH --account=hays-lab
#SBATCH --qos=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --constraint=a40|rtx_6000
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=16:00:00
#SBATCH --output=models/DiTallTracker/logs/%x_%j.out
# 256 px: native clip size, no resize; the input size of the WAN + AllTracker and native AllTracker
# team runs. Peak 11.5 GiB on the longest (147-frame) clip.
# Usage, from the repo root: sbatch models/DiTallTracker/scripts/eval_vr_folding_256.sbatch <key in configs/ditalltracker_models.json>
set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"
bash models/DiTallTracker/scripts/eval_vr_folding.sh "${1:?config key}" 256
