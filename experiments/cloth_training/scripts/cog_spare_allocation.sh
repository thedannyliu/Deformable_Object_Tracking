#!/bin/bash
# Run inside a team's existing allocation after its assigned training and scoring finish.
set -euo pipefail
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export PATH="${PATH:-/usr/local/bin:/usr/bin:/bin}:/opt/slurm/current/bin"
root="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results
primary=$1
arm=$2
task=$3
until test -s "$root/dit_vr_eight_pass/$primary/result.json"; do sleep 45; done
# Independently scheduled tasks keep their place in the queue. If one starts while
# this worker is active it takes over at a saved checkpoint or clip boundary.
state=$(squeue -h -j "$task" -o '%T')
[[ $state == PENDING ]] || exit 0
export COG_SPARE_WORKER=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
py="${CLOTH_PYTHON:-python3}"
stages=(train after)
if [[ $arm == cog_alltracker_seed43 ]]; then stages=(train before after); fi
for stage in "${stages[@]}"; do
    [[ ! -e "$root/vr_adaptation_496/$arm/scheduled_worker" ]] || exit 0
    "$py" -u scripts/vr_adaptation.py "$arm" "$stage"
done
"${CLOTH_CPU_PYTHON:-python3}" scripts/score_dit_vr_cutoff.py
