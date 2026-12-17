#!/bin/bash
#SBATCH --job-name=domain-track
#SBATCH --partition=ice-bw-gpu
#SBATCH --gres=gpu:rtx_pro_6000_blackwell:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=40G
#SBATCH --time=12:00:00
#SBATCH --output=logs/domain-%j.log
set -eu
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
"${CLOTH_PYTHON:-python3}" -u "scripts/$1.py" "${@:2}"
if [[ $1 == evaluate_domain_comparison && ${3:-} == 25600 && ${2:-} != score ]]; then
  final="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results/wan_domain_comparison/score_25600
  if (( $(find "$final" -name '*.npz' | wc -l) == 384 )); then
    /usr/bin/flock "$final/score.lock" "${CLOTH_PYTHON:-python3}" -u scripts/evaluate_domain_comparison.py score 25600
  fi
fi
