#!/bin/bash
#SBATCH --job-name=rgb-tracking-audit
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=01:00:00
#SBATCH --output=results/rgb-tracker-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
export OMP_NUM_THREADS=8
model=${1:?MODEL required};clip_id=${2:?CLIP_ID required}
case "$model" in cotracker3_online|bootstapir|alltracker) ;; *) exit 2 ;; esac
case "$clip_id" in
  aloha_high_ep000_5to10) clip="data/reference_pilot/$clip_id" ;;
  youtube_cloth|youtube_wipe_table) clip="data/youtube_prepared/$clip_id" ;;
  rigid_yellow_block|rigid_patterned_tray|rigid_rubiks_cube) clip="data/rigid_prepared/$clip_id" ;;
  *) echo 'Unknown or unapproved clip.' >&2; exit 2 ;;
esac
queries="annotations/completed/${clip_id}_queries.json"
reference="annotations/completed/${clip_id}_annotator_A.csv"
output="results/${clip_id}_${model}_${SLURM_JOB_ID}"
.venv/bin/python scripts/validate_annotation_exports.py --clip "$clip_id" --annotator annotator_A
.venv/bin/python scripts/run_rgb_tracker.py --model "$model" --clip "$clip" --queries "$queries" --output "$output"
.venv/bin/python scripts/compare_reference.py --clip "$clip" --reference "$reference" --run "$output"
.venv/bin/python scripts/plot_tracking_diagnostics.py --run "$output"
printf 'Completed GT + prediction overlays: %s\n' "$output"
