#!/bin/bash
#SBATCH --job-name=vggt-tapip3d-audit
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=01:00:00
#SBATCH --output=results/vggt-tapip3d-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
export OMP_NUM_THREADS=8
clip_id=${1:-aloha_high_ep000_5to10}
annotator_id=${2:-annotator_A}
[[ "$annotator_id" =~ ^[A-Za-z0-9_-]+$ ]] || { echo 'Invalid annotator ID' >&2; exit 2; }
case "$clip_id" in
  aloha_high_ep000_5to10|unitree_right_ep000_20to28) clip="data/reference_pilot/${clip_id}" ;;
  youtube_cloth|youtube_wipe_table|youtube_hoodie|youtube_pant) clip="data/youtube_prepared/${clip_id}" ;;
  rigid_yellow_block|rigid_patterned_tray|rigid_rubiks_cube) clip="data/rigid_prepared/${clip_id}" ;;
  *) echo "Unknown clip: $clip_id" >&2; exit 2 ;;
esac
queries="annotations/completed/${clip_id}_queries.json"
reference="annotations/completed/${clip_id}_${annotator_id}.csv"
.venv/bin/python scripts/validate_annotation_exports.py --clip "$clip_id" --annotator "$annotator_id"
geometry="results/${clip_id}_vggt_${SLURM_JOB_ID}"
output="results/${clip_id}_vggt_tapip3d_${SLURM_JOB_ID}"
.venv/bin/python scripts/run_vggt_geometry.py --clip "$clip" --output "$geometry" --chunk-size 32
for mode in progressive continuous; do
  if [[ "$mode" == continuous ]]; then output="results/${clip_id}_vggt_tapip3d_continuous_${SLURM_JOB_ID}"; fi
  .venv/bin/python scripts/run_tapip3d_geometry.py --clip "$clip" --geometry "$geometry" --queries "$queries" --output "$output" --tracking-mode "$mode"
  .venv/bin/python scripts/compare_reference.py --clip "$clip" --reference "$reference" --run "$output"
  .venv/bin/python scripts/plot_tracking_diagnostics.py --run "$output"
  .venv/bin/python scripts/build_results_index.py
  printf 'Completed GT + prediction overlays: %s\n' "$output"
done
