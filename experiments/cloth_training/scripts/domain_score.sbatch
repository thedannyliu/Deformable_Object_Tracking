#!/bin/bash
#SBATCH --job-name=domain-score
#SBATCH --partition=coc-cpu,ice-cpu
#SBATCH --cpus-per-task=1
#SBATCH --mem=12G
#SBATCH --time=03:00:00
#SBATCH --output=logs/domain-score-%j.log
set -euo pipefail
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
out="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results/wan_domain_comparison
step=$1
dir="$out/score_$step"
if [[ $step == 25600 && ! -s "$out/vr/step_25600.pt" || $step == 25600 && ! -s "$out/kubric/step_25600.pt" ]]; then exit 3; fi
while [[ ! -d "$dir/vr" || ! -d "$dir/kubric" ]] || (( $(find "$dir" -type f -name '*.npz' | wc -l) < 384 )); do sleep 15; done
/bin/bash scripts/domain_gpu.sbatch evaluate_domain_comparison score "$step"
