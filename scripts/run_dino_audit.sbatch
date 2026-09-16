#!/bin/bash
#SBATCH --job-name=dino-tracking-audit
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=02:00:00
#SBATCH --output=results/dino-audit-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
export OMP_NUM_THREADS=8
export OPENBLAS_NUM_THREADS=8
clip_id=${1:?clip};clip=${2:?prepared};geometry=${3:?geometry}
queries="annotations/completed/${clip_id}_queries.json"
selection="results/${clip_id}_dino_selection_${SLURM_JOB_ID}"
auto="results/${clip_id}_dino_auto_${SLURM_JOB_ID}"
joint="results/${clip_id}_dino_joint_${SLURM_JOB_ID}"
output="results/${clip_id}_dino_support_${SLURM_JOB_ID}"
.venv/bin/python scripts/select_dino_queries.py --clip "$clip" --queries "$queries" --output "$selection"
.venv/bin/python scripts/run_tapip3d_geometry.py --clip "$clip" --geometry "$geometry" --queries "$selection/auto_queries.json" --output "$auto" --query-origin dino_auto
.venv/bin/python scripts/run_tapip3d_geometry.py --clip "$clip" --geometry "$geometry" --queries "$selection/probe_queries.json" --output "$joint" --query-origin dino_plus_probe
.venv/bin/python scripts/finish_dino_audit.py --clip "$clip" --selection "$selection" --auto-run "$auto" --joint-run "$joint" --human-queries "$queries" --output "$output"
.venv/bin/python scripts/compare_reference.py --clip "$clip" --reference "annotations/completed/${clip_id}_annotator_A.csv" --run "$output"
.venv/bin/python scripts/plot_tracking_diagnostics.py --run "$output"
