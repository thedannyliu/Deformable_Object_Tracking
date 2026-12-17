#!/bin/bash
#SBATCH --job-name=native-vr
#SBATCH --partition=coc-gpu,ice-gpu,ice-bw-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=gpu-l40s|gpu-a100|gpu-rtxpro-blackwell
#SBATCH --cpus-per-task=2
#SBATCH --mem=40G
#SBATCH --time=12:00:00
#SBATCH --requeue
#SBATCH --output=logs/native-%j.log
set -euo pipefail
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export TORCH_HOME="$HOME/.cache/torch"
out="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results/native_alltracker_matched
py="${CLOTH_PYTHON:-python3}"
if [[ ${1:-} == eval ]]; then exec "$py" -u scripts/native_alltracker_eval.py "$2"; fi
# The warm-up can already be running in a separate Slurm allocation.
mkdir -p "$out/warmup"
if ! [[ -e "$out/warmup/complete" ]]; then
    flock "$out/warmup/training.lock" true
    "$py" -u scripts/train_wan_alltracker.py --mode native --epoch --frames 16 --steps 496
    "$py" -c 'import sys,torch; s=torch.load(sys.argv[1],weights_only=True,map_location="cpu"); assert s["step"]==496 and s["mode"]=="native"' "$out/warmup/latest.pt"
    touch "$out/warmup/complete"
fi
for step in 496 992 25600; do
    if [[ $step != 496 && ! -s "$out/vr/step_$step.pt" ]]; then
        remaining=$(( SLURM_JOB_END_TIME - $(date +%s) - 480 ))
        if (( remaining > 0 )); then "$py" -u scripts/train_domain_comparison.py vr --native --until "$step" --seconds "$remaining"; fi
        if [[ ! -s "$out/vr/step_$step.pt" ]]; then
            scontrol requeue "$SLURM_JOB_ID" || sbatch --parsable scripts/native_matched.sbatch
            exit 0
        fi
    fi
    if [[ ! -s "$out/score_$step/summary.md" && -z "$(squeue --me -h -n "native-e$step" -o '%i')" ]]; then
        sbatch --parsable --time=01:00:00 --job-name="native-e$step" scripts/native_matched.sbatch eval "$step"
    fi
done
