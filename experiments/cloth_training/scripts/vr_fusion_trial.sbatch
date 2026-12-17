#!/bin/bash
#SBATCH --job-name=vr-cost-fusion
#SBATCH --partition=ice-bw-gpu
#SBATCH --gres=gpu:rtx_pro_6000_blackwell:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=42G
#SBATCH --time=03:00:00
#SBATCH --output=logs/fusion-%j.log
set -euo pipefail
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
out="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results/vr_wan_separate_cost_496
mkdir -p "$out"
# Both a live allocation and its Slurm relay can resume this job on the same GPU.
exec 9>"$out/worker-${SLURM_JOB_ID}-${CUDA_VISIBLE_DEVICES:-0}.lock"
flock 9
for stage in before after; do
  if [[ -s "$out/${stage}_scores.json" ]]; then continue; fi
  if [[ "$stage" == after ]]; then "${CLOTH_PYTHON:-python3}" -u scripts/vr_fusion_trial.py train; fi
  while [[ ! -d "$out/$stage" ]] || (( $(find "$out/$stage" -name '*.npz' | wc -l) < 192 )); do
    "${CLOTH_PYTHON:-python3}" -u scripts/vr_fusion_trial.py "$stage"
  done
  "${CLOTH_CPU_PYTHON:-python3}" -u scripts/score_vr_fusion_trial.py "$stage"
done
