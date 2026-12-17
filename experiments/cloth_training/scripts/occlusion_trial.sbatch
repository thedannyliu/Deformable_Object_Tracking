#!/bin/bash
#SBATCH --job-name=wan-vr-occlusion
#SBATCH --partition=coc-cpu
#SBATCH --cpus-per-task=2
#SBATCH --mem=1G
#SBATCH --time=04:00:00
#SBATCH --output=logs/occlusion-%j.log
set -euo pipefail
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
a100=${1:?A100 allocation required}
l40s=${2:?L40S allocation required}
out="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results/wan_vr_occlusion_trial
mkdir -p "$out"
exec 9>"$out/controller.lock"
flock -n 9 || exit 0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
run_gpu() {
    local allocation=$1
    shift
    srun --jobid="$allocation" --overlap -N1 -n1 -c2 --mem=32G --export=ALL \
        "${CLOTH_PYTHON:-python3}" -u "$@"
}
train() {
    local allocation=$1 arm=$2 target=$3
    if [[ ! -s "$out/$arm/step_$target.pt" ]]; then
        run_gpu "$allocation" scripts/train_domain_comparison.py vr --occlusion-trial "$arm" --until "$target"
    fi
    test -s "$out/$arm/step_$target.pt"
}
evaluate() {
    run_gpu "$a100" scripts/score_occlusion_trial.py "$1"
}

# Both arms use the same physical GPU for each corresponding update and evaluation.
train "$a100" weighted 25848
train "$l40s" weighted 26096 &
weighted_pid=$!
train "$a100" control 25848
wait "$weighted_pid"
train "$l40s" control 26096 &
control_pid=$!
evaluate weighted
wait "$control_pid"
evaluate control
run_gpu "$a100" scripts/score_occlusion_trial.py compare
