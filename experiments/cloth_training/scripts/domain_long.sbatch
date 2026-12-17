#!/bin/bash
#SBATCH --job-name=domain-20pct
#SBATCH --partition=ice-bw-gpu
#SBATCH --gres=gpu:rtx_pro_6000_blackwell:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=40G
#SBATCH --time=12:00:00
#SBATCH --output=logs/domain-long-%j.log
set -euo pipefail
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
domain=$1
case "$domain" in kubric|vr) ;; *) exit 2;; esac
out="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results/wan_domain_comparison
test -s "$out/score_992/comparison.json"
if [[ -s "$out/$domain/step_25600.pt" ]]; then
  # A predecessor can end after writing the milestone, before submitting evaluation.
  if [[ -s "$out/score_25600/comparison.json" ]]; then exit 0; fi
  if [[ -n "$(squeue --noheader --user="$USER" --name="eval-final-$domain" --format='%i')" ]]; then exit 0; fi
  exec /bin/bash scripts/domain_gpu.sbatch evaluate_domain_comparison "$domain" 25600
fi
end=${SLURM_JOB_END_TIME:-$(date -d '+12 hours' +%s)}
# Keep time for cold imports, a clean checkpoint and requeue on shared GPUs.
budget=$(( end - $(date +%s) - 600 ))
((budget>0))
/bin/bash scripts/domain_gpu.sbatch train_domain_comparison "$domain" --until 25600 --seconds "$budget"
if [[ -s "$out/$domain/step_25600.pt" ]]; then
  sbatch --parsable --time=02:00:00 --job-name="eval-final-$domain" scripts/domain_gpu.sbatch evaluate_domain_comparison "$domain" 25600
else
  # Requeue retains the job resources and dependencies while restarting from latest.pt.
  scontrol requeue "$SLURM_JOB_ID" || sbatch --parsable scripts/domain_long.sbatch "$domain"
fi
