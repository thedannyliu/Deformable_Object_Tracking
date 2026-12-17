#!/bin/bash
set -eu
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
root="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results/wan_domain_comparison
while [[ ! -s "$root/score_992/comparison.json" ]]; do sleep 25; done
end=$(scontrol show job "$SLURM_JOB_ID" -o | tr ' ' '\n' | sed -n 's/^EndTime=//p')
budget=$(( $(date -d "$end" +%s) - $(date +%s) - 600 ))
if (( budget>300 )); then
  exec /bin/bash scripts/domain_gpu.sbatch train_domain_comparison "$1" --until 25600 --seconds "$budget" --spare
fi
