#!/bin/bash
#SBATCH --job-name=uniform-support
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=01:00:00
#SBATCH --output=results/uniform-support-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
export OMP_NUM_THREADS=8
clip_id=${1:?clip};clip=${2:?prepared};geometry=${3:?geometry}
queries="annotations/completed/${clip_id}_queries.json"
selection="results/${clip_id}_uniform_selection_${SLURM_JOB_ID}"
joint="results/${clip_id}_uniform_joint_${SLURM_JOB_ID}"
output="results/${clip_id}_uniform_support_${SLURM_JOB_ID}"
.venv/bin/python scripts/uniform_support_audit.py --clip "$clip" --queries "$queries" --output "$selection"
.venv/bin/python scripts/run_tapip3d_geometry.py --clip "$clip" --geometry "$geometry" --queries "$selection/queries.json" --output "$joint" --query-origin uniform_plus_probe
.venv/bin/python scripts/uniform_support_audit.py --clip "$clip" --queries "$queries" --output "$output" --joint-run "$joint"
.venv/bin/python scripts/compare_reference.py --clip "$clip" --reference "annotations/completed/${clip_id}_annotator_A.csv" --run "$output"
.venv/bin/python scripts/plot_tracking_diagnostics.py --run "$output"
