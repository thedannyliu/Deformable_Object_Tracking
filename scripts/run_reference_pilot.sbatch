#!/bin/bash
#SBATCH --job-name=cloth-reference-pilot
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --partition=coc-gpu
#SBATCH --gres=gpu:l40s:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=00:30:00
#SBATCH --output=results/reference-pilot-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
export OMP_NUM_THREADS=8
clip_id=${1:?Usage: sbatch scripts/run_reference_pilot.sbatch CLIP_ID ANNOTATOR_ID}
annotator_id=${2:-annotator_A}
case "$clip_id" in
  aloha_high_ep000_5to10|unitree_right_ep000_20to28) ;;
  *) echo "Unknown clip: $clip_id" >&2; exit 2 ;;
esac
if [[ ! "$annotator_id" =~ ^[A-Za-z0-9_-]+$ ]]; then
  echo 'Use an annotator ID containing only letters, digits, _ or -.' >&2
  exit 2
fi
queries="annotations/completed/${clip_id}_queries.json"
reference="annotations/completed/${clip_id}_${annotator_id}.csv"
for path in "$queries" "$reference"; do
  if [[ ! -s "$path" ]]; then
    echo "Missing annotation export: $path" >&2
    exit 2
  fi
done
output="results/${clip_id}_cotracker3_${SLURM_JOB_ID}"
.venv/bin/python scripts/run_cotracker.py \
  --clip "data/reference_pilot/${clip_id}" \
  --queries "$queries" \
  --output "$output"
.venv/bin/python scripts/score_reference.py \
  --reference "$reference" \
  --run "$output" \
  --output "${output}/reference_metrics.json"
.venv/bin/python scripts/compare_reference.py \
  --reference "$reference" --run "$output" --clip "data/reference_pilot/${clip_id}"
printf 'Results: %s\n' "$output"
